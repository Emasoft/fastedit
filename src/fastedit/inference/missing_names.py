"""Names that a move leaves a file without (issue 161).

The moved code can use names of its old file, and that file can still use the moved
name. Nothing is imported for the caller: the names are only reported. A language is
checked when its family is in ``_CHECKS``.
"""

from __future__ import annotations

import ast
import builtins
import symtable
import warnings
from dataclasses import dataclass
from pathlib import Path

from ..split_join import split_lines

_OWN_SCOPE = (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef, ast.Lambda)


@dataclass
class _Names:
    bound: set[str]  # at module level
    used: set[str]  # taken from the module level
    stars: set[str]  # the modules of `from m import *`


def _python_names(code: str) -> _Names:
    code = code.removeprefix("\ufeff")
    first = next((line for line in split_lines(code) if line.strip() and not line.lstrip().startswith("#")), "")
    if first.startswith((" ", "\t")):  # a moved method is still indented
        code = "if 1:\n" + code
    with warnings.catch_warnings():  # The code of the caller can have invalid escapes, which is not our news.
        warnings.simplefilter("ignore")
        top = symtable.symtable(code, "<names>", "exec")
        tree = ast.parse(code)
    bound = {s.get_name() for s in top.get_symbols() if s.is_assigned() or s.is_imported() or s.is_namespace()}
    # `:=` in a comprehension at module level sets a name of the module, which symtable shows like a `global` name.
    around: list[ast.AST] = [tree]
    while around:
        node = around.pop()
        if isinstance(node, ast.NamedExpr):
            bound.add(node.target.id)
        around.extend(c for c in ast.iter_child_nodes(node) if not isinstance(c, _OWN_SCOPE))
    used: set[str] = set()
    tables = [top]
    while tables:
        table = tables.pop()
        tables.extend(table.get_children())
        # A `global` name is the module's own, also when the function only writes it.
        used.update(
            s.get_name() for s in table.get_symbols()
            if (s.is_referenced() and s.is_global()) or (table is not top and s.is_declared_global())
        )
    stars = {
        "." * node.level + (node.module or "")
        for node in ast.walk(tree)
        if isinstance(node, ast.ImportFrom) and node.names[0].name == "*"
    }
    return _Names(bound, used, stars)


_CHECKS = {"python": _python_names}


def _listed(names: set[str]) -> str:
    return ", ".join(sorted(names))


def _stars(modules: set[str]) -> str:
    return ", ".join(f"`from {module} import *`" for module in sorted(modules))


def missing_name_warnings(
    family: str, from_path: Path, to_path: Path, *, before: str, moved: str, source: str, target: str,
) -> list[str]:
    """What each file lacks after the move: one warning per file, none when nothing is missing.

    *before* is the source file as it was, *moved* the code that moves, *source* and *target*
    the two files as they will be. Only names that *before* had at module level are reported,
    so a name that was never defined is not. When one of the texts does not parse, nothing is
    checked, and one warning says so.
    """
    check = _CHECKS.get(family)
    if check is None:
        return []
    names = []
    for text, where in ((before, from_path), (moved, "the moved code"), (source, from_path), (target, to_path)):
        try:
            names.append(check(text))
        except (SyntaxError, ValueError, RecursionError):
            return [f"it was not checked which names the two files lack after the move: this version of Python cannot parse {where}."]
    old, code, left, right = names
    found = []
    for path, names, has, what in (
        (to_path, code.used, right, f"which the moved code uses and {from_path} has"),
        (from_path, left.used, left, f"which it still uses and which moved to {to_path}"),
    ):
        missing = (names - has.bound) & old.bound
        if not missing:
            continue
        unsure = f" (unless its {_stars(has.stars)} provides them, which is not known)" if has.stars else ""
        found.append(f"{path} lacks {_listed(missing)}, {what}{unsure}. Add the imports or move the names too.")
    # What the moved code takes from a star import of the source cannot be told by name.
    unknown = {
        name for name in code.used - old.bound - right.bound - set(dir(builtins))
        if not (name.startswith("__") and name.endswith("__"))
    }
    lost = old.stars - right.stars
    if unknown and lost:
        found.append(
            f"it is not known whether {to_path} lacks {_listed(unknown)}: the moved code may take "
            f"them from {_stars(lost)} in {from_path}."
        )
    return found
