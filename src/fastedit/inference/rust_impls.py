"""Whether two Rust ``impl`` blocks are for different types, so that both may have a method of one name (issue #216).

The same type can be written in several ways: an alias, a path, a lifetime or a default parameter that is left out. So
only what differs for certain counts as different.
"""

from __future__ import annotations

from collections.abc import Iterator

import tree_sitter

from ..data_gen.ast_analyzer import parse_code

# Types that every Rust file has without an import. Not `Result`, which many crates give a meaning of their own. A star
# import could do that to these too; that is not looked for.
_PRELUDE = frozenset({"Box", "Option", "String", "Vec"})
_DECLARATIONS = frozenset({"struct_item", "enum_item", "union_item", "trait_item"})


def _nodes(node: tree_sitter.Node) -> Iterator[tree_sitter.Node]:
    waiting = [node]
    while waiting:
        node = waiting.pop()
        yield node
        waiting.extend(node.named_children)


def _named(node: tree_sitter.Node, field: str) -> str:
    part = node.child_by_field_name(field)
    return part.text.decode("utf-8", errors="replace") if part is not None else ""


def _types_of_the_file(root: tree_sitter.Node) -> tuple[frozenset[str], frozenset[str]]:
    """The names that stand for a type or a trait of their own, and the aliases. An imported name can be either."""
    own, aliases, imported = set(_PRELUDE), set(), set()
    for node in _nodes(root):
        if node.type == "primitive_type":  # certain too, but `type u8 = u16;` is allowed
            own.add(node.text.decode("utf-8", errors="replace"))
        elif node.type in _DECLARATIONS:
            own.add(_named(node, "name"))
        elif node.type == "type_item":
            aliases.add(_named(node, "name"))
        elif node.type == "use_declaration":
            imported.update(name.text.decode("utf-8", errors="replace") for name in _nodes(node) if name.type == "identifier")
    return frozenset(own - aliases - imported), frozenset(aliases)


def _impl_of_each_line(root: tree_sitter.Node) -> dict[int, tree_sitter.Node]:
    """The innermost ``impl`` block around each 1-based line."""
    blocks = sorted((n for n in _nodes(root) if n.type == "impl_item"), key=lambda n: n.start_byte)
    return {line: block for block in blocks for line in range(block.start_point[0] + 1, block.end_point[0] + 2)}


def _shape(node: tree_sitter.Node, own: frozenset[str]) -> tuple[str, bool, list[tree_sitter.Node]] | None:
    """The outermost part of a type, whether it is certainly no other type under another name, and the types inside."""
    parts = [part for part in node.named_children if "comment" not in part.type]
    if node.type in ("primitive_type", "type_identifier"):
        name = node.text.decode("utf-8", errors="replace")
        return name, name in own, []
    if node.type == "generic_type":
        head, inside = node.child_by_field_name("type"), node.child_by_field_name("type_arguments")
        if head is None or inside is None or head.type != "type_identifier":
            return None
        name = head.text.decode("utf-8", errors="replace")
        return name, name in own, [part for part in inside.named_children if part.type != "lifetime" and "comment" not in part.type]
    if node.type == "tuple_type" and len(parts) > 1:  # `(u8)` is u8
        return f"({len(parts)})", True, parts
    if node.type == "unit_type":
        return "()", True, []
    if node.type == "reference_type":
        changes = any(part.type == "mutable_specifier" for part in parts)
        return "&mut" if changes else "&", True, parts[-1:]
    if node.type == "array_type" and (element := node.child_by_field_name("element")) is not None:
        return "[]", True, [element]  # not its length, which can be an expression
    return None


def _differ(one: tree_sitter.Node | None, two: tree_sitter.Node | None, own: frozenset[str]) -> bool:
    """Whether two types are different for certain."""
    shapes = [_shape(node, own) if node is not None else None for node in (one, two)]
    if None in shapes:
        return False
    (name, certain, parts), (other_name, other_certain, other_parts) = shapes
    if not certain or not other_certain:  # also with one name: `type Any<T> = u8` is the same type for each T
        return False
    if name != other_name:
        return True
    return len(parts) == len(other_parts) and any(_differ(a, b, own) for a, b in zip(parts, other_parts, strict=True))


def lines_in_other_impls(source: str, line: int, others: list[int]) -> set[int]:
    """Those of the 1-based lines *others* whose ``impl`` block may have a method with the name of one on *line*."""
    root = parse_code(source, "rust").root_node
    blocks, (own, aliases) = _impl_of_each_line(root), _types_of_the_file(root)
    return {other for other in others if _may_share_names(blocks.get(line), blocks.get(other), own, aliases)}


def _may_share_names(
    one: tree_sitter.Node | None, two: tree_sitter.Node | None, own: frozenset[str], aliases: frozenset[str],
) -> bool:
    if one is None or two is None or one == two:
        return False
    traits = [block.child_by_field_name("trait") for block in (one, two)]
    if (traits[0] is None) != (traits[1] is None):
        return True  # a method of the type itself, and one of a trait
    if any(part.type == "ERROR" or part.has_error for block in (one, two) for part in block.children if part.type != "declaration_list"):
        return False  # `impl<u8> C<u8>`: what the parser cannot read is not certain
    parameters = {
        name.text.decode("utf-8", errors="replace")
        for block in (one, two) if (listed := block.child_by_field_name("type_parameters")) is not None
        for name in _nodes(listed) if name.type in ("type_identifier", "identifier")
    }
    own -= parameters
    types = [block.child_by_field_name("type") for block in (one, two)]
    # The trait and the type of the block often come from another file. One name in both blocks is taken for one trait or
    # type there; an alias that ignores its parameter, `type Any<T> = u8`, is seen only when it stands in this file.
    return any(
        _differ(*pair, own | {_named(pair[0], "type")} & {_named(pair[1], "type")} - aliases)
        for pair in (traits, types) if None not in pair
    )
