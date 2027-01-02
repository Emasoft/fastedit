"""Cross-file symbol relocation: ``move_to_file``.

Milestone 4 (VAL-M4-001..003). Relocates a function / class / method from
``from_file`` into ``to_file`` and rewrites every dependent file's import
statement so the symbol still resolves.

Design:
    * Source span detection reuses :mod:`.ast_utils` (``get_ast_map`` +
      ``_resolve_symbol``) — the same AST pass that backs ``delete_symbol``
      and ``move_symbol``. No duplication.
    * Consumer discovery runs through ``tldr references <symbol> <root>``
      at workspace scope. On tldr's AST-native langs (python, typescript,
      go, rust) we filter by ``kind == "import"``. On the other 9 langs
      tldr emits ``kind == "other"``, so we fall back to a text-level
      heuristic — a per-language regex that recognizes that language's
      import syntax — applied to the reference's ``context`` line.
    * Writes are staged and applied atomically at the end so a crash
      mid-plan leaves the tree coherent (``_atomic_write`` snapshots into
      ``BackupStore`` for ``fast_undo``).

Milestone 4.7: per-language import rewriters. Python + JS/TS still use
the hand-tuned rewriters below; java, kotlin, go, rust, swift, c#, ruby,
php, scala, elixir, lua, c, and cpp each get a thin rewriter that:

    (1) derives the new module/namespace path from ``to_file`` relative
        to ``project_root`` (dotted path for JVM-family langs, backslash
        path for PHP, filesystem path for ruby/lua/go/C-family, crate::
        path for rust), and
    (2) performs a substring replacement inside the already-identified
        import line, swapping the old module segment for the new one.

Rust's ``use`` trees add one extra case: a braced multi-import
``use crate::foo::{Bar, Baz};`` where only ``Bar`` is being moved — we
split into ``use crate::foo::{Baz};`` plus a fresh
``use crate::new::Bar;``. Nested braces / wildcard imports / renamed
items (``use foo::Bar as Renamed;``) are flagged as manual review
rather than attempting a half-handled rewrite that could break valid
code.

Same-file moves (``from_file == to_file``) are rejected with a hint to
use ``fast_move`` / the ``move`` CLI subcommand.
"""

from __future__ import annotations

import ast
import codecs
import contextlib
import os
import re
import warnings
from dataclasses import dataclass, field
from pathlib import Path

from ..data_gen.ast_analyzer import detect_language, parse_code, validate_parse
from ..io_utils import UnsupportedEncodingError, read_source
from ..split_join import (
    detect_line_ending,
    normalize_bare_cr_for_ast,
    normalize_line_endings,
    split_lines,
    split_lines_keepends,
)
from .ast_utils import (
    ASTNode,
    _resolve_symbol,
    get_ast_map,
    get_ast_map_from_source,
    symbol_name,
    symbol_not_found,
)
from .caller_safety import _PROJECT_ROOT_MARKERS, _find_project_root
from .file_named_imports import (
    block_around_the_file,
    end_of_guard,
    find_import_of_target,
    leads_to,
    names_go_folder,
    needs_review,
    nothing_is_left,
    path_for,
)
from .missing_names import missing_name_warnings
from .module_level import place_above_first_use, update_all
from .rename import (
    _collect_skip_ranges,
    _files_tldr_searches,
    _in_skip_zone,
    _run_tldr_references,
    with_files_tldr_misreads,
)
from .surroundings import Surroundings, header_length

# ---------------------------------------------------------------------------
# Supported extensions and language families.
# ---------------------------------------------------------------------------
#
# Each language family has:
#   * A set of file extensions that dispatch to it.
#   * A ``_import_specifier_for_<family>`` function that converts a
#     ``to_file`` path into the string used in that language's import
#     statement (dotted path / backslash path / relative fs path / etc).
#   * A ``_rewrite_<family>_import_line`` function that takes an
#     already-identified import line and produces the rewritten text.
#   * A ``_looks_like_import_line_<family>`` text matcher used on
#     non-AST-native langs where tldr emits ``kind="other"`` for every
#     reference, including imports.
#
# Langs that share syntax (java/kotlin/scala — all dotted, with minor
# trailing-punctuation differences) share a rewriter; the dispatcher
# selects the right one per extension.

_PY_EXTS = frozenset({".py", ".pyi", ".pyw"})
_TS_EXTS = frozenset({".ts", ".tsx", ".js", ".jsx", ".mjs", ".cjs", ".mts", ".cts"})
# The endings of an import path that stand for a TS file, by the ending of that file (TS ES modules).
_TS_STAND_INS = {".ts": (".js",), ".tsx": (".js", ".jsx"), ".mts": (".mjs",), ".cts": (".cjs",)}
_TS_BUILT = frozenset(ending for endings in _TS_STAND_INS.values() for ending in endings)
# A file that no import finds when its path has no ending (issue #265).
_ENDING_IS_NEEDED = frozenset({".mjs", ".cjs", ".mts", ".cts"})
_JAVA_EXTS = frozenset({".java"})
_KOTLIN_EXTS = frozenset({".kt", ".kts"})
_SCALA_EXTS = frozenset({".scala"})
_CSHARP_EXTS = frozenset({".cs"})
_PHP_EXTS = frozenset({".php"})
_GO_EXTS = frozenset({".go"})
_RUST_EXTS = frozenset({".rs"})
_SWIFT_EXTS = frozenset({".swift"})
_RUBY_EXTS = frozenset({".rb"})
_ELIXIR_EXTS = frozenset({".ex", ".exs"})
_LUA_EXTS = frozenset({".lua"})
_C_EXTS = frozenset({".c", ".h"})
_CPP_EXTS = frozenset({".cpp", ".cc", ".cxx", ".hpp", ".hh"})

_SUPPORTED_EXTS = (
    _PY_EXTS | _TS_EXTS | _JAVA_EXTS | _KOTLIN_EXTS | _SCALA_EXTS
    | _CSHARP_EXTS | _PHP_EXTS | _GO_EXTS | _RUST_EXTS | _SWIFT_EXTS
    | _RUBY_EXTS | _ELIXIR_EXTS | _LUA_EXTS | _C_EXTS | _CPP_EXTS
# The imports of .pyi and .pyw are read, but fastedit has no symbols for them. In .cjs no `export` loads.
) - {".pyi", ".pyw", ".cjs"}


def _ext_family(ext: str) -> str | None:
    """Return the rewriter-family name for a file extension, or None."""
    if ext in _PY_EXTS:
        return "python"
    if ext in _TS_EXTS:
        return "ts"
    if ext in _JAVA_EXTS:
        return "java"
    if ext in _KOTLIN_EXTS:
        return "kotlin"
    if ext in _SCALA_EXTS:
        return "scala"
    if ext in _CSHARP_EXTS:
        return "csharp"
    if ext in _PHP_EXTS:
        return "php"
    if ext in _GO_EXTS:
        return "go"
    if ext in _RUST_EXTS:
        return "rust"
    if ext in _SWIFT_EXTS:
        return "swift"
    if ext in _RUBY_EXTS:
        return "ruby"
    if ext in _ELIXIR_EXTS:
        return "elixir"
    if ext in _LUA_EXTS:
        return "lua"
    if ext in _C_EXTS:
        return "c"
    if ext in _CPP_EXTS:
        return "cpp"
    return None


@dataclass
class ImportRewrite:
    """One file's worth of import changes for a move operation."""

    file: str
    line: int
    old_import: str
    new_import: str
    # When True, the old line had other symbols on it and we split the
    # moved name into a fresh line targeting the new module. The old
    # line is preserved with the moved name stripped.
    split: bool = False
    # True when the rewrite could not be applied automatically and is
    # surfaced as a manual-review hint.
    manual_review: bool = False
    reason: str = ""


@dataclass
class MoveToFilePlan:
    """Result of planning and/or executing a cross-file move."""

    symbol: str
    from_file: str
    to_file: str
    # 1-indexed inclusive span of the extracted symbol in the ORIGINAL
    # source file (pre-removal). Useful for CLI dry-run display.
    source_span: tuple[int, int]
    # 1-indexed line in ``to_file`` AFTER which the symbol will be
    # inserted (0 means "at top of file"; file-end insertion uses the
    # pre-insertion line count).
    insertion_line: int
    # Every caller-file rewrite we planned. Flagged entries with
    # ``manual_review=True`` were not applied automatically.
    import_rewrites: list[dict] = field(default_factory=list)
    # Files we identified as importers but chose not to rewrite (wildcard
    # imports, re-exports, etc.). Paired with a short reason string.
    skipped_importers: list[dict] = field(default_factory=list)
    # Files that use the symbol and import the target already (issue #169).
    unchanged_users: list[str] = field(default_factory=list)
    # True when the plan was applied (files written), False on dry-run.
    applied: bool = False
    # Free-form human message suitable for CLI/MCP output.
    message: str = ""
    # Issue 39: advisories that do not stop the move (an emptied source
    # file). The CLI prints them to stderr; MCP appends them to the message.
    warnings: list[str] = field(default_factory=list)


# ---------------------------------------------------------------------------
# tldr helpers — local to this module to keep coupling minimal.
# ---------------------------------------------------------------------------


# Per-language import-line recognizers. Used to filter tldr refs when the
# ``--kinds import`` upstream filter doesn't fire — i.e., on non-AST-
# native langs where every reference is ``kind="other"``. These regexes
# only have to match the *import line text*, not the full import
# grammar; they run against the line's stripped content.
_IMPORT_LINE_PATTERNS: dict[str, re.Pattern] = {
    "python": re.compile(r"^\s*(from\s+\S+\s+import\b|import\s+\S)"),
    # ``export ... from`` imports a name too, although tldr calls it a read (issue #254).
    "ts": re.compile(r"^\s*(?:import\b|export(?:\s+type)?\s*(?:\*(?:\s*as\s+[\w$]+)?|\{[^}]*\})\s*from\b)"),
    "java": re.compile(r"^\s*import\s+[\w.]+;?\s*$"),
    "kotlin": re.compile(r"^\s*import\s+[\w.]+(?:\s+as\s+\w+)?\s*$"),
    "scala": re.compile(r"^\s*import\s+[\w.]+(?:\.\{[^}]+\})?\s*$"),
    "csharp": re.compile(r"^\s*using\s+[\w.]+\s*;"),
    "php": re.compile(r"^\s*use\s+(?:(?:function|const)\s+)?[\w\\]+(?:\s+as\s+\w+)?\s*;"),
    "go": re.compile(r"^\s*(?:import\s+)?\"[^\"]+\"\s*$"),
    "rust": re.compile(r"^\s*(?:pub\s+)?use\s+[\w:{},\s\*]+;"),
    "swift": re.compile(r"^\s*import\s+[\w.]+\s*$"),
    "ruby": re.compile(r"^\s*(require|require_relative|load)\s+['\"][^'\"]+['\"]"),
    "elixir": re.compile(r"^\s*(alias|import|require|use)\s+[\w.]+"),
    "lua": re.compile(r"^\s*(?:local\s+\w+\s*=\s*)?require\s*[\(\"']"),
    "c": re.compile(r"^\s*#include\s+[<\"][^>\"]+[>\"]"),
    "cpp": re.compile(r"^\s*#include\s+[<\"][^>\"]+[>\"]"),
}


def _is_import_line_for(family: str, line: str) -> bool:
    """Return True when ``line`` looks like an import statement in ``family``.

    Used as a text-level fallback when tldr emits ``kind="other"`` for
    every reference (non-AST-native langs). The match is intentionally
    loose — we already know the ref points at the symbol in question,
    so we just need to confirm we're looking at an import statement
    and not a usage site.
    """
    pattern = _IMPORT_LINE_PATTERNS.get(family)
    if pattern is None:
        return False
    return bool(pattern.match(line))


def _filter_refs_to_imports(
    refs: list[dict], family: str,
) -> list[dict]:
    """Return only the refs whose line looks like an import in ``family``.

    AST-native langs (python/ts/go/rust) get tldr's semantic ``kind``
    checked first; falls back to text match for consistency.
    """
    out: list[dict] = []
    for r in refs:
        if r.get("kind") == "import":
            out.append(r)
            continue
        # Text-level match on the ref's context line.
        ctx = r.get("context")
        if isinstance(ctx, str) and _is_import_line_for(family, ctx):
            out.append(r)
    return out


# Languages where the import statement names the FILE, not the symbol:
#   * Ruby:  require_relative "a"  — path string
#   * Go:    import "./a"          — path string (when local)
#   * Lua:   require "a"           — path string
#   * C/C++: #include "a.h"        — header path
#
# tldr's ``references <symbol>`` can't find these lines because the
# symbol name doesn't appear in them. We instead scan project files
# for lines mentioning the source file's basename, within an import-
# shaped line.
_FILE_NAMED_IMPORT_FAMILIES = frozenset({"ruby", "go", "lua", "c", "cpp"})
# Their new path comes from the old import line. Go, like the dotted languages, names it from the searched folder.
_PATH_FROM_THE_IMPORT = _FILE_NAMED_IMPORT_FAMILIES - {"go"}

# Issue 39: families whose import line names the moved SYMBOL itself, so the
# import of it in the destination is dropped or narrowed once the symbol is
# defined there. Swift and Elixir lines name modules (an alias may still be
# needed), so their destination imports go to manual review; the
# _FILE_NAMED_IMPORT_FAMILIES never reach that planner, because their line
# names the source file, which the destination may still need.
_DROPPABLE_DESTINATION_IMPORT_FAMILIES = frozenset(
    {"python", "ts", "rust", "java", "kotlin", "scala", "csharp", "php"},
)


def _scan_file_named_imports(
    family: str,
    from_file: Path,
    root: Path,
) -> list[dict]:
    """Scan ``root`` for import lines referencing ``from_file`` by path.

    Walks every file under ``root`` matching the family's extension set
    and returns synthetic ref dicts (``file``, ``line``, ``context``,
    ``kind="import"``) for each import line that names the source
    file's basename or stem.

    Returns an empty list on read failures. Only an import whose path leads
    to ``from_file`` counts, not one of another file with the same name.
    """
    exts_by_family = {
        "ruby": _RUBY_EXTS,
        "go": _GO_EXTS,
        "lua": _LUA_EXTS,
        "c": _C_EXTS | _CPP_EXTS,   # headers often included cross-family
        "cpp": _C_EXTS | _CPP_EXTS,
    }
    exts = exts_by_family.get(family)
    if exts is None:
        return []

    out: list[dict] = []
    try:
        from_resolved = from_file.resolve()
    except OSError:
        from_resolved = from_file

    for path in root.rglob("*"):
        if not path.is_file():
            continue
        if path.suffix not in exts:
            continue
        try:
            if path.resolve() == from_resolved:
                continue
        except OSError:
            pass
        try:
            content = path.read_text(encoding="utf-8-sig", errors="replace")  # a BOM would hide an import in line 1
        except OSError:
            continue
        for i, line in enumerate(split_lines(content), start=1):
            stripped = line.strip()
            if not _is_import_line_for(family, stripped):
                continue
            if not leads_to(family, line, path, from_file, root):
                continue
            out.append({
                "file": str(path),
                "line": i,
                "context": line,
                "kind": "import",
            })
    return out


# ---------------------------------------------------------------------------
# Module-path conversion — per language.
# ---------------------------------------------------------------------------


def _dotted_module_for(file_path: Path, project_root: Path) -> str:
    """Return ``pkg.sub.mod`` for ``<root>/pkg/sub/mod.ext``.

    Common helper for python/java/kotlin/scala/c#. The caller may want
    to drop the module *or* retain it depending on the language's
    convention; callers handle trailing semantics.
    """
    try:
        rel = file_path.resolve().relative_to(project_root.resolve())
    except ValueError:
        return file_path.stem
    parts = list(rel.with_suffix("").parts)
    # Drop trailing ``__init__`` for Python packages.
    if parts and parts[-1] == "__init__":
        parts = parts[:-1]
    return ".".join(parts) if parts else file_path.stem


def _python_module_for(file_path: Path, project_root: Path) -> str:
    """Python dotted module path. See :func:`_dotted_module_for`."""
    return _dotted_module_for(file_path, project_root)


def _java_module_for(file_path: Path, project_root: Path) -> str:
    """Java ``pkg.sub.Class`` path.

    Java imports point at a specific class, so the path is the package
    (directories) plus the class name (file stem). The file stem is
    preserved case-sensitively — Java conventions capitalize public
    class names, which must match the file name.
    """
    try:
        rel = file_path.resolve().relative_to(project_root.resolve())
    except ValueError:
        return file_path.stem
    parts = list(rel.with_suffix("").parts)
    return ".".join(parts) if parts else file_path.stem


def _kotlin_module_for(file_path: Path, project_root: Path) -> str:
    """Kotlin ``pkg.sub.Symbol`` — same dotted form as Java, but Kotlin
    imports name the symbol (not the file), so we return the package
    path plus a trailing ``.<symbol>`` appended at the call site.

    This helper returns just the package prefix; the caller appends
    ``.<symbol>`` so the same helper works for moving a
    top-level-in-package function (dotted path = pkg + symbol) or a
    class (pkg + class-name).
    """
    try:
        rel = file_path.resolve().relative_to(project_root.resolve())
    except ValueError:
        return ""
    # Kotlin imports use the directory path as the package, not the
    # file stem. Files can declare any package via ``package ...``
    # header; we default to the directory path which is the most
    # common convention.
    parts = list(rel.parent.parts)
    return ".".join(parts)


def _scala_module_for(file_path: Path, project_root: Path) -> str:
    """Scala ``pkg.sub`` — same as Kotlin: package path only, caller
    appends the symbol.
    """
    return _kotlin_module_for(file_path, project_root)


def _csharp_namespace_for(file_path: Path, project_root: Path) -> str:
    """C# ``Namespace.Sub`` — directory-path in PascalCase.

    Real C# projects derive namespaces from .csproj settings; we can't
    see those, so we use the directory path as-is. Callers can always
    edit the derived path after the rewrite — this is a best-effort
    scaffold.
    """
    try:
        rel = file_path.resolve().relative_to(project_root.resolve())
    except ValueError:
        return ""
    parts = list(rel.parent.parts)
    return ".".join(parts)


def _php_namespace_for(file_path: Path, project_root: Path) -> str:
    """PHP ``Foo\\Bar`` — backslash-separated namespace path.

    PSR-4 autoloading maps ``Foo\\Bar\\Baz`` to ``Foo/Bar/Baz.php``, so
    we use the directory path with backslash separators. The class
    name (file stem) is appended by the caller.
    """
    try:
        rel = file_path.resolve().relative_to(project_root.resolve())
    except ValueError:
        return ""
    parts = list(rel.parent.parts)
    return "\\".join(parts)


# The statement with which a file names the package that an import of one of its names starts with, for the
# languages whose imports name a dotted path: the word, and what may follow the name (issue #261). A block
# such as ``namespace X {`` does not match: code at the end of the file is not in it.
_LINE_END = r"[ \t]*;?[ \t]*(?=$|//|/\*)"
_PACKAGE_STATEMENTS = {
    "java": ("package", r"\s*;"),
    "kotlin": ("package", _LINE_END),
    "scala": (r"package(?![ \t]+object\b)", _LINE_END),  # a package object is not the package of the file
    "csharp": ("namespace", r"\s*;"),
    "php": ("namespace", r"\s*;"),
}


def _declared_package(family: str, text: str, path: Path) -> str | None:
    """The package that *text* says it is in, "" when it says none, None when that cannot be told."""
    word, end = _PACKAGE_STATEMENTS[family]
    text = re.sub(r"\r\n?", "\n", text.removeprefix("\ufeff"))
    skipped: list[tuple[int, int]] = []
    with contextlib.suppress(ImportError, RuntimeError, ValueError):  # no parser: every match counts
        _collect_skip_ranges(parse_code(text, detect_language(path)).root_node, skipped)
    name = re.compile(rf"[ \t]+([\w.\\]+){end}", re.MULTILINE)
    names: list[str | None] = []
    for found in re.finditer(rf"(?:^|;|<\?php\b)[ \t]*({word})\b", text, re.MULTILINE):
        at = len(text[: found.start(1)].encode())
        if not _in_skip_zone(at, at + 1, skipped):
            written = name.match(text, found.end())
            names.append(written[1] if written else None)
    if not names:
        return ""
    if None in names or (len(names) > 1 and family != "scala"):  # Scala adds one clause to the one above
        return None
    return ".".join(names)


def _package_of_the_target(
    family: str, symbol: str, old_line: str, from_path: Path, to_path: Path, source_text: str, target_text: str,
) -> tuple[str, str]:
    """The package for the new import of *symbol*, or "" and why it is not known (issue #261).

    The folders below the searched one need not be a part of it, as in ``src/main/java``. The package line of
    the target names it. Without one, the old import shows at which folder names start.
    """
    declared = _declared_package(family, target_text, to_path)
    if declared is None:
        return "", f"it cannot be told from {to_path.name} which package '{symbol}' is in"
    if declared:
        return declared, ""
    if _declared_package(family, source_text, from_path) != "":
        return "", f"{to_path.name} has no package line, so it is not known how '{symbol}' would be imported"
    separator = "\\" if family == "php" else "."
    written = re.match(r"\s*(?:import|using|use(?:\s+(?:function|const)\b)?)\s+([\w.\\]+)", old_line)
    names = written[1].split(separator)[:-1] if written else []
    folder = from_path.resolve().parent.parts
    target = to_path.resolve().parent
    if names and list(folder[-len(names) :]) == names:
        top = Path(*folder[: -len(names)])
        parts = target.relative_to(top).parts if target.is_relative_to(top) else ()
        if parts and all(map(str.isidentifier, parts)):
            return separator.join(parts), ""
    return "", f"neither a package line nor the old import shows how '{symbol}' would be imported"


def _crate_of(path: Path, project_root: Path) -> Path:
    """The folder of the Rust crate of *path*, the nearest one with a Cargo.toml (issue #261)."""
    top = project_root.resolve()
    return next((p for p in path.resolve().parents if p == top or (p / "Cargo.toml").exists()), top)


def _go_import_path_for(file_path: Path, project_root: Path) -> str:
    """Go ``module/path/subdir`` — POSIX-path of the containing directory.

    Real Go modules have an import prefix declared in go.mod. We can't
    see that, so we return the directory path relative to project root
    (a common case for local-only modules and the substring the user
    needs to replace in their existing import string).
    """
    try:
        rel = file_path.resolve().relative_to(project_root.resolve())
    except ValueError:
        return file_path.parent.name
    parts = list(rel.parent.parts)
    return "/".join(parts) if parts else "."


def _rust_use_path_for(file_path: Path, project_root: Path) -> str:
    """Rust ``crate::pkg::sub`` — module path for a ``use`` statement.

    Rust modules nest via ``pub mod foo;`` declarations and
    ``foo/mod.rs`` files. The reliable approximation is a path-based
    one: the directory portion relative to ``src/`` becomes
    ``crate::<parts>`` and the file stem becomes the module name.
    """
    try:
        rel = file_path.resolve().relative_to(project_root.resolve())
    except ValueError:
        return "crate::" + file_path.stem
    parts = list(rel.with_suffix("").parts)
    # Drop a leading ``src`` directory — by convention that's the crate
    # root, not part of the module path.
    if parts and parts[0] == "src":
        parts = parts[1:]
    # ``mod.rs`` files don't contribute a segment of their own.
    if parts and parts[-1] == "mod":
        parts = parts[:-1]
    return "crate::" + "::".join(parts) if parts else "crate"


def _swift_module_for(file_path: Path, project_root: Path) -> str:
    """Swift ``import Foo`` — just the top-level module name.

    Swift modules map 1:1 to build targets, not filesystem paths. Best
    approximation: the top-level directory under ``project_root``.
    """
    try:
        rel = file_path.resolve().relative_to(project_root.resolve())
    except ValueError:
        return file_path.parent.name
    parts = list(rel.parent.parts)
    return parts[0] if parts else file_path.stem


def _ruby_require_path_for(
    from_file: Path, to_file: Path, project_root: Path,
) -> str:
    """Ruby ``require_relative`` path — relative path, no extension.

    Ruby's ``require`` uses $LOAD_PATH; ``require_relative`` uses a path
    relative to the importing file. We generate the require_relative
    form because it's deterministic from filesystem layout.
    """
    try:
        rel = os.path.relpath(
            str(to_file.resolve().with_suffix("")),
            start=str(from_file.resolve().parent),
        )
    except (ValueError, OSError):
        return to_file.stem
    return rel.replace(os.sep, "/")


def _elixir_module_for(file_path: Path, project_root: Path) -> str:
    """Elixir ``Foo.Bar`` — PascalCase directory path.

    Convention: ``lib/foo/bar.ex`` defines ``Foo.Bar``. We convert
    directory segments to PascalCase.
    """
    try:
        rel = file_path.resolve().relative_to(project_root.resolve())
    except ValueError:
        return file_path.stem.capitalize()
    parts = list(rel.with_suffix("").parts)
    # Drop leading ``lib`` directory by convention.
    if parts and parts[0] == "lib":
        parts = parts[1:]

    def _pascal(seg: str) -> str:
        return "".join(part.capitalize() for part in seg.split("_"))

    return ".".join(_pascal(p) for p in parts) or file_path.stem.capitalize()


def _lua_require_path_for(
    from_file: Path, to_file: Path, project_root: Path,
) -> str:
    """Lua ``require "foo.bar"`` path — dotted or slashed form.

    Lua's ``require`` uses package paths resolved via ``package.path``.
    We return the project-root-relative path with dots so it matches
    the default ``?.lua`` resolution.
    """
    try:
        rel = to_file.resolve().relative_to(project_root.resolve())
    except ValueError:
        return to_file.stem
    parts = list(rel.with_suffix("").parts)
    return ".".join(parts) if parts else to_file.stem


def _c_include_path_for(
    from_file: Path, to_file: Path, project_root: Path,
) -> str:
    """C/C++ ``#include "path.h"`` path — relative to the caller.

    ``#include <...>`` uses system search paths we can't see. Local
    project includes use ``"..."`` with paths relative to the caller
    (or to a standard include dir). Moving a function normally moves
    its declaration across .h files — which we can't infer with just
    the .c/.cpp source. We return a caller-relative path for the
    target file and let the caller decide whether to apply or flag.
    """
    try:
        rel = os.path.relpath(
            str(to_file.resolve()),
            start=str(from_file.resolve().parent),
        )
    except (ValueError, OSError):
        return to_file.name
    return rel.replace(os.sep, "/")


def _ts_relative_path(from_file: Path, to_file: Path) -> str:
    """Return the TypeScript-style relative module specifier.

    ``import { x } from "<here>"`` — the returned string has no extension
    and is prefixed with ``./`` or ``../`` as needed. On any failure we
    return ``"./" + to_file.stem`` as a fallback (caller's same-directory
    case).
    """
    try:
        rel = os.path.relpath(
            str(to_file.resolve().with_suffix("")),
            start=str(from_file.resolve().parent),
        )
    except (ValueError, OSError):
        return "./" + to_file.stem
    # Normalize Windows-style separators; TS import specifiers are POSIX.
    rel = rel.replace(os.sep, "/")
    if not rel.startswith("."):
        rel = "./" + rel
    return rel


def _ts_specifier_like(new_specifier: str, old_specifier: str, target_suffix: str) -> str:
    """*new_specifier* with the kind of ending that *old_specifier* has (issue #254).

    A path with an ending keeps one: an ES module is not found without it. One that stands for a TS file stays;
    any other names the file itself, so it is that of the target.
    """
    ending = Path(old_specifier).suffix
    stand_ins = _TS_STAND_INS.get(target_suffix, ())
    if ending not in _TS_EXTS:
        if target_suffix not in _ENDING_IS_NEEDED:
            return new_specifier
        ending = stand_ins[0] if stand_ins else target_suffix
    if target_suffix and ending not in stand_ins:
        # An ending of a built file, as `.js` for a `.ts` file, becomes that of the built target; one of a source file is the target's own.
        ending = stand_ins[0] if stand_ins and ending in _TS_BUILT else target_suffix
    return new_specifier + ending


# ---------------------------------------------------------------------------
# Import-line rewriters (per language family).
# ---------------------------------------------------------------------------


def _rewrite_python_import_line(
    line: str, symbol: str, new_module: str,
) -> tuple[str | None, bool, str]:
    """Rewrite a single Python ``from <mod> import ...`` line.

    Returns ``(new_text, split, reason)`` where:
        new_text   — replacement text for the line (including the newline
                     if the original had one). When multiple symbols share
                     the line we split into two lines. ``None`` means the
                     line could not be rewritten (wildcard / aliased /
                     malformed) and the caller should surface it as a
                     manual-review entry.
        split      — True when we emitted an additional line for the
                     moved symbol (multi-name import split).
        reason     — Explanation when ``new_text`` is ``None``.
    """
    stripped = line.rstrip("\n")
    newline = line[len(stripped):] or "\n"

    # Wildcard: nothing to rewrite, leave for manual review.
    if "import *" in stripped:
        return None, False, "wildcard import"

    # Only handle ``from X import Y[, Z]`` — not plain ``import X``,
    # which doesn't refer to the moved symbol anyway (tldr wouldn't
    # flag it with --kinds import pointing at the symbol).
    if not stripped.lstrip().startswith("from "):
        return None, False, "not a from-import"

    try:
        head, tail = stripped.split(" import ", 1)
    except ValueError:
        return None, False, "unparsable import"

    # Preserve the original leading whitespace (the import might be
    # nested inside a function — unusual but legal).
    indent_len = len(head) - len(head.lstrip())
    indent = head[:indent_len]

    # Multi-line parenthesized imports are out of scope for v1 — the
    # tldr reference points at the symbol's column but not the line
    # span, and splitting across lines correctly requires parsing the
    # paren group. Flag for manual review.
    if "(" in tail and ")" not in tail:
        return None, False, "multi-line parenthesized import"

    # Strip surrounding parens if present on a single line.
    inner = tail.strip()
    had_parens = False
    if inner.startswith("(") and inner.endswith(")"):
        had_parens = True
        inner = inner[1:-1].strip()

    # Split names. Each item may be ``name`` or ``name as alias``.
    parts = [p.strip() for p in inner.split(",") if p.strip()]
    if not parts:
        return None, False, "empty import list"

    def _base_name(item: str) -> str:
        return item.split(" as ", 1)[0].strip()

    matching = [p for p in parts if _base_name(p) == symbol]
    if not matching:
        # tldr pointed at this line but the symbol isn't in the import
        # list — probably an aliased rename we can't pattern-match. Let
        # the user handle it.
        return None, False, "symbol not directly named in import list"

    remaining = [p for p in parts if _base_name(p) != symbol]
    moved_piece = matching[0]  # preserve ``foo as bar`` if present

    new_line_for_symbol = f"{indent}from {new_module} import {moved_piece}{newline}"

    if not remaining:
        # The whole line was for this symbol — just rewrite in place.
        return new_line_for_symbol, False, ""

    # Multi-name import — emit both lines: the original with the moved
    # name stripped, plus a fresh line for the new module.
    joined = ", ".join(remaining)
    if had_parens:
        joined = f"({joined})"
    remaining_line = f"{indent}{head.lstrip()} import {joined}{newline}"
    # Re-attach indent properly (we stripped above for the lstrip call).
    remaining_line = f"{indent}from {head.lstrip()[5:]} import {joined}{newline}"
    return remaining_line + new_line_for_symbol, True, ""


# ``export { a, b as c } from "x";`` alone on its line: the head, the names, the quoted path and what follows.
_TS_REEXPORT_RE = re.compile(
    r"""(\s*export(?:\s+type)?\s*)\{([^{}]*)\}(\s*from\s*)(["'])([^"']+)\4(\s*;?\s*(?://.*)?)""",
)


def _rewrite_ts_reexport_line(
    line: str, symbol: str, new_specifier: str, target_suffix: str = "",
) -> tuple[str | None, bool, str]:
    """Rewrite a single TS/JS ``export { ... } from "..."`` line (issue #254).

    Same return contract as :func:`_rewrite_python_import_line`.
    """
    stripped = line.rstrip("\n")
    newline = line[len(stripped):] or "\n"
    found = _TS_REEXPORT_RE.fullmatch(stripped)
    if found is None:
        return None, False, "a re-export that is not one list of names alone on its line"
    head, listed, between, quote, old_specifier, tail = found.groups()
    names = [n.strip() for n in listed.split(",") if n.strip()]
    matching = [n for n in names if re.split(r"\s+as\s+", n.removeprefix("type "))[0] == symbol]
    if not matching:
        return None, False, "symbol not in the re-exported names"
    remaining = [n for n in names if n not in matching]
    pad = " " if listed.startswith(" ") else ""
    new_path = _ts_specifier_like(new_specifier, old_specifier, target_suffix)

    def statement(items: list[str], path: str, end: str) -> str:
        return f"{head}{{{pad}{', '.join(items)}{pad}}}{between}{quote}{path}{quote}{end}{newline}"

    if not remaining:
        return statement(matching, new_path, tail), False, ""
    added = statement(matching, new_path, tail.split("//")[0].rstrip())
    return statement(remaining, old_specifier, tail) + added, True, ""


def _rewrite_ts_import_line(
    line: str, symbol: str, new_specifier: str, target_suffix: str = "",
) -> tuple[str | None, bool, str]:
    """Rewrite a single TS/JS ``import { ... } from "..."`` line.

    Same return contract as :func:`_rewrite_python_import_line`.
    """
    stripped = line.rstrip("\n")
    newline = line[len(stripped):] or "\n"

    s = stripped.strip()

    if s.startswith("export"):
        return _rewrite_ts_reexport_line(line, symbol, new_specifier, target_suffix)
    # Out of scope: side-effect imports, default imports, namespace
    # imports, dynamic imports.
    if s.startswith("import *"):
        return None, False, "namespace import"
    if not s.startswith("import "):
        return None, False, "not a top-level import"
    if "{" not in s or "}" not in s:
        return None, False, "no named-import brace"

    brace_start = s.index("{")
    brace_end = s.index("}")
    if brace_end < brace_start:
        return None, False, "malformed braces"

    names_raw = s[brace_start + 1 : brace_end]
    names = [n.strip() for n in names_raw.split(",") if n.strip()]

    def _base_name(item: str) -> str:
        # ``foo as bar`` — rare in named imports but legal.
        return item.split(" as ", 1)[0].strip()

    matching = [n for n in names if _base_name(n) == symbol]
    if not matching:
        return None, False, "symbol not in named imports"

    remaining = [n for n in names if _base_name(n) != symbol]
    moved_piece = matching[0]

    # Preserve leading whitespace.
    indent_len = len(stripped) - len(stripped.lstrip())
    indent = stripped[:indent_len]

    # Preserve the tail after the closing brace (``from "..."``) so we
    # can reuse it on the residual line when we split.
    tail_after_brace = s[brace_end + 1:]  # includes ``from "<spec>";``

    old_specifier = re.search(r"""["']([^"']+)["']""", tail_after_brace)
    if old_specifier:  # the moved name keeps the kind of ending that the line had
        new_specifier = _ts_specifier_like(new_specifier, old_specifier[1], target_suffix)
    new_symbol_line = (
        f'{indent}import {{ {moved_piece} }} from "{new_specifier}";{newline}'
    )

    if not remaining:
        return new_symbol_line, False, ""

    # Split: keep the remaining named imports pointing at the original
    # source, and add a fresh line for the moved symbol.
    residual = (
        f"{indent}import {{ {', '.join(remaining)} }}{tail_after_brace}{newline}"
    )
    return residual + new_symbol_line, True, ""


def _rewrite_dotted_import_line(
    line: str,
    symbol: str,
    new_module: str,
    *,
    keyword: str,
    trailing_semi: bool,
    path_sep: str = ".",
) -> tuple[str | None, bool, str]:
    """Rewrite a Java/Kotlin/Scala/C#-style ``<keyword> pkg.sub.Sym;`` line.

    Java / Kotlin / Scala / C# all share the same basic shape:

        import pkg.sub.Symbol[;]        # java/kotlin/scala
        using Pkg.Sub.Symbol;           # c#

    The import points at the symbol directly (Java inner classes use
    ``pkg.sub.Outer.Inner`` — still a dotted path ending in Symbol).
    We match the trailing ``.<symbol>`` segment (or ``.<Symbol>`` with
    the exact case tldr gave us), swap the prefix for ``new_module``,
    and keep the trailing semicolon if the lang requires one.

    PHP's ``use Foo\\Bar\\Sym;`` reuses this function with
    ``path_sep='\\'``.
    """
    stripped = line.rstrip("\n")
    newline = line[len(stripped):] or "\n"

    s = stripped.strip()
    # Indent preserved for nested imports (rare but legal in some langs).
    indent_len = len(stripped) - len(stripped.lstrip())
    indent = stripped[:indent_len]

    # Strip trailing semicolon for uniform matching; re-add per lang.
    had_semi = s.endswith(";")
    if had_semi:
        s = s[:-1].rstrip()

    if not s.startswith(keyword + " "):
        return None, False, f"not a {keyword} statement"

    path = s[len(keyword) + 1:].strip()

    # Wildcards: java `import pkg.*;`, c# `using X.*;` — moving a single
    # symbol doesn't require rewriting a wildcard because the whole
    # package is already in scope. Flag for manual review since the
    # semantics are: after the move, the symbol lives elsewhere and the
    # wildcard won't cover it.
    if path.endswith((path_sep + "*", ".*")):
        return None, False, "wildcard import"

    # Split on the path separator to find the symbol suffix.
    if path_sep == "\\":
        segments = path.split(path_sep)
    else:
        segments = path.split(path_sep)
    if not segments:
        return None, False, "empty import path"

    last = segments[-1]
    # Some langs allow ``import pkg.sub.{A, B}`` (scala). Flag and let
    # the user handle.
    if "{" in path or "}" in path:
        return None, False, "braced multi-import (manual review)"

    if last != symbol:
        return None, False, f"last segment {last!r} != symbol {symbol!r}"

    # Swap: new_module already includes the full prefix up to the
    # symbol for JVM-family, and up to the namespace for PHP. We append
    # the symbol with the right path separator.
    if path_sep == "\\":
        new_path = new_module + "\\" + symbol
    else:
        new_path = new_module + "." + symbol
    rebuilt = f"{indent}{keyword} {new_path}"
    if had_semi or trailing_semi:
        rebuilt += ";"
    return rebuilt + newline, False, ""


def _rewrite_java_import_line(
    line: str, symbol: str, new_module: str,
) -> tuple[str | None, bool, str]:
    """Java: ``import pkg.sub.Symbol;``."""
    return _rewrite_dotted_import_line(
        line, symbol, new_module, keyword="import", trailing_semi=True,
    )


def _rewrite_kotlin_import_line(
    line: str, symbol: str, new_module: str,
) -> tuple[str | None, bool, str]:
    """Kotlin: ``import pkg.sub.Symbol`` (no semicolon)."""
    return _rewrite_dotted_import_line(
        line, symbol, new_module, keyword="import", trailing_semi=False,
    )


def _rewrite_scala_import_line(
    line: str, symbol: str, new_module: str,
) -> tuple[str | None, bool, str]:
    """Scala: ``import pkg.sub.Symbol`` (no semicolon, Scala 3 / 2 both)."""
    return _rewrite_dotted_import_line(
        line, symbol, new_module, keyword="import", trailing_semi=False,
    )


def _rewrite_csharp_import_line(
    line: str, symbol: str, new_module: str,
) -> tuple[str | None, bool, str]:
    """C#: ``using Pkg.Sub.Cls;``."""
    return _rewrite_dotted_import_line(
        line, symbol, new_module, keyword="using", trailing_semi=True,
    )


def _rewrite_php_import_line(
    line: str, symbol: str, new_module: str,
) -> tuple[str | None, bool, str]:
    """PHP: ``use Foo\\Bar\\Symbol;``, also ``use function`` and ``use const``."""
    keyword = re.match(r"\s*(use(?:\s+(?:function|const)\b)?)", line)
    return _rewrite_dotted_import_line(
        line, symbol, new_module, keyword=keyword[1] if keyword else "use", trailing_semi=True,
        path_sep="\\",
    )


def _rewrite_go_import_line(
    line: str, symbol: str, new_specifier: str,
) -> tuple[str | None, bool, str]:
    """Go: ``import "module/path"`` (the symbol isn't named in the
    import — Go imports are package-path-only).

    Go imports don't carry symbol names — the symbol is accessed via
    ``<pkg>.<Symbol>`` at the call site. Moving ``Foo`` from
    ``pkg/a`` to ``pkg/b`` means callers' import lines must be
    switched from ``"pkg/a"`` to ``"pkg/b"``. We do a substring swap
    inside the quoted path.

    ``new_specifier`` is the new package path (no quotes).
    """
    stripped = line.rstrip("\n")
    newline = line[len(stripped):] or "\n"

    s = stripped.strip()
    # Normalize: ``import "path"`` and bare ``"path"`` inside a grouped
    # import block both end up here; tldr flags either shape.
    if s.startswith("import "):
        prefix = s[:7]
        rest = s[7:].strip()
    else:
        prefix = ""
        rest = s
    if not (rest.startswith('"') and rest.endswith('"')):
        return None, False, "not a quoted import specifier"
    indent_len = len(stripped) - len(stripped.lstrip())
    indent = stripped[:indent_len]
    rebuilt = f"{indent}{prefix}\"{new_specifier}\"{newline}"
    return rebuilt, False, ""


def _rewrite_rust_import_line(
    line: str, symbol: str, new_use_path: str,
) -> tuple[str | None, bool, str]:
    """Rust: rewrite a ``use`` statement so ``symbol`` now resolves via
    ``new_use_path``.

    Cases handled automatically:

    * Simple: ``use crate::foo::Bar;`` → ``use crate::new::Bar;``.
    * Aliased top-level: ``use crate::foo::Bar as R;`` →
      ``use crate::new::Bar as R;`` — the ``as R`` clause is preserved
      verbatim.
    * Braced (flat): ``use crate::foo::{Bar, Baz};`` moving ``Bar`` →
      ``use crate::foo::Baz;`` + ``use crate::new::Bar;``. Collapses the
      braces when one name remains, drops the line entirely when none do.
    * Braced with an aliased sibling: ``use crate::foo::{Bar as R, Baz};``
      — the sibling's ``as`` clause is kept verbatim.
    * Nested (arbitrary depth): ``use crate::foo::{sub::{Bar, Qux}};``
      moving ``Bar`` → a new top-level ``use crate::new::Bar;`` plus the
      original tree with ``Bar`` structurally removed (empty subgroups
      collapse cleanly).
    * Wildcard: ``use crate::foo::*;`` — the wildcard line is preserved
      unchanged and an explicit ``use <new_use_path>::<symbol>;`` is
      appended. A ``manual_review`` warning is emitted noting the glob
      may now be unused.

    ``new_use_path`` is the path prefix up to (but not including) the
    symbol — e.g. ``crate::new_module`` — with no trailing ``::``.

    Returns ``(new_text | None, split_flag, reason)``. ``new_text``
    contains the replacement line(s) (possibly multi-line, joined with
    the original newline style). ``split_flag`` is True when the
    rewrite produced a residual import in addition to the moved-symbol
    line. ``reason`` is non-empty iff new_text is None *or* the
    rewrite succeeded but carries a manual_review advisory (currently
    only the wildcard case). When ``reason`` is non-empty alongside a
    non-None new_text, callers should treat the rewrite as applied but
    surface the reason to the user.
    """
    stripped = line.rstrip("\n")
    newline = line[len(stripped):] or "\n"
    s = stripped.strip()
    indent_len = len(stripped) - len(stripped.lstrip())
    indent = stripped[:indent_len]

    had_semi = s.endswith(";")
    if had_semi:
        s = s[:-1].rstrip()

    # Strip ``pub `` visibility qualifier — the rewrite preserves it.
    pub_prefix = ""
    if s.startswith("pub "):
        pub_prefix = "pub "
        s = s[4:]
    if not s.startswith("use "):
        return None, False, "not a use statement"
    path = s[4:].strip()

    semi = ";" if had_semi else ""

    # --- Wildcard: preserve line, append explicit import ---------------
    # Users write ``use foo::*;`` to get every public symbol of ``foo``.
    # We can't tell which symbols they actually use without a type
    # checker, so the safe bounded solution is: leave the wildcard alone
    # (other symbols may still need it), append an explicit import for
    # the moved symbol, and warn the caller.
    if path.endswith("::*") or path == "*":
        wildcard_line = f"{indent}{pub_prefix}use {path}{semi}{newline}"
        explicit_line = (
            f"{indent}{pub_prefix}use {new_use_path}::{symbol}{semi}{newline}"
        )
        return (
            wildcard_line + explicit_line,
            True,
            (
                "wildcard import may now be unused \u2014 consider "
                f"removing ``use {path};`` if ``{path.removesuffix('::*')}::*`` "
                f"was only used for ``{symbol}``"
            ),
        )

    # --- Top-level aliased simple path: ``use a::b::Bar as R;`` --------
    # The ``as R`` clause lives on the whole path; preserve it verbatim.
    # We only match when the alias applies to the ENTIRE path (no
    # braces), because an alias inside ``{...}`` is a sibling item and
    # is handled by the braced/nested branch below.
    if " as " in path and "{" not in path:
        alias_idx = path.rfind(" as ")
        head = path[:alias_idx].strip()
        alias = path[alias_idx + 4 :].strip()
        segments = head.split("::")
        if not segments or segments[-1] != symbol:
            return (
                None,
                False,
                f"aliased use last segment {segments[-1]!r} != symbol",
            )
        rebuilt = (
            f"{indent}{pub_prefix}use {new_use_path}::{symbol} as {alias}"
            f"{semi}{newline}"
        )
        return rebuilt, False, ""

    # --- Braced group (possibly nested): use tree-sitter ---------------
    if "{" in path:
        result = _rewrite_rust_braced_use(
            stripped=stripped,
            pub_prefix=pub_prefix,
            indent=indent,
            newline=newline,
            symbol=symbol,
            new_use_path=new_use_path,
            had_semi=had_semi,
        )
        if result is not None:
            return result
        # Tree-sitter unavailable / unparseable — fall back to the flat
        # regex handler below for the simplest case, else flag.
        if path.count("{") > 1:
            return None, False, "nested use tree (tree-sitter unavailable)"
        brace_start = path.index("{")
        if not path.endswith("}"):
            return None, False, "malformed use-tree"
        prefix = path[:brace_start].rstrip(":")
        inner = path[brace_start + 1 : -1]
        names = [n.strip() for n in inner.split(",") if n.strip()]
        if any("::" in n or "{" in n for n in names):
            return None, False, "nested use-tree (tree-sitter unavailable)"
        if symbol not in names and not any(
            _alias_head(n) == symbol for n in names
        ):
            return None, False, "symbol not in use-tree"
        remaining = [n for n in names if _alias_head(n) != symbol]
        new_symbol_line = (
            f"{indent}{pub_prefix}use {new_use_path}::{symbol}{semi}{newline}"
        )
        if not remaining:
            return new_symbol_line, False, ""
        if len(remaining) == 1:
            residual = (
                f"{indent}{pub_prefix}use {prefix}::{remaining[0]}{semi}{newline}"
            )
        else:
            joined = ", ".join(remaining)
            residual = (
                f"{indent}{pub_prefix}use {prefix}::{{{joined}}}{semi}{newline}"
            )
        return residual + new_symbol_line, True, ""

    # --- Simple ``use foo::bar::Symbol;`` ------------------------------
    segments = path.split("::")
    if not segments or segments[-1] != symbol:
        return None, False, f"last segment {segments[-1]!r} != symbol"
    rebuilt = (
        f"{indent}{pub_prefix}use {new_use_path}::{symbol}{semi}{newline}"
    )
    return rebuilt, False, ""


def _alias_head(name: str) -> str:
    """Given a use-list item like ``Bar`` or ``Bar as R``, return the
    head identifier (``Bar`` in both cases). Used to match group items
    against the moved symbol without tripping on the alias.
    """
    if " as " in name:
        return name.split(" as ", 1)[0].strip()
    return name.strip()


def _rewrite_rust_braced_use(
    *,
    stripped: str,
    pub_prefix: str,
    indent: str,
    newline: str,
    symbol: str,
    new_use_path: str,
    had_semi: bool,
) -> tuple[str | None, bool, str] | None:
    """Rewrite a Rust braced ``use`` statement using tree-sitter-rust.

    Handles arbitrary nesting. Returns a ``(new_text, split, reason)``
    tuple on success, ``(None, False, reason)`` on a bounded failure
    (symbol not found, malformed tree), or ``None`` when tree-sitter is
    unavailable — caller then falls back to the flat regex path.
    """
    try:
        import tree_sitter_rust  # type: ignore[import-not-found]
        from tree_sitter import Language, Parser  # type: ignore[import-not-found]
    except ImportError:
        return None

    try:
        lang = Language(tree_sitter_rust.language())
        parser = Parser(lang)
    except Exception:  # noqa: BLE001 -- deliberate: any tree-sitter version/API hiccup means "unavailable", caller falls back to the regex path
        return None

    # Parse just the single stripped line so byte offsets are local.
    src_bytes = stripped.encode("utf-8")
    tree = parser.parse(src_bytes)
    root = tree.root_node
    # Find the use_declaration child.
    use_decl = None
    for child in root.children:
        if child.type == "use_declaration":
            use_decl = child
            break
    if use_decl is None:
        return None, False, "could not parse use declaration"

    # The interesting payload is the child after ``use`` (and before ``;``).
    # For braced groups it's a ``scoped_use_list``.
    payload = None
    for child in use_decl.children:
        if child.type in {
            "scoped_use_list", "use_list", "scoped_identifier",
            "use_as_clause", "use_wildcard", "identifier",
        }:
            payload = child
            break
    if payload is None:
        return None, False, "use declaration has no payload"

    def node_text(n) -> str:
        return src_bytes[n.start_byte : n.end_byte].decode("utf-8")

    def path_before(use_list_node) -> str:
        """The path in front of a group: ``super::o`` of ``super::o::{a, b}``."""
        return src_bytes[use_list_node.parent.start_byte : use_list_node.start_byte].decode("utf-8").rstrip(": ")

    def list_items(use_list_node):
        """Yield direct item children of a ``use_list`` (skip punctuation)."""
        items = []
        for c in use_list_node.children:
            if c.type in {"{", "}", ","}:
                continue
            items.append(c)
        return items

    def item_head(item_node) -> str:
        """Return the identifier that ``item_node`` imports at the leaf.

        * ``identifier`` → its text.
        * ``use_as_clause`` → the aliased target's head (``Bar`` in
          ``Bar as R``).
        * ``scoped_identifier`` / ``scoped_use_list`` → the last path
          segment's head (for scoped_identifier) or, for a scoped_use_list,
          its own name (the group as a whole has no single symbol).
        """
        t = item_node.type
        if t == "identifier":
            return node_text(item_node)
        if t == "use_as_clause":
            # First child is the aliased thing.
            for c in item_node.children:
                if c.type in {"identifier", "scoped_identifier"}:
                    return item_head(c)
            return ""
        if t == "scoped_identifier":
            last = None
            for c in item_node.children:
                if c.type == "identifier":
                    last = c
            return node_text(last) if last else ""
        if t == "scoped_use_list":
            # A group like ``a::{...}`` — no single leaf.
            return ""
        if t == "self":
            return "self"
        if t == "use_wildcard":
            return "*"
        return ""

    def contains_symbol(item_node) -> bool:
        """Recursively check whether ``item_node`` imports ``symbol``."""
        t = item_node.type
        if t in {"identifier", "use_as_clause", "scoped_identifier"}:
            return item_head(item_node) == symbol
        if t in {"scoped_use_list", "use_list"}:
            for sub in (
                list_items(item_node) if t == "use_list"
                else [
                    c for c in item_node.children
                    if c.type == "use_list"
                ]
            ):
                if t == "use_list":
                    if contains_symbol(sub):
                        return True
                else:
                    for inner in list_items(sub):
                        if contains_symbol(inner):
                            return True
        return False

    def find_symbol_alias(item_node) -> str | None:
        """If ``item_node`` imports ``symbol`` via a ``use_as_clause``,
        return the alias string (the ``R`` in ``Bar as R``). Walks into
        nested groups. Returns None when the symbol appears unaliased
        or not at all.
        """
        t = item_node.type
        if t == "use_as_clause":
            if item_head(item_node) == symbol:
                # Last identifier child is the alias.
                last_id = None
                for c in item_node.children:
                    if c.type == "identifier":
                        last_id = c
                if last_id is not None:
                    return node_text(last_id)
            return None
        if t in {"identifier", "scoped_identifier"}:
            return None
        if t == "use_list":
            for inner in list_items(item_node):
                alias = find_symbol_alias(inner)
                if alias is not None:
                    return alias
            return None
        if t == "scoped_use_list":
            for c in item_node.children:
                if c.type == "use_list":
                    alias = find_symbol_alias(c)
                    if alias is not None:
                        return alias
            return None
        return None

    def serialize_without_symbol(item_node) -> str | None:
        """Return the source for ``item_node`` with ``symbol`` removed.

        Returns ``None`` when the item itself is the symbol (the caller
        should then drop it from its parent list). The returned text
        preserves the surviving tree shape; an empty subgroup collapses
        by returning None at that level.
        """
        t = item_node.type
        if t in {"identifier", "use_as_clause", "scoped_identifier"}:
            if item_head(item_node) == symbol:
                return None
            return node_text(item_node)
        if t == "scoped_use_list":
            # scoped_use_list := <scoped_ident or ident> :: use_list
            inner_list_node = next((c for c in item_node.children if c.type == "use_list"), None)
            if inner_list_node is None:
                return node_text(item_node)  # shouldn't happen
            surviving = []
            for inner in list_items(inner_list_node):
                piece = serialize_without_symbol(inner)
                if piece is not None:
                    surviving.append(piece)
            if not surviving:
                return None
            head_prefix = path_before(inner_list_node)
            if len(surviving) == 1:
                # Collapse single-element group.
                piece = surviving[0]
                # If piece is a scoped_use_list already serialized with
                # its own prefix, joining with ``::`` still works.
                return f"{head_prefix}::{piece}"
            return f"{head_prefix}::{{{', '.join(surviving)}}}"
        if t == "use_list":
            surviving = []
            for inner in list_items(item_node):
                piece = serialize_without_symbol(inner)
                if piece is not None:
                    surviving.append(piece)
            if not surviving:
                return None
            if len(surviving) == 1:
                return surviving[0]
            return f"{{{', '.join(surviving)}}}"
        if t in {"self", "use_wildcard"}:
            return node_text(item_node)
        return node_text(item_node)

    # Payload shape dispatch.
    if payload.type != "scoped_use_list":
        # We only handle braced groups here; the caller handles simple /
        # aliased / wildcard before delegating.
        return None, False, "braced helper invoked on non-braced payload"

    # Confirm the symbol is somewhere inside.
    inner_list = next((c for c in payload.children if c.type == "use_list"), None)
    if inner_list is None:
        return None, False, "scoped_use_list has no use_list child"

    found = False
    matched_alias: str | None = None
    for item in list_items(inner_list):
        if contains_symbol(item):
            found = True
            matched_alias = find_symbol_alias(item)
            break
    if not found:
        return None, False, "symbol not in use-tree"

    # Serialize surviving items.
    surviving: list[str] = []
    for item in list_items(inner_list):
        piece = serialize_without_symbol(item)
        if piece is not None:
            surviving.append(piece)

    semi = ";" if had_semi else ""
    alias_suffix = f" as {matched_alias}" if matched_alias else ""
    new_symbol_line = (
        f"{indent}{pub_prefix}use {new_use_path}::{symbol}{alias_suffix}"
        f"{semi}{newline}"
    )

    head_prefix = path_before(inner_list)
    if not surviving:
        # Entire use-tree collapsed — just the new line.
        return new_symbol_line, False, ""
    if len(surviving) == 1:
        residual = (
            f"{indent}{pub_prefix}use {head_prefix}::{surviving[0]}{semi}{newline}"
        )
    else:
        residual = (
            f"{indent}{pub_prefix}use {head_prefix}::{{{', '.join(surviving)}}}{semi}{newline}"
        )
    return residual + new_symbol_line, True, ""


def _rewrite_swift_import_line(
    line: str, symbol: str, new_module: str,
) -> tuple[str | None, bool, str]:
    """Swift: ``import Foo`` (module name only).

    Swift imports name modules, not symbols. Moving a symbol between
    files in the same module requires no import rewrite; moving
    between modules requires swapping the module name.
    """
    stripped = line.rstrip("\n")
    newline = line[len(stripped):] or "\n"
    s = stripped.strip()
    indent_len = len(stripped) - len(stripped.lstrip())
    indent = stripped[:indent_len]

    if not s.startswith("import "):
        return None, False, "not a Swift import"
    current = s[7:].strip()
    # Skip submodule imports like ``import Foo.Bar`` — we'd need to
    # know whether the user wants the whole module or a submodule.
    if "." in current:
        return None, False, "submodule import (manual review)"
    if current == new_module:
        # No-op: destination in same module.
        return stripped + newline, False, ""
    rebuilt = f"{indent}import {new_module}{newline}"
    return rebuilt, False, ""


def _rewrite_ruby_import_line(
    line: str, symbol: str, new_require_path: str,
) -> tuple[str | None, bool, str]:
    """Ruby: ``require_relative "foo/bar"`` or ``require "foo/bar"``.

    Ruby imports name the FILE, not the symbol. We do a path-string
    substring swap inside the existing quotes.
    """
    stripped = line.rstrip("\n")
    newline = line[len(stripped):] or "\n"
    s = stripped.strip()
    indent_len = len(stripped) - len(stripped.lstrip())
    indent = stripped[:indent_len]

    m = re.match(
        r"^(require|require_relative|load)\s+(['\"])([^'\"]+)(['\"])\s*$",
        s,
    )
    if not m:
        return None, False, "unparsable require"
    keyword = m.group(1)
    quote = m.group(2)
    rebuilt = (
        f"{indent}{keyword} {quote}{new_require_path}{quote}{newline}"
    )
    return rebuilt, False, ""


def _rewrite_elixir_import_line(
    line: str, symbol: str, new_module: str,
) -> tuple[str | None, bool, str]:
    """Elixir: ``alias Foo.Bar`` or ``import Foo.Bar`` / ``use ...``.

    Handles ``alias`` and ``import`` with a single dotted-module
    reference. Braced aliases (``alias Foo.{Bar, Baz}``) are flagged
    for manual review — the same nested-group caveat as Rust applies.
    """
    stripped = line.rstrip("\n")
    newline = line[len(stripped):] or "\n"
    s = stripped.strip()
    indent_len = len(stripped) - len(stripped.lstrip())
    indent = stripped[:indent_len]

    m = re.match(
        r"^(alias|import|require|use)\s+([\w.]+(?:\.\{[^}]+\})?)"
        r"(?:\s*,\s*as:\s*(\w+))?\s*$",
        s,
    )
    if not m:
        return None, False, "unparsable elixir alias/import"
    keyword = m.group(1)
    path = m.group(2)
    as_clause = m.group(3)

    if "{" in path:
        return None, False, "braced alias group (manual review)"

    segments = path.split(".")
    if not segments or segments[-1] != symbol:
        return None, False, (
            f"last segment {segments[-1]!r} != symbol {symbol!r}"
        )

    new_path = f"{new_module}.{symbol}" if new_module else symbol
    rebuilt = f"{indent}{keyword} {new_path}"
    if as_clause:
        rebuilt += f", as: {as_clause}"
    return rebuilt + newline, False, ""


def _rewrite_lua_import_line(
    line: str, symbol: str, new_require_path: str,
) -> tuple[str | None, bool, str]:
    """Lua: ``require "foo.bar"`` or ``require("foo.bar")`` or
    ``local m = require "foo.bar"``.

    Like Ruby, Lua imports name modules/files, not symbols. Swap the
    quoted path string.
    """
    stripped = line.rstrip("\n")
    newline = line[len(stripped):] or "\n"
    s = stripped.strip()
    indent_len = len(stripped) - len(stripped.lstrip())
    indent = stripped[:indent_len]

    # Match ``require "x"``, ``require('x')``, ``local v = require "x"``.
    m = re.match(
        r"^(local\s+\w+\s*=\s*)?require\s*[\(\s]\s*(['\"])([^'\"]+)\2\s*\)?"
        r"\s*$",
        s,
    )
    if not m:
        return None, False, "unparsable lua require"
    prefix = m.group(1) or ""
    quote = m.group(2)
    # Rebuild with either call-style or bare-string-style based on the
    # original form. We check for a '(' after ``require`` to decide.
    uses_parens = "(" in s.split("require", 1)[1]
    if uses_parens:
        rebuilt = (
            f"{indent}{prefix}require({quote}{new_require_path}{quote})"
            f"{newline}"
        )
    else:
        rebuilt = (
            f"{indent}{prefix}require {quote}{new_require_path}{quote}"
            f"{newline}"
        )
    return rebuilt, False, ""


def _rewrite_c_import_line(
    line: str, symbol: str, new_header_path: str,
) -> tuple[str | None, bool, str]:
    """C/C++: ``#include "foo.h"`` or ``#include <foo.h>``.

    We only rewrite the ``"..."`` form (project-local includes).
    ``<...>`` is left for manual review — it implies a system or
    compiler-searched include whose path can't be inferred from
    filesystem layout alone.
    """
    stripped = line.rstrip("\n")
    newline = line[len(stripped):] or "\n"
    s = stripped.strip()
    indent_len = len(stripped) - len(stripped.lstrip())
    indent = stripped[:indent_len]

    m = re.match(r'^#include\s+"([^"]+)"\s*$', s)
    if m:
        rebuilt = f"{indent}#include \"{new_header_path}\"{newline}"
        return rebuilt, False, ""
    m = re.match(r"^#include\s+<[^>]+>\s*$", s)
    if m:
        return None, False, "system include (manual review)"
    return None, False, "unparsable include"


# ---------------------------------------------------------------------------
# Family dispatch — import specifier + rewriter.
# ---------------------------------------------------------------------------


def _compute_import_specifier(
    family: str,
    symbol: str,
    from_file: Path,
    to_file: Path,
    caller_file: Path,
    project_root: Path,
) -> str:
    """Compute the new module/namespace/path string for a rewrite.

    The returned value is what the family's rewriter expects as its
    ``new_module`` / ``new_specifier`` argument — NOT the full new
    import line. Each family has different conventions:

    * python: dotted module path (caller appends ``.<symbol>`` via
      ``from <this> import <symbol>``)
    * ts/js: relative path from caller to target, no extension
    * java/scala: ``pkg.sub`` (caller appends ``.<symbol>``)
    * kotlin: ``pkg.sub`` (caller appends ``.<symbol>``)
    * csharp: ``Pkg.Sub`` (caller appends ``.<symbol>``)
    * php: ``Foo\\Bar`` (caller appends ``\\<symbol>``)
    * go: package path in quotes (no symbol)
    * rust: ``crate::pkg::sub`` (caller appends ``::<symbol>``)
    * swift: module name only
    * ruby: relative require path, no quotes, no extension
    * elixir: ``Foo.Bar`` (caller appends ``.<symbol>``)
    * lua: dotted require path
    * c/cpp: caller-relative header path
    """
    if family == "python":
        return _python_module_for(to_file, project_root)
    if family == "ts":
        return _ts_relative_path(caller_file, to_file)
    if family == "java":
        # Java imports name the class; ``pkg.sub`` + class stem.
        try:
            rel = to_file.resolve().relative_to(project_root.resolve())
            parts = list(rel.parent.parts)
        except ValueError:
            parts = []
        return ".".join(parts)
    if family == "kotlin":
        return _kotlin_module_for(to_file, project_root)
    if family == "scala":
        return _scala_module_for(to_file, project_root)
    if family == "csharp":
        return _csharp_namespace_for(to_file, project_root)
    if family == "php":
        return _php_namespace_for(to_file, project_root)
    if family == "go":
        return _go_import_path_for(to_file, project_root)
    if family == "rust":
        return _rust_use_path_for(to_file, _crate_of(to_file, project_root))
    if family == "swift":
        return _swift_module_for(to_file, project_root)
    if family == "ruby":
        return _ruby_require_path_for(caller_file, to_file, project_root)
    if family == "elixir":
        return _elixir_module_for(to_file, project_root)
    if family == "lua":
        return _lua_require_path_for(caller_file, to_file, project_root)
    if family in {"c", "cpp"}:
        return _c_include_path_for(caller_file, to_file, project_root)
    return ""


def _rewrite_line_for_family(
    family: str, line: str, symbol: str, specifier: str, target_suffix: str = "",
) -> tuple[str | None, bool, str]:
    """Dispatch to the family's import-rewriter. See the individual
    ``_rewrite_<family>_import_line`` docstrings for semantics.
    """
    if family == "python":
        return _rewrite_python_import_line(line, symbol, specifier)
    if family == "ts":
        return _rewrite_ts_import_line(line, symbol, specifier, target_suffix)
    if family == "java":
        return _rewrite_java_import_line(line, symbol, specifier)
    if family == "kotlin":
        return _rewrite_kotlin_import_line(line, symbol, specifier)
    if family == "scala":
        return _rewrite_scala_import_line(line, symbol, specifier)
    if family == "csharp":
        return _rewrite_csharp_import_line(line, symbol, specifier)
    if family == "php":
        return _rewrite_php_import_line(line, symbol, specifier)
    if family == "go":
        return _rewrite_go_import_line(line, symbol, specifier)
    if family == "rust":
        return _rewrite_rust_import_line(line, symbol, specifier)
    if family == "swift":
        return _rewrite_swift_import_line(line, symbol, specifier)
    if family == "ruby":
        return _rewrite_ruby_import_line(line, symbol, specifier)
    if family == "elixir":
        return _rewrite_elixir_import_line(line, symbol, specifier)
    if family == "lua":
        return _rewrite_lua_import_line(line, symbol, specifier)
    if family in {"c", "cpp"}:
        return _rewrite_c_import_line(line, symbol, specifier)
    return None, False, f"no rewriter for {family}"


def _plan_destination_imports(
    family: str,
    symbol: str,
    to_path: Path,
    dest_refs: list[dict],
    specifier: str,
) -> tuple[dict[int, str], list[ImportRewrite]]:
    """Plan the edits to the imports of the moved symbol in the destination (issue 39).

    Once the symbol is defined in the destination, an import of it there is a
    duplicate binding (TypeScript reports an import conflict). The family
    rewriter decides the shape. An unsplit rewrite means the line imported
    only the moved symbol, so the line is dropped. A split rewrite is the
    residual import followed by ONE line for the moved symbol, the order every
    rewriter returns, so the residual is kept; a residual equal to the
    original line (a Rust glob import) changes nothing. An aliased import of
    the moved symbol, a family outside _DROPPABLE_DESTINATION_IMPORT_FAMILIES
    and a line the rewriter cannot handle stay unchanged for manual review.

    Returns ``(overrides, rewrites)``: *overrides* maps a 0-based destination
    line index to its new text, where "" drops the line.
    """
    content_lines = split_lines_keepends(read_source(to_path)[0])
    overrides: dict[int, str] = {}
    rewrites: list[ImportRewrite] = []
    for ln in sorted({ref.get("line", 0) for ref in dest_refs}):
        if ln < 1 or ln > len(content_lines):
            continue
        old_line = content_lines[ln - 1]
        if family in _DROPPABLE_DESTINATION_IMPORT_FAMILIES:
            new_text, split, reason = _rewrite_line_for_family(
                family, old_line, symbol, specifier,
            )
        else:
            new_text, split, reason = None, False, f"{family} imports name modules"
        # An aliased import (any spacing before "as") stays: dropping it would
        # orphan the alias. The word boundary keeps a longer name that ends in
        # the symbol from matching.
        if new_text is not None and re.search(
            rf"\b{re.escape(symbol)}\s+as\s", split_lines_keepends(new_text)[-1],
        ):
            new_text, reason = None, "aliased import of the moved symbol"
        if new_text is None:
            rewrites.append(
                ImportRewrite(
                    file=str(to_path),
                    line=ln,
                    old_import=old_line.rstrip("\r\n"),
                    new_import="",
                    manual_review=True,
                    reason=reason,
                )
            )
            continue
        residual = "".join(split_lines_keepends(new_text)[:-1]) if split else ""
        if residual:
            # The rewriters end every line they build with LF; the kept residual
            # takes the terminator of the line it replaces, so a CRLF destination
            # gains no mixed-ending line (and a CRLF Rust glob line compares equal).
            ending = old_line[len(old_line.rstrip("\r\n")):]
            residual = normalize_line_endings(residual.rstrip("\r\n"), ending or "\n") + ending
        if residual == old_line:
            continue
        overrides[ln - 1] = residual
        rewrites.append(
            ImportRewrite(
                file=str(to_path),
                line=ln,
                old_import=old_line.rstrip("\r\n"),
                new_import=residual.rstrip("\r\n"),
                split=split,
            )
        )
    return overrides, rewrites


# ---------------------------------------------------------------------------
# Source-span extraction + destination insertion.
# ---------------------------------------------------------------------------


# Comment lines that count for the whole file, by language family. They stay when the first symbol moves (issue #151).
_CODING_LINE_RE = re.compile(r"#.*?coding[:=][ \t]*([-\w.]+)")  # PEP 263; Ruby reads the same line
_CODING_LINE_FAMILIES = frozenset({"python", "ruby"})
_FILE_COMMENT_RES = {
    "ruby": re.compile(r"#\s*(?:frozen_string_literal|warn_indent|shareable_constant_value|typed):"),
    "ts": re.compile(r"//\s*@(?:ts-check|ts-nocheck|flow)\b"),
}


def _header_length(family: str | None, lines: list[str]) -> int:
    """How many of *lines*, a whole file, are its header and do not belong to the first symbol.

    That is everything down to the last such line, so a licence above it stays too.
    """
    length = 0
    for idx, raw_line in enumerate(lines):
        line = raw_line.lstrip()  # PEP 263 allows spaces, tabs and form feeds before the comment
        if not line:
            continue
        if not line.startswith(("#", "//")):
            break
        coding = _CODING_LINE_RE.match(line) if idx < 2 and family in _CODING_LINE_FAMILIES else None
        file_comment = _FILE_COMMENT_RES.get(family or "")
        if (
            (idx == 0 and raw_line.startswith("#!"))
            or (coding and _is_encoding(coding[1]))
            or (file_comment and file_comment.match(line))
        ):
            length = idx + 1
    return length


def _is_encoding(name: str) -> bool:
    try:
        codecs.lookup(name)
    except LookupError:
        return False
    return True


def _find_symbol(symbol: str, file_path: str, text: str) -> tuple[ASTNode | None, list[ASTNode]]:
    """The node that *symbol* names in the file, and the map it was looked for in.

    The map in memory knows what a symbol belongs to, the one of tldr has more kinds of symbols. One that only tldr
    lists inside a class, such as a field, is a part of it and means nothing in another file (issue #143).
    """
    in_memory = get_ast_map_from_source(normalize_bare_cr_for_ast(text), file_path) or []
    last = symbol_name(symbol).rsplit(".", 1)[-1]
    known = any(node.name in (last, symbol_name(symbol)) for node in in_memory)
    nodes = in_memory if known else get_ast_map(file_path, len(split_lines(text)))
    try:
        found = _resolve_symbol(symbol, nodes, goes_away=True)
    except ValueError as exc:
        raise ValueError(f"{Path(file_path).name}: {exc}") from None
    if found is not None and not known:
        holder = next((
            n for n in in_memory
            if n.kind in ("class", "function", "method") and n.line_start <= found.line_start <= found.line_end <= n.line_end
        ), None)
        if holder is not None:
            raise ValueError(
                f"'{symbol}' at line {found.line_start} of {file_path} is a part of the {holder.kind} '{holder.name}', "
                f"so it cannot move to another file alone"
            )
    return found, nodes


def _python_loads(text: str) -> bool:
    """Whether Python can parse *text*. The grammar of fastedit accepts a definition that is indented too far."""
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        try:
            ast.parse(text.removeprefix("\ufeff"))
        except (SyntaxError, ValueError, RecursionError):
            return False
    return True


def _refuse_a_lost_class(symbol: str, source: str, span: tuple[int, int], path: Path, after: str, line: int) -> None:
    """Refuse a method that would belong to nothing in the target, as the move inside one file does (issue #214).

    *span* is the first and last line of the symbol in *source*, *line* the 0-based line at which it was put into *after*. A Python file with an indented method below its
    end does not load, and in Kotlin or Ruby the method would be another function. A nested class may stand alone.
    A method that the parser of fastedit does not find in the new text is not checked.
    """
    found = next((
        node for node in get_ast_map_from_source(normalize_bare_cr_for_ast(source), str(path)) or []
        if node.name == symbol.rsplit(".", 1)[-1] and span[0] <= node.line_start <= node.line_end <= span[1]
    ), None)
    if found is None or found.kind != "method" or not found.parent:
        return
    nodes = get_ast_map_from_source(normalize_bare_cr_for_ast(after), str(path)) or []
    moved = next((node for node in nodes if node.name == found.name and node.line_end > line), None)
    if moved is not None and not moved.parent:
        raise ValueError(
            f"'{symbol}' is a method of '{found.parent}', and in {path} it would stand outside of any class. No file was "
            f"changed. Name a method of the class that it should go to, with --after CLASS.METHOD. When it has none, "
            f"write the first line of the class and the method below it with `fastedit edit <file> --lines FROM:TO --snippet '...'`, "
            f"and take the method out of its old class afterwards"
        )


def _refuse_a_broken_file(symbol: str, source: str, path: Path, before: str, after: str) -> None:
    """A part of a declaration, such as one type of a Go ``type ( ... )`` group, is no code in another file."""
    from ..data_gen.ast_analyzer import detect_language, parse_diagnostics
    from .chunked_merge import merged_is_acceptable

    language = detect_language(path)
    if language is None:
        return
    try:
        acceptable, _reason = merged_is_acceptable(parse_diagnostics(before, language), parse_diagnostics(after, language))
    except (ValueError, RuntimeError, ImportError):  # no parser for this language
        return

    if language == "python" and _python_loads(before) and not _python_loads(after):
        acceptable = False

    def with_its_name(text: str) -> int:
        nodes = get_ast_map_from_source(normalize_bare_cr_for_ast(text), str(path), language) or []
        return sum(node.name == symbol.rsplit(".", 1)[-1] for node in nodes)

    # The Go parser takes a lone `N = int` for an assignment, which is no error to it. Counted, because a method there
    # can have the same name.
    if not acceptable or (with_its_name(source) and with_its_name(after) <= with_its_name(before)):
        raise ValueError(
            f"{path} would not have '{symbol}' as valid code, because that is a part of a larger declaration or needs what "
            f"is around it. No file was changed. Give it a declaration of its own first, for example with "
            f"`fastedit edit <file> --lines FROM:TO --snippet '...'`"
        )


def _refuse_a_broken_source(symbol: str, path: Path, before: str, after: str) -> None:
    """Refuse a move that takes the only statement of a block, as `delete` and `move` do (issue #217)."""
    language = detect_language(path)
    if language is None or not validate_parse(before, language):
        return
    if validate_parse(after, language) and not (language == "python" and _python_loads(before) and not _python_loads(after)):
        return
    raise ValueError(
        f"{path} would not be valid code without '{symbol}'. No file was changed. When it is the only statement of its "
        f"class or block, put another one there first, such as `pass` in Python, or move the whole class"
    )


def _extract_span(
    file_path: str, original: str, symbol: str,
) -> tuple[list[str], tuple[int, int], list[str]]:
    """Extract symbol's full AST span from *original*, the text of file_path.

    Returns (remaining_lines, span, extracted_lines):
        remaining_lines -- the source lines with the symbol removed
        span            -- (start, end) 1-indexed inclusive (pre-removal)
        extracted_lines -- the lines representing the symbol (incl. one
                          trailing blank separator when present)

    Raises ValueError if the symbol is not found.
    """
    lines = split_lines_keepends(original)
    total = len(lines)

    target, ast_nodes = _find_symbol(symbol, file_path, original)
    if target is None:
        raise ValueError(symbol_not_found(symbol, file_path, ast_nodes))
    from .shared_lines import refuse_shared_lines

    refuse_shared_lines(original, target, file_path, None, "moving it")

    header = header_length(file_path, lines)
    # Comments and attributes right above the symbol belong to it (issue #142).
    start_idx = Surroundings(original, detect_language(file_path)).first_line(target.line_start, header) - 1  # 0-indexed
    end_idx = target.line_end           # exclusive
    # The span can start below line 1 and still hold a header line, after a blank first line.
    start_idx = max(start_idx, header)

    # Include a single trailing blank line as separator (mirrors
    # move_symbol's behaviour).
    if end_idx < total and lines[end_idx].strip() == "":
        end_idx += 1

    extracted = lines[start_idx:end_idx]
    remaining = lines[:start_idx] + lines[end_idx:]

    return remaining, (start_idx + 1, target.line_end), extracted


# Languages that use each other's symbols.
_SHARED_SYMBOLS = (frozenset({"c", "cpp"}), frozenset({"java", "kotlin", "scala"}))


def _is_same_language(file: str | None, family: str) -> bool:
    """Whether a reference in *file* can mean a symbol of *family*: in Ruby ``a`` is not the ``a`` of a Python file.

    A file type that is not known here counts.
    """
    other = _ext_family(Path(file).suffix.lower()) if file else None
    return other in (None, family) or any({other, family} <= group for group in _SHARED_SYMBOLS)


_IMPORT_WORDS_RE = re.compile(r"^\s*(?:pub\s+)?(?:import|use|using|alias|require)\s+(?:(?:static|function|const|type)\s+)?")
# ``const q = require("./s")``, ``await import("./s")`` and ``import_module("s")``: no import statement.
_LOADS_MODULE_RE = re.compile(r"\b(?:require|\w*import\w*)\s*\(")
# Folders at the top whose content is imported without their name.
_SOURCE_ROOTS = ("", "src", "lib")


def _import_leads_to(
    family: str, line: str, symbol: str, caller: Path, definition: Path, root: Path,
) -> bool | None:
    """Whether an import *line* leads to *definition*, or None when that cannot be told (issue #175).

    The path can name the file or its folder, as in Kotlin, for an index file, and for a package that hands the
    symbol on. A path that starts with dots, ``self`` or ``super`` is followed from *caller*. Any other one starts
    in a folder that is not known here, so its end is compared, without case and underscores: Elixir writes
    ``Foo.Bar`` for ``foo/bar``. One word alone also fits a library, so the place of the file has to speak for it.
    """
    if not _is_import_line_for(family, line):
        return None  # a part of an import over several lines
    places = (definition.resolve().parent, definition.resolve().with_suffix(""))
    base = caller.resolve().parent
    quoted = re.search(r"""["']([^"']+)["']""", line)
    from_module = re.match(r"\s*from\s+([\w.]+)\s+import\b", line)
    if quoted and quoted[1].startswith("."):
        followed = Path(os.path.normpath(base / quoted[1]))
        return any(place in (followed, followed / "index", followed.with_suffix("")) for place in places)
    if from_module and from_module[1].startswith("."):  # one dot is the folder of the caller, each further one the folder above
        name = from_module[1].lstrip(".")
        for _ in range(len(from_module[1]) - len(name) - 1):
            base = base.parent
        return base.joinpath(*filter(None, name.split("."))) in places

    text = quoted[1] if quoted else from_module[1] if from_module else _IMPORT_WORDS_RE.sub("", line)
    before, brace, names = text.partition("{")
    if brace and before.strip():  # ``use crate::{s::a, o::b}``: the part that names the symbol
        if "{" in names:
            return None
        items = [re.split(r"\s+as\s|=>", item)[0].strip() for item in re.split(r"[,{}]", names)]
        text = before + next((item for item in items if re.search(rf"(?:^|\W){re.escape(symbol)}$", item)), "")
    else:
        text = re.split(r"\{|,?\s+as:?\s|=>", text)[0]
    from_caller = re.match(r"(?:(?:self|super)\s*::\s*)+", text)
    if from_caller:
        names = [name for name in re.split(r"\W+", text[from_caller.end():]) if name]
        if names[-1:] != [symbol] or line[:1].isspace():  # an indented line can stand in a module inside the file
            return None
        # The module of the caller: its folder for the file that stands for the folder.
        base = base if caller.stem in ("mod", "lib", "main") else caller.resolve().with_suffix("")
        for _ in range(from_caller[0].count("super")):
            base = base.parent
        return base.joinpath(*names[:-1]) in places
    parts = [part for part in re.split(r"\W+", text) if part and part != "crate"]
    names_symbol = bool(parts) and parts[-1] == symbol and not quoted and not from_module
    if names_symbol:
        parts.pop()
    top = root.resolve()
    at_the_top = {top / name for name in _SOURCE_ROOTS}
    if not parts:  # The symbol without a path means the folder at the top; else the path is in another line.
        return places[0] in at_the_top if names_symbol else None

    def plain(names) -> list[str]:
        return [name.replace("_", "").lower() for name in names]

    fitting = [place for place in places if plain(place.parts[-len(parts):]) == plain(parts)]
    if len(parts) == 1 and fitting:
        return True if any(place.parent in {base, *at_the_top} for place in fitting) else None
    return bool(fitting)


def _binds(line: str, symbol: str) -> bool:
    """Whether an import *line* makes *symbol* a name of its file; ``import a as other`` does not."""
    return re.search(rf"""(?<![\w/"'])(?:{re.escape(symbol)})\b(?!\s*(?:as\s|=>|import\b|::|[./\\"']))""", line) is not None


def _only_a_member(path: Path, symbol: str) -> bool:
    """Whether *path* defines *symbol* only inside a class. An import that means it has the class in its path."""
    try:
        nodes = get_ast_map(str(path), len(split_lines(read_source(path)[0])))
    except (OSError, UnsupportedEncodingError):
        return False
    found = [node for node in nodes if node.name == symbol]
    return bool(found) and all(node.parent or node.kind == "method" for node in found)


def _imports_of_the_source(
    family: str, refs: list[dict], symbol: str, from_path: Path, definitions: list[Path], root: Path,
) -> tuple[list[dict], list[dict], list[dict]]:
    """Split the imports of the name: those that lead to the source, those where that is not clear, and those
    that lead to another definition of the name.

    One that leads to none can be a library, a package that hands the symbol on, or a path that is mapped in a
    project file, so it is not clear.
    """
    others = [
        path for path in dict.fromkeys(p.resolve() for p in definitions)
        if path != from_path.resolve() and not _only_a_member(path, symbol)
    ]
    change, unclear, foreign = [], [], []
    for ref in refs:
        def leads_to(definition: Path, ref: dict = ref) -> bool | None:
            return _import_leads_to(family, str(ref.get("context") or ""), symbol, Path(ref["file"]), definition, root)

        to_source, to_others = leads_to(from_path), [leads_to(other) for other in others]
        if to_source and not any(answer is not False for answer in to_others):
            change.append(ref)
        elif to_source is False and any(to_others):
            foreign.append(ref)
        else:
            unclear.append(ref)
    return change, unclear, foreign


def _uses_through_the_module(
    family: str, refs: list[dict], symbol: str, from_path: Path, to_path: Path,
) -> list[ImportRewrite]:
    """The files that reach the symbol by the name of its module, such as ``import s`` and ``s.a()`` (issue #173).

    Their import does not name the symbol, so it is not rewritten. Whether such a file needs the old module, the
    new one or both cannot be read from one line, so its first use is listed for manual review. For languages
    whose imports name the symbol.
    """
    # The name of a package or an index file is that of its folder.
    module = from_path.parent.name if from_path.stem in ("__init__", "index", "mod") else from_path.stem
    by_file: dict[Path, list[dict]] = {}
    for ref in refs:
        if ref.get("file"):
            by_file.setdefault(Path(ref["file"]).resolve(), []).append(ref)
    review = []
    for path, file_refs in by_file.items():
        if path == from_path.resolve():
            continue
        imports = {id(ref) for ref in _filter_refs_to_imports(file_refs, family)}
        uses = [ref for ref in file_refs if id(ref) not in imports and ref.get("kind") != "definition"]
        try:
            lines = split_lines(read_source(path)[0])
        except (OSError, UnsupportedEncodingError):
            continue
        # The words of the imports that name the module; an alias (``import s as q``) is one of them.
        imported = {
            word for line in lines
            # A re-export hands a name on and binds none here, so it reaches nothing (issue #254).
            if (_is_import_line_for(family, line) and not line.lstrip().startswith("export")) or _LOADS_MODULE_RE.search(line)
            for word in (re.findall(r"\w+", line) if re.search(rf"\b{re.escape(module)}\b", line) else ())
        }
        # It defines the name, imports it by name, or will define it: the target.
        has_own = len(uses) < len(file_refs) or path == to_path.resolve()
        for ref in uses:
            line = lines[ref["line"] - 1] if 0 < ref.get("line", 0) <= len(lines) else ""
            before = re.findall(rf"(\w+)\s*(?:\.|::)\s*{re.escape(symbol)}\b", line)
            reached = bool({module, *imported} & set(before)) if before else bool(imported) and not has_own
            if not reached:
                continue
            review.append(ImportRewrite(
                file=ref["file"], line=ref["line"], old_import=line.strip(), new_import="", manual_review=True,
                reason=f"it seems to reach '{symbol}' through a module named {module}, not by an import of the name",
            ))
            break
    return review


def _has_marker(root: Path) -> bool:
    return any((root / name).exists() for name in _PROJECT_ROOT_MARKERS)


def _outside_the_packages(folder: Path) -> Path:
    """The first folder at or above *folder* that is no regular Python package: where its imports start from."""
    while (folder / "__init__.py").exists() and folder != folder.parent:
        folder = folder.parent
    return folder


def root_for_move(from_path: Path, to_path: Path) -> Path:
    """The folder that is searched for the imports of a moved symbol (issue #253).

    Without a marker, the folder of the source would miss the files beside its package. Imports start above the
    outermost package. The current folder tells nothing: it can hold other projects, whose files would be changed.
    """
    root = _find_project_root(from_path)
    # The other languages name the new module from the searched folder, so a wider one would change what is written.
    named_from_the_import = _PATH_FROM_THE_IMPORT | {"python", "ts"}
    if _has_marker(root) or _ext_family(from_path.suffix.lower()) not in named_from_the_import:
        return root
    folder = _outside_the_packages(from_path.resolve().parent)
    # The home folder and the disk are not projects.
    return root if Path.home().resolve().is_relative_to(folder) else folder


def _python_module_as_written(line: str, caller: Path, source: Path, target: Path, root: Path) -> str | None:
    """The module of *target* in the form that the from-import *line* has for *source*, or None (issue #253).

    A relative import stays relative. It can go up as many packages as the old one did, or as ``__init__.py``
    files show; else the folder above the packages of *caller* is the one that its imports surely start from.
    An absolute one keeps the folder that it starts from, which need not be the one that was searched.
    """
    written = re.match(r"\s*from\s+([\w.]+)\s+import\b", line)
    if written is None:
        return _python_module_for(target, root)  # the rewriter refuses such a line
    old, new = (path.resolve().with_suffix("") for path in (source, target))
    old, new = (path.parent if path.name == "__init__" else path for path in (old, new))
    name = written[1].lstrip(".")

    def dotted(base: Path) -> str | None:
        parts = new.relative_to(base).parts if new.is_relative_to(base) else None
        return None if parts is None or not all(map(str.isidentifier, parts)) else ".".join(parts)

    if name == written[1]:  # absolute
        parts = tuple(name.split("."))
        for place in (old, old.parent):  # the module, or the package that hands the name on
            if place.parts[-len(parts):] == parts:
                return dotted(Path(*place.parts[:-len(parts)])) or None
        return None
    folder = caller.resolve().parent
    above, up = folder, 0
    while not new.is_relative_to(above):
        above, up = above.parent, up + 1
    top = root.resolve()
    marked = _has_marker(top)
    # ``__init__.py`` in the marked folder itself does not prove that imports start above it (issue #253).
    proven = up < len(written[1]) - len(name) or not (marked and above == top) and all(
        (p / "__init__.py").exists() for p in [folder, *folder.parents][:up + 1])
    if proven:
        below = dotted(above)
        return None if below is None else "." * (up + 1) + below
    base = _outside_the_packages(folder)
    # No package shows where imports start from, or the marked folder is itself one: imports are taken to start
    # there, as they always were (issue #253).
    if marked and (base == folder or not base.is_relative_to(top)):
        base = top
    return None if base == folder and not marked else dotted(base) or None


# Statements that hand every name of a module on, or hand names on over several lines (issue #254).
# ``tldr references`` does not report the first, and a rewriter sees one line of the second.
_HAND_ON_RES = {
    "python": re.compile(r"^[ \t]*from[ \t]+(?P<path>[\w.]+)[ \t]+import[ \t]+(?P<names>\*)", re.MULTILINE),
    "ts": re.compile(
        r"""^[ \t]*export(?:\s+type)?\s*(?P<names>\*(?:\s*as\s+[\w$]+)?|\{[^{}]*\})\s*from\s*["'](?P<path>[^"'\n]+)["']""",
        re.MULTILINE,
    ),
}
# Whether a star brought the name on, from the name and the text of the source.
_STAR_BRINGS = {
    "python": lambda name, text: not name.startswith("_") or "__all__" in text,
    "ts": lambda name, text: re.search(
        rf"^[ \t]*export\b(?!\s+default\b)[^\n]*(?<![\w$]){re.escape(name)}(?![\w$])"
        rf"|^[ \t]*export\s*\{{[^{{}}]*(?<![\w$]){re.escape(name)}(?![\w$])", text, re.MULTILINE,
    ) is not None,
}
# The path of such a statement, as one line that _import_leads_to reads.
_HAND_ON_LINES = {"python": "from {} import *", "ts": 'export * from "{}"'}


def _unchanged_hand_ons(
    family: str, symbol: str, from_path: Path, to_path: Path, source_text: str, root: Path,
) -> list[ImportRewrite]:
    """The statements that hand the moved symbol on and are not rewritten, for manual review (issue #254)."""
    pattern = _HAND_ON_RES.get(family)
    if pattern is None or _only_a_member(from_path, symbol):  # a member of a class is not handed on by its name
        return []
    star_brings = _STAR_BRINGS[family](symbol, source_text)
    review = []
    for path in _files_tldr_searches(root):
        if _ext_family(path.suffix.lower()) != family or path.resolve() == from_path.resolve():
            continue
        try:
            text = re.sub(r"\r\n?", "\n", read_source(path)[0])
        except (OSError, UnsupportedEncodingError):
            continue
        if not pattern.search(text):
            continue
        skipped_text: list[tuple[int, int]] = []
        with contextlib.suppress(ImportError, RuntimeError, ValueError):  # no parser: every match counts
            _collect_skip_ranges(parse_code(text, detect_language(path)).root_node, skipped_text)
        for found in pattern.finditer(text):
            at = len(text[:found.start("names")].encode())
            if _in_skip_zone(at, at + 1, skipped_text):  # it stands in a comment or a string
                continue
            names = found["names"]
            if names.startswith("*"):
                # The destination defines the name itself.
                if not star_brings or path.resolve() == to_path.resolve():
                    continue
                reason = f"it hands on every name of {from_path.name}, which '{symbol}' leaves"
            elif "\n" in found[0] and re.search(rf"[{{,]\s*(?:type\s+)?{re.escape(symbol)}(?![\w$])", names):
                reason = "a re-export over several lines"
            else:  # one line with names: rewritten like an import
                continue
            line = _HAND_ON_LINES[family].format(found["path"])
            if _import_leads_to(family, line, symbol, path, from_path, root) is False:
                continue
            number = text.count("\n", 0, found.start()) + 1
            review.append(ImportRewrite(
                file=str(path), line=number, old_import=text.split("\n")[number - 1].strip(), new_import="",
                manual_review=True, reason=reason,
            ))
    return review


def _split_by_use(
    family: str, refs_by_file: dict[str, list[dict]], uses: dict[Path, dict], from_path: Path, to_path: Path,
) -> tuple[dict[str, list[dict]], list[ImportRewrite]]:
    """For a source that keeps other symbols: the importing files that use the moved one, and the users to review.

    A file can use the symbol without an import that leads to the source, for example through a third
    file. Nothing can be added there, so it is named. In C and C++ that is normal for a ``.c`` file,
    whose functions are declared in a header, and in Go for a file of the same package.
    """
    imported = {Path(name).resolve(): name for name in refs_by_file}
    kept = {name: refs_by_file[name] for path, name in imported.items() if path in uses}
    if family in ("c", "cpp") and not from_path.suffix.lower().startswith(".h"):
        return kept, []
    if family == "go" and from_path.resolve().parent == to_path.resolve().parent:
        return {}, []
    review = [
        ImportRewrite(
            file=ref["file"], line=ref.get("line", 0), old_import=(ref.get("context") or "").strip(), new_import="", manual_review=True,
            reason=f"uses the moved symbol without an import that leads to {from_path.name}",
        )
        for path, ref in uses.items() if path not in imported and path not in (from_path.resolve(), to_path.resolve())
    ]
    return kept, review


def _insert_into_destination(
    to_path: Path,
    dst_text: str,
    extracted: list[str],
    after: str | None,
    overrides: dict[int, str] | None = None,
    use: tuple[int, int, int, str, str] | None = None,
) -> tuple[str, int]:
    """Return the new content of to_path and the insertion line.

    When after is None we append to end-of-file, or above the #endif of a
    C or C++ include guard around the whole file. When it's a name we
    locate the matching AST node and insert just after its last line.
    Raises ValueError when after is given but not found.

    *overrides* (issue 39) maps a 0-based destination line index to its new
    text, where "" drops the line: the imports of the moved symbol in the
    destination, planned by _plan_destination_imports. *use* is what
    place_above_first_use says of the destination.
    """
    dst_lines = split_lines_keepends(dst_text)
    # Issue 39: overrides replace lines in place, so the list keeps its length
    # while the anchor is resolved below from the file on disk.
    for idx, text in (overrides or {}).items():
        dst_lines[idx] = text

    # The moved block carries its SOURCE file's line endings; normalize it
    # to the DESTINATION's prevailing convention so the insertion point
    # does not become a mixed-ending seam. Untouched destination lines
    # (prefix/suffix) are never touched here.
    line_ending = detect_line_ending(dst_text)
    extracted = split_lines_keepends(normalize_line_endings("".join(extracted), line_ending))

    # Issue 165: below the #endif of its include guard, a header would define the symbol twice.
    is_c = to_path.suffix.lower() in _C_EXTS | _CPP_EXTS
    insert_at = end_of_guard(dst_lines, to_path.name) if after is None and is_c else None

    if after is None and insert_at is None and use is None:
        prefix = [line for line in dst_lines if line]  # Issue 39: drop "" lines
        if prefix and not prefix[-1].endswith(("\n", "\r")):
            prefix = list(prefix)
            prefix[-1] = prefix[-1] + line_ending
        # Separator blank line between existing content and the
        # extracted symbol (only if there's existing content and the
        # last line isn't already blank).
        if prefix and prefix[-1].strip() != "":
            prefix = list(prefix) + [line_ending]
        merged = prefix + list(extracted)
        # Ensure final newline.
        if merged and not merged[-1].endswith(("\n", "\r")):
            merged[-1] = merged[-1] + line_ending
        return "".join(merged), len(prefix)

    if after is not None:  # resolve via the destination's AST
        anchor, ast_nodes = _find_symbol(after, str(to_path), dst_text)
        if anchor is None:
            raise ValueError(symbol_not_found(after, to_path, ast_nodes, "Anchor"))
        from .shared_lines import refuse_insert_below

        refuse_insert_below(dst_text, anchor, str(to_path), None)
        insert_at = anchor.line_end  # 0-indexed exclusive == 1-indexed end

    if use is not None:  # the target runs into the name as it is loaded (issue #262)
        index, floor, line, problem, _warning = use
        if problem:
            raise ValueError(problem)
        if after is None:
            insert_at = index
        elif not floor <= insert_at < line:
            wrong = (
                f"below line {line} of {to_path}, which uses the name as the file is loaded" if insert_at >= line
                else f"above line {floor} of {to_path}, which sets a name that it needs"
            )
            raise ValueError(
                f"--after {after} puts the definition {wrong}. Name another symbol, or leave --after out. "
                "No file was changed."
            )
    # Issue 39: lines an override dropped ("") leave here; split_lines_keepends
    # never yields an empty line, so "" can only be a dropped one.
    prefix = [line for line in dst_lines[:insert_at] if line]
    suffix = [line for line in dst_lines[insert_at:] if line]

    # Separator blank line before the extracted symbol if the anchor
    # didn't end with one.
    if prefix and prefix[-1].strip() != "":
        prefix.append(line_ending)

    injected = list(extracted)
    # Ensure a trailing blank between the extracted span and the
    # following content.
    if suffix and injected and injected[-1].strip() != "":
        injected.append(line_ending)

    merged = prefix + injected + suffix
    if merged and not merged[-1].endswith(("\n", "\r")):
        merged[-1] = merged[-1] + line_ending
    return "".join(merged), len(prefix)


# ---------------------------------------------------------------------------
# Main entry point.
# ---------------------------------------------------------------------------


def move_to_file(
    symbol: str,
    from_file: str,
    to_file: str,
    after: str | None,
    project_root: Path | str,
    dry_run: bool = False,
) -> MoveToFilePlan:
    """Move ``symbol`` from ``from_file`` into ``to_file`` and rewrite imports.

    See module docstring for the full design. Raises ``ValueError`` for
    user-recoverable problems (same-file move, conflict, missing file,
    unsupported extension, symbol not found).
    """
    # --- Input validation --------------------------------------------------
    from_path = Path(from_file)
    to_path = Path(to_file)
    root = Path(project_root)

    if from_path.resolve() == to_path.resolve():
        raise ValueError(
            "from_file and to_file are the same — use fast_move "
            "(MCP) / `fastedit move` (CLI) for same-file moves."
        )

    if not from_path.exists():
        raise ValueError(f"Source file not found: {from_file}")
    if not to_path.exists():
        raise ValueError(f"Target file not found: {to_file}")

    from_ext = from_path.suffix
    to_ext = to_path.suffix
    if from_ext not in _SUPPORTED_EXTS:
        raise ValueError(
            f"Unsupported source extension '{from_ext}'. "
            f"Supported: {sorted(_SUPPORTED_EXTS)}"
        )
    if to_ext not in _SUPPORTED_EXTS:
        raise ValueError(
            f"Unsupported target extension '{to_ext}'. "
            f"Supported: {sorted(_SUPPORTED_EXTS)}"
        )

    # Cross-family moves (e.g. .py -> .ts) are nonsense.
    from_family = _ext_family(from_ext)
    to_family = _ext_family(to_ext)
    if from_family != to_family:
        raise ValueError(
            "Cross-language move not supported: "
            f"{from_ext} -> {to_ext}"
        )
    family = from_family or ""

    # --- Conflict check: symbol already defined in destination -----------
    # Each file is written back in the encoding it was read with (issue #149).
    src_text, src_encoding, src_stat = read_source(from_path, return_stat=True)
    dst_text, dst_encoding, dst_stat = read_source(to_path, return_stat=True)
    if _find_symbol(symbol, str(to_path), dst_text)[0] is not None:
        raise ValueError(
            f"Symbol '{symbol}' already exists in {to_file} — "
            f"conflict, refusing to move."
        )

    # --- Extract span from source (in-memory) ----------------------------
    remaining_src_lines, span, extracted = _extract_span(str(from_path), src_text, symbol)
    symbol = symbol_name(symbol)  # from here on it is searched for and written into imports
    # Latin-1 is only the guess for a file that is not UTF-8, so its characters are not converted. A coding line is
    # no guess, and gives the codec another name than `latin-1` (issue #154).
    guessed = [encoding == "latin-1" for encoding in (src_encoding, dst_encoding)]
    same_encoding = codecs.lookup(src_encoding.removesuffix("-sig")) == codecs.lookup(dst_encoding.removesuffix("-sig"))
    if any(guessed) and not same_encoding and not "".join(extracted).isascii():
        raise ValueError(
            f"'{symbol}' has characters that are not ASCII, and the two files have different encodings: "
            f"{from_file} is read as {src_encoding}, {to_file} as {dst_encoding}. "
            "Convert one of them first. No file was changed."
        )

    # --- Plan import rewrites -------------------------------------------
    # Query tldr for every reference (not just imports — on non-native
    # langs tldr emits kind="other" for imports too), then filter to
    # import-shaped lines with the per-family text matcher.
    # Without the ``--kinds import`` filter: for some languages tldr calls an import "other".
    # Strict: a failed search would read as "no consumers" and leave their imports broken (issue #158).
    # Imports that name the file are found without tldr, by _scan_file_named_imports. But when something is
    # left in the source, only tldr knows which files use the moved symbol (issue #159).
    file_named = family in _FILE_NAMED_IMPORT_FAMILIES
    something_left = file_named and not nothing_is_left(family, remaining_src_lines, _is_import_line_for, from_path.name)
    same_folder = from_path.resolve().parent == to_path.resolve().parent
    if family == "go" and not same_folder:  # the calls name the package, whose other files can still be in use
        something_left = True
    unreadable: list[Path] = []
    strict = something_left or not file_named
    answer = _run_tldr_references(symbol, root, strict=strict)
    raw_refs = with_files_tldr_misreads(answer, symbol, root, strict=strict, unreadable=unreadable)["references"]
    raw_refs = [  # The first line of a file comes with its BOM, which would hide an import there.
        {**ref, "context": str(ref.get("context") or "").lstrip("\ufeff")}
        for ref in raw_refs if _is_same_language(ref.get("file"), family)
    ]
    import_refs = _filter_refs_to_imports(raw_refs, family)

    unclear_imports: list[dict] = []
    if not file_named:
        definitions = [Path(ref["file"]) for ref in raw_refs if ref.get("kind") == "definition" and ref.get("file")]
        import_refs, unclear_imports, foreign = _imports_of_the_source(
            family, import_refs, symbol, from_path, definitions, root,
        )
        # A re-export binds no name here, so it conflicts only with a declaration that is exported (issue #254).
        exported = any(line.lstrip().startswith("export") for line in extracted)
        in_target = [
            ref for ref in foreign if Path(ref["file"]).resolve() == to_path.resolve() and _binds(ref["context"], symbol)
            and (exported or not ref["context"].lstrip().startswith("export"))
        ]
        if in_target:
            raise ValueError(
                f"{to_file} imports another '{symbol}' in line {in_target[0]['line']}, which would conflict with the "
                f"moved one. No file was changed."
            )

    # For langs where imports name the FILE (not the symbol) — ruby,
    # go, lua, c/cpp — tldr won't find the import line via the symbol
    # name. Scan consumer files directly for import-shaped lines that
    # mention the source file's basename.
    uses: dict[Path, dict] = {}  # the first use in each file, for the files that need an import of the target
    if file_named:
        import_ids = {id(ref) for ref in import_refs}
        for ref in raw_refs:
            if ref.get("file") and ref.get("kind") != "definition" and id(ref) not in import_ids:
                uses.setdefault(Path(ref["file"]).resolve(), ref)
        scanned = _scan_file_named_imports(family, from_path, root)
        if family == "go" and same_folder:  # an import of the package stays right
            scanned = [r for r in scanned if not names_go_folder(r["context"], Path(r["file"]), from_path)]
        # Dedupe against any hits tldr already produced.
        seen: set[tuple[str, int]] = {
            (r.get("file"), r.get("line"))
            for r in import_refs
        }
        for r in scanned:
            key = (r.get("file"), r.get("line"))
            if key in seen:
                continue
            seen.add(key)
            import_refs.append(r)

    # Group refs by file so we apply once per file (multi-name import
    # rewrites generate multiple output lines from a single input line).
    refs_by_file: dict[str, list[dict]] = {}
    dest_refs: list[dict] = []
    for ref in import_refs:
        f = ref.get("file")
        if not f:
            continue
        # Drop refs in the source file itself — it's about to go away.
        try:
            if Path(f).resolve() == from_path.resolve():
                continue
        except OSError:
            continue
        # Issue 39: refs in the destination are planned below, not dropped.
        # Dropping them left the destination importing a name it now defines
        # (a duplicate binding, exit 0). File-named families keep the drop:
        # their line names the source FILE, which the destination may still
        # need for other symbols, and does not name the moved one.
        try:
            if Path(f).resolve() == to_path.resolve():
                if family not in _FILE_NAMED_IMPORT_FAMILIES:
                    dest_refs.append(ref)
                continue
        except OSError:
            pass
        refs_by_file.setdefault(f, []).append(ref)

    # --- Compute destination content (in-memory) -------------------------
    # Imports of the moved symbol in the destination are edited in the same
    # pass as the insertion, so the destination is still written once.
    dest_overrides: dict[int, str] = {}
    dest_rewrites: list[ImportRewrite] = []
    if dest_refs:
        dest_overrides, dest_rewrites = _plan_destination_imports(
            family=family,
            symbol=symbol,
            to_path=to_path,
            dest_refs=dest_refs,
            specifier=_compute_import_specifier(
                family=family,
                symbol=symbol,
                from_file=from_path,
                to_file=to_path,
                caller_file=to_path,
                project_root=root,
            ),
        )
    use = place_above_first_use(family, symbol, to_path, dst_text, "".join(extracted))
    new_to_content, insertion_line = _insert_into_destination(
        to_path, dst_text, extracted, after, dest_overrides, use,
    )

    if something_left:
        refs_by_file, without_import = _split_by_use(family, refs_by_file, uses, from_path, to_path)
        dest_rewrites += without_import
    if not file_named:
        dest_rewrites += _uses_through_the_module(family, raw_refs, symbol, from_path, to_path)
        dest_rewrites += [
            ImportRewrite(
                file=ref["file"], line=ref["line"], old_import=str(ref.get("context") or "").strip(), new_import="",
                manual_review=True, reason=f"it is not clear whether this import leads to {from_path.name}",
            )
            for ref in unclear_imports if Path(ref["file"]).resolve() != from_path.resolve()
        ]
    listed = {Path(r.file).resolve() for r in dest_rewrites if r.manual_review}  # a file is named once
    dest_rewrites += [
        r for r in _unchanged_hand_ons(family, symbol, from_path, to_path, src_text, root)
        if Path(r.file).resolve() not in listed
    ]
    rewrites: list[ImportRewrite] = list(dest_rewrites)
    skipped: list[dict] = []
    unchanged: list[str] = []
    kept_source, all_warnings = update_all(  # before the checks, which then see what is written (issue #263)
        family, symbol, from_path, to_path, "".join(remaining_src_lines), "".join(extracted), dst_text,
    )
    remaining_src_lines = split_lines_keepends(kept_source)
    # Every write is staged, so a dry-run is a no-op: content, encoding and stat of the read.
    # The target comes first and the source last: whatever stops the writes, the symbol is never lost.
    _refuse_a_lost_class(symbol, src_text, span, to_path, new_to_content, insertion_line)
    _refuse_a_broken_file(symbol, src_text, to_path, dst_text, new_to_content)
    _refuse_a_broken_source(symbol, from_path, src_text, "".join(remaining_src_lines))
    staged_writes: list[tuple[Path, str, str, os.stat_result]] = [(to_path, new_to_content, dst_encoding, dst_stat)]

    for file_str, file_refs in refs_by_file.items():
        caller_path = Path(file_str)
        try:
            content, encoding, stat = read_source(caller_path, return_stat=True)
        except (OSError, UnsupportedEncodingError):
            skipped.append({"file": file_str, "reason": "read error"})
            continue
        content_lines = split_lines_keepends(content)

        # Unique line numbers. A single import line may be emitted more
        # than once (e.g. definition + reference in older tldr versions).
        seen_lines: set[int] = set()
        lines_to_rewrite: list[int] = []
        for ref in file_refs:
            ln = ref.get("line", 0)
            if ln < 1 or ln > len(content_lines):
                continue
            if ln in seen_lines:
                continue
            seen_lines.add(ln)
            lines_to_rewrite.append(ln)

        # Per-file import specifier: some langs derive from caller (ts
        # relative, ruby require_relative, c/cpp include), others from
        # the destination alone (python dotted, java/kotlin, rust).
        specifier = _compute_import_specifier(
            family=family,
            symbol=symbol,
            from_file=from_path,
            to_file=to_path,
            caller_file=caller_path,
            project_root=root,
        )

        # Apply rewrites bottom-up to keep earlier line indices valid.
        new_content_lines = list(content_lines)
        lines_to_rewrite.sort(reverse=True)
        file_rewrites: list[ImportRewrite] = []
        for ln in lines_to_rewrite:
            old_line = new_content_lines[ln - 1]
            path = specifier
            reason = needs_review(family, old_line) if something_left else ""
            if family in _PATH_FROM_THE_IMPORT:
                path = path_for(family, old_line, caller_path, from_path, to_path)
                reason = reason or ("" if path else "the target is outside the folder that this path starts from")
            elif family == "python":
                path = _python_module_as_written(old_line, caller_path, from_path, to_path, root)
                reason = reason or ("" if path else "it is not certain how this file would import the target")
            elif family in _PACKAGE_STATEMENTS:
                path, unknown = _package_of_the_target(
                    family, symbol, old_line, from_path, to_path, src_text, dst_text,
                )
                reason = reason or unknown
            elif family == "rust" and _crate_of(caller_path, root) != _crate_of(to_path, root):
                reason = reason or "it is in another crate than the target, so its path does not start with `crate`"
            new_text, split = None, False
            if not reason:
                new_text, split, reason = _rewrite_line_for_family(family, old_line, symbol, path, to_path.suffix)
            has_target = False
            if file_named and new_text is not None:
                has_target, reason = find_import_of_target(
                    family, content_lines, ln - 1, caller_path, to_path, new_to_content, root, _is_import_line_for,
                )
                if reason:
                    new_text = None
            if has_target and something_left:
                unchanged.append(file_str)
                continue
            if has_target:  # a second one would define everything twice in C
                new_text = ""
            elif new_text is not None and something_left:
                # The rest of the source is still needed, so the old import stays above the new one.
                new_text, split = old_line.rstrip("\r\n") + "\n" + new_text, True
            if new_text is None:
                file_rewrites.append(
                    ImportRewrite(
                        file=file_str,
                        line=ln,
                        old_import=old_line.rstrip("\n"),
                        new_import="",
                        split=False,
                        manual_review=True,
                        reason=reason,
                    )
                )
                continue
            file_rewrites.append(
                ImportRewrite(
                    file=file_str,
                    line=ln,
                    old_import=old_line.rstrip("\n"),
                    new_import=new_text.rstrip("\n"),
                    split=split,
                    reason="this file already imports the target" if has_target else "",
                )
            )
            # The rewriters end every line with LF.
            new_content_lines[ln - 1 : ln] = [normalize_line_endings(new_text, detect_line_ending(old_line))]

        if any(r for r in file_rewrites if not r.manual_review):
            staged_writes.append((caller_path, "".join(new_content_lines), encoding, stat))
        rewrites.extend(file_rewrites)

    staged_writes.append((from_path, "".join(remaining_src_lines), src_encoding, src_stat))
    from ..mcp.backup import encoded_for

    # All of them before the first write: a refusal of the source would leave the symbol in both files.
    for path, content, encoding, _stat in staged_writes:
        try:
            encoded_for(path, content, encoding)
        except UnsupportedEncodingError as e:
            raise ValueError(f"{e} No file was changed.") from e

    # --- Build plan object -----------------------------------------------
    plan = MoveToFilePlan(
        symbol=symbol,
        from_file=str(from_path),
        to_file=str(to_path),
        source_span=span,
        insertion_line=insertion_line,
        import_rewrites=[
            {
                "file": r.file,
                "line": r.line,
                "old_import": r.old_import,
                "new_import": r.new_import,
                "split": r.split,
                "manual_review": r.manual_review,
                "reason": r.reason,
            }
            for r in rewrites
        ],
        skipped_importers=skipped,
        unchanged_users=list(dict.fromkeys(unchanged)),
        applied=False,
    )
    if not _has_marker(root.resolve()):  # a file outside this folder can still import it (issue #253)
        plan.warnings.append(
            f"No .git, pyproject.toml or package.json marks the project: imports of '{symbol}' were looked for "
            f"under {root.resolve()} only."
        )
    if unreadable:
        plan.warnings.append(
            f"imports of '{symbol}' were not looked for in {len(unreadable)} path(s) that cannot be read, such as {unreadable[0]}."
        )
    if all(guessed) and not "".join(extracted).isascii():
        plan.warnings.append(
            f"'{symbol}' has characters that are not ASCII. {from_path} and {to_path} are not UTF-8 and name no encoding, "
            "so it was assumed that they have the same one."
        )
    is_c = to_path.suffix.lower() in _C_EXTS | _CPP_EXTS
    if after is None and is_c and (block := block_around_the_file(split_lines(dst_text), to_path.name)):
        plan.warnings.append(
            f"'{symbol}' stands below the #endif of `{block}` in {to_path}. If that is an include guard, move the "
            "function above it, or a second #include defines it twice."
        )
    plan.warnings.extend(all_warnings)
    if use and use[4]:
        plan.warnings.append(use[4])
    plan.warnings.extend(missing_name_warnings(
        family, from_path, to_path, before=src_text, moved="".join(extracted),
        source="".join(remaining_src_lines), target=new_to_content,
    ))
    # Issue 39: a source left with nothing but whitespace is almost always
    # dead now; say so instead of leaving an empty file behind silently.
    if not "".join(remaining_src_lines).strip():
        plan.warnings.append(
            f"{from_path} is left empty by this move; delete it if nothing else needs it."
        )

    if dry_run:
        plan.message = _format_plan_message(plan, preview=True)
        return plan

    # --- Apply writes via atomic helper ---------------------------------
    from ..mcp.backup import (
        BackupStore,
        ConcurrentModificationError,
        _atomic_write,
        _refuse_if_changed_on_disk,
    )

    backups = BackupStore()

    written: list[str] = []
    try:
        for path, _content, _encoding, stat in staged_writes:
            _refuse_if_changed_on_disk(path, stat)
        for path, content, encoding, stat in staged_writes:
            _atomic_write(path, content, backups=backups, encoding=encoding, expected_stat=stat)
            written.append(str(path))
    except (ConcurrentModificationError, OSError) as e:
        if not written:
            raise ValueError(f"{path} cannot be written: {e}") from e
        reason = "it changed on disk during the move" if isinstance(e, ConcurrentModificationError) else str(e)
        raise ValueError(
            f"{path} was not written ({reason}), but these files were: "
            f"{', '.join(written)}. `fastedit undo` takes each of them back."
        ) from e

    plan.applied = True
    plan.message = _format_plan_message(plan, preview=False)
    return plan


def _rewrite_after_text(rewrite: dict) -> str:
    """The ``+`` side of one import rewrite in the plan message."""
    if rewrite["manual_review"]:
        return f"<no change — review needed: {rewrite['reason']}>"
    if rewrite["new_import"]:
        return rewrite["new_import"]
    # Without a reason it is an import of the moved symbol in the destination, dropped (issue 39).
    return f"<line removed: {rewrite['reason'] or 'the symbol is defined in this file now'}>"


def _format_plan_message(plan: MoveToFilePlan, preview: bool) -> str:
    """Render a human-friendly summary. Shared between dry-run + applied."""
    header = "Plan (dry-run):" if preview else "Moved:"
    lines = [
        f"{header} {plan.symbol}",
        f"  source: {plan.from_file}:L{plan.source_span[0]}-{plan.source_span[1]}",
        f"  target: {plan.to_file} (inserted after line {plan.insertion_line})",
    ]
    rewritten = [r for r in plan.import_rewrites if not r["manual_review"]]
    review = [r for r in plan.import_rewrites if r["manual_review"]]
    if not plan.import_rewrites and not plan.unchanged_users:
        lines.append("  imports rewritten: none (no import to change was found)")
    for title, tag, entries in (("imports rewritten", "", rewritten), ("not changed, for manual review", " [manual review]", review)):
        if not entries:
            continue
        lines.append(f"  {title}: {len(entries)} entr(y/ies) across {len({r['file'] for r in entries})} file(s)")
        for r in entries[:10]:
            lines.append(
                f"    {r['file']}:{r['line']}{tag}\n"
                f"      - {r['old_import']}\n"
                f"      + {_rewrite_after_text(r)}"
            )
        if len(entries) > 10:
            lines.append(f"    ... and {len(entries) - 10} more")
    if plan.unchanged_users:
        lines.append(f"  no change needed, the target is imported already: {len(plan.unchanged_users)} file(s)")
        lines += [f"    {name}" for name in plan.unchanged_users[:10]]
        if len(plan.unchanged_users) > 10:
            lines.append(f"    ... and {len(plan.unchanged_users) - 10} more")
    if plan.skipped_importers:
        lines.append(f"  skipped importers: {len(plan.skipped_importers)}")
    return "\n".join(lines)
