"""Put the members that a snippet with a keep-marker changes in their place first (issues #127, #185).

The text match knows lines only. Beside a marker it adds a changed member and keeps the old one, or mixes the
lines of the two. So each method, nested type, field or key that the target already has gets its new text here, and
a new one goes beside the member that the snippet has next to it. Other lines are then placed by the text match.
"""

from __future__ import annotations

import re
from collections.abc import Callable
from dataclasses import dataclass, replace
from itertools import accumulate, pairwise

from ..data_gen.ast_analyzer import parse_code
from ..split_join import normalize_bare_cr_for_ast, split_lines, split_lines_keepends
from .ast_utils import (
    _CLASS_LIKE_NODE_TYPES,
    _FORMAT_SYMBOL_SPECS,
    _FUNCTION_LIKE_NODE_TYPES,
    ASTNode,
    get_ast_map_from_source,
)
from .markers import _CANONICAL_HASH_MARKER, is_marker_line
from .surroundings import Surroundings, _width
from .text_match import (
    _bracket_balance,
    _indent_width,
    _mentions,
    _owners,
    _reads_own_target,
    _split_assignment,
)

# What sets a value directly in a data format whose symbols are its tables or rules.
_ENTRY_NODE_TYPES: dict[str, str] = {"toml": "pair", "css": "declaration"}
_DOCSTRING = "docstring"
_FUNCTION_KINDS = ("function", "method")
# With the methods that have no body: `fn f(&self);` in a Rust trait, `F()` in a Go interface.
_FIELD_NODE_TYPE = re.compile(
    r"assignment|field|property|constant|const_|variable|^declaration$|function_signature|method_elem"
)
_BODY_NODE_TYPE = re.compile(r"body|block|list|table")


@dataclass(frozen=True)
class Member:
    """A member directly inside a symbol, by its lines (first and last, from 1)."""

    name: str
    kind: str
    first: int
    last: int
    comma: bool = False  # A comma that is not part of it, but separates it from the next one, stands at its end.
    shares: bool = False  # Other code stands on its first or last line.


@dataclass(frozen=True)
class InPlace:
    """The file with the members of the snippet in it, and the snippets that place the rest, best first.

    Without snippets there is nothing left to place.
    """

    code: str
    snippets: tuple[str, ...]


def _text(lines: list[str], member: Member) -> list[tuple[int, str]]:
    """The lines of a member, each with its depth below the first one, without blank lines and the comma behind it."""
    level = _indent_width(lines[member.first - 1])
    text = [(_indent_width(line) - level, line.strip()) for line in lines[member.first - 1:member.last] if line.strip()]
    if text and member.comma:
        text[-1] = (text[-1][0], text[-1][1].removesuffix(",").rstrip())
    return text


def _ends_with_comma(line: str) -> bool:
    return line.rstrip().endswith(",")


def _outermost(nodes: list[ASTNode]) -> list[ASTNode]:
    """The nodes that no larger one of them holds."""
    found: list[ASTNode] = []
    around = range(0)
    for node in sorted(nodes, key=lambda n: (n.line_start, -n.line_end)):
        lines = range(node.line_start, node.line_end + 1)
        if lines != around and lines.start in around and lines.stop <= around.stop:
            continue
        found.append(node)
        around = lines
    return found


class _Symbol:
    """The members of the symbol that starts at *line* of *code*. Marker lines are read as blank ones."""

    def __init__(self, code: str, file_path: str, language: str | None, line: int, name: str) -> None:
        self.lines = split_lines_keepends(code)
        self.language = language
        source = normalize_bare_cr_for_ast(
            "".join("\n" if is_marker_line(ln) else ln for ln in self.lines),
        )
        nodes = get_ast_map_from_source(source, file_path, language) or []
        self._around = Surroundings(source, language)
        self.node = next((n for n in nodes if n.line_start == line and n.name == name), None)
        self.members: list[Member] = []
        self.blocks: list[tuple[int, int]] = []
        self.in_blocks: set[str] = set()  # The names of methods and types that stand in such a block, not directly here.
        if self.node is None:
            return
        inside = [
            n for n in nodes
            if n is not self.node and self.node.line_start <= n.line_start and n.line_end <= self.node.line_end
            and n.kind in ("method", "class", "key", "function")
        ]
        spec = _FORMAT_SYMBOL_SPECS.get(language or "")
        self.separated = bool(spec and spec.separator)
        self.members = [
            Member(
                n.name, n.kind, n.line_start, last, self.separated and _ends_with_comma(self.lines[last - 1]),
                self._shares(n, last),
            )
            for n in _outermost(inside) for last in [self._last_line(n.line_start, n.line_end)]
        ]
        values = self._values(source)
        self.in_blocks = {
            m.name for m in self.members if any(first < m.first and m.last <= last for first, last in self.blocks)
        }
        self.members = [m for m in self.members if m.name not in self.in_blocks] + values
        self.members.sort(key=lambda m: m.first)
        ends = [0, *accumulate((m.last for m in self.members), max)]
        starts = [m.first for m in self.members[1:]] + [len(self.lines) + 1]
        self.members = [
            replace(m, shares=m.shares or m.first <= max(end, self.node.line_start) or start <= m.last)
            for m, end, start in zip(self.members, ends, starts, strict=False)
        ]
        self.separated = self.separated or any(m.comma for m in self.members)

    def _last_line(self, first: int, last: int) -> int:
        """The last line of a member, with a marker below it that stands deeper than its head: it keeps lines of it.

        The range of a YAML key can end with the comment above the next key.
        """
        level = _indent_width(self.lines[first - 1])

        def is_below(line: str, row: int) -> bool:
            """Whether it is a blank line, or a marker or comment that is not deeper than the head."""
            return not line.strip() or _indent_width(line) <= level and (
                is_marker_line(line) or self._around.attached_at(row) is not None
            )

        while last > first and is_below(self.lines[last - 1], last - 1):
            last -= 1
        ends_open = _indent_width(self.lines[last - 1]) > level or self.lines[last - 1].rstrip().endswith(":")
        if not ends_open:  # A closing brace, or a value on one line, has nothing below it.
            return last
        at = last
        while at < len(self.lines) and (not self.lines[at].strip() or is_marker_line(self.lines[at])):
            at += 1
            if is_marker_line(self.lines[at - 1]) and _indent_width(self.lines[at - 1]) > level:
                last = at
        return last

    def head_end(self) -> int:
        """The last line of the head of the symbol, such as ``class C {`` or the ``):`` of a long one."""
        from .chunked_merge import _extract_signature_via_ast

        first = max(self.node.line_start, self.node.name_line or 0)
        head = _extract_signature_via_ast(
            "".join(self.lines), self.language, first, self.node.line_end, self.lines[first - 1],
        )
        return first + max(len(split_lines(head)), 1) - 1

    def _shares(self, node: ASTNode, last: int) -> bool:
        """Whether other code stands on the first or last line of *node*, a method, type or key."""
        if node.end_col is None:  # a key: `"y": 2 }` closes what another line opens
            return _bracket_balance("".join(self.lines[node.line_start - 1:last])) != 0
        before = self.lines[node.line_start - 1].encode()[:node.start_col or 0]
        after = self.lines[node.line_end - 1].encode()[node.end_col:]
        return bool(before.strip() or after.strip(b" \t\r\n;,"))

    def first_line(self, member: Member) -> int:
        """The first of the comment lines right above *member*, or of the member itself."""
        return self._around.first_line(member.first)

    def _belongs_to_the_body(self, node) -> bool:
        """Whether *node* holds members of the symbol itself: its body, or a list of statements that adds no level.

        Everything else, such as ``static { }``, ``if`` or a companion object, has contents of its own.
        """
        if node.start_point[0] + 1 <= self.node.line_start:
            return True
        parent, definition = node.parent, max(self.node.line_start, self.node.name_line or 0)
        text = self.lines[node.start_point[0]].encode()[node.start_point[1]:]
        if parent.start_point[0] + 1 <= definition and not parent.text.startswith(b"{") and (
            parent.child_by_field_name("body") == node or text.startswith(b"{")
        ):
            return True
        return bool(node.named_children) and node.named_children[0].start_byte == node.start_byte

    def _values(self, source: str) -> list[Member]:
        """The fields, keys and assignments directly in the symbol. Fills ``blocks`` with the ranges inside it that
        have contents of their own."""
        entry = _ENTRY_NODE_TYPES.get(self.language or "")
        if self.language is None or (entry is None and self.language in _FORMAT_SYMBOL_SPECS):
            return []
        spec = _FORMAT_SYMBOL_SPECS.get(self.language)
        members = set(spec.node_types) if spec else (
            _CLASS_LIKE_NODE_TYPES.get(self.language, set()) | _FUNCTION_LIKE_NODE_TYPES.get(self.language, set())
        )
        found, todo = [], [parse_code(source, self.language).root_node]
        while todo:
            node = todo.pop()
            first, last = node.start_point[0] + 1, node.end_point[0] + (node.end_point[1] > 0)
            if last < self.node.line_start or first > self.node.line_end:
                continue
            if first > self.node.line_start and last <= self.node.line_end and node.is_named:
                name = self._value_name(node, entry)
                alone = self._alone(node, first, last)
                if name is not None and (alone or _BODY_NODE_TYPE.search(node.parent.type)):
                    after = self.lines[last - 1].encode()[node.end_point[1]:] if node.end_point[1] else b""
                    found.append(Member(name, "value", first, last, after.lstrip().startswith(b","), not alone))
                if name is not None or node.type in members:
                    continue
            if self._belongs_to_the_body(node):
                todo += node.children
            else:
                self.blocks.append((first, last))
        return found

    def _value_name(self, node, entry: str | None) -> str | None:
        if entry is not None:
            return node.children[0].text.decode() if node.type == entry and node.children else None
        inner = node.named_children[0] if node.type == "expression_statement" and node.named_children else node
        if inner.type == "string" and node.parent is not None and node == next(
            (c for c in node.parent.named_children if c.type != "comment"), None,
        ):
            return _DOCSTRING
        if not _FIELD_NODE_TYPE.search(inner.type):
            return None
        from .chunked_merge import _declared_name

        names, declarator = inner.children_by_field_name("name"), inner.child_by_field_name("declarator")
        if len(names) == 1:
            return names[0].text.decode(errors="replace")
        if declarator is not None and declarator.type == "function_declarator":  # ``void f(int a);`` can have overloads
            return " ".join(declarator.text.decode(errors="replace").split())
        name = _declared_name(inner.text.decode(errors="replace"))
        return name if re.fullmatch(r"[#$\w]+", name) else None

    def _alone(self, node, first: int, last: int) -> bool:
        before = self.lines[first - 1].encode()[:node.start_point[1]]
        after = self.lines[last - 1].encode()[node.end_point[1]:]
        return not before.strip() and not after.strip(b" \t\r\n;,")


@dataclass(frozen=True)
class Part:
    """The outermost symbol around a target, cut out of its file: a large file need not be parsed for every member."""

    code: str
    target: ASTNode  # with its lines in *code*
    above: str = ""
    below: str = ""
    alone: tuple[str, str] = ("", "")  # what stands around the symbol in *code* only for the parser
    behind: str | None = None  # what was cut off the end of the symbol, such as the comma behind a JSON pair

    @classmethod
    def around(cls, code: str, target: ASTNode, nodes: list, file_path: str, language: str | None) -> Part:
        """The part of *code* around *target*; all of it when the part does not parse alone, as in PHP."""
        lines, spec = split_lines_keepends(code), _FORMAT_SYMBOL_SPECS.get(language or "")
        around = [n for n in nodes if n.line_start <= target.line_start and target.line_end <= n.line_end]
        first, last = min(n.line_start for n in [target, *around]), max(n.line_end for n in [target, *around])
        text, behind, alone = "".join(lines[first - 1:last]), None, spec.alone if spec else ("", "")
        if spec and spec.separator:
            bare = text.rstrip().removesuffix(spec.separator)
            text, behind = bare + "\n", text[len(bare):]
        shift = first - 1 - alone[0].count("\n")
        moved = replace(target, line_start=target.line_start - shift, line_end=target.line_end - shift)
        part = cls(alone[0] + text + alone[1], moved, "".join(lines[:first - 1]), "".join(lines[last:]), alone, behind)
        found = get_ast_map_from_source(normalize_bare_cr_for_ast(part.code), file_path, language) or []
        same = any((n.name, n.line_start, n.line_end) == (moved.name, moved.line_start, moved.line_end) for n in found)
        return part if same else cls(code, target)

    def file(self, code: str) -> str:
        """The whole file, with *code* for the part."""
        text = code[len(self.alone[0]):len(code) - len(self.alone[1])]
        if self.behind is not None:
            text = text.rstrip("\r\n") + self.behind
        return self.above + text + self.below

    def of(self, file: str) -> str:
        """The part in *file*, where only its own lines have changed."""
        text = file[len(self.above):len(file) - len(self.below)]
        if self.behind is not None:
            text = text.removesuffix(self.behind) + "\n"
        return self.alone[0] + text + self.alone[1]


def has_marker(snippet: str) -> bool:
    return any(is_marker_line(line) for line in split_lines(snippet))


def put_in_place(
    code: str, snippet: str, target, symbol: str, file_path: str, language: str | None,
    edit: Callable[[str, str, str], str],
) -> InPlace | None:
    """Put the members that the snippet changes or adds into *target*, or return None if there are none.

    *edit* replaces one member: ``(code, "Class.member", new text) -> code``. It raises ValueError for one that it
    cannot place, and so does this function.
    """
    if not has_marker(snippet) or language is None:
        return None
    if target.kind in _FUNCTION_KINDS:  # Only `_has_no_effect` applies; most snippets need no parse for it.
        filled = [line for line in split_lines(snippet) if line.strip()]
        if not any(re.match(r"\s*[rRuU]?[\"']", line) for line in filled) and not (
            is_marker_line(filled[-1]) and any("=" in line for line in filled)
        ):
            return None
    changed = False
    limit = 2 * len(split_lines(snippet)) + 1
    for _ in range(limit):
        step = _one_step(code, snippet, target, symbol, file_path, language, edit)
        if step is None:
            break
        code, snippet = step
        changed = True
    if not changed and (target.kind in _FUNCTION_KINDS or not _changes_nothing(code, snippet, target, file_path, language)):
        return None
    return InPlace(code, _rest(code, snippet, target, file_path, language))


def _changes_nothing(code: str, snippet: str, target, file_path: str, language: str) -> bool:
    """Whether the snippet holds only members that the file has like that."""
    old = _Symbol(code, file_path, language, target.line_start, target.name)
    if old.node is None or not old.members:
        return False
    new, above, own_lines = _in_the_file(code, snippet, old, file_path)
    if new.node is None or not any(above < m.first <= above + len(own_lines) for m in new.members):
        return False
    try:
        return _rest(code, snippet, target, file_path, language) == ()
    except ValueError:  # It leaves something out: the caller finds out what that means.
        return False


def _in_the_file(code: str, snippet: str, old: _Symbol, file_path: str) -> tuple[_Symbol, int, list[str]]:
    """The snippet read at the place of *old*: its symbol, the lines above it, and the lines of the snippet there.

    A method, a list of JSON pairs or the bare body of a class does not parse alone.
    """
    from .chunked_merge import _extract_signature_via_ast
    from .indent import _align_snippet_to_symbol_indent

    node = old.node
    above, below = old.lines[:node.line_start - 1], old.lines[node.line_end:]
    head = old.lines[node.line_start - 1]

    def placed(top: list[str], text: str, end: list[str]) -> tuple[_Symbol, int, list[str]]:
        own = [line + "\n" for line in split_lines(text)]
        found = _Symbol(
            "".join(above + top + own + end + below), file_path, old.language, node.line_start, node.name,
        )
        return found, len(above) + len(top), own

    first = next((i for i, line in enumerate(split_lines(snippet)) if line.strip()), 0)
    alone = placed([], "".join(split_lines_keepends(_align_snippet_to_symbol_indent(snippet, head))[first:]), [])
    if alone[0].node is not None or _indent_width(split_lines(snippet)[first]) <= _indent_width(head):
        return alone
    signature = _extract_signature_via_ast(code, old.language, node.line_start, node.line_end, head)
    end = old.lines[node.line_end - 1]
    closes = node.line_end > node.line_start and _indent_width(end) == _indent_width(head)
    return placed(split_lines_keepends(signature), snippet, [end] if closes else [])


# What makes two members of one name stand beside each other: a getter and a setter, or an overload.
_ACCESSOR = re.compile(r"\b[gs]et\b(?=\s+[\w#$\[])|@[\w.]*\.(?:setter|getter|deleter|register)\b|@[\w.]*overload\b")
# A changed signature is a changed member here. `_REDEFINING_LANGUAGES` is narrower: there a second one runs without
# an error, while in Go, Rust or PHP it does not compile, and TypeScript lists the signatures of an overload.
_ONE_PER_NAME = frozenset({"python", "ruby", "javascript", "typescript", "tsx", "go", "rust", "php", "lua"})


def _twin(child: Member, new: _Symbol, old: _Symbol) -> Member | None:
    """The member of *old* that *child* stands for, or None if *old* has none."""
    from .chunked_merge import _extract_signature_via_ast

    twins, news = (
        [m for m in symbol.members if (m.name, m.kind) == (child.name, child.kind)] for symbol in (old, new)
    )
    if child.kind != "value" and child.name in old.in_blocks:
        raise ValueError(f"'{child.name}' stands inside a block of its own there, not directly in '{old.node.name}'")
    alike = next((m for m in twins if _text(old.lines, m) == _text(new.lines, child)), None)
    if not twins or alike is not None:
        return alike
    if child.kind in ("value", "key"):
        if len(twins) == len(news) == 1:
            return twins[0]
        raise ValueError(f"'{child.name}' is there more than once, so it is not clear which one is meant")

    def header(symbol: _Symbol, member: Member) -> str:
        line = symbol.lines[member.first - 1]
        text = _extract_signature_via_ast("".join(symbol.lines), symbol.language, member.first, member.last, line)
        return " ".join(text.split())

    own = header(new, child)
    same = [m for m in twins if header(old, m) == own]
    if len(same) == 1 and sum(header(new, m) == own for m in news) == 1:
        return same[0]
    beside = {tuple(_ACCESSOR.findall(header(old, m))) for m in twins}
    if not same and (old.language not in _ONE_PER_NAME or tuple(_ACCESSOR.findall(own)) not in beside):
        return None
    if len(twins) == len(news) == 1:
        return twins[0]
    raise ValueError(f"'{child.name}' is there more than once, so it is not clear which one is meant")


def _has_no_effect(child: Member, twin: Member, new: _Symbol, old: _Symbol, own: range) -> bool:
    """Whether *child*, an assignment above the marker that ends the snippet, would only be overwritten by *twin*.

    Then it can only stand for *twin*. A value with a call can be meant for what the call does.
    """
    end = old.lines[old.node.line_end - 1]
    if _indent_width(end) <= _indent_width(old.lines[old.node.line_start - 1]):
        return False  # The text match sees a closing line below the marker and replaces the assignment by itself.
    if child.name == _DOCSTRING:
        return True  # The second one is none.
    lines = [line for line in new.lines[own.start - 1:own.stop - 1] if line.strip()]
    text, below = ([line for _depth, line in _text(s.lines, m)] for s, m in ((new, child), (old, twin)))
    parts = _split_assignment(text[0]) if len(text) == 1 else None
    if parts is None or parts[1] not in ("=", ":=") or "(" in parts[2] or not is_marker_line(lines[-1]):
        return False
    head, before = old.node.line_start, new.lines[own.start - 1:child.first - 1]
    if any(is_marker_line(line) for line in before) or any(
        _reads_own_target(assignment, 0) for assignment in (text, below)
    ):
        return False
    at = head
    for line in before:
        found = [i for i, ln in enumerate(old.lines, 1) if head < i <= old.node.line_end and ln.strip() == line.strip()]
        if line.strip() and found:
            at = max(at, found[-1])
    between = old.lines[at:twin.first - 1] + new.lines[child.last:own.stop - 1]
    names = {parts[0]} | _owners(parts[0])
    return at < twin.first and not any(_mentions(between, name, whole=name != parts[0]) for name in names)


def _bare(new: _Symbol, child: Member, first: int, like: str) -> str:
    """The text of *child* from line *first* on, at the indentation of the line *like*, without the comma behind it."""
    from .indent import _align_snippet_to_symbol_indent

    text = _align_snippet_to_symbol_indent("".join(new.lines[first - 1:child.last]), like).rstrip()
    return text.removesuffix(",") if child.comma else text


def _swapped(old: _Symbol, twin: Member, new: _Symbol, child: Member) -> str:
    """The file with the lines of *child* for those of *twin*."""
    text = _bare(new, child, child.first, old.lines[twin.first - 1]) + ("," if twin.comma else "")
    return "".join(old.lines[:twin.first - 1] + split_lines_keepends(text + "\n") + old.lines[twin.last:])


def _refuse_shared_line(*members: Member) -> None:
    shared = next((m for m in members if m.shares), None)
    if shared is not None:
        raise ValueError(f"'{shared.name}' shares a line with other code, so it cannot be handled beside a keep-marker")


def _lead(symbol: _Symbol, member: Member) -> int:
    """The first of the comment lines right above *member*, or of the member itself."""
    first = symbol.first_line(member)
    ends = [m.last for m in symbol.members if m.last < member.first]
    return max(first, max(ends, default=symbol.node.line_start) + 1)


def _inserted(child: Member, new: _Symbol, old: _Symbol, own: range) -> str:
    """The file with the new member *child* beside the member that the snippet has next to it."""
    def marked(first: int, last: int) -> bool:
        return any(is_marker_line(line) for line in new.lines[first - 1:last])

    def blank(lines: list[str]) -> list[str]:
        """The blank lines that the snippet has there, or else those between two methods of the file."""
        given = [line for line in lines if not line.strip()]
        if given or child.kind in ("value", "key"):
            return given
        blocks = [m for m in old.members if m.kind == child.kind]
        for upper, lower in pairwise(blocks):
            between = [line for line in old.lines[upper.last:lower.first - 1] if not line.strip()]
            if between:
                return between
        return []

    given = [m for m in new.members if m.first in own]
    at, lead = given.index(child), _lead(new, child)
    above = given[at - 1] if at and not marked(given[at - 1].last + 1, lead) else None
    beside = _twin(above, new, old) if above else None
    below, following = None, child
    for before, following in pairwise(given[at:]):
        if marked(before.last + 1, following.first - 1):
            break
        if below := _twin(following, new, old):
            break
    marker_above, marker_below = marked(own.start, lead - 1), marked(child.last + 1, own.stop - 1)
    place = None  # The member of the file that the new one goes below; else it goes above *below*,
    top = None  # or below this line, at the top of the symbol.
    if beside is not None:
        place, gap = beside, blank(new.lines[above.last:lead - 1])
    elif below is not None:
        gap = blank(new.lines[child.last:following.first - 1])
    elif not old.members and marker_above != marker_below:  # only lines that are no member, such as `pass`
        closes = _indent_width(old.lines[old.node.line_end - 1]) <= _indent_width(old.lines[old.node.line_start - 1])
        lines, at = list(old.lines), old.head_end() if marker_below else old.node.line_end - closes
        lines[at:at] = split_lines_keepends(_bare(new, child, lead, new.lines[lead - 1]) + "\n")
        return "".join(lines)
    elif marker_above and not marker_below:
        place, gap = old.members[-1], blank(new.lines[lead - 2:lead - 1])
    elif marker_below and not marker_above:
        below, gap = old.members[0], blank(new.lines[child.last:child.last + 1])
        top = old.head_end() if child.name == _DOCSTRING or below.name != _DOCSTRING else below.last
    else:
        raise ValueError(f"'{child.name}' is new and stands between two keep-markers, so its place is not clear")
    _refuse_shared_line(child, place or below)
    text, lines = _bare(new, child, lead, old.lines[(place or below).first - 1]), list(old.lines)
    if place is None:
        start = _lead(old, below) - 1 if top is None else top
        while top is not None and start < len(lines) and not lines[start].strip():
            start += 1
        lines[start:start] = [*split_lines_keepends(text + ("," if old.separated else "") + "\n"), *gap]
        return "".join(lines)
    end = lines[place.last - 1]
    if place.comma:
        text += ","
    elif old.separated:
        lines[place.last - 1] = end.rstrip() + "," + end[len(end.rstrip()):]
    if not lines[place.last - 1].endswith(("\n", "\r")):
        lines[place.last - 1] += "\n"
    lines[place.last:place.last] = [*gap, *split_lines_keepends(text + "\n")]
    return "".join(lines)


def _one_step(
    code: str, snippet: str, target, symbol: str, file_path: str, language: str,
    edit: Callable[[str, str, str], str],
) -> tuple[str, str] | None:
    """One changed or new member put in its place, or None when all of them are there."""
    from .chunked_merge import _leaves_lines_out

    old = _Symbol(code, file_path, language, target.line_start, target.name)
    if old.node is None:
        return None
    new, above, own_lines = _in_the_file(code, snippet, old, file_path)
    if new.node is None:
        return None
    own = range(above + 1, above + len(own_lines) + 1)
    in_function = target.kind in _FUNCTION_KINDS
    children = [m for m in new.members if m.first in own and m.last in own and (m.kind == "value" or not in_function)]
    for child in children:
        if in_function and sum(m.name == child.name for m in old.members + children) != 2:
            continue  # An assignment of its own beside several others.
        twin = _twin(child, new, old)
        if twin is None or _text(old.lines, twin) == _text(new.lines, child):
            continue
        if in_function and not _has_no_effect(child, twin, new, old, own):
            continue
        _refuse_shared_line(child, twin)
        text = "".join(new.lines[child.first - 1:child.last])
        partial = has_marker(text)
        several = child.kind == "value" or sum(m.name == child.name for m in old.members) > 1
        if several and partial:
            raise ValueError(f"'{child.name}' has a keep-marker of its own. Change it with an edit of its own")
        if several and child.kind == "class":  # no name tells `edit` which one, so its methods cannot be compared
            raise ValueError(f"the class '{child.name}' is there more than once. Change it with `--lines FROM:TO`")
        # The number of lines says nothing about the methods of a nested class: `edit` compares those.
        if several or not (
            partial or child.kind == "class" or _leaves_lines_out("".join(old.lines[twin.first - 1:twin.last]), text)
        ):
            result = _swapped(old, twin, new, child)
        else:
            result = edit(code, f"{symbol}.{child.name}", _bare(new, child, child.first, text) + "\n")
        lines = split_lines_keepends(result)
        now = lines[twin.first - 1:twin.last + len(lines) - len(old.lines)]
        own_lines[child.first - above - 1:child.last - above] = now
        return result, "".join(own_lines)
    if in_function:
        return None
    for child in children:
        if _twin(child, new, old) is None:
            if has_marker("".join(new.lines[child.first - 1:child.last])):
                raise ValueError(f"'{child.name}' is new and has a keep-marker, but there is nothing to keep")
            return _inserted(child, new, old, own), snippet
    return None


def _rest(code: str, snippet: str, target, file_path: str, language: str) -> tuple[str, ...]:
    """The snippets that place the other lines, after the members are in the file. None if there are no others."""
    from .chunked_merge import _extract_signature_via_ast

    old = _Symbol(code, file_path, language, target.line_start, target.name)
    new, above, own_lines = _in_the_file(code, snippet, old, file_path)
    own = range(above + 1, above + len(own_lines) + 1)
    placed = []  # The members of the snippet with their place in the file.
    for child in new.members:
        twin = next((
            m for m in old.members
            if (m.name, m.kind) == (child.name, child.kind) and _text(old.lines, m) == _text(new.lines, child)
        ), None)
        if twin is not None and child.first in own:
            placed.append((child, twin))
    given = {m.name for m in new.members}
    for (child, twin), (following, after) in pairwise(placed):
        if target.kind in _FUNCTION_KINDS or any(is_marker_line(ln) for ln in new.lines[child.last:following.first - 1]):
            continue
        left_out = [m.name for m in old.members if twin.last < m.first and m.last < after.first]
        if missing := next((name for name in left_out if name not in given), None):
            raise ValueError(
                f"the snippet leaves out '{missing}' between '{child.name}' and '{following.name}'. To keep it, put a "
                f"keep-marker there"
            )
    node = old.node
    head = _extract_signature_via_ast(code, language, node.line_start, node.line_end, old.lines[node.line_start - 1])
    known = {line.strip() for line in split_lines(head)} | {old.lines[node.line_end - 1].strip().rstrip(",;"), ""}
    inside: set[int] = set()
    for child, twin in placed:
        first = _lead(new, child)
        lead = [line.strip() for line in new.lines[first - 1:child.first - 1]]
        there = [line.strip() for line in old.lines[_lead(old, twin) - 1:twin.first - 1]]
        inside.update(range(first if there[len(there) - len(lead):] == lead else child.first, child.last + 1))
    others = [line for number, line in enumerate(own_lines, above + 1) if number not in inside]

    def says_nothing(line: str) -> bool:
        return is_marker_line(line) or bool({line.strip(), line.strip().rstrip(",;")} & known)

    if all(says_nothing(line) for line in others):
        return ()
    rest = "".join(others)
    if placed:
        child, twin = placed[0]
        at = child.first - above - 1
        # Lines of the file above the first member, such as a docstring, are kept, so new lines go beside the member.
        if all(says_nothing(ln) and not is_marker_line(ln) for ln in own_lines[:at]) and twin.first > node.line_start + 1:
            indent = old.lines[twin.first - 1][:_width(old.lines[twin.first - 1])]
            own_lines.insert(at, f"{indent}{_CANONICAL_HASH_MARKER}\n")
    return "".join(own_lines), rest


def member_fault(symbol: str, fault: str) -> str:
    return (
        f"the snippet for '{symbol}' cannot be placed beside its keep-marker: {fault.rstrip('.')}. Give the members in the order of "
        f"the file, or send one edit for each member, with '{symbol}.<member>' as its target"
    )


def fault_of(
    edited: str, original: str, snippet: str, target: ASTNode, nodes: list, file_path: str, language: str | None,
) -> str | None:
    """What is wrong with the members of *target* after the text match placed a snippet with a keep-marker."""
    if language is None or target.kind in _FUNCTION_KINDS or not has_marker(snippet):
        return None
    part = Part.around(original, target, nodes, file_path, language)
    edited, original, target = part.of(edited), part.code, part.target
    got = _Symbol(edited, file_path, language, target.line_start, target.name)
    old = _Symbol(original, file_path, language, target.line_start, target.name)
    if got.node is None or old.node is None:
        return None
    if got.node.kind == "class":
        from .chunked_merge import _misplaced_member

        before, after = ("".join(s.lines[s.node.line_start - 1:s.node.line_end]) for s in (old, got))
        if (misplaced := _misplaced_member(before, after, snippet, language)) is not None:
            return misplaced
    new, above, own_lines = _in_the_file(original, snippet, old, file_path)
    given = [m for m in new.members if above < m.first and m.last <= above + len(own_lines)]
    for child in given:
        text = _text(new.lines, child)
        alike = [_text(got.lines, m) for m in got.members if (m.name, m.kind) == (child.name, child.kind)]
        if not any(is_marker_line(line) for _depth, line in text) and text not in alike:
            return f"'{child.name}' would not be there as the snippet gives it"
    for member in got.members:
        if member.kind not in ("key", "value"):
            continue
        counts = [sum(m.name == member.name for m in group) for group in (got.members, old.members, given)]
        if counts[0] > max(counts[1:]):
            return f"'{member.name}' would be there twice"
    return None
