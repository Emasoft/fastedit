"""Imports that name a file instead of a symbol: Ruby, Lua, Go, C and C++ (issue #159).

Such an import brings every symbol of the file. So when one symbol moves away, the import can only be
replaced if nothing else is left in the file, and only a path that leads to the file counts.
"""

from __future__ import annotations

import os
import re
from pathlib import Path

_QUOTED_PATH_RE = re.compile(r"""["'<]([^"'<>]+)["'>]""")

_COMMENT_STARTS: dict[str, tuple[str, ...]] = {
    "ruby": ("#",), "lua": ("--",), "go": ("//", "/*", "*"), "c": ("//", "/*", "*"), "cpp": ("//", "/*", "*"),
}

# A comment that ends on its line, so that code beside it is seen.
_C_COMMENT_RE = re.compile(r"/\*.*?\*/|^\s*\*/")
_LUA_COMMENT_RE = re.compile(r"--\[\[.*?\]\]")

# Families whose import path has no file extension.
_WITHOUT_EXTENSION = frozenset({"ruby", "lua", "go"})


def nothing_is_left(family: str, lines: list[str], is_import) -> bool:
    """Whether *lines*, the source without the moved symbol, give nothing that an importing file could use.

    Only blank lines and comments count as nothing: a macro, a struct or a variable is something,
    although a symbol map may not list it. An import is something too, because an importing file gets
    what it loads. Only in Go it brings nothing to others, and neither does the package line.
    """
    for line in lines:
        text = (_LUA_COMMENT_RE if family == "lua" else _C_COMMENT_RE).sub("", line).strip()
        comment = text.startswith(_COMMENT_STARTS[family]) and "*/" not in text
        go_header = family == "go" and (is_import(family, text) or re.fullmatch(r"package\s+\w+", text))
        if text and not comment and not go_header:
            return False
    return True


def _parts(family: str, line: str) -> list[str] | None:
    """The path in an import *line* as parts, without the file extension where the family leaves it out."""
    match = _QUOTED_PATH_RE.search(line)
    if match is None:
        return None
    path = match[1]
    if family == "ruby":
        path = path.removesuffix(".rb")
    if family == "lua" and "/" not in path:
        path = path.removesuffix(".lua").replace(".", "/")
    return [part for part in path.split("/") if part]


def _absolute(line: str) -> Path | None:
    """The path of an import *line* that starts at the root of the disk."""
    match = _QUOTED_PATH_RE.search(line)
    return Path(os.path.normpath(match[1])) if match and match[1].startswith("/") else None


def _is_relative(family: str, line: str, parts: list[str]) -> bool:
    return parts[0] in (".", "..") or (family == "ruby" and "require_relative" in line)


def _without_extension(family: str, path: Path) -> Path:
    return path.with_suffix("") if family in _WITHOUT_EXTENSION else path


def leads_to(family: str, line: str, caller: Path, file: Path, root: Path) -> bool:
    """Whether the import *line* in *caller* names *file*.

    A relative path is followed. Any other path is looked up in folders that are not known here, so
    its end must fit the end of the path of *file*. In Go the path names the folder of *file*.
    """
    parts = _parts(family, line)
    if not parts:
        return False
    wanted = _without_extension(family, file.resolve())
    absolute = _absolute(line)
    if absolute is not None:
        return _without_extension(family, absolute.resolve()) == wanted
    beside = Path(os.path.normpath(caller.resolve().parent.joinpath(*parts)))
    if _is_relative(family, line, parts):
        return beside == wanted or (family == "go" and beside == wanted.parent)
    if family == "go":
        try:
            folder = wanted.parent.relative_to(root.resolve()).parts
        except ValueError:
            return False
        return bool(folder) and tuple(parts[-len(folder):]) == folder
    if family in ("c", "cpp"):
        if beside == wanted:
            return True
        if beside.exists():  # another file with the same name, which the compiler takes first
            return False
    return wanted.parts[-len(parts):] == tuple(parts)


def path_for(family: str, line: str, caller: Path, source: Path, target: Path) -> str | None:
    """The path of *target* in the form that *line* has for *source*, or None when that form cannot reach it."""
    parts = _parts(family, line) or ["."]
    match = _QUOTED_PATH_RE.search(line)
    written = match[1] if match else ""
    extension = ".rb" if family == "ruby" and written.endswith(".rb") else ""  # `load` needs it
    wanted, new = (_without_extension(family, path.resolve()) for path in (source, target))
    if _absolute(line) is not None:
        return new.as_posix() + extension
    beside = Path(os.path.normpath(caller.resolve().parent.joinpath(*parts)))
    if _is_relative(family, line, parts) or (family in ("c", "cpp") and beside == wanted):
        return Path(os.path.relpath(new, caller.resolve().parent)).as_posix() + extension
    folder = Path(*wanted.parts[:-len(parts)])
    if not new.is_relative_to(folder):
        return None
    relative = new.relative_to(folder).as_posix()
    return relative.replace("/", ".") if family == "lua" and "/" not in written else relative + extension


def conditions(family: str, lines: list[str]) -> list[tuple[int, ...]]:
    """For each line, the lines that open the conditions it stands under, the outermost first.

    In C and C++ these are the branches of the preprocessor. In the other families an indented import, or
    one with code behind its path (``require 't' if X``), counts as standing under a condition of its own.
    """
    stack: list[int] = []
    result = []
    for number, line in enumerate(lines):
        if family not in ("c", "cpp"):
            path = _QUOTED_PATH_RE.search(line)
            alone = path and not line[:1].isspace() and re.fullmatch(r"[\s);]*((#|--).*)?", line[path.end():].rstrip())
            result.append(() if alone else (number,))
            continue
        directive = re.match(r"\s*#\s*(if|elif|else|endif)", line)
        if directive and directive[1] != "if" and stack:
            stack.pop()
        if directive and directive[1] != "endif":
            stack.append(number)
        result.append(tuple(stack))
    return result


def needs_review(family: str, line: str) -> str:
    """Why an import cannot be added for a file that uses the moved symbol, or "" when it can."""
    if family == "go":
        return "the calls name the package"
    if family == "lua" and re.match(r"\s*local\s+\w+\s*=", line):
        return "the calls name the module"
    return ""


def names_go_folder(line: str, caller: Path, file: Path) -> bool:
    """Whether a Go import that leads to *file* names its folder, as Go does, and not the file itself."""
    parts = _parts("go", line) or ["."]
    return Path(os.path.normpath(caller.resolve().parent.joinpath(*parts))) != file.resolve().with_suffix("")
