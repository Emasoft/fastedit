"""A symbol whose first or last line also holds other code (issue #247).

The edits of a symbol work with whole lines, so they would take that code along, or put new code where it does not belong.
"""

from __future__ import annotations

import re
from collections import Counter
from dataclasses import dataclass

from ..data_gen.ast_analyzer import canonical_language_name, detect_language, parse_code
from ..split_join import (
    detect_line_ending,
    normalize_bare_cr_for_ast,
    normalize_line_endings,
    split_lines_keepends,
)
from .ast_utils import ASTNode, _resolve_symbol, get_ast_map_from_source

# One name of a statement that can have several: `a = 1, b = 2`.
_DECLARATOR_TYPES = frozenset({"variable_declarator", "init_declarator", "const_element"})
# What stands in front of a definition and goes with it.
_GOES_WITH = frozenset({
    "annotation", "attribute", "attribute_item", "attribute_list", "decorator", "marker_annotation", "modifiers",
    "requires_clause", "template_parameter_list", "visibility_modifier",
})
_BLANKS = b" \t\r\n"
# Keywords that only lead into a body: in front of a definition they are other code, not a part of it as `export` is.
_LEADS_INTO_A_BODY = frozenset({"begin", "do", "else", "then"})
# Behind these a line below is not beside the symbol: the file is no code any more, or a tag closes what is around.
_ENDS_THE_CODE = frozenset({"end_tag", "php_end_tag"})
# What wraps a definition and belongs to it, as the Julia `@inline function f()`.
_WRAPPERS = frozenset({"macrocall_expression", "macro_argument_list"})
# A condition behind a definition, as the Ruby `end unless method_defined?(:f)`.
_CONDITIONS = frozenset({"if_modifier", "unless_modifier"})
_SEPARATORS = _BLANKS + b";,"


@dataclass(frozen=True)
class _Text:
    """The text of a symbol that does not have its lines for itself, by bytes of the file."""

    start: int
    end: int
    before: str  # what stands in front of it on its first line
    behind: str  # what stands behind it on its last line
    line: int  # the line with the other code, from 1
    declarator: str = ""  # the node type, when the symbol is one of several names of its statement
    in_front: bool = False  # *before* is other code
    behind_code: bool = False  # *behind* is other code
    names: frozenset[bytes] = frozenset()  # all names of that statement, when its lines are its own


def _parse(code: str, language: str | None):
    """The bytes of *code* and the root of its tree, or None when no grammar reads it."""
    if language is None:
        return None
    source = normalize_bare_cr_for_ast(code)
    try:
        return source.encode(), parse_code(source, language).root_node
    except (ValueError, RuntimeError, ImportError):
        return None


def _line_of(source: bytes, at: int) -> tuple[int, int, int]:
    """The row of the byte *at*, and where its line starts and ends."""
    end = source.find(b"\n", at)
    return source.count(b"\n", 0, at), source.rfind(b"\n", 0, at) + 1, len(source) if end < 0 else end


def _statement(root, start: int, end: int, removing: bool = False):
    """The node of a symbol found at these bytes, and the start and end of the statement that is its own.

    With *removing*, what modifies this definition alone, as the Ruby `private def f`, is part of it.
    """
    node = root.descendant_for_byte_range(start, end)
    while node.parent is not None:
        parent = node.parent
        # `struct C { ... } first, second;` declares the variables with the type: they are no other code.
        if parent.child_by_field_name("type") == node or removing and _modifies(parent, node):
            start, end = parent.start_byte, parent.end_byte
        elif parent.type in _WRAPPERS and parent.end_byte == node.end_byte:
            start = parent.start_byte
        elif (parent.start_byte, parent.end_byte) != (node.start_byte, node.end_byte):
            break
        node = parent
    return node, start, end


def _modifies(parent, node) -> bool:
    """Whether *parent* of *node* only says something about the definition in it: it goes when the definition goes.

    A replacement keeps it, so there it counts as other code (issue #247).
    """
    if parent.type == "argument_list":  # the only argument of a call, with or without parentheses
        return parent.named_child_count == 1
    if parent.type in _CONDITIONS:
        return parent.start_byte == node.start_byte
    return parent.end_byte == node.end_byte and (
        parent.type == "linkage_specification" or parent.type == "call" and node.type == "argument_list"
    )


def _declared(declarators: list) -> frozenset[bytes]:
    """The names that *declarators* declare."""
    return frozenset(found[1] for node in declarators if (found := re.match(rb"[*&\s$]*(\w+)", node.text)))


def _names_in_place(lines: list[str], snippet: str, symbol: ASTNode, language: str) -> frozenset[bytes]:
    """The names of the statement that *snippet* is, with the lines of *symbol* replaced by it."""
    head = "".join(lines[:symbol.line_start - 1])
    new = snippet.strip("\r\n").rstrip() + "\n"
    parsed = _parse(head + new + "".join(lines[symbol.line_end:]), language)
    if parsed is None:
        return frozenset()
    _, root = parsed
    low, high = len(head.encode()), len((head + new).encode())
    first = low + len(new) - len(new.lstrip())
    node = root.descendant_for_byte_range(first, first + 1)
    while node is not None and node.start_byte >= low and node.end_byte <= high:
        if several := _several_names(node):
            return _declared(several)
        node = node.parent
    return frozenset()


def _several_names(node) -> list:
    """The declarators of *node*, when it declares more than one name."""
    for holder in (node, *node.named_children):
        found = holder.children_by_field_name("declarator") or [
            child for child in holder.named_children if child.type in _DECLARATOR_TYPES
        ]
        if len(found) <= 1:  # Go `var a, b` and Swift `let a = 1, b = 2` have the names alone (issue #247)
            found = [child for child in holder.children_by_field_name("name") if child.is_named]
        if len(found) > 1:
            return found
    return []


def _ends_unread(node) -> bool:
    """Whether the grammar had to add the end of *node*.

    Behind an unknown macro it ends a declaration in front of the definition: in ``INLINE`` and ``T operator [] (int n)``
    on the next line, ``T`` is the type of the operator and no other code.
    """
    while node.children:
        node = node.children[-1]
    return node.is_missing


def _has_other_code(source: bytes, root, low: int, high: int, symbol: tuple[int, int], *, in_front: bool) -> bool:
    """Whether ``source[low:high]``, beside the symbol at *symbol*, holds more than what goes with it.

    A comment and a separator go with it; in front of it also decorators and keywords such as ``export``.
    """
    left = bytearray(source[low:high])
    todo = [root]
    while todo:
        node = todo.pop()
        if node.end_byte <= low or node.start_byte >= high:
            continue
        goes_with = "comment" in node.type or in_front and node.end_byte <= symbol[0] and _ends_unread(node) or in_front and (
            node.type in _GOES_WITH
            or not node.is_named and node.type.isalpha() and node.type not in _LEADS_INTO_A_BODY
            and node.parent.start_byte <= symbol[0] and node.parent.end_byte >= symbol[1]
        )
        if goes_with:
            first, last = max(node.start_byte, low), min(node.end_byte, high)
            left[first - low:last - low] = b" " * (last - first)
        else:
            todo.extend(node.children)
    return bool(bytes(left).strip(_SEPARATORS))


def _stands_alone(code: str, symbol: ASTNode) -> bool:
    """Whether nothing but blanks and separators stands beside *symbol*. Saves the parse of a large file for most edits."""
    if symbol.span is None or symbol.kind == "constant":  # a constant can be one name of several
        return False
    source, (start, end) = normalize_bare_cr_for_ast(code).encode(), symbol.span
    while end > start and source[end - 1] in _BLANKS:
        end -= 1
    beside = source[_line_of(source, start)[1]:start] + source[end:_line_of(source, end)[2]]
    return not beside.strip(_SEPARATORS)


def _text_of(parsed, symbol: ASTNode, removing: bool = False) -> _Text | None:
    """The text of *symbol* when its first or last line holds other code; None when the lines are its own."""
    if parsed is None or symbol.span is None:
        return None
    source, root = parsed
    node, start, end = _statement(root, *symbol.span, removing)
    while end > start and source[end - 1] in _BLANKS:
        end -= 1
    several = _several_names(node) if symbol.kind == "constant" else []
    statement_end = end
    names = frozenset()
    if several:
        if not (
            _has_other_code(source, root, _line_of(source, start)[1], start, (start, end), in_front=True)
            or _has_other_code(source, root, end, _line_of(source, end)[2], (start, end), in_front=False)
        ):
            names = _declared(several)
        start, end = several[0].start_byte, several[0].end_byte
    first_row, low, _ = _line_of(source, start)
    last_row = _line_of(source, end)[0]
    high = _line_of(source, statement_end)[2]
    # A symbol whose range was made larger or smaller than its node does not end where the node does.
    in_front = (bool(several) or first_row == symbol.line_start - 1) and _has_other_code(
        source, root, low, start, (start, end), in_front=True,
    )
    behind = (bool(several) or last_row == symbol.line_end - 1) and _has_other_code(
        source, root, end, high, (start, end), in_front=False,
    )
    if not (several or in_front or behind):
        return None
    return _Text(
        start, end,
        source[low:start].decode(errors="replace"),
        source[end:high].decode(errors="replace").rstrip("\r"),
        first_row + 1 if in_front or several else last_row + 1,
        several[0].type if several else "",
        in_front, behind, names,
    )


def refuse_shared_lines(code: str, symbol: ASTNode, file_path: str, language: str | None, doing: str) -> None:
    """Raise when *doing* something with the whole lines of *symbol* would take other code with it."""
    language = canonical_language_name(language) if language else detect_language(file_path)
    text = _text_of(_parse(code, language), symbol, removing=True)
    if text is not None:
        raise ValueError(
            f"'{symbol.name}' shares line {text.line} with other code, which {doing} would take too. No file was "
            f"changed. Change that line with `fastedit edit <file> --lines {text.line}:{text.line} --snippet '...'`."
        )


def refuse_insert_below(code: str, anchor: ASTNode, file_path: str, language: str | None) -> None:
    """Raise when the line below *anchor* is not beside it: code behind it closes or opens a block."""
    language = canonical_language_name(language) if language else detect_language(file_path)
    parsed = _parse(code, language)
    if parsed is None or anchor.insert_line != anchor.line_end:
        return
    source, root = parsed
    span = anchor.span
    if span is None:  # a symbol from `tldr`: the node that starts its first line and ends in its lines (issue #247)
        lines = source.split(b"\n")
        first = sum(len(line) + 1 for line in lines[:anchor.line_start - 1])
        first += len(lines[anchor.line_start - 1]) - len(lines[anchor.line_start - 1].lstrip())
        node = root.descendant_for_byte_range(first, first + 1)
        while node.parent is not None and node.parent.start_byte == first and node.parent.end_point[0] < anchor.line_end:
            node = node.parent
        span = (node.start_byte, node.end_byte)
    _, start, end = _statement(root, *span, removing=True)
    while end > start and source[end - 1] in _BLANKS:
        end -= 1
    row, _, high = _line_of(source, end)
    if row != anchor.line_end - 1:
        return
    complete = source[end:high].rstrip().endswith((b";", b"}"))
    todo = [root]
    while todo:
        node = todo.pop()
        if node.end_byte <= end or node.start_byte >= high:
            continue
        # A comment matters only when it goes on below: the new line would be inside of it.
        comment = "comment" in node.type
        if node.children and not comment:
            todo.extend(node.children)
            continue
        if node.start_byte < end or not source[node.start_byte:node.end_byte].strip(_SEPARATORS):
            continue
        branch = node  # the part of the tree beside the anchor that holds this token
        while branch.parent is not None and not (branch.parent.start_byte <= start and branch.parent.end_byte >= end):
            branch = branch.parent
        # A closer is the last token of what it closes: the Ruby `end if x` closes nothing with its `if`.
        closer = branch is node and not node.is_named and not comment and node.end_byte == node.parent.end_byte
        # An operator at the end of the line, or a class head before its `{`: the code goes on below.
        following = node.next_sibling if branch is node and not node.is_named else None
        goes_on = following is not None and following.start_point[0] > row
        # What the grammar could not read does not tell where it ends, only the last character of the line does.
        unread = (branch.has_error or branch.parent is not None and branch.parent.type == "ERROR") and not complete
        # The PHP `?>` stands inside of a node of text; an end tag is the node around its `</`.
        closes = closer or bool({node.type, branch.type} & _ENDS_THE_CODE)
        last_row = branch.end_point[0] - (branch.end_point[1] == 0)
        if closes or goes_on or unread or last_row > row:
            why = "cannot be read" if unread else "closes or opens a block or a comment, or goes on below"
            raise ValueError(
                f"the code behind '{anchor.name}' on line {row + 1} {why}, so a line below it "
                f"would not stand beside '{anchor.name}'. No file was changed. Split that line first with "
                f"`fastedit edit <file> --lines {row + 1}:{row + 1} --snippet '...'`."
            )


def _candidates(snippet: str, text: _Text):
    """The snippet as sent, and without what it restates of the other code on the lines of the symbol."""
    full = snippet.strip("\r\n").rstrip()
    heads = [full]
    before, stripped = text.before.strip(), full.lstrip()
    for word in re.finditer(r"\S+", before):
        restated = before[word.start():]
        if stripped.startswith(restated) and not (restated[-1].isalnum() and stripped[len(restated):][:1].isalnum()):
            indent = full[:len(full) - len(stripped)]
            heads.append(indent + stripped[len(restated):].lstrip(" \t"))
            break
    behind = text.behind.strip()
    for head in heads:
        for body in dict.fromkeys((head, head.removesuffix(behind).rstrip() if behind else head)):
            forms = [body]
            if behind[:1] in (",", ";") and body.endswith((",", ";")):
                # Without its own separator first, or `});` would become `});;`.
                forms.insert(0 if body.endswith(behind[:1]) else 1, body[:-1].rstrip())
            yield from forms


def _stands_there(parsed, nodes: list[ASTNode], text: _Text, start: int, end: int, name: str) -> str | None:
    """The name of the one whole definition that ``[start, end)`` of the edited file is, or None.

    *name* is the name that the symbol had; one name of several cannot change it.
    """
    source, root = parsed
    if text.declarator:
        node = root.descendant_for_byte_range(start, end)
        whole = (node.start_byte, node.end_byte, node.type) == (start, end, text.declarator)
        return name if whole and re.match(rb"[*&\s]*" + re.escape(name.encode()) + rb"(?!\w)", source[start:end]) else None
    for symbol in nodes:
        if symbol.span is None or symbol.kind == "imports":
            continue
        _, first, last = _statement(root, *symbol.span)
        while last > first and source[last - 1] in _BLANKS:
            last -= 1
        if start <= first < end and not (
            _has_other_code(source, root, start, first, (first, last), in_front=True)
            or _has_other_code(source, root, min(last, end), max(last, end), (first, last), in_front=False)
        ):
            return symbol.name
    return None


def _others(nodes: list[ASTNode], start: int, end: int, target: ASTNode | None = None) -> Counter:
    """The symbols that are neither *target* nor inside of ``[start, end)``."""
    return Counter(
        (node.name, node.kind, node.parent) for node in nodes
        if node is not target and node.kind != "imports"
        and not (node.span and start <= node.span[0] and node.span[1] <= end)
    )


def replace_shared_symbol(
    code: str, snippet: str, replace: str, file_path: str, language: str | None, indent: int | None = None,
    *, whole_lines: bool = False, nodes: list[ASTNode] | None = None, preserve_siblings: bool = False,
) -> tuple[str, str] | None:
    """``--replace`` of a symbol that does not have its lines for itself: only its own text changes.

    Returns the edited file and a note for the answer, or None when the symbol has its lines for itself, or when the
    edit with whole lines keeps the other code. With *whole_lines*, a class may not lose other lines than it gains, as
    when its lines are its own (issue #111). With *preserve_siblings* it keeps the members that the snippet leaves out.

    Raises:
        ValueError: The snippet is not the whole symbol, or the result would not keep the rest as it is.
    """
    from .chunked_merge import (
        _merge_preserve_siblings,
        _new_parse_error,
        _refuse_lost_methods,
        _strip_leading_doc_duplicate,
        _try_json_key_replace,
        refuse_extension,
        refuse_namesake,
    )
    from .indent import _align_snippet_to_symbol_indent
    from .text_match import snippet_has_keep_marker

    language = canonical_language_name(language) if language else detect_language(file_path)
    if language is None:
        return None
    nodes = (get_ast_map_from_source(code, file_path, language) if nodes is None else nodes) or []
    target = _resolve_symbol(replace, nodes)
    if target is None or _stands_alone(code, target):
        return None
    parsed_code = _parse(code, language)
    text = _text_of(parsed_code, target)
    if text is None:
        return None
    if language == "json" and target.kind == "key" and _try_json_key_replace(code, snippet, replace, target) is not None:
        return None  # it changes the value alone
    refusal = (
        f"'{target.name}' shares line {text.line} with other code, so only its own text can be replaced, and this "
        f"snippet cannot take its place. No file was changed. Send the whole definition of '{target.name}' and "
        f"nothing else, without a comment above or behind it, a keep-marker or --indent, or rewrite the line with "
        f"`fastedit edit <file> --lines {text.line}:{text.line} --snippet '...'`."
    )
    lines = split_lines_keepends(code)
    function = "".join(lines[target.line_start - 1:target.line_end])

    def whole_lines_keep_the_rest() -> bool:
        """Whether the edit with whole lines drops no other code that the snippet does not restate."""
        if text.declarator:  # a snippet for the whole statement, with every name of it
            return bool(text.names) and text.names <= _names_in_place(lines, snippet, target, language)
        if _text_of(parsed_code, target, removing=True) is not None:
            return False
        # Only what modifies this definition stands there, and a part of the definition leaves it alone.
        return (
            snippet_has_keep_marker(snippet, function, language) or text.before.strip() in snippet
            or not any(node.name == target.name for node in get_ast_map_from_source(snippet, file_path, language) or [])
        )

    # With preserve_siblings a keep-marker says nothing more, so the merge of the class drops it.
    if indent is not None or not preserve_siblings and snippet_has_keep_marker(snippet, function, language):
        if whole_lines_keep_the_rest():
            return None
        raise ValueError(refusal)
    refuse_namesake(target, nodes, snippet, file_path, language)
    refuse_extension(target, function, snippet, language)
    stripped = _strip_leading_doc_duplicate(snippet, lines, target.line_start - 1, language)[0]
    source = code.encode()
    taken = {(node.name, node.parent) for node in nodes if node is not target}
    # The file with blanks for the other code in front and none behind: the symbol with its lines for itself.
    before, behind = len(text.before.encode()), len(text.behind.encode())
    alone = (
        source[:text.start - before] + b" " * before + source[text.start:text.end] + source[text.end + behind:]
    ).decode()
    if preserve_siblings:
        # The members keep their indentation when the class has that of its line, not one as wide as the code in front.
        margin = text.before[:len(text.before) - len(text.before.lstrip(" \t"))].encode()
        on_its_own = (source[:text.start - before] + margin + source[text.start:text.end] + source[text.end + behind:]).decode()
        whole = split_lines_keepends(_merge_preserve_siblings(on_its_own, stripped, file_path, replace, language).merged_code)
        behind_it = len(split_lines_keepends(on_its_own)) - target.line_end
        stripped = "".join(whole[target.line_start - 1:len(whole) - behind_it])
    for candidate in _candidates(stripped, text):
        if not candidate.strip():
            continue
        placed = _align_snippet_to_symbol_indent(candidate + "\n", lines[target.line_start - 1], function)
        placed = normalize_line_endings(placed.rstrip("\r\n").lstrip(" \t"), detect_line_ending(code)).encode()
        merged = (source[:text.start] + placed + source[text.end:]).decode()
        end = text.start + len(placed)
        parsed = _parse(merged, language)
        new_nodes = get_ast_map_from_source(merged, file_path, language) or []
        if _new_parse_error(code, merged, language) is not None:
            continue
        # A comment at the end of the snippet must not take in the code behind.
        if text.behind_code and not _has_other_code(*parsed, end, end + behind, (text.start, end), in_front=False):
            continue
        # A comment above the definition would leave the code in front alone on its line, as a bare Ruby `private`.
        if text.in_front and b"\n" in placed and not _has_other_code(
            *parsed, text.start, text.start + placed.index(b"\n"), (text.start, end), in_front=False,
        ):
            continue
        name = _stands_there(parsed, new_nodes, text, text.start, end, target.name)
        if (
            name is None
            or name != target.name and (name, target.parent) in taken  # it would be there twice (issue #137)
            or _others(nodes, text.start, text.end, target) - _others(new_nodes, text.start, end)
        ):
            continue
        return merged, _refuse_lost_methods(
            target, nodes, candidate, file_path, language, text=alone,
            original=alone if whole_lines and target.kind == "class" else None,
        )
    if whole_lines_keep_the_rest():
        return None
    raise ValueError(refusal)
