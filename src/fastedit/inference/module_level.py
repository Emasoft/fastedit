"""The top level of a module, for move-to-file: what runs when it is loaded, and its ``__all__``.

A language is checked for the load order when its family is in ``_STATEMENTS``.
"""

from __future__ import annotations

import ast
import re
import warnings
from dataclasses import dataclass, field
from pathlib import Path

from ..data_gen.ast_analyzer import detect_language, parse_code
from ..split_join import split_lines, split_lines_keepends


@dataclass
class _Statement:  # a statement at the top level of a module
    line: int  # its first line, 1-indexed; 0 for what is set before the module runs
    above: int  # the 0-based line where it starts together with the comments above it
    loads: set[str] = field(default_factory=set)  # the names that it reads when the module is loaded
    calls: set[str] = field(default_factory=set)  # those of them that it calls for sure
    later: set[str] = field(default_factory=set)  # the names that its functions read when they are called
    local: set[str] = field(default_factory=set)  # the names that its functions and classes bind for themselves
    binds: set[str] = field(default_factory=set)
    imported: set[str] = field(default_factory=set)  # those of ``binds`` that an import sets; "*" for a star


def _python_tree(text: str) -> ast.Module:
    with warnings.catch_warnings():  # Invalid escapes in the code are not our news.
        warnings.simplefilter("ignore")
        return ast.parse(text.removeprefix("\ufeff"))


def _python_statements(text: str, path: Path) -> list[_Statement]:
    if text[:1] in (" ", "\t"):  # a method is still indented, and is not what this is about
        return []
    tree = _python_tree(text)
    lines = split_lines(text)
    postponed = any(
        isinstance(node, ast.ImportFrom) and node.module == "__future__" and any(a.name == "annotations" for a in node.names)
        for node in tree.body
    )
    statements, end = [], 0
    for top in tree.body:
        first = min([top.lineno, *(d.lineno for d in getattr(top, "decorator_list", []))])
        found = _Statement(first, first - 1)
        # Not further up than the statement before: a line of its string can start with "#".
        while found.above > end > 0 and lines[found.above - 1].lstrip().startswith("#"):
            found.above -= 1
        end = top.end_lineno
        # A lambda that is the value of a name waits to be called, like a function.
        named = {id(n.value) for n in ast.walk(top) if isinstance(n, (ast.Assign, ast.AnnAssign))}
        # The node, the set that its reads belong to, and whether its names are those of the module.
        around: list[tuple[ast.AST, set[str], bool]] = [(top, found.loads, True)]
        while around:
            node, reads, outer = around.pop()
            if isinstance(node, ast.Name):
                if not isinstance(node.ctx, ast.Store):
                    reads.add(node.id)
                else:
                    (found.binds if outer else found.local).add(node.id)
            elif isinstance(node, ast.arg):
                found.local.add(node.arg)
            elif isinstance(node, (ast.Import, ast.ImportFrom)) and outer:
                names = {a.asname or a.name.split(".")[0] for a in node.names}
                found.binds |= names
                found.imported |= names
            if reads is found.loads:
                called = [node.func] if isinstance(node, ast.Call) else getattr(node, "decorator_list", [])
                found.calls.update(n.id for n in called if isinstance(n, ast.Name))
            definition = isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef))
            if definition:
                (found.binds if outer else found.local).add(node.name)
            own_scope = definition or isinstance(node, (ast.ListComp, ast.SetComp, ast.DictComp, ast.GeneratorExp, ast.Lambda))
            waits = isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) or (isinstance(node, ast.Lambda) and id(node) in named)
            for name, value in ast.iter_fields(node):
                if postponed and name in ("annotation", "returns"):
                    continue
                for child in value if isinstance(value, list) else [value]:
                    if isinstance(child, ast.AST):
                        around.append((child, found.later if waits and name == "body" else reads, outer and not own_scope))
        statements.append(found)
    return statements


# Nodes of JavaScript and TypeScript that declare a function; one that is the value of a name waits like them.
_JS_DECLARED = frozenset({"function_declaration", "generator_function_declaration", "method_definition"})
_JS_VALUES = frozenset({"arrow_function", "function_expression", "function", "generator_function"})
_JS_NAMED_BY = frozenset({"variable_declarator", "export_statement"})
# The nodes whose ``name`` is bound in the scope around them.
_JS_BINDERS = frozenset({
    "function_declaration", "generator_function_declaration", "class_declaration", "abstract_class_declaration",
    "enum_declaration", "variable_declarator",
})
# The field with which a node binds a name without a declarator.
_JS_LOCAL_FIELDS = {"arrow_function": "parameter", "catch_clause": "parameter", "for_in_statement": "left"}
# What reads no value when the module is loaded.
_JS_NOT_READ = frozenset({"export_clause", "type_annotation", "type_alias_declaration", "interface_declaration", "type_arguments"})
_JS_NAMES = frozenset({"identifier", "shorthand_property_identifier"})
_JS_BOUND = frozenset({"identifier", "type_identifier", "shorthand_property_identifier_pattern"})
# The field that holds the default value, per node that can have one.
_JS_DEFAULTS = {
    "assignment_pattern": "right", "object_assignment_pattern": "right",
    "required_parameter": "value",
}


def _js_statements(text: str, path: Path) -> list[_Statement]:
    root = parse_code(text, detect_language(path)).root_node
    if root.has_error:
        raise SyntaxError(f"{path} does not parse")

    def bound(node) -> set[str]:
        if node.type in _JS_BOUND:
            return {node.text.decode()}
        # The default of a parameter or of a pattern is read, not bound.
        default = node.child_by_field_name(_JS_DEFAULTS.get(node.type, ""))
        return {name for child in node.named_children if child != default for name in bound(child)}

    statements, above, end = [], None, -1
    for top in root.named_children:
        row = top.start_point[0]
        if top.type == "comment":
            if above is None and row > end:  # not one that trails a statement
                above = row
            continue
        found = _Statement(row + 1, row if above is None else above)
        above, end = None, top.end_point[0]
        # Imports and function declarations are set before the first statement runs.
        declaration = top.child_by_field_name("declaration") or top
        if top.type == "import_statement" or declaration.type in _JS_DECLARED:
            found.line = 0
        # The node, the set that its reads belong to, and whether its names are those of the module.
        around = [(top, found.loads, True)]
        while around:
            node, reads, outer = around.pop()
            if node.type in _JS_NOT_READ:
                continue
            name = node.child_by_field_name("name")
            if node.type == "import_statement":
                found.imported |= bound(node)
                found.binds |= found.imported
                continue
            called = node.child_by_field_name({"call_expression": "function", "new_expression": "constructor"}.get(node.type, ""))
            if called is not None and called.type == "identifier" and reads is found.loads:
                found.calls.add(called.text.decode())
            if node.type in _JS_NAMES:
                reads.add(node.text.decode())
                continue
            local = node if node.type == "formal_parameters" else None
            if node.type in _JS_LOCAL_FIELDS:
                local = node.child_by_field_name(_JS_LOCAL_FIELDS[node.type])
            if local:
                found.local |= bound(local)
            if node.type in _JS_BINDERS and name:
                (found.binds if outer else found.local).update(bound(name))
                if node.type == "variable_declarator":
                    around += [(child, reads, outer) for child in node.named_children if child != name]
                    continue
            if node.type in _JS_DECLARED or (node.type in _JS_VALUES and node.parent.type in _JS_NAMED_BY):
                reads = found.later
            outer = outer and node.type not in _JS_DECLARED | _JS_VALUES
            around += [(child, reads, outer) for child in node.named_children if child != name]
        statements.append(found)
    return statements


_STATEMENTS = {"python": _python_statements, "ts": _js_statements}


def place_above_first_use(
    family: str, symbol: str, path: Path, text: str, moved: str,
) -> tuple[int, int, int, str, str] | None:
    """Where the definition of *symbol* must stand when *path* uses the name as it is loaded (issue #262).

    *path* imported the name, and loses that import. The result is the 0-based line of *text* to insert at, the
    line below which the definition has to stand for the names that it needs when it is made (or 0), the line of
    the first use, the reason why no place will do, or "", and what to warn of, or "". None when any place will
    do: nothing uses the name at load time, or the definition is one that is set before the module runs.
    """
    parse = _STATEMENTS.get(family)
    if parse is None:
        return None
    try:
        definition, statements = parse(moved, path), parse(text, path)
    except (SyntaxError, ValueError, RecursionError):
        return None
    if not definition or all(s.line == 0 for s in definition):
        return None
    if not any({symbol, "*"} & s.imported for s in statements):
        return None

    needed = {symbol}  # and every name through which a function of the module reads it
    while True:
        more = {name for s in statements if (s.later - s.local) & needed for name in s.binds} - needed
        if not more:
            break
        needed |= more
    use = None
    for statement in statements:
        if statement.loads & needed:
            use = statement
            break
        if symbol in statement.binds - statement.imported:  # the module has its own value of that name
            return None
    if use is None:
        return None

    made_with = {name for s in definition for name in s.loads}
    # What its functions read has to be set too, for the use can call them.
    wanted = made_with.union(*(s.later - s.local for s in definition)) - {symbol}
    floor, problem, doubt = 0, "", ""
    for name in sorted(wanted):
        places = [s.line for s in statements if name in s.binds]
        if places and min(places) >= use.line:
            late = f"'{name}', which is set only in line {min(places)}"
            if name in made_with or symbol in use.calls:
                problem = (
                    f"'{symbol}' is used in line {use.line} of {path}, so it has to stand above that line, but it needs "
                    f"{late}. Move that line up first. No file was changed."
                )
                break
            doubt = (  # the line names it in a table, or a function or class that may or may not call it
                f"'{symbol}' stands above line {use.line} of {path} now and reads {late}: if line {use.line} calls it, "
                "move that line up."
            )
        if places and name in made_with:
            floor = max(floor, min(places))
    return use.above, floor, use.line, problem, doubt


def _all_statements(tree: ast.Module) -> list[ast.stmt]:
    """The statements that run at load time and name ``__all__``."""
    found = []
    for top in tree.body:
        around: list[ast.AST] = [top]
        while around:
            node = around.pop()
            if isinstance(node, ast.Name) and node.id == "__all__":
                found.append(top)
                break
            if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                around.extend(ast.iter_child_nodes(node))
    return found


def _plain_all(statements: list[ast.stmt]) -> ast.List | ast.Tuple | None:
    """The value of ``__all__`` when one statement sets it to a list or tuple of strings, else None."""
    if len(statements) != 1 or not isinstance(statements[0], (ast.Assign, ast.AnnAssign)):
        return None
    statement = statements[0]
    targets = statement.targets if isinstance(statement, ast.Assign) else [statement.target]
    value = statement.value
    if [getattr(t, "id", None) for t in targets] != ["__all__"] or not isinstance(value, (ast.List, ast.Tuple)):
        return None
    return value if all(isinstance(e, ast.Constant) and isinstance(e.value, str) for e in value.elts) else None


def _offset(lines: list[str], line: int, column: int) -> int:
    """The byte offset of a position that ``ast`` gives."""
    return len("".join(lines[: line - 1]).encode()) + column


def _without_element(text: str, value: ast.List | ast.Tuple, at: int) -> str:
    """*text* without element *at* of the list or tuple *value*, with its layout."""
    body = text.removeprefix("\ufeff")
    lines = split_lines_keepends(body)
    data = body.encode()
    spans = [
        (_offset(lines, e.lineno, e.col_offset), _offset(lines, e.end_lineno, e.end_col_offset)) for e in value.elts
    ]
    start, end = spans[at]
    element = value.elts[at]
    line_start, line_end = _offset(lines, element.lineno, 0), _offset(lines, element.end_lineno + 1, 0)
    if not data[line_start:start].strip() and re.fullmatch(rb"[ \t]*,?[ \t]*(#[^\r\n]*)?[\r\n]*", data[end:line_end]):
        cut = (line_start, line_end)
    elif at + 1 < len(spans) and re.fullmatch(rb"\s*,\s*", data[end : spans[at + 1][0]]):
        cut = (start, spans[at + 1][0])
    elif at and re.fullmatch(rb"\s*,\s*", data[spans[at - 1][1] : start]):
        cut = (spans[at - 1][1], end)
    else:
        cut = (start, end + len(re.match(rb"[ \t]*,?[ \t]*", data[end:])[0]))
    return text[: len(text) - len(body)] + (data[: cut[0]] + data[cut[1] :]).decode()


def _remove_from_all(text: str, name: str, value: ast.List | ast.Tuple) -> str | None:
    """*text* with *name* taken out of its plain ``__all__``, or None when the result is not the expected list."""
    expected = [e.value for e in value.elts if e.value != name]
    was_tuple = isinstance(value, ast.Tuple)
    try:
        while True:
            at = next((i for i, e in enumerate(value.elts) if e.value == name), None)
            if at is None:
                return text
            body = text.removeprefix("\ufeff")
            lines = split_lines_keepends(body)
            data = body.encode()
            start, end = _offset(lines, value.lineno, value.col_offset), _offset(lines, value.end_lineno, value.end_col_offset)
            in_brackets = data.startswith(b"(", start) and data.endswith(b")", start, end)
            if was_tuple and len(value.elts) == 1 and not in_brackets:
                # `"f",` or `("f"),` without its one name is no expression: the empty tuple. Inside the brackets of the
                # tuple itself the name is cut out as anywhere.
                text = text[: len(text) - len(body)] + (data[:start] + b"()" + data[end:]).decode()
            else:
                text = _without_element(text, value, at)
            left = _all_statements(_python_tree(text))[0].value
            if was_tuple and isinstance(left, ast.Constant):  # one name in brackets is no tuple without a comma
                body = text.removeprefix("\ufeff")
                lines = split_lines_keepends(body)
                data = body.encode()
                end = _offset(lines, left.end_lineno, left.end_col_offset)
                text = text[: len(text) - len(body)] + (data[:end] + b"," + data[end:]).decode()
                left = _all_statements(_python_tree(text))[0].value
            value = _plain_all(_all_statements(_python_tree(text)))
            if value is None or (was_tuple and not isinstance(value, ast.Tuple)):
                return None
            if [e.value for e in value.elts if e.value != name] != expected:
                return None
    except (SyntaxError, ValueError, IndexError, AttributeError, RecursionError):
        return None


def update_all(
    family: str, symbol: str, from_path: Path, to_path: Path, source: str, moved: str, target: str,
) -> tuple[str, list[str]]:
    """*source* without the moved name in its ``__all__``, and what has to be said of either file (issue #263).

    *source* is the file without the definition, *moved* the code that moves, *target* the destination as it was.
    """
    if family != "python" or moved[:1] in (" ", "\t"):  # a method is not listed under its own name
        return source, []
    found: list[str] = []
    try:
        statements = _all_statements(_python_tree(source))
        still_set = any(symbol in s.binds for s in _python_statements(source.removeprefix("\ufeff"), from_path))
    except (SyntaxError, ValueError, RecursionError):
        statements, still_set = [], True  # the warning for missing names says that it cannot be parsed
    if statements and not still_set:
        value = _plain_all(statements)
        changed = None if value is None else _remove_from_all(source, symbol, value)
        if changed is None:
            found.append(
                f"the __all__ of {from_path} (line {statements[0].lineno}) was not changed, because it is not one "
                f"plain list of names: take `{symbol}` out of it if it is there."
            )
        else:
            source = changed
    try:
        statements = _all_statements(_python_tree(target))
    except (SyntaxError, ValueError, RecursionError):
        statements = []
    value = _plain_all(statements)
    if value is not None and symbol not in [e.value for e in value.elts]:
        found.append(
            f"`{symbol}` is not in the __all__ of {to_path} (line {statements[0].lineno}): add it if "
            "`from ... import *` should give it."
        )
    return source, found
