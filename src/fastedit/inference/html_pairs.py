"""Pairs of HTML tags that reach across the sections of a text, such as ``<details>`` around one of them (issue #240)."""

from __future__ import annotations

import re
from bisect import bisect_left
from collections import Counter
from collections.abc import Callable, Iterable, Iterator
from typing import NamedTuple

import tree_sitter

# Nodes that hold the blocks of a text. A tag in a list or a quote has no partner outside of it, so these are left out.
HOLDS_BLOCKS: dict[str, frozenset[str]] = {"markdown": frozenset({"document", "section"})}
# Tags that show something without a text in them, so they are content of a section.
SHOWN = ("audio", "button", "canvas", "embed", "hr", "iframe", "img", "input", "li", "meter", "object", "picture", "progress", "select", "svg", "textarea", "video")
_MAYBE_A_TAG = re.compile(rb"<(?:/?[a-z]|!--)", re.IGNORECASE)
# Comments, and elements whose content is no HTML, come first: what looks like a tag in them is none.
_TOKEN = rb"""(?P<comment><!--.*?-->)|<(?P<raw>script|style|textarea)\b.*?</(?P=raw)\s*>
    |<(?P<closes>/?)(?P<name>[a-z][\w.:-]*)(?=[\s/>])(?:[^<>"']|"[^"]*"|'[^']*')*?(?P<alone>/?)>"""
_IN_HTML = re.compile(_TOKEN, re.DOTALL | re.IGNORECASE | re.VERBOSE)
# In a paragraph ``\\<`` and what stands in backquotes are text.
_IN_TEXT = re.compile(rb"(?P<text>\\<|(?<!`)(?P<quote>`+)(?!`).*?(?<!`)(?P=quote)(?!`))|" + _TOKEN, re.DOTALL | re.IGNORECASE | re.VERBOSE)
# Comments that mark the start and the end of a part for a tool: ``x:start`` and ``x:end``, ``BEGIN x`` and ``END x``, ``x``
# and ``/x``. Only two with the same name are a pair. In the second form the words behind the name count too: those
# of one have to begin like those of the other. Numbers and versions are compared apart, so one of the two can be without them.
_START_OR_END = rb"(?:(?P<start>start|begin)|(?P<end>end|stop))"
_NAME = rb"(?P<name>[a-z0-9@](?:(?!--+>)[^\s,;:])*)"  # also a path: two files in one folder are not the same
_MARKERS = [re.compile(rb"<!--+\s*" + form, re.IGNORECASE | re.DOTALL) for form in (
    rb"(?P<name>[a-z0-9@](?:(?!--+>)[^\s,;])*?)(?:[:_.-]" + _START_OR_END + rb"(?=[\s,;]|--+>)|\s+"
    + _START_OR_END.replace(b"start>", b"start2>").replace(b"end>", b"end2>") + rb"\s*--+>)",
    _START_OR_END + rb"(?:\s+of)?(?:\s*[:_-]\s*|\s+)" + _NAME + rb"(?P<more>(?:(?!--+>).)*)",
    rb"(?P<slash>/)?" + _NAME + rb"\s*(?:--+>|:\s|[\xe2-]\S*\s)",
)]
_WORD = re.compile(rb"[^\s:,;()]*\w[^\s:,;()]*")
_NUMBER = re.compile(rb"v?\d[\d.]*$", re.IGNORECASE)
_MOST_OPEN = 100  # start comments of one name that an end is compared with, so that thousands of them take no long time
_NEVER_CLOSED = frozenset(b"area base br col embed hr img input link meta source track wbr".split())
_SHOWN = frozenset(name.encode() for name in SHOWN)


class _Tag(NamedTuple):
    row: int  # from 0
    at: int  # byte
    partner: int  # the row of the other tag of the pair
    name: bytes


class _Opened(NamedTuple):
    name: bytes
    row: int
    at: int


def _begin_alike(some: list[bytes], others: list[bytes]) -> bool:
    return all(a == b for a, b in zip(some, others, strict=False))


class _Cut:
    """The tags that stay without a partner when a part of the text goes."""

    def __init__(self, tags: Iterable[_Tag], first: int) -> None:
        self._first = first  # a partner above this row opens, one below the part closes
        self._tags: set[_Tag] = set()
        self._rest: Counter[bytes] = Counter()
        self._alone = 0
        for tag in tags:
            self.turn(tag)

    def turn(self, tag: _Tag) -> None:
        """Take *tag* out when it is in, else put it in. The sum is kept, so a long part is not counted again for each of its rows."""
        step = 1 if tag.partner < self._first else -1
        if tag in self._tags:
            self._tags.remove(tag)
            step = -step
        else:
            self._tags.add(tag)
        before = self._rest[tag.name]
        self._rest[tag.name] += step
        self._alone += abs(before + step) - abs(before)

    def __contains__(self, tag: _Tag) -> bool:
        return tag in self._tags

    @property
    def cost(self) -> tuple[int, int]:
        """How many tags stay without a partner, and how many pairs are cut."""
        return self._alone, len(self._tags)


class TagPairs:
    """The pairs of tags of a text on different lines, and the lines of its HTML that show something."""

    def __init__(self, text: bytes, lines: list[str], root: tree_sitter.Node, language: str) -> None:
        self._text, self._lines, self._root = text, lines, root
        self._holders = HOLDS_BLOCKS[language]
        self._tags: list[_Tag] = []
        self._html: set[int] = set()  # the rows of HTML and of paragraphs with tags
        self._body: set[int] = set()  # the rows with content that is no summary
        self._shown: dict[int, int] = {}  # the first byte in a row that is content, not only a tag
        self._last_shown: dict[int, int] = {}  # where the last content in a row starts
        self._broken: set[int] = set()  # rows that begin inside of a tag or a comment
        self._opened: list[_Opened] = []
        self._standing: Counter[bytes] = Counter()
        self._summaries = 0  # the ones open at this place of the block
        self._summary_row = 0  # where the first of them opens
        self._marked: dict[tuple[int, bytes], list[tuple[_Opened, list[bytes], list[bytes]]]] = {}  # start comments without an end yet, with the next words
        if b"</" in text or text.count(b"<!--") > 1:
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
        self._last_shown[row] = max(at, self._last_shown.get(row, at))
        if not self._summaries:
            self._body.add(row)

    def _read(self, block: tree_sitter.Node) -> None:
        in_text = block.type == "paragraph"
        tokens = list((_IN_TEXT if in_text else _IN_HTML).finditer(self._text, block.start_byte, block.end_byte))
        if in_text and all(token["text"] for token in tokens):
            return
        ends = [block.start_byte, *(token.end() for token in tokens)]
        starts = [*(token.start() for token in tokens), block.end_byte]
        row, self._summaries = block.start_point[0], 0
        for number, (end, start) in enumerate(zip(ends, starts, strict=True)):
            at = end
            for part in self._text[end:start].split(b"\n"):
                if part.strip():
                    self._show(row, at)
                at += len(part) + 1
                row += at <= start
            if number < len(tokens):
                token = tokens[number]
                self._take(token, row)
                last = row + token[0].count(b"\n")
                self._broken.update(range(row + 1, last + 1))
                row = last
        rows = range(block.start_point[0], block.end_point[0] + bool(block.end_point[1]))
        self._html.update(rows)
        if self._summaries:  # not closed here: perhaps a text about the tag, see _rows_of_summaries
            self._body.update(range(self._summary_row, rows.stop))
            self._summaries = 0

    def _take(self, token: re.Match[bytes], row: int) -> None:
        if token["comment"]:
            self._take_marker(token, row)
            return
        if "text" in token.groupdict() and token["text"]:
            self._show(row, token.start())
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
            if name == b"summary":
                self._summary_row = self._summary_row if self._summaries else row
                self._summaries += 1
            return
        while (other := self._opened.pop()).name != name:  # opened after the partner and never closed
            self._standing[other.name] -= 1
            self._show(other.row, other.at)
        self._standing[name] -= 1
        if name == b"summary":  # only now: a placeholder in it, as in ``List<String>``, is a part of it
            self._summaries = max(0, self._summaries - 1)
        if other.row != row:
            self._tags += (_Tag(other.row, other.at, row, name), _Tag(row, token.start(), other.row, name))

    def _take_marker(self, token: re.Match[bytes], row: int) -> None:
        form, marker = next(((n, m) for n, pattern in enumerate(_MARKERS) if (m := pattern.match(token["comment"]))), (0, None))
        if marker is None:
            return
        found = marker.groupdict()
        name = found["name"].lower()
        words = _WORD.findall((found.get("more") or b"").lower())
        more, numbers = [word for word in words if not _NUMBER.match(word)], [word for word in words if _NUMBER.match(word)]
        standing = self._marked.setdefault((form == 2, name), [])
        if not (found.get("end") or found.get("end2") or found.get("slash")):
            standing.append((_Opened(name, row, token.start()), more, numbers))
            return
        number = next((n for n in range(len(standing) - 1, max(len(standing) - _MOST_OPEN, 0) - 1, -1) if _begin_alike(more, standing[n][1]) and _begin_alike(numbers, standing[n][2])), None)
        if number is None:
            return
        start, *words = standing.pop(number)
        if start.row != row:
            name = b" ".join((b"!" + name, *words[0], *words[1]))  # the end of one part is no partner for the start of another
            self._tags += (_Tag(start.row, start.at, row, name), _Tag(row, token.start(), start.row, name))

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

        The end moves up only over lines that show nothing, and over the block that opens around the next section, to the
        place where the fewest tags lose their partner. So no content of the section is left behind, and a delete breaks no
        pair that it did not break before. When ``</div>`` and the next ``<div>`` go together, the two that stay are a pair,
        but a place that cuts none is better. The second value is the row above which a new section goes, when that is not the end:
        the place among those lines with the fewest pairs around it. *is_mark* tells whether a row outside of HTML is a
        comment.
        """
        tags = self._between(first, end)
        if all(first <= tag.partner < end for tag in tags):
            return end, None
        top = self._top_of_the_next(tags, first, end, is_mark)
        cut = _Cut((tag for tag in tags if not first <= tag.partner < end), first)
        fewest = cut.cost
        depth = lowest = 0
        last, below, row = end, end, end
        while fewest != (0, 0) and row - 1 > first:
            row -= 1
            if row < top and not (row not in self._shown if row in self._html else not self._lines[row].strip() or is_mark(row)):
                break
            for tag in self._between(row, row + 1):
                if tag in cut:
                    cut.turn(tag)
                else:
                    for other in self._between(tag.partner, tag.partner + 1):
                        if other.partner == row and other not in cut:
                            cut.turn(other)
                depth += 1 if tag.partner < row else -1
            if row in self._broken or row > top:
                continue
            if (cost := cut.cost) < fewest:
                fewest, last = cost, row
            if depth <= lowest:
                lowest, below = depth, row
        last, below = self._last_filled(last), self._last_filled(below)
        moved = last != self._last_filled(end)
        return last if moved else end, below if below != last and (moved or lowest < 0) else None

    def _top_of_the_next(self, tags: list[_Tag], first: int, end: int, is_mark: Callable[[int], bool]) -> int:
        """The first row from which only blocks open that go on below *end*; *end* when there is none.

        A block with content of this section in it is none of these. A summary is no content: it is about the whole block.
        The rows are read once from below, not again for each tag that opens (issues #245 and #259).
        """
        summary_of = self._rows_of_summaries(first, end)
        top, needs = end, end  # the row above which a summary has to open, for the content read up to now
        opening = {}
        for tag in tags:
            if tag.partner >= end:
                opening.setdefault(tag.row, tag)
        for row in range(end - 1, first, -1):
            if not (row in self._html and row not in self._body or not self._lines[row].strip() or is_mark(row)):
                if row not in summary_of:
                    break
                needs = min(needs, summary_of[row])
            if (tag := opening.get(row)) is not None and row <= needs and (above := self._row_above_marks(tag, first)) is not None:
                top = above
        return top

    def _row_above_marks(self, opening: _Tag, first: int) -> int | None:
        """The row where the line of *opening* starts, with a comment that ends on it; None when content stands before the tag."""
        top = opening.row
        while top in self._broken:  # a comment that began above ends on this line
            top -= 1
        if top <= first or any(self._shown.get(row, opening.at) < opening.at for row in range(top, opening.row + 1)):
            return None
        return top

    def _rows_of_summaries(self, first: int, end: int) -> dict[int, int]:
        """The rows of each summary with the row where it opens. One with blank lines in it is no single block, so only its two tags tell."""
        rows: dict[int, int] = {}
        for tag in self._between(first, end):
            if tag.name == b"summary" and tag.row < tag.partner < end and self._shown.get(tag.row, tag.at) >= tag.at:
                closes = max(other.at for other in self._between(tag.partner, tag.partner + 1) if other.partner == tag.row and other.name == tag.name)
                # Of two that share a row the lower one counts: a tag between them stands in the block of that one.
                rows.update(dict.fromkeys(range(tag.row, tag.partner + (self._last_shown.get(tag.partner, 0) < closes)), tag.row))
        return rows
