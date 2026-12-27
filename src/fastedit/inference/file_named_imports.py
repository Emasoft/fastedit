"""Imports that name a file instead of a symbol: Ruby, Lua, Go, C and C++ (issue #159).

Such an import brings every symbol of the file. So when one symbol moves away, the import can only be
replaced if nothing else is left in the file, and only a path that leads to the file counts.
"""

from __future__ import annotations

import os
import re
from pathlib import Path

from ..split_join import split_lines

_QUOTED_PATH_RE = re.compile(r"""["'<]([^"'<>]+)["'>]""")

# A string is matched too, so that a comment sign in it is not taken for one.
_STRING = r""""(?:\\.|[^"\\\n])*"|'(?:\\.|[^'\\\n])*'"""
_C_COMMENT_RE = re.compile(_STRING + r"|//[^\n]*|/\*.*?\*/", re.DOTALL)
_COMMENT_RES: dict[str, re.Pattern] = {
    "ruby": re.compile(_STRING + r"|^=begin\b.*?^=end\b[^\n]*|#[^\n]*", re.DOTALL | re.MULTILINE),
    "lua": re.compile(_STRING + r"|--\[(=*)\[.*?\]\1\]|--[^\n]*", re.DOTALL),
    "go": _C_COMMENT_RE, "c": _C_COMMENT_RE, "cpp": _C_COMMENT_RE,
}

_PRAGMA_ONCE_RE = re.compile(r"#\s*pragma\s+once")

# Families whose import path has no file extension.
_WITHOUT_EXTENSION = frozenset({"ruby", "lua", "go"})


def _without_comments(family: str, lines: list[str]) -> list[str]:
    """*lines* stripped, with nothing where a comment stood. Their number stays the same."""
    text = "\n".join(line.rstrip("\r\n") for line in lines)
    text = _COMMENT_RES[family].sub(lambda m: m[0] if m[0][0] in "\"'" else " " + "\n" * m[0].count("\n"), text)
    return [line.strip() for line in text.split("\n")]


def nothing_is_left(family: str, lines: list[str], is_import, file: str) -> bool:
    """Whether *lines*, the source without the moved symbol, give nothing that an importing file could use.

    Only blank lines, comments and an include guard count as nothing: a macro, a struct or a variable is
    something, although a symbol map may not list it. An import is something too, because an importing file
    gets what it loads. Only in Go it brings nothing to others, and neither does the package line.
    """
    code = _without_comments(family, lines)
    inside = _inside_guard(code, file) if family in ("c", "cpp") else None
    return all(
        not text or (family == "go" and (is_import(family, text) or re.fullmatch(r"package\s+\w+", text)))
        for text in (code if inside is None else inside)
    )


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


def _conditions(code: list[str]) -> list[tuple[int, ...]]:
    """For each line of C or C++, the lines that open the preprocessor branches it stands in, the outermost first."""
    stack: list[int] = []
    result = []
    for number, line in enumerate(code):
        directive = re.match(r"#\s*(if|elif|else|endif)", line)
        if directive and directive[1] != "if" and stack:
            stack.pop()
        if directive and directive[1] != "endif":
            stack.append(number)
        result.append(tuple(stack))
    return result


# What may follow the name of the file in the macro of an include guard. Any other word can make it a setting: T_H_LEVEL.
_GUARD_WORDS = frozenset({"included", "include", "inc", "guard", "defined"})
# Before the name these make it a switch that a build sets, such as HAVE_CONFIG_H beside config.h.
_SWITCH_WORDS = frozenset({"have", "has", "no", "use", "with", "without", "enable", "disable", "need", "want", "max", "min"})


def _names_the_file(macro: str, file: str) -> bool:
    """Whether *macro* is a usual guard of *file*: ``T_H``, ``MY_T_H_`` or ``T_H_INCLUDED`` for t.h."""
    words = [word for word in macro.lower().split("_") if word]
    while words and words[-1] in _GUARD_WORDS:
        words.pop()
    name = re.sub(r"[\W_]", "", file.lower())
    return any("".join(words[i:]) == name and _SWITCH_WORDS.isdisjoint(words[:i]) for i in range(len(words)))


def _is_guarded(code: list[str], file: str) -> bool:
    """Whether the first line of *code*, C or C++ without blank lines, opens a guard that the last line closes.

    *file* is the name of the file that has the code.
    """
    # The whole line has to match: with `&& defined(FEATURE)` behind it, it is more than a guard.
    guard = re.fullmatch(r"#\s*(?:ifndef\s+|if\s*!\s*defined\s*(?:\(\s*|\s))(\w+)\s*\)?", code[0]) if len(code) > 2 else None
    # With a value it can be a default for a macro that a program sets, such as `#define DEBUG 1`. Code put into that
    # would be gone then. So a value is taken only when the macro has the name of the file (issue #174).
    return bool(
        guard and re.fullmatch(rf"#\s*define\s+{guard[1]}" + (r"(?:\s+1)?" if _names_the_file(guard[1], file) else ""), code[1])
        and all(under[:1] == (0,) for under in _conditions(code)[:-1])
    )


def _inside_guard(code: list[str], file: str) -> list[str] | None:
    """The lines of a C or C++ file without `#pragma once` or the guard around all of it, or None without one."""
    code = [line for line in code if line]
    rest = [line for line in code if not _PRAGMA_ONCE_RE.fullmatch(line)]
    if _is_guarded(rest, file):
        return rest[2:-1]
    return rest if len(rest) < len(code) else None


def end_of_guard(lines: list[str], file: str) -> int | None:
    """The 0-based line of the `#endif` that closes the include guard around all of a C or C++ file, if it has one.

    None too when a comment that started above ends in that line: a text put there would be part of the comment.
    """
    code = {number: line for number, line in enumerate(_without_comments("c", lines)) if line and not _PRAGMA_ONCE_RE.fullmatch(line)}
    if not _is_guarded(list(code.values()), file):
        return None
    end = max(code)
    in_comment = not _without_comments("c", [*lines[:end], "*/"])[-1]  # only an open comment takes the sign away
    return None if in_comment else end


def block_around_the_file(lines: list[str], file: str) -> str | None:
    """The first line of a block around all of a C or C++ file that looks like an include guard but is not taken for one."""
    code = [line for line in _without_comments("c", lines) if line and not _PRAGMA_ONCE_RE.fullmatch(line)]
    macro = re.fullmatch(r"#\s*define\s+(\w+)\s+\S.*", code[1]) if len(code) > 2 else None
    without_value = [code[0], f"#define {macro[1]}", *code[2:]] if macro else []
    return code[0] if macro and not _is_guarded(code, file) and _is_guarded(without_value, file) else None


def find_import_of_target(
    family: str, lines: list[str], source_line: int, caller: Path, target: Path, target_text: str, root: Path, is_import,
) -> tuple[bool, str]:
    """Whether *lines*, the text of *caller*, import *target* so that *source_line* (0-based) needs no import of it.

    An import counts when it surely runs before anything that *source_line* made possible: it stands above, under
    no other condition, or below with only blank lines between. A file imported in between could use the moved symbol.

    When none counts, a second import does no harm, except that Ruby's `load` runs the file again. Only a C file
    without a guard cannot be included twice; the second value then says why neither is right.
    """
    code = _without_comments(family, lines)
    is_c = family in ("c", "cpp")
    stands_in = _conditions(code) if is_c else []
    others = []
    for number, line in enumerate(code):
        if not is_import(family, line) or not leads_to(family, line, caller, target, root):
            continue
        if number > source_line:
            enough = _is_alone(line) and not any(code[source_line + 1:number])
        elif is_c:
            enough = stands_in[source_line][:len(stands_in[number])] == stands_in[number]
        else:  # The blocks of Ruby and Lua are not known here, so nothing that can end one may stand between.
            enough = _is_alone(line) and all(
                not text or (is_import(family, text) and _is_alone(text)) for text in code[number + 1:source_line]
            )
        if enough or family == "go":
            return True, ""
        others.append(number + 1)
    if is_c and others and _inside_guard(_without_comments(family, split_lines(target_text)), target.name) is None:
        return False, f"line {others[0]} includes the target already, maybe too late or not always, and it has no include guard"
    return False, ""


def _is_alone(line: str) -> bool:
    """Whether nothing stands behind the path of an import, such as a condition in Ruby."""
    path = _QUOTED_PATH_RE.search(line)
    return bool(path and re.fullmatch(r"[\s);]*", line[path.end():]))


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
