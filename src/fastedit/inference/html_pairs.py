"""Pairs of HTML tags that reach across the sections of a text, such as ``<details>`` around one of them (issue #240)."""

from __future__ import annotations

import re
from bisect import bisect_left
from collections import Counter
from collections.abc import Callable, Iterator
from typing import NamedTuple

import tree_sitter

# Nodes that hold the blocks of a text. A tag in a list or a quote has no partner outside of it, so these are left out.
HOLDS_BLOCKS: dict[str, frozenset[str]] = {"markdown": frozenset({"document", "section"})}
# Tags that show something without a text in them, so they are content of a section.
SHOWN = ("audio", "button", "canvas", "embed", "hr", "iframe", "img", "input", "meter", "object", "picture", "progress", "select", "svg", "textarea", "video")
_MAYBE_A_TAG = re.compile(rb"<(?:/?[a-z]|!--)", re.IGNORECASE)
# Comments, and elements whose content is no HTML, come first: what looks like a tag in them is none.
_TOKEN = rb"""(?P<comment><!--.*?-->)|<(?P<raw>script|style|textarea)\b.*?</(?P=raw)\s*>
    |<(?P<closes>/?)(?P<name>[a-z][\w.:-]*)(?=[\s/>])(?:[^<>"']|"[^"]*"|'[^']*')*?(?P<alone>/?)>"""
_IN_HTML = re.compile(_TOKEN, re.DOTALL | re.IGNORECASE | re.VERBOSE)
# In a paragraph ``\\<`` and what stands in backquotes are text.
_IN_TEXT = re.compile(rb"(?P<text>\\<|(?<!`)(?P<quote>`+)(?!`).*?(?<!`)(?P=quote)(?!`))|" + _TOKEN, re.DOTALL | re.IGNORECASE | re.VERBOSE)
_NEVER_CLOSED = frozenset(b"area base br col embed hr img input link meta source track wbr".split())
_SHOWN = frozenset(name.encode() for name in SHOWN)


class _Tag(NamedTuple):
    row: int  # from 0
    at: int  # byte
    partner: int  # the row of the other tag of the pair


class _Opened(NamedTuple):
    name: bytes
    row: int
    at: int


class TagPairs:
    """The pairs of tags of a text on different lines, and the lines of its HTML that show something."""

    def __init__(self, text: bytes, lines: list[str], root: tree_sitter.Node, language: str) -> None:
        self._text, self._lines, self._root = text, lines, root
        self._holders = HOLDS_BLOCKS[language]
        self._tags: list[_Tag] = []
        self._html: set[int] = set()  # the rows of HTML and of paragraphs with tags
        self._text_rows: set[int] = set()  # the ones of such paragraphs with a text in them
        self._shown: dict[int, int] = {}  # the first byte in a row that is content, not only a tag
        self._broken: set[int] = set()  # rows that begin inside of a tag or a comment
        self._opened: list[_Opened] = []
        self._standing: Counter[bytes] = Counter()
        if b"</" in text:
            for block in self._blocks():
                self._read(block)
            for tag in self._opened:  # never closed, so perhaps a placeholder: ``<explain why>``
                self._show(tag.row, tag.at)
        self._tags.sort()
        self._rows = [tag.row for tag in self._tags]

    def __bool__(self) -> bool:
        return bool(self._tags)

    def _blocks(self) -> Iterator[tree_sitter.Node]:
        """The HTML blocks and the paragraphs with a tag, outside of lists and quotes."""
        done = 0
        for tag in _MAYBE_A_TAG.finditer(self._text):
            if tag.start() < done:
                continue
            node = self._root.descendant_for_byte_range(tag.start(), tag.start() + 1)
            while node.parent is not None and node.parent.type not in self._holders:
                node = node.parent
            done = max(node.end_byte, tag.end()) if node.type not in self._holders else tag.end()
            if node.type in ("html_block", "paragraph"):
                yield node

    def _show(self, row: int, at: int) -> None:
        self._shown[row] = min(at, self._shown.get(row, at))

    def _read(self, block: tree_sitter.Node) -> None:
        in_text = block.type == "paragraph"
        tokens = list((_IN_TEXT if in_text else _IN_HTML).finditer(self._text, block.start_byte, block.end_byte))
        if in_text and all(token["text"] for token in tokens):
            return
        ends = [block.start_byte, *(token.end() for token in tokens)]
        starts = [*(token.start() for token in tokens), block.end_byte]
        row = block.start_point[0]
        for number, (end, start) in enumerate(zip(ends, starts, strict=True)):
            at = end
            for part in self._text[end:start].split(b"\n"):
                if part.strip():
                    self._show(row, at)
                    if in_text:
                        self._text_rows.add(row)
                at += len(part) + 1
                row += at <= start
            if number < len(tokens):
                token = tokens[number]
                self._take(token, row)
                last = row + token[0].count(b"\n")
                self._broken.update(range(row + 1, last + 1))
                row = last
        self._html.update(range(block.start_point[0], block.end_point[0] + bool(block.end_point[1])))

    def _take(self, token: re.Match[bytes], row: int) -> None:
        if token["comment"]:
            return
        if "text" in token.groupdict() and token["text"]:
            self._show(row, token.start())
            self._text_rows.add(row)
            return
        name = (token["name"] or token["raw"]).lower()
        if name in _SHOWN or token["raw"]:
            self._show(row, token.start())
        if token["raw"] or name in _NEVER_CLOSED:
            return
        if token["alone"] or (token["closes"] and not self._standing[name]):
            self._show(row, token.start())
            return
        if not token["closes"]:
            self._opened.append(_Opened(name, row, token.start()))
            self._standing[name] += 1
            return
        while (other := self._opened.pop()).name != name:  # opened after the partner and never closed
            self._standing[other.name] -= 1
            self._show(other.row, other.at)
        self._standing[name] -= 1
        if other.row != row:
            self._tags += (_Tag(other.row, other.at, row), _Tag(row, token.start(), other.row))

    def _between(self, first: int, end: int) -> list[_Tag]:
        return self._tags[bisect_left(self._rows, first):bisect_left(self._rows, end)]

    def reach_beyond(self, first: int, end: int, until: int) -> bool:
        """Whether a tag in the rows from *first* to *end* has a partner outside of the rows from *first* to *until*."""
        return any(not first <= tag.partner < max(end, until) for tag in self._between(first, end))

    def _last_filled(self, end: int) -> int:
        while end > 0 and not self._lines[end - 1].strip():
            end -= 1
        return end

    def apart(self, first: int, end: int, is_mark: Callable[[int], bool]) -> tuple[int, int | None]:
        """Where the section of the rows from *first* to *end* ends without the tags of what is around it or below it.

        The end moves up over lines that show nothing, and only if every pair is whole then, in the section and without
        it. Else it stays. So no content of a section is left behind, and no pair is torn apart that was whole before.
        The second value is the row above which a new section goes, when that is not the end: below the tags that close
        what is around this section, and above the ones that open around the next. *is_mark* tells whether a row outside
        of HTML is a comment.
        """
        tags = self._between(first, end)
        if all(first <= tag.partner < end for tag in tags):
            return end, None
        opening = next((tag for tag in tags if tag.partner >= end), None)
        top = end
        if opening is not None:
            goes_on = all(row in self._html and row not in self._text_rows or not self._lines[row].strip() or is_mark(row) for row in range(opening.row, end))
            top = opening.row
            while top in self._broken:  # a comment that began above ends on this line
                top -= 1
            if not goes_on or top <= first or any(self._shown.get(row, opening.at) < opening.at for row in range(top, opening.row + 1)):
                return end, None
        new_end = self._whole_end(first, top, is_mark)
        if new_end is None:
            if opening is None or any(tag.partner < top for tag in self._between(top, opening.row + 1)):
                return end, None
            while top - 1 > first and self._lines[top - 1].strip() and is_mark(top - 1):
                top -= 1
            return end, self._last_filled(top)
        last = self._last_filled(new_end)
        closing = [tag.row for tag in self._between(new_end, top) if tag.partner < first]
        if not closing:
            return last, None
        below = closing[-1] + 1
        while (others := [tag.partner for tag in self._between(new_end, below) if below <= tag.partner < top]):
            below = max(others) + 1  # not into a pair that opens on the line of the closing tag
        return last, below

    def _whole_end(self, first: int, end: int, is_mark: Callable[[int], bool]) -> int | None:
        """The lowest row at or above *end* where no pair is cut, with only lines above *end* that show nothing."""
        cut = sum(not first <= tag.partner < end for tag in self._between(first, end))
        while cut or end in self._broken:
            end -= 1
            shows_nothing = end not in self._shown if end in self._html else not self._lines[end].strip() or is_mark(end)
            if end <= first or not shows_nothing:
                return None
            cut += sum(1 if first <= tag.partner < end else -1 for tag in self._between(end, end + 1))
        return end
