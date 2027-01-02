"""Pure rename logic: word-boundary symbol rename with tree-sitter skip zones.

Extracted from mcp/tools_ast.py so both the MCP server and CLI can use it
without any MCP dependency.
"""

from __future__ import annotations

import contextlib
import os
import re
from itertools import accumulate
from pathlib import Path

from ..split_join import split_lines_keepends
from ..tldr_process import run_tldr

# Tree-sitter node types that represent literal text (not code).
# Matches in these ranges are skipped during rename to avoid
# renaming inside strings, comments, and docstrings.
_SKIP_NODE_TYPES = frozenset({
    # Comments (all languages)
    "comment", "line_comment", "block_comment",
    # String content (language-specific names for the text inside quotes)
    "string_content",                       # Python, Ruby, Rust
    "string_fragment",                      # JavaScript, TypeScript, Java
    "interpreted_string_literal_content",   # Go
})


def _collect_skip_ranges(
    node, ranges: list[tuple[int, int]],
) -> None:
    """Walk tree-sitter AST and collect byte ranges of strings/comments."""
    if node.type in _SKIP_NODE_TYPES:
        ranges.append((node.start_byte, node.end_byte))
        return  # Don't recurse into children (they're covered)
    for child in node.children:
        _collect_skip_ranges(child, ranges)


def _in_skip_zone(
    start: int, end: int, ranges: list[tuple[int, int]],
) -> bool:
    """Check if a byte range overlaps any skip zone."""
    for zone_start, zone_end in ranges:
        if start >= zone_start and end <= zone_end:
            return True
    return False


def do_rename(
    original: str,
    old_name: str,
    new_name: str,
    language: str | None = None,
) -> tuple[str, int, int]:
    """Rename all word-boundary occurrences of old_name to new_name.

    Uses tree-sitter to skip matches inside strings, comments, and docstrings.
    Falls back to plain regex if the language is not supported.

    Args:
        original: The original file content.
        old_name: The symbol name to find.
        new_name: The replacement name.
        language: Optional language identifier for tree-sitter parsing.

    Returns:
        (renamed_text, replacement_count, skipped_count)
    """
    pattern = re.compile(r"\b" + re.escape(old_name) + r"\b")

    # Build skip zones from tree-sitter (strings, comments, docstrings)
    skip_ranges: list[tuple[int, int]] = []
    if language:
        # Deliberate: any tree-sitter failure falls back to unfiltered regex.
        with contextlib.suppress(Exception):
            from ..data_gen.ast_analyzer import parse_code
            tree = parse_code(original, language)
            _collect_skip_ranges(tree.root_node, skip_ranges)

    # Replace only matches outside skip zones
    original_bytes = original.encode("utf-8")
    parts: list[bytes] = []
    last_end = 0
    count = 0

    for m in pattern.finditer(original):
        # Convert char offsets to byte offsets for tree-sitter comparison
        byte_start = len(original[:m.start()].encode("utf-8"))
        byte_end = len(original[:m.end()].encode("utf-8"))

        if _in_skip_zone(byte_start, byte_end, skip_ranges):
            continue

        parts.append(original_bytes[last_end:byte_start])
        parts.append(new_name.encode("utf-8"))
        last_end = byte_end
        count += 1

    parts.append(original_bytes[last_end:])
    renamed = b"".join(parts).decode("utf-8")

    skipped = len(list(pattern.finditer(original))) - count
    return renamed, count, skipped

# ---------------------------------------------------------------------------
# Cross-file rename
# ---------------------------------------------------------------------------

# Default directory names to skip when walking. Rename passes that walk into
# vendor trees are almost always a bug, and the performance cost of re-renaming
# a million vendored files is real, so we prune aggressively. Users who need
# to rename inside these can point rename-all directly at the subdirectory.
DEFAULT_IGNORE_DIRS = frozenset({
    ".git", ".hg", ".svn", ".jj",
    "node_modules", ".npm", "bower_components", ".yarn",
    "__pycache__", ".venv", "venv", "env", ".env",
    ".mypy_cache", ".pytest_cache", ".tox", ".ruff_cache", ".hypothesis",
    "target", ".cargo",
    "build", "dist", "out", ".next", ".nuxt", ".output",
    "vendor", "Godeps",
    ".gradle", ".idea", ".vscode",
    "coverage", ".coverage", "htmlcov",
})

# Valid values for kind_filter. These map to tldr's `definition.kind` field
# for the symbol being renamed. When set, the rename only applies if the
# resolved definition matches — catches same-name collisions like a class
# Foo vs a local variable foo.
_VALID_KIND_FILTERS = frozenset({"class", "function", "method", "variable"})

# tldr `references` output labels each hit with a `kind` and a
# `confidence` (0..1). On its 4 AST-native langs (python, typescript, go,
# rust) tldr emits semantic kinds like "call" / "import" / "read". On the
# other 9 langs it emits `kind="other"` with confidence=1.0 for real code
# hits and confidence=0.5 for string/comment substring hits.
#
# We drive the filter off confidence, not kind, so non-native langs get
# real rename coverage. The `--min-confidence 0.9` CLI flag we pass to
# tldr already excludes the 0.5 "other" substring hits; this client-side
# check is belt-and-suspenders in case a tldr version skew changes the
# scoring. Anything the CLI flag lets through, we apply.
_MIN_REFERENCE_CONFIDENCE = 0.9


# tldr returns at most this many uses and does not say when there are more (issue #158).
TLDR_REFERENCE_LIMIT = 1_000_000


# Said in --help of both commands, in the MCP descriptions and in the answer that needs it (issue #252).
NAME_ALONE = (
    "The rename goes by the name alone: a parameter, a property or a member of another class that has the old name "
    "is renamed too."
)


class RenamePlan(dict):
    """``{path: (new text, count, skipped, stat)}`` with what the writer of the plan needs beside it."""

    def __init__(self) -> None:
        super().__init__()
        self.encodings: dict[Path, str] = {}
        self.unreadable: list[Path] = []
        self.notes: list[str] = []


class RenameAnalysisError(ValueError):
    """Raised when a strict search cannot establish complete references."""


def _refuse_path(name: str) -> None:
    """A rename changes every use of a bare name, so it cannot be told which definition is meant (issue #143)."""
    from .ast_utils import symbol_name

    if symbol_name(name) != name:
        raise RenameAnalysisError(
            f"rename takes a bare name, such as '{symbol_name(name)}', not '{name}'. It changes every use of that name"
        )


def _ref_passes_filter(ref: dict) -> bool:
    """Return True iff a tldr reference should participate in a rename.

    Confidence-based: accept any ref whose confidence meets
    :data:`_MIN_REFERENCE_CONFIDENCE`. Missing confidence defaults to 1.0
    (older tldr versions didn't emit the field; the ``--min-confidence``
    CLI flag already gated those anyway). A final safety net in
    :func:`_apply_refs_to_content` verifies the pre-slice matches
    ``old_name`` exactly before any rewrite happens.
    """
    conf = ref.get("confidence")
    if conf is None:
        return True
    try:
        return float(conf) >= _MIN_REFERENCE_CONFIDENCE
    except (TypeError, ValueError):
        return True


# File types that `tldr references` searches although EXTENSION_TO_LANGUAGE does not have them
# (Language::from_extension in its types.rs). A test compares both searches for every type of tldr.
_TLDR_ONLY_EXTENSIONS = frozenset({
    ".c++", ".cls", ".dtx", ".h++", ".ksh", ".ltx", ".lua", ".luau", ".ml", ".mli",
    ".pyi", ".pyw", ".rake", ".scala", ".sty", ".tex", ".xsd", ".xsl", ".zsh",
})


# File types that it does not search although fastedit knows them, and the ending under which it reads them (issue #265).
_READ_AS = {".mts": ".ts", ".cts": ".ts"}


def _searched_extensions() -> set[str]:
    from ..data_gen.ast_analyzer import EXTENSION_TO_LANGUAGE

    return _TLDR_ONLY_EXTENSIONS.union(EXTENSION_TO_LANGUAGE)


def _iter_code_files(
    root: Path,
    supported_exts: set[str],
    ignore_dirs: set[str],
):
    """Yield Path objects for files under root whose suffix is in supported_exts.

    Prunes ignore_dirs at every directory level without descending into them.
    Also prunes any directory containing a Python venv marker (pyvenv.cfg),
    which catches non-standard venv names like .venv311, myenv, virtualenv
    that aren't in DEFAULT_IGNORE_DIRS. Uses os.walk so we can mutate
    dirnames in place (Path.rglob does not). followlinks is False so
    symlinks aren't descended — prevents double-rename when a project has
    a symlink pointing back into its own tree.
    """
    import os
    from pathlib import Path

    for dirpath, dirnames, filenames in os.walk(root, followlinks=False):
        dp = Path(dirpath)
        # Prune by basename and by PEP 405 venv marker.
        dirnames[:] = [
            d for d in dirnames
            if d not in ignore_dirs and not (dp / d / "pyvenv.cfg").exists()
        ]
        for name in filenames:
            if Path(name).suffix.lower() in supported_exts:
                yield dp / name


def _extract_json_object(text: str) -> str:
    """Return the first balanced {...} object in text, or '' if none.

    tldr's references command can print trailing 'No references found.' /
    'Suggestions:' lines after the JSON on stdout when there are zero hits.
    We want just the first top-level JSON object.
    """
    start = text.find("{")
    if start == -1:
        return ""
    depth = 0
    in_str = False
    esc = False
    for i in range(start, len(text)):
        c = text[i]
        if in_str:
            if esc:
                esc = False
            elif c == "\\":
                esc = True
            elif c == '"':
                in_str = False
            continue
        if c == '"':
            in_str = True
        elif c == "{":
            depth += 1
        elif c == "}":
            depth -= 1
            if depth == 0:
                return text[start:i + 1]
    return ""


def _run_tldr_references(
    old_name: str, root: Path, scope: str = "workspace", strict: bool = False,
) -> dict:
    """Invoke `tldr references` and return the parsed JSON payload.

    Args:
        old_name: Symbol to look up.
        root: Path to pass to tldr (directory for scope='workspace',
            single file for scope='file').
        scope: tldr's --scope flag. 'workspace' for cross-file rename,
            'file' for single-file rename.

    Returns an empty payload ({"references": []}) on any failure -- tldr
    missing, non-zero exit, or unparseable output. The rename then
    becomes a no-op rather than crashing the caller.
    """
    import contextlib
    import json
    import os
    import re
    import tempfile
    from pathlib import Path as _Path

    from ..io_utils import write_all

    # tldr counts rows by scanning for "\n" -- a bare CR (classic-Mac line
    # ending) is invisible to it and collapses a single-file lookup's rows
    # into one, corrupting the line/column it reports. Point it at an
    # LF-normalized temp copy for the file-scope case (same-length,
    # same-position substitution, so the reported positions stay valid
    # against the real file). Workspace-scope (a whole directory) is left
    # as-is -- normalizing an entire tree is out of scope here.
    query_root = root
    tmp_path = None
    if scope == "file":
        try:
            raw = _Path(root).read_bytes()
            if re.search(rb"\r(?!\n)", raw):
                normalized = re.sub(rb"\r(?!\n)", b"\n", raw)
                fd, tmp_path = tempfile.mkstemp(suffix=_Path(root).suffix)
                write_all(fd, normalized)
                os.close(fd)
                query_root = _Path(tmp_path)
        except OSError:
            pass

    cmd = [
        "references", old_name, str(query_root),
        "--format", "json",
        "--scope", scope,
        "--min-confidence", "0.9",
        "--limit", str(TLDR_REFERENCE_LIMIT),
    ]
    try:
        try:
            result = run_tldr(*cmd)
        except OSError as exc:
            if strict:
                hint = "; install tldr and retry" if isinstance(exc, FileNotFoundError) else ""
                raise RenameAnalysisError(f"tldr references failed ({exc}){hint}") from exc
            return {"references": []}

        if result.returncode != 0:
            message = (result.stderr or "").strip() or f"exit status {result.returncode}"
            if strict:
                raise RenameAnalysisError(f"tldr references failed: {message}")
            return {"references": []}

        payload = _extract_json_object(result.stdout or "")
        if not payload:
            if strict:
                raise RenameAnalysisError("tldr references returned no valid JSON object")
            return {"references": []}
        try:
            data = json.loads(payload)
        except (json.JSONDecodeError, ValueError) as exc:
            if strict:
                raise RenameAnalysisError(f"tldr references returned malformed JSON: {exc}") from exc
            return {"references": []}
        if not isinstance(data, dict):
            if strict:
                raise RenameAnalysisError("tldr references JSON must be an object")
            return {"references": []}
        refs = data.get("references", [])
        if not isinstance(refs, list) or any(not isinstance(ref, dict) for ref in refs):
            if strict:
                raise RenameAnalysisError("tldr references field must be a list of objects")
            return {"references": []}
        truncated = data.get("truncated") is True or data.get("has_more") is True
        if strict and (truncated or len(refs) >= TLDR_REFERENCE_LIMIT):
            raise RenameAnalysisError(
                f"tldr references may be truncated at the limit of {TLDR_REFERENCE_LIMIT:,} uses"
            )
        data["references"] = refs
        return data
    finally:
        if tmp_path is not None:
            with contextlib.suppress(OSError):
                os.unlink(tmp_path)


# Folders that `tldr references` skips in every project (DEFAULT_EXCLUDE_DIRS in its walker.rs), beside hidden
# ones. It also skips build, dist, out, bin and obj, but not in a project that is mostly JavaScript. They are
# searched here: a use too many asks for --force, a use too few deletes a function that is still called.
_NEVER_SEARCHED_DIRS = frozenset({"__pycache__", "coverage", "dox", "node_modules", "target", "vendor"})


def _is_searched_folder(name: str) -> bool:
    return not name.startswith(".") and name not in _NEVER_SEARCHED_DIRS


def _files_tldr_searches(root: Path):
    """The code files under *root* that `tldr references` searches in workspace scope, and a few more.

    A folder that cannot be opened is yielded itself: reading it fails, and that is reported.
    """
    import os
    import subprocess

    extensions = _searched_extensions()

    def git(*arguments: str) -> subprocess.CompletedProcess | None:
        try:
            return subprocess.run(
                ["git", "-C", str(root), *arguments], capture_output=True, encoding="utf-8", errors="surrogateescape", timeout=60, check=False,
            )
        except (OSError, subprocess.TimeoutExpired):
            return None

    listed = git("ls-files", "-z", "--cached", "--others", "--exclude-standard")
    # A repository around *root* can ignore it as a whole: git then lists nothing, but tldr searches it.
    ignored = git("check-ignore", "-q", "--no-index", ".")
    if listed is not None and listed.returncode == 0 and (ignored is None or ignored.returncode != 0):
        paths = [Path(name) for name in dict.fromkeys(listed.stdout.split("\0")) if name]
    else:  # no git, no repository, or an ignored root
        paths = []
        locked: list[OSError] = []
        for folder, subfolders, names in os.walk(root, onerror=locked.append):
            subfolders[:] = filter(_is_searched_folder, subfolders)
            paths += [Path(folder, name).relative_to(root) for name in names]
        yield from (Path(error.filename) for error in locked)
    for path in paths:
        if not all(map(_is_searched_folder, path.parts[:-1])):
            continue
        full = root / path
        try:
            if full.is_symlink():  # tldr does not follow links, and one can lead back to the root
                continue
            is_folder = full.is_dir()
            is_repository = is_folder and (full / ".git").exists()
        except OSError:
            yield full
            continue
        if is_folder:
            # git names a submodule or another repository inside this one, but not its files.
            if is_repository and _is_searched_folder(path.name):
                yield from _files_tldr_searches(full)
        elif path.suffix.lower() in extensions:
            yield full


def with_files_tldr_misreads(
    answer: dict, name: str, root: Path, strict: bool = False, unreadable: list[Path] | None = None,
) -> dict:
    """*answer*, what `tldr references` gave for *root*, completed for the files that it does not read right.

    It leaves out files that are not UTF-8 (issue #152) and TypeScript modules with their own endings (issue #265)
    without a word, and it takes a file with bare CR line ends for one line (issue #163). Those that hold the name are
    searched apart, as copies that it reads, in UTF-8 with LF, and what *answer* says about them is replaced.
    With *strict*, a path that cannot be read or a failed search raises RenameAnalysisError. Paths that cannot
    be read go into *unreadable* instead, when it is given. A UTF-16 file with the name counts as one of them;
    a binary file is left out.
    """
    from ..io_utils import (
        UnsupportedEncodingError,
        _decode_source_bytes,
        _is_utf8,
        declared_encoding,
    )

    def not_read(path: Path, reason: object) -> None:
        if unreadable is not None:
            unreadable.append(path)
        elif strict:
            raise RenameAnalysisError(f"{path} cannot be read: {reason}")

    files: list[tuple[Path, str]] = []
    for path in _files_tldr_searches(root):
        try:
            data = path.read_bytes()
        except FileNotFoundError:  # git still lists a file that was deleted
            continue
        except OSError as exc:
            not_read(path, exc)
            continue
        if data.startswith((b"\xff\xfe", b"\xfe\xff")):
            if re.search(rf"\b{re.escape(name)}\b", data.decode("utf-16", "replace")):
                not_read(path, "it is UTF-16 text")
            continue
        misread = path.suffix.lower() in _READ_AS or not _is_utf8(data) or re.search(rb"\r(?!\n)", data)
        spelled = {name.encode(codec, "replace") for codec in ("latin-1", "utf-8", declared_encoding(data, path) or "utf-8")}
        if not misread or not any(spelling in data for spelling in spelled):
            continue
        try:
            text, encoding = _decode_source_bytes(data, path)
            if encoding == "utf-8-sig":  # tldr counts the BOM in its columns
                text = "\ufeff" + text
        except UnsupportedEncodingError:
            continue
        files.append((path, text))
    if not files:
        return answer
    apart = {path.resolve() for path, _text in files}

    def is_known(found: dict | None) -> bool:
        return bool(found) and not (found.get("file") and Path(found["file"]).resolve() in apart)

    copies = _search_copies(name, files, strict)
    definition = answer.get("definition")
    return {
        "definition": definition if is_known(definition) else copies["definition"],
        "references": [*filter(is_known, answer["references"]), *copies["references"]],
    }


def _search_copies(name: str, files: list[tuple[Path, str]], strict: bool) -> dict:
    """What `tldr references` gives for *name* in the texts of *files*, searched in one temporary folder."""
    import tempfile

    with tempfile.TemporaryDirectory(prefix="fastedit-references-") as folder:
        copies = Path(folder).resolve()
        for number, (path, text) in enumerate(files):
            copy = copies / f"file{number}" / (path.stem + _READ_AS.get(path.suffix.lower(), path.suffix))
            copy.parent.mkdir()
            # A bare CR is no line end for tldr; an LF in its place keeps every position.
            copy.write_bytes(re.sub(r"\r(?!\n)", "\n", text).encode("utf-8"))
        answer = _run_tldr_references(name, copies, strict=strict)

        def in_the_real_file(found: dict) -> dict:
            number = int(Path(found["file"]).resolve().relative_to(copies).parts[0].removeprefix("file"))
            return {**found, "file": str(files[number][0])}

        definition = answer.get("definition")
        return {
            "definition": in_the_real_file(definition) if definition and definition.get("file") else None,
            "references": list(map(in_the_real_file, answer["references"])),
        }


def _tldr_col_to_byte_offset(line_bytes: bytes, col_1_indexed: int) -> int:
    """Convert tldr's 1-indexed column to a 0-indexed byte offset within the
    given line bytes.

    Empirically, tldr emits *byte* columns (1-indexed), not character columns
    — this was confirmed by observing that a multi-byte UTF-8 character
    earlier in a line shifts the reported column by the extra byte count
    (e.g. `x = "ω"; f = oldFunc()` reports column 15 for `o`, matching its
    byte index 14+1, not its char index 13+1). Likewise, a BOM on line 1
    shifts the first real symbol by 3 columns because the BOM is 3 bytes.

    This helper therefore returns ``col - 1`` directly (clamped to line
    length). Keeping the translator named and central means if tldr ever
    changes semantics we only have one place to fix.
    """
    if col_1_indexed <= 1:
        return 0
    return min(col_1_indexed - 1, len(line_bytes))


def _apply_refs_to_content(
    content: str, refs: list[dict], old_name: str, new_name: str, places: list[int] | None = None,
) -> tuple[str, int]:
    """Apply a list of tldr reference hits to file content.

    Each ref is {line: int (1-indexed), column: int (1-indexed),
                 end_column: int, kind: str}. We rewrite right-to-left per
    line so earlier edits don't shift later column positions.

    Returns (new_content, replacement_count). The byte offset in *content* of each replaced name
    goes into *places*.
    """
    if not refs:
        return content, 0

    # Split preserving line endings. split_lines_keepends round-trips and counts
    # lines like tldr references do (LF/CR/CRLF only, issue 36).
    lines = split_lines_keepends(content)
    # Dedupe refs by (line, column) — tldr sometimes emits both a
    # 'definition' and a usage-kind row at the same position.
    seen: set[tuple[int, int]] = set()
    unique: list[dict] = []
    for r in refs:
        key = (r.get("line", 0), r.get("column", 0))
        if key in seen:
            continue
        seen.add(key)
        unique.append(r)

    # Bucket refs per line index (0-indexed).
    per_line: dict[int, list[dict]] = {}
    for r in unique:
        line_no = r.get("line", 0)
        if line_no < 1 or line_no > len(lines):
            continue
        per_line.setdefault(line_no - 1, []).append(r)

    count = 0
    old_bytes = old_name.encode("utf-8")
    new_bytes = new_name.encode("utf-8")

    # Where each line starts in *content*, taken before any line is changed.
    line_starts = list(accumulate((len(line.encode("utf-8")) for line in lines), initial=0))
    for idx, line_refs in per_line.items():
        raw = lines[idx].encode("utf-8")
        # Sort by column descending so replacements don't invalidate earlier
        # column offsets.
        line_refs.sort(key=lambda r: r.get("column", 0), reverse=True)
        for ref in line_refs:
            col = ref.get("column", 0)
            end_col = ref.get("end_column", col + len(old_name))
            byte_start = _tldr_col_to_byte_offset(raw, col)
            byte_end = _tldr_col_to_byte_offset(raw, end_col)
            # Verify the slice we're about to replace actually equals
            # old_name. Guards against column-math surprises on exotic
            # unicode or tldr version skew.
            if raw[byte_start:byte_end] != old_bytes:
                continue
            raw = raw[:byte_start] + new_bytes + raw[byte_end:]
            count += 1
            if places is not None:  # right to left, so this offset is that of the original
                places.append(line_starts[idx] + byte_start - (3 if content.startswith("\ufeff") else 0))
        lines[idx] = raw.decode("utf-8")

    return "".join(lines), count


def _add_uses_in_strings(refs_by_file: dict[Path, list[dict]], name: str, root: Path, known: dict[Path, Path]) -> None:
    """Add to *refs_by_file* the uses of *name* inside of strings (issue #264), also of a file that has no other use.

    *known* maps the resolved path of each file of the rename to the path that the caller gave.
    """
    from ..io_utils import UnsupportedEncodingError
    from .rename_check import uses_in_strings

    if not refs_by_file:
        return
    texts: dict[Path, tuple[Path, str]] = {}
    for resolved in dict.fromkeys([*refs_by_file, *(path.resolve() for path in _files_tldr_searches(root))]):
        if resolved not in known:
            continue
        try:
            original = _read_with_bom(known[resolved])[0]
        except (OSError, UnsupportedEncodingError):
            continue
        if name in original:
            texts[known[resolved]] = resolved, original
    files = [(path, original, refs_by_file.get(resolved, [])) for path, (resolved, original) in texts.items()]
    for path, refs in uses_in_strings(name, files).items():
        refs_by_file.setdefault(texts[path][0], []).extend(refs)


def do_cross_file_rename(
    root_dir,
    old_name: str,
    new_name: str,
    supported_exts: set[str] | None = None,
    ignore_dirs: set[str] | None = None,
    kind_filter: str | None = None,
    strict_references: bool = False,
) -> RenamePlan:
    """Rename old_name -> new_name across all supported code files under root_dir.

    Drives edits from tldr references <old_name> <root> --format json, which
    uses tree-sitter + language-aware name resolution to distinguish real
    references from coincidental substrings in strings, comments, and
    docstrings. The previous text-based word-boundary engine is no longer the
    primary match source -- it used regex plus a tree-sitter skip-zone filter
    and could not tell a variable foo from a class Foo at the same name.

    Does NOT write any files -- returns a plan that callers can apply
    atomically or preview (dry-run).

    Args:
        root_dir: Path (or str) to walk.
        old_name: Symbol name to find.
        new_name: Replacement name.
        supported_exts: File suffixes to consider (.py/.ts/...). Defaults to
            every type that tldr finds uses in.
        ignore_dirs: Directory basenames to skip. Defaults to
            DEFAULT_IGNORE_DIRS.
        kind_filter: When set, restrict the rename to targets whose
            tldr-resolved definition.kind matches. Valid values:
            class, function, method, variable. Semantics: this
            filters on the definition's kind (not per-reference usage kind)
            because tldr groups all refs under one resolved definition. An
            unmatched filter returns an empty plan -- the caller can retry
            without the filter or pick a different kind.

    Returns:
        Dict mapping Path -> (new_content, replacement_count, skipped_count,
        read_stat) for every file where replacement_count > 0. read_stat is
        the os.stat_result captured when this file's bytes were read (B37
        lost-update guard): callers that apply the plan through
        ``_atomic_write(expected_stat=read_stat)`` refuse — instead of
        clobbering — when a non-fastedit writer changed the file between
        planning and writing. Files with zero matches are omitted. The plan
        also has the encoding of each file, and in ``unreadable`` the paths
        that could not be searched. Binary files are silently skipped. An
        empty plan is returned
        when old_name == new_name (no-op guard), when tldr is unavailable,
        or when kind_filter does not match.
    """
    from pathlib import Path

    from ..io_utils import UnsupportedEncodingError
    from .rename_check import RenameCheck

    _refuse_path(old_name)
    plan = RenamePlan()
    if old_name == new_name:
        return plan

    if kind_filter is not None and kind_filter not in _VALID_KIND_FILTERS:
        raise ValueError(
            f"kind_filter must be one of {sorted(_VALID_KIND_FILTERS)} "
            f"or None, got {kind_filter!r}"
        )

    root = Path(root_dir)
    exts = supported_exts if supported_exts is not None else _searched_extensions()
    ignore = ignore_dirs if ignore_dirs is not None else DEFAULT_IGNORE_DIRS

    # Walk once, keeping both a resolved->original map (so we can return the
    # caller-facing Path as the dict key, not the realpath -- tmp_path on
    # macOS contains a /private prefix after resolve()) and an allowed set.
    # The intersection with tldr's output enforces fastedit's pruning rules
    # (pyvenv.cfg marker, symlink non-following, supported_exts filter) which
    # are stricter than tldr's built-in ignore list.
    resolved_to_original: dict[Path, Path] = {}
    try:
        for p in _iter_code_files(root, exts, ignore):
            try:
                resolved_to_original[p.resolve()] = p
            except OSError:
                resolved_to_original[p] = p
    except OSError:
        pass

    data = _run_tldr_references(old_name, root, strict=strict_references)
    data = with_files_tldr_misreads(data, old_name, root, strict=strict_references, unreadable=plan.unreadable)

    # kind_filter applies to the definition's kind. When the filter does not
    # match the resolved definition, we return {} rather than silently
    # dropping refs -- avoids accidentally renaming a same-name variable
    # when the caller asked for a class-only rename.
    if kind_filter is not None:
        definition = data.get("definition") or {}
        if definition.get("kind") != kind_filter:
            return plan

    # Group refs by resolved path. Filter on confidence rather than kind so
    # non-AST-native langs (java/kotlin/ruby/swift/php/c#/cpp/c/scala/
    # elixir/lua) still get real coverage -- they receive kind="other" with
    # confidence=1.0 for real code hits and 0.5 for string substrings.
    refs_by_file: dict[Path, list[dict]] = {}
    for ref in data["references"]:
        if not _ref_passes_filter(ref):
            continue
        file_str = ref.get("file")
        if not file_str:
            continue
        try:
            resolved = Path(file_str).resolve()
        except (OSError, ValueError):
            continue
        if resolved not in resolved_to_original:
            continue
        refs_by_file.setdefault(resolved, []).append(ref)
    _add_uses_in_strings(refs_by_file, old_name, root, resolved_to_original)

    word_pattern = re.compile(r"\b" + re.escape(old_name) + r"\b")
    check = RenameCheck(old_name, new_name)  # refuses before any file is written
    for resolved, refs in refs_by_file.items():
        original_path = resolved_to_original[resolved]
        try:
            # B37: the stat of the read lets callers that apply the plan through
            # _atomic_write(expected_stat=...) refuse a non-fastedit change that
            # lands in the plan-to-write window. A file that vanishes here is
            # skipped like any other unreadable file.
            original, encoding, read_stat = _read_with_bom(original_path)
        except (OSError, UnsupportedEncodingError):
            continue
        places: list[int] = []
        new_content, count = _apply_refs_to_content(
            original, refs, old_name, new_name, places,
        )
        if count == 0:
            continue
        _check_that_it_fits(new_name, encoding, original_path)
        check.file(original_path, original, new_content, places)
        # 'skipped' is the number of raw word-boundary occurrences that the
        # rename did not change -- i.e. text of strings, comments, or
        # docstrings. Computed client-side because tldr's output does not carry
        # a per-file skip count.
        raw_hits = len(word_pattern.findall(original))
        skipped = max(0, raw_hits - count)
        plan[original_path] = (new_content.removeprefix("\ufeff"), count, skipped, read_stat)
        plan.encodings[original_path] = encoding
    plan.notes = check.notes()
    return plan


def _read_with_bom(path: Path) -> tuple[str, str, os.stat_result]:
    """Text, encoding and stat of *path*. A UTF-8 BOM stays in the text, because tldr counts it in its columns."""
    from ..io_utils import read_source

    text, encoding, stat = read_source(path, return_stat=True)
    return ("\ufeff" + text if encoding == "utf-8-sig" else text), encoding, stat


def _check_that_it_fits(new_name: str, encoding: str, path: Path) -> None:
    """Refuse a name that the file cannot hold, while no file of the rename is written yet.

    Latin-1 is only the guess for a file that is not UTF-8, so only ASCII is sure to be right in it. A codec that the
    coding line of the file names has another name.
    """
    if new_name.isascii():
        return
    if encoding == "latin-1":
        raise RenameAnalysisError(
            f"'{new_name}' has characters that are not ASCII, and the encoding of {path} is not known. "
            "Convert the file to UTF-8 first. No file was changed."
        )
    try:
        new_name.encode(encoding)
    except UnicodeEncodeError as error:
        raise RenameAnalysisError(
            f"'{new_name}' has characters that {encoding}, the encoding of {path}, does not have. No file was changed."
        ) from error


def do_rename_ast(
    file_path,
    old_name: str,
    new_name: str,
    strict: bool = False,
    notes: list[str] | None = None,
) -> tuple[str, int, int]:
    """Rename all AST-verified references to old_name in a single file.

    Drives matching through tldr references <name> <file> --scope file,
    which uses tree-sitter + language-aware name resolution to distinguish
    real code references from coincidental substrings in strings, comments,
    and docstrings. This replaces the previous regex + tree-sitter skip-zone
    engine (do_rename) for the single-file code path.

    Behaviour when tldr is unavailable or emits no references: returns the
    original content unchanged with count=0 and skipped=0. Callers treat
    count==0 as "no matches" and surface it to the user. With *strict*, a
    failed search raises RenameAnalysisError instead.

    Args:
        file_path: Path (or str) to a single file.
        old_name: Symbol name to find.
        new_name: Replacement name.

    Returns:
        (new_content, replacement_count, skipped_count).

        skipped_count is the number of raw word-boundary occurrences that
        tldr did *not* verify as a real reference (i.e., substrings inside
        strings, comments, or docstrings). Computed client-side because
        tldr references does not carry a per-file skip count.

    A new name that a file does not take (issue #250) or that is taken there (issue #251) raises
    RenameAnalysisError. What the answer must say about the renamed places goes into *notes*.
    """
    from pathlib import Path

    from ..io_utils import UnsupportedEncodingError
    from .rename_check import RenameCheck, uses_in_strings

    _refuse_path(old_name)
    path = Path(file_path)
    try:
        original, encoding, _stat = _read_with_bom(path)
    except (OSError, UnsupportedEncodingError):
        return "", 0, 0
    if old_name == new_name:
        return original, 0, 0

    if encoding.startswith("utf-8") and path.suffix.lower() not in _READ_AS:
        data = _run_tldr_references(old_name, path, scope="file", strict=strict)
    else:
        data = _search_copies(old_name, [(path, original)], strict)
    if not encoding.startswith("utf-8"):
        _check_that_it_fits(new_name, encoding, path)

    # With --scope file, every reference in the payload belongs to `path`.
    # Filter on confidence (see _ref_passes_filter) so non-AST-native langs
    # (kind="other" at confidence 1.0) participate normally; string/comment
    # substring hits (confidence 0.5) are already excluded by the tldr CLI
    # flag plus this belt-and-suspenders client check.
    refs: list[dict] = []
    for ref in data.get("references") or []:
        if not _ref_passes_filter(ref):
            continue
        refs.append(ref)
    # tldr leaves out the uses inside of strings (issue #264).
    refs += uses_in_strings(old_name, [(path, original, refs)]).get(path, [])

    places: list[int] = []
    new_content, count = _apply_refs_to_content(
        original, refs, old_name, new_name, places,
    )
    if count:
        check = RenameCheck(old_name, new_name)
        check.file(path, original, new_content, places)
        if notes is not None:
            notes.extend(check.notes())

    # skipped = raw word-boundary hits not verified as references. Mirrors
    # the semantics exposed by do_cross_file_rename so callers get a
    # consistent "N matches in strings/comments were skipped" signal.
    word_pattern = re.compile(r"\b" + re.escape(old_name) + r"\b")
    raw_hits = len(word_pattern.findall(original))
    skipped = max(0, raw_hits - count)

    return new_content, count, skipped
