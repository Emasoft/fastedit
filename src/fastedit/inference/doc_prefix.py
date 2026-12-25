"""Plan AST-backed replacement of an existing documentation prefix."""

from __future__ import annotations

import re
from dataclasses import dataclass

import tree_sitter

from ..data_gen.ast_analyzer import parse_code
from ..split_join import (
    detect_line_ending,
    normalize_bare_cr_for_ast,
    normalize_line_endings,
    split_lines_keepends,
)
from .indent import _align_snippet_to_symbol_indent


@dataclass(frozen=True)
class _DocSpec:
    node_type: str
    prefix: re.Pattern[str]
    transparent_prefixes: tuple[re.Pattern[str], ...] = ()


_DOC_SPECS = {
    "javascript": _DocSpec("comment", re.compile(r"^/\*\*")),
    "typescript": _DocSpec("comment", re.compile(r"^/\*\*")),
    "tsx": _DocSpec("comment", re.compile(r"^/\*\*")),
    "elixir": _DocSpec(
        "unary_operator",
        re.compile(r"^@doc\b"),
        tuple(re.compile(pattern) for pattern in (r"^@spec\b", r"^@impl\b", r"^@deprecated\b")),
    ),
}

_LINE_BREAK = re.compile(rb"[ \t]*(?:\r\n|\r|\n)[ \t]*")


@dataclass(frozen=True)
class DocReplacement:
    """A doc-aware snippet and the source prefix it replaces atomically."""

    snippet: str
    old_prefix: str
    new_prefix: str

    def apply(self, merged: str) -> str:
        """Swap the checked original prefix without touching the merged body."""
        if not merged.startswith(self.old_prefix):
            raise ValueError(
                "merged text no longer starts with the planned source prefix; "
                "use --lines FROM:TO instead"
            )
        return self.new_prefix + merged[len(self.old_prefix) :]


def _line_offsets(lines: list[str]) -> list[int]:
    offsets = [0]
    for line in lines:
        offsets.append(offsets[-1] + len(line))
    return offsets


def _byte_column_to_char(line: str, column: int) -> int:
    return len(line.encode("utf-8")[:column].decode("utf-8"))


def _node_text(node: tree_sitter.Node, source_bytes: bytes) -> str:
    return source_bytes[node.start_byte : node.end_byte].decode("utf-8")


def _matches(node: tree_sitter.Node, source_bytes: bytes, spec: _DocSpec) -> bool:
    return node.type == spec.node_type and spec.prefix.match(_node_text(node, source_bytes)) is not None


def _matches_transparent(
    node: tree_sitter.Node, source_bytes: bytes, spec: _DocSpec,
) -> bool:
    if node.type != "unary_operator":
        return False
    text = _node_text(node, source_bytes)
    return any(pattern.match(text) is not None for pattern in spec.transparent_prefixes)


def is_doc_or_attached(node: tree_sitter.Node, source_bytes: bytes, language: str) -> bool:
    """Whether *node* is a documentation prefix, or stands between one and its definition: ``@doc``, ``@spec``."""
    spec = _DOC_SPECS.get(language)
    return spec is not None and (_matches(node, source_bytes, spec) or _matches_transparent(node, source_bytes, spec))


def _standalone_node(
    node: tree_sitter.Node,
    lines: list[str],
    offsets: list[int],
) -> tuple[int, int, str] | None:
    """Return full-line character bounds and indentation for a standalone node."""
    start_row, start_byte_col = node.start_point
    end_row, end_byte_col = node.end_point
    if start_row >= len(lines) or end_row >= len(lines) or end_row < start_row:
        return None
    start_line = lines[start_row]
    end_line = lines[end_row]
    start_col = _byte_column_to_char(start_line, start_byte_col)
    end_col = _byte_column_to_char(end_line, end_byte_col)
    if start_line[:start_col].strip(" \t") or end_line[end_col:].rstrip("\r\n").strip(" \t"):
        return None
    indent = start_line[:start_col]
    if any(char not in " \t" for char in indent):
        return None
    return offsets[start_row], offsets[end_row + 1], indent


def _walk_named(node: tree_sitter.Node):
    if node.is_named:
        yield node
    for child in node.children:
        yield from _walk_named(child)


def _definition_container(
    root: tree_sitter.Node, row: int, column: int,
) -> tree_sitter.Node | None:
    candidates = [
        node for node in _walk_named(root)
        if node.start_point == (row, column)
    ]
    if not candidates:
        return None
    node = max(candidates, key=lambda candidate: _depth(candidate))
    while (
        node.parent is not None
        and node.parent.type != "program"
        and node.parent.start_point == node.start_point
    ):
        node = node.parent
    return node


def _depth(node: tree_sitter.Node) -> int:
    depth = 0
    while node.parent is not None:
        depth += 1
        node = node.parent
    return depth


def _refuse_ambiguous() -> ValueError:
    return ValueError(
        "documentation prefix ownership is ambiguous; use --lines FROM:TO"
    )


def has_doc_prefix(snippet: str, language: str | None) -> bool:
    spec = _DOC_SPECS.get(language or "")
    return spec is not None and spec.prefix.match(snippet.lstrip(" \t\r\n")) is not None


def plan_doc_replacement(
    original_code: str,
    snippet: str,
    line_start: int,
    language: str | None,
) -> DocReplacement | None:
    """Plan replacement of a directly attached old doc prefix, if present."""
    spec = _DOC_SPECS.get(language or "")
    if spec is None or not has_doc_prefix(snippet, language):
        return None
    original_lines = split_lines_keepends(original_code)
    if not 1 <= line_start <= len(original_lines):
        return None

    normalized_snippet = normalize_bare_cr_for_ast(snippet)
    normalized_original = normalize_bare_cr_for_ast(original_code)
    try:
        snippet_root = parse_code(normalized_snippet, language).root_node
        original_root = parse_code(normalized_original, language).root_node
    except (ImportError, RuntimeError, ValueError) as exc:
        raise _refuse_ambiguous() from exc

    snippet_bytes = normalized_snippet.encode("utf-8")
    snippet_named = snippet_root.named_children
    if len(snippet_named) < 2 or not _matches(snippet_named[0], snippet_bytes, spec):
        raise _refuse_ambiguous()
    snippet_lines = split_lines_keepends(snippet)
    snippet_offsets = _line_offsets(snippet_lines)
    previous_head = snippet_named[0]
    snippet_doc_bounds = _standalone_node(previous_head, snippet_lines, snippet_offsets)
    if snippet_doc_bounds is None:
        raise _refuse_ambiguous()
    snippet_doc_start, snippet_doc_end, snippet_indent = snippet_doc_bounds
    for head in snippet_named[1:]:
        gap = snippet_bytes[previous_head.end_byte : head.start_byte]
        if _LINE_BREAK.fullmatch(gap) is None or head.start_point[1] != len(snippet_indent):
            raise _refuse_ambiguous()
        if not _matches_transparent(head, snippet_bytes, spec):
            break
        if _standalone_node(head, snippet_lines, snippet_offsets) is None:
            raise _refuse_ambiguous()
        previous_head = head
    else:
        raise _refuse_ambiguous()
    # A comment further below documents the next declaration (issue #171). Two
    # in a row, and one that nothing follows, have no declaration of their own.
    if _matches(head, snippet_bytes, spec) or _matches(snippet_named[-1], snippet_bytes, spec):
        raise _refuse_ambiguous()

    snippet_doc = snippet[snippet_doc_start:snippet_doc_end]
    remaining_snippet = snippet[:snippet_doc_start] + snippet[snippet_doc_end:]
    offsets = _line_offsets(original_lines)
    definition_line = original_lines[line_start - 1].rstrip("\r\n")
    definition_indent = definition_line[: len(definition_line) - len(definition_line.lstrip(" \t"))]
    definition_column = len(definition_indent.encode("utf-8"))
    container = _definition_container(original_root, line_start - 1, definition_column)
    if container is None or container.parent is None:
        raise _refuse_ambiguous()
    original_bytes = normalized_original.encode("utf-8")

    # A method fragment may not parse at top level. Match the actual
    # owner in context, not a nested definition on the same line.
    from ..data_gen.ast_analyzer import _is_elixir_function_node
    from .ast_utils import (
        _CLASS_LIKE_NODE_TYPES,
        _CONST_LIKE_NODE_TYPES,
        _FUNCTION_LIKE_NODE_TYPES,
    )

    probe_prefix = normalized_original[:offsets[line_start - 1]]
    probe = probe_prefix + normalized_snippet + "\n" + original_bytes[container.end_byte:].decode("utf-8")
    owner = _definition_container(
        parse_code(probe, language).root_node,
        line_start - 1 + head.start_point[0],
        head.start_point[1],
    )
    if owner is None or owner.end_byte > len(probe_prefix.encode("utf-8")) + len(snippet_bytes):
        raise _refuse_ambiguous()
    wrapper_fields = {"export_statement": "declaration"}
    if (field := wrapper_fields.get(owner.type)) is not None:
        owner = owner.child_by_field_name(field)
        if owner is None:
            raise _refuse_ambiguous()
    node_types = (_FUNCTION_LIKE_NODE_TYPES, _CLASS_LIKE_NODE_TYPES, _CONST_LIKE_NODE_TYPES)
    if not any(owner.type in kinds.get(language or "", ()) for kinds in node_types):
        raise _refuse_ambiguous()
    predicates = {"call": _is_elixir_function_node}
    if (predicate := predicates.get(owner.type)) is not None and not predicate(owner, probe.encode("utf-8")):
        raise _refuse_ambiguous()
    siblings = container.parent.named_children
    sibling_index = siblings.index(container)

    current = container
    doc_entry: tuple[tree_sitter.Node, tuple[int, int, str]] | None = None
    ambiguous = False
    for previous in reversed(siblings[:sibling_index]):
        matching_doc = _matches(previous, original_bytes, spec)
        if not matching_doc and not _matches_transparent(previous, original_bytes, spec):
            break
        gap = original_bytes[previous.end_byte : current.start_byte]
        if _LINE_BREAK.fullmatch(gap) is None:
            if b"\n" in gap or b"\r" in gap:
                # A blank separator ends attachment, even after finding a doc.
                break
            ambiguous = True
        bounds = _standalone_node(previous, original_lines, offsets)
        if bounds is None or bounds[2] != definition_indent:
            ambiguous = True
        if matching_doc:
            if ambiguous or doc_entry is not None or bounds is None:
                raise _refuse_ambiguous()
            doc_entry = (previous, bounds)
        current = previous

    if doc_entry is None:
        return None
    if ambiguous:
        raise _refuse_ambiguous()
    doc_node, (doc_start, doc_end, _) = doc_entry
    prefix_end = offsets[line_start - 1]
    old_prefix = original_code[:prefix_end]
    old_doc = original_code[doc_start:doc_end]
    old_doc_head = original_lines[doc_node.start_point[0]].rstrip("\r\n")
    ending = detect_line_ending(old_doc)
    new_doc = normalize_line_endings(_align_snippet_to_symbol_indent(snippet_doc, old_doc_head), ending)
    new_prefix = old_prefix
    if new_doc != normalize_line_endings(old_doc, ending):
        new_prefix = original_code[:doc_start] + new_doc + original_code[doc_end:prefix_end]
    return DocReplacement(remaining_snippet, old_prefix, new_prefix)
