"""What stands around a symbol and belongs to it: comments, attributes, blank lines."""

from __future__ import annotations

import re
from bisect import bisect_left
from collections import Counter
from collections.abc import Iterator
from functools import cached_property
from itertools import takewhile
from pathlib import Path

import tree_sitter

from ..data_gen.ast_analyzer import parse_code
from ..split_join import split_lines

# Nodes that belong to the definition below them although the parser does not
# put them inside it: ``#[test]`` in Rust, a decorator of a TypeScript method.
_ATTACHED_NODE_TYPES: dict[str, frozenset[str]] = {
    "rust": frozenset({"attribute_item"}),
    "javascript": frozenset({"decorator"}),
    "typescript": frozenset({"decorator"}),
    "tsx": frozenset({"decorator"}),
}
# Nodes around a definition whose first line stands above it: ``template <typename T>``.
_WRAPPER_NODE_TYPES: dict[str, frozenset[str]] = {"cpp": frozenset({"template_declaration"})}
# Comments that describe the file or block they stand in, not what follows: ``//! About this crate`` in Rust.
_INNER_COMMENTS: dict[str, tuple[bytes, ...]] = {"rust": (b"//!", b"/*!")}
# Texts whose last blank lines can be part of the value: YAML ``|+``.
_TEXT_NODE_TYPES: dict[str, frozenset[str]] = {"yaml": frozenset({"block_scalar"})}
# Markdown has no comments of its own. These stand for one, or mark the heading below (issue #215): ``<!-- x -->``,
# ``[//]: # (x)``, which shows nothing, and an anchor alone on its line. The end marker of a
# tool has no rule of its own: with one, a delete of the section above took it and left the start marker alone.
_MARKS_IN_TEXT: dict[str, dict[str, re.Pattern[bytes]]] = {
    "markdown": {
        "html_block": re.compile(rb"(?:(?:<!--(?:(?!-->).)*-->|<a\s[^<>]*>\s*</a>)\s*)+$", re.IGNORECASE | re.DOTALL),
        "paragraph": re.compile(rb"<a\s[^<>]*>\s*</a>\s*$", re.IGNORECASE),
        "link_reference_definition": re.compile(rb"\[(?P<label>[^\]]+)\]:\s*(?:#|<>)(?:\s|$)"),
    },
}
# The labels of definitions that links use, as group 1 or 2. What comes before uses none: a definition, also in a list, a
# quote or a code sample, and the text of ``[text](address)``. The label of ``[text][label]`` is read with its text, because
# ``(more)`` can follow it.
_LINK_LABELS = re.compile(
    r"""^[ ]{0,3}\[[^\[\]]+\]:|\[[^\[\]]+\]:[ \t]*(?:\#|<>)
    |\[[^\[\]]+\]\[([^\[\]]+)\]
    |\[[^\[\]]+\]\([ \t]*(?:[^\s()]|\([^\s()]*\))*(?:[ \t]+(?:"[^"\n]*"|'[^'\n]*'))?[ \t]*\)
    |\[([^\[\]]+)\]""", re.MULTILINE | re.VERBOSE)
# Where a mark that touches the next symbol belongs to it, also without a blank line above.
_TOUCHING_IS_ENOUGH = frozenset({"markdown"})

# Nodes that hold the blocks of a text. A tag in a list or a quote has no partner outside of it, so these are left out.
_HOLDS_BLOCKS: dict[str, frozenset[str]] = {"markdown": frozenset({"document", "section"})}
_LINE_WITH_A_TAG = re.compile(rb"^ {0,3}<(?:/?[a-z]|!--)", re.MULTILINE | re.IGNORECASE)
# The tags of an HTML block. A comment and the content of a script have none, so they come first and are skipped.
_TAG = re.compile(
    rb"""<!--.*?-->|<(script|style)\b.*?</\1\s*>
    |<(?P<closes>/?)(?P<name>[a-z][\w.:-]*)(?:[^<>"']|"[^"]*"|'[^']*')*?(?P<alone>/?)>""", re.DOTALL | re.IGNORECASE | re.VERBOSE)
_ONLY_CLOSING_TAGS = re.compile(r"\s*(?:(?:</[a-z][\w.:-]*\s*>|<!--(?:(?!-->).)*-->)\s*)+$", re.IGNORECASE)
# A comment or an anchor below a closing tag without a blank line between them is no block of its own.
_ONLY_A_MARK = re.compile(r"\s*(?:<!--.*-->|<a\s[^<>]*>\s*</a>)\s*$", re.IGNORECASE)
_NO_CONTENT = re.compile(rb"(?:\s|<!--.*?-->|</[a-z][\w.:-]*\s*>)*", re.IGNORECASE)
_NEVER_CLOSED = frozenset(b"area base br col embed hr img input link meta source track wbr".split())


class Surroundings:
    """The comments and attributes of one file. Without a parser for its language there are none.

    Lines are looked up one by one, so a large file is not walked, except once for the links of a text with link
    definitions. Rows count from 0, lines from 1.
    """

    def __init__(self, source: str, language: str | None, root: tree_sitter.Node | None = None) -> None:
        self.lines = split_lines(source)
        self.language = language or ""
        self._bytes = source.encode("utf-8")
        self._root = root
        if root is None and language:
            try:
                self._root = parse_code(source, language).root_node
            except (ImportError, RuntimeError, ValueError):  # no parser for this language
                self._root = None

    def _nodes_at(self, row: int, column: int):
        """The smallest node at a place, then the ones around it."""
        return _around(self._root.descendant_for_point_range((row, column), (row, column)) if self._root is not None else None)

    def _belongs_to_what_follows(self, node: tree_sitter.Node) -> bool:
        from .doc_prefix import is_doc_or_attached

        if self._bytes.startswith(_INNER_COMMENTS.get(self.language, ()), node.start_byte):
            return False
        if "comment" in node.type or node.type in _ATTACHED_NODE_TYPES.get(self.language, ()):
            return True
        if (mark := _MARKS_IN_TEXT.get(self.language, {}).get(node.type)) is not None:
            found = mark.match(self._bytes[node.start_byte:node.end_byte].strip())
            label = found.groupdict().get("label") if found else None
            return found is not None and (label is None or _label(label.decode("utf-8")) not in self._linked)
        return is_doc_or_attached(node, self._bytes, self.language)

    @cached_property
    def _linked(self) -> frozenset[str]:
        """The labels that a link can use: ``[Back][top]`` uses ``[top]: #``, which is no comment then."""
        names = _LINK_LABELS.finditer(self._bytes.decode("utf-8"))
        return frozenset(_label(name[1] or name[2]) for name in names if name[1] or name[2])

    def attached_at(self, row: int) -> tuple[int, int] | None:
        """The first row and the column of the comment or attribute that fills *row* alone; None for other lines."""
        if not 0 <= row < len(self.lines) or not self.lines[row].strip():
            return None
        found = next(
            (node for node in self._nodes_at(row, _width(self.lines[row])) if self._belongs_to_what_follows(node)), None,
        )
        if found is None:
            return None
        (first, column), (last, end) = found.start_point, found.end_point
        after = self.lines[last].encode("utf-8")[end:].strip() if end and last < len(self.lines) else b""
        if self.lines[first].encode("utf-8")[:column].strip() or after:
            return None  # it shares a line with code
        return first, column

    def attached_block(self, row: int, column: int, header: int = 0) -> int:
        """The first row of the comments and attributes that end right above *row* at *column*; else *row*."""
        while (above := self.attached_at(row - 1)) is not None and above[1] == column and above[0] >= header:
            row = above[0]
        return row

    def first_line(self, line_start: int, header: int = 0) -> int:
        """The first line of what belongs to the symbol at *line_start*: comments and attributes right above it.

        A blank line ends it, and so does another indentation. The first *header* lines belong to the file.
        """
        row, wrappers = line_start - 1, _WRAPPER_NODE_TYPES.get(self.language, ())
        column = _width(self.lines[row])
        if wrappers:
            # Only what is right around the definition: a method also stands inside the ``template`` of its class.
            around = next((node for node in self._nodes_at(row, column) if node.start_point[0] < row), None)
            if around is not None and around.type in wrappers:
                row = around.start_point[0]
        return self.attached_block(row, column, header) + 1

    def last_line(self, line_start: int, line_end: int, deeper_inside: bool = False) -> int:
        """The last line of a symbol whose range reaches down to the next one, as in TOML and Markdown.

        A comment below a blank line does not belong to it: it can describe the next symbol, and a delete must not
        take it (issue #135). One right below a value, such as a disabled entry, does, and so does a deeper one.
        With *deeper_inside* the entries stand deeper than the symbol, so one that does not is about the next symbol.
        In Markdown one that touches the next heading belongs to that.
        """
        column, end = _width(self.lines[line_start - 1]), line_end
        while True:
            last = end
            while last > line_start and not self.lines[last - 1].strip():
                last -= 1
            place = self.attached_at(last - 1)
            if place is None or place[1] > column:
                return end
            first = self.attached_block(last, place[1])
            above = self.lines[first - 1]
            touches = self.language in _TOUCHING_IS_ENOUGH and last == line_end < len(self.lines) and bool(self.lines[last].strip())
            of_the_next = touches or (deeper_inside and (first == line_start or _width(above) > place[1]))
            if first < line_start or (above.strip() and not of_the_next):
                return end
            end = first
            while not self.lines[end - 1].strip():
                end -= 1

    def _html_block(self, nodes: Iterator[tree_sitter.Node]) -> tree_sitter.Node | None:
        """The HTML block among *nodes*, the ones around a place, unless it stands in a list or a quote."""
        found = next((node for node in nodes if node.type == "html_block"), None)
        return found if found is not None and found.parent.type in _HOLDS_BLOCKS[self.language] else None

    @cached_property
    def _pairs(self) -> dict[int, list[int]]:
        """For each row with tags of HTML blocks whose partners stand in other rows: the rows of those. By row."""
        pairs: dict[int, list[int]] = {}
        opened, standing, done = [], Counter(), 0
        for line in _LINE_WITH_A_TAG.finditer(self._bytes) if self._root is not None and b"</" in self._bytes else ():
            if line.end() <= done:
                continue
            block = self._html_block(_around(self._root.descendant_for_byte_range(line.end() - 1, line.end())))
            if block is None:
                continue
            here, read, done = block.start_point[0], block.start_byte, block.end_byte
            for tag in _TAG.finditer(self._bytes, read, done):
                here += self._bytes.count(b"\n", read, tag.start())  # from the tag before, a block can be long
                read = tag.start()
                name = (tag["name"] or b"").lower()
                if not name or tag["alone"] or name in _NEVER_CLOSED:
                    continue
                if not tag["closes"]:
                    opened.append((name, here))
                    standing[name] += 1
                while tag["closes"] and standing[name]:  # the tags opened after the partner were never closed
                    other, there = opened.pop()
                    standing[other] -= 1
                    if other == name:
                        if there != here:
                            pairs.setdefault(there, []).append(here)
                            pairs.setdefault(here, []).append(there)
                        break
        return dict(sorted(pairs.items()))

    @cached_property
    def _rows_with_pairs(self) -> list[int]:
        return list(self._pairs)

    def _opens_what_follows(self, row: int, line_end: int) -> bool:
        """Whether only tags and comments stand from *row*, with an opening tag, down to *line_end*.

        Then they go with what follows. Closing tags can stand before the opening one: ``</div><div>``.
        """
        text = self.lines[row].encode("utf-8")
        tag = next((tag for tag in _TAG.finditer(text) if tag["name"] and not tag["closes"]), None)
        if tag is None or not _NO_CONTENT.fullmatch(text, 0, tag.start()):
            return False
        end = line_end
        while (end := blank_lines_around(self.lines, end, end)[0]) > row:
            block = self._html_block(self._nodes_at(end - 1, _width(self.lines[end - 1])))
            place = block.start_point if block is not None else self.attached_at(end - 1)
            if place is None:
                return False
            end = place[0]
        return True

    def tags_apart(self, line_start: int, line_end: int) -> tuple[int, int | None]:
        """The last line of a section without the tags at its end that belong to a pair around it or below it.

        ``</details>`` and ``<details>`` between two sections stay when one of them goes (issue #240). Where the pairs cannot
        be kept whole in this way, the last line stays as it is. Also the line below which a new section goes, when that is
        another one: below the tags that close what is around this section, and above the ones that open around the next.
        """
        if self.language not in _HOLDS_BLOCKS or not self._pairs:
            return line_end, None
        pairs, rows, first = self._pairs, self._rows_with_pairs, line_start - 1
        inside = rows[bisect_left(rows, first):bisect_left(rows, line_end)]
        split = [row for row in inside if any(not first <= other < line_end for other in pairs[row])]
        if not split:
            return line_end, None
        opening = next((row for row in split if any(other >= line_end for other in pairs[row])), line_end)
        if opening < line_end and (
            any(first <= other < opening for other in pairs[opening]) or not self._opens_what_follows(opening, line_end)
        ):
            return line_end, None
        # A line that also closes a tag of this section cannot stay without it.
        closing = [row for row in split if row < opening and not any(first <= other < line_end for other in pairs[row])]
        for row in range(split[0], opening):  # a line with more than the closing tags belongs to this section
            line = self.lines[row]
            if line.strip() and not (_ONLY_CLOSING_TAGS if row in closing else _ONLY_A_MARK).match(line) and self.attached_at(row) is None:
                break
        else:
            last, _ = blank_lines_around(self.lines, split[0], split[0])
            return last, closing[-1] + 1 if closing else None
        if opening == line_end:
            return line_end, None
        above, _ = blank_lines_around(self.lines, *[self.attached_block(opening, 0)] * 2)
        return line_end, above

    def ends_a_text(self, row: int) -> bool:
        """Whether the last line above *row* belongs to a text that can keep the blank lines below it."""
        while row > 0 and not self.lines[row - 1].strip():
            row -= 1
        types = _TEXT_NODE_TYPES.get(self.language, ())
        return bool(types) and row > 0 and any(node.type in types for node in self._nodes_at(row - 1, _width(self.lines[row - 1])))


def _around(node: tree_sitter.Node | None) -> Iterator[tree_sitter.Node]:
    """*node*, then the ones around it."""
    while node is not None:
        yield node
        node = node.parent


def header_length(file_path: str, lines: list[str]) -> int:
    """The number of lines at the top that belong to the file, such as a coding line."""
    from .move_to_file import _ext_family, _header_length

    return _header_length(_ext_family(Path(file_path).suffix), lines)


def note_on_attached(first: int, start: int) -> str:
    """A sentence for the answer when lines above the symbol went with it."""
    if first == start:
        return ""
    where = f"line {first}" if first == start - 1 else f"lines {first}-{start - 1}"
    return f" The comment or attribute right above it ({where}) went with it."


def _label(text: str) -> str:
    """The label of a link as Markdown compares it: without regard to case and to the kind of white space."""
    return " ".join(text.split()).casefold()


def _width(line: str) -> int:
    return len(line) - len(line.lstrip())


def indentation(line: str) -> str:
    return line[:len(line) - len(line.lstrip(" \t"))]


def blank_lines_around(lines: list[str], start: int, end: int) -> tuple[int, int]:
    """Where the blank lines above ``lines[start:end]`` begin and where those below it end."""
    while start > 0 and not lines[start - 1].strip():
        start -= 1
    while end < len(lines) and not lines[end].strip():
        end += 1
    return start, end


def is_last_in_its_block(lines: list[str], start: int, following: int) -> bool:
    """True when the symbol at *start* is followed by a line with less indentation, or by nothing."""
    return following >= len(lines) or len(indentation(lines[following])) < len(indentation(lines[start]))


def parent_lines(nodes: list) -> dict[int, int | None]:
    """For each node, by its id, the first line of the smallest other node around it."""
    parents, around = {}, []
    for node in sorted(nodes, key=lambda node: (node.line_start, -node.line_end)):
        while around and around[-1].line_end < node.line_end:
            around.pop()
        parents[id(node)] = around[-1].line_start if around else None
        around.append(node)
    return parents


def gap_to_sibling_above(lines: list[str], nodes: list, node, leaving: range = range(0)) -> list[int] | None:
    """The blank lines between *node* and the symbol above it on its level; None where that cannot be told.

    A call can stand below the symbol above, a comment above *node*: the wider gap of the two ends counts. Blank
    lines further inside do not, they can be part of a string or of a block. *leaving* are lines that go away.
    """
    parents = parent_lines(nodes)
    above = [
        other.line_end for other in nodes
        if other.line_end < node.line_start and parents[id(other)] == parents[id(node)] and other.line_start - 1 not in leaving
    ]
    if not above:
        return None
    between = range(max(above), node.line_start - 1)

    def is_gap(line: int) -> bool:
        return not lines[line].strip() and line not in leaving

    widest = max((sorted(takewhile(is_gap, rows)) for rows in (between, reversed(between))), key=len)
    return widest if widest or not between else None  # lines but no blank one at either end tell nothing
