"""AST data types and retrieval via tldr structure/extract.

Provides the ASTNode dataclass and functions to get AST maps from files
using tldr's structure and extract commands.
"""

from __future__ import annotations

import functools
import json
import re
from collections.abc import Callable
from dataclasses import dataclass, field, replace

from ..split_join import split_lines, split_lines_keepends
from ..tldr_process import run_tldr, why_no_answer
from .surroundings import Surroundings


@dataclass
class ASTNode:
    """A function, method, or class from the AST map."""
    name: str
    kind: str  # "function", "method", "class", "interface", etc.
    line_start: int
    line_end: int
    signature: str
    parent: str | None = None  # parent class name (from tldr extract)
    # Set by the in-memory walk for classes and functions: byte columns of the
    # first character and after the last one. None is the start or end of the line.
    start_col: int | None = None
    end_col: int | None = None
    word: str = ""  # the word before the name of a class: `class`, `struct`, `impl`
    name_line: int | None = None  # the line of that name, below any decorators
    end_known: bool = True  # False: *line_end* is only the line of the name (issue #178)
    # What a definition without a *parent* belongs to: the type of a Go method, ``N.K`` of ``void N::K::go()``, a Rust
    # module, a namespace. "?" when that has no name. None for one at the top of the file (issues #143, #188).
    owner: str | None = None
    # *parent* is no symbol but a word before the name, as in Terraform: ``aws_vpc`` of ``resource "aws_vpc" "main"``.
    parent_is_label: bool = False
    # A new neighbour goes below this line, where that is not *line_end*: a tag below a Markdown section closes what is
    # around it (issue #240).
    below_line: int | None = None
    head_end: int | None = None  # the last line of an underlined Markdown heading (issue #249)
    # Where the in-memory walk found the symbol: the bytes of its first character and behind its last one.
    span: tuple[int, int] | None = field(default=None, compare=False)

    @property
    def insert_line(self) -> int:
        return self.below_line or self.line_end

    @property
    def head_lines(self) -> int:
        """How many lines name the symbol: a heading and its underline are more than one (issue #249)."""
        return self.head_end - self.line_start + 1 if self.head_end else 1


@dataclass
class ChunkRegion:
    """A region of the file to extract and merge."""
    start_line: int  # 1-indexed, inclusive
    end_line: int     # 1-indexed, inclusive
    matched_nodes: list[str]  # names of AST nodes in this region


@dataclass
class ChunkedMergeResult:
    """Result of a chunked merge operation."""
    merged_code: str
    parse_valid: bool
    chunks_used: int
    chunk_regions: list[tuple[int, int]]  # (start, end) of each chunk
    model_tokens: int
    latency_ms: float
    chunks_rejected: int = 0  # chunks rejected due to hallucination
    # Step A2: validation-retry attempts consumed by the unified
    # retry-until-valid loop (merge attempts beyond the first per merge
    # site — whole-file counts as one site, each chunk as one). 0 for
    # deterministic paths and first-attempt successes.
    retries: int = 0
    # Issue #24 (defect C): the rejection CATEGORIES the exhausted merge
    # saw ("parse" / "faithfulness" / "truncation" / "trait" / "attribute"),
    # so the shared write-gate refusal can branch its advice: an all-
    # faithfulness exhaustion is a content-fidelity refusal (the caller
    # should use the deterministic primitives), not a size problem.
    rejection_categories: tuple[str, ...] = ()
    # Issue #105: what a whole-symbol swap removed, for the caller to print
    # after its success message. Starts with a newline when not empty.
    note: str = ""


@dataclass
class BatchEdit:
    """A single edit operation in a batch. Extensible — add any number to a list."""
    snippet: str
    after: str | None = None
    replace: str | None = None
    preserve_siblings: bool = False
    """When True with `replace=ClassName`: carry over any named sibling
    members (methods, nested classes) that exist in the original class
    but aren't mentioned in the snippet. Lets you edit a subset of a
    class's members without enumerating the rest. No-op without `replace`."""


BATCH_EDIT_KEYS = ("snippet", "after", "replace", "preserve_siblings")


def batch_edit_key_error(entry: dict) -> str | None:
    """Name what is wrong with the keys of a batch entry, or None.

    An unknown key used to be dropped, so {"lines": "3:3"} became an untargeted
    edit that the model applied to unrelated lines (issue 63). A blank or falsy
    "after" or "replace" was read as omitted, with the same result (issue 88);
    JSON null still means omitted.
    """
    unknown = sorted(str(key) for key in entry if key not in BATCH_EDIT_KEYS)
    if unknown:
        hint = " For a line range use: fastedit edit FILE --lines FROM:TO." if "lines" in unknown else ""
        return f"unknown key(s): {', '.join(unknown)}. Allowed keys: {', '.join(BATCH_EDIT_KEYS)}.{hint}"
    for key in ("after", "replace"):
        value = entry.get(key)
        if value is not None and not (isinstance(value, str) and value.strip()):
            return f"'{key}' needs a non-blank symbol name; leave the key out if it is not meant."
    return None


@dataclass
class DeleteResult:
    """Result of a deterministic symbol deletion."""
    merged_code: str
    parse_valid: bool
    deleted_symbol: str
    deleted_kind: str  # "function", "method", "class", etc.
    deleted_lines: tuple[int, int]  # (start, end) that were removed
    lines_removed: int
    note: str = ""  # that comments or attributes above the symbol left with it


@dataclass
class MoveResult:
    """Result of a deterministic symbol move."""
    merged_code: str
    parse_valid: bool
    moved_symbol: str
    moved_kind: str
    from_lines: tuple[int, int]  # original position
    after_symbol: str
    new_lines: tuple[int, int]   # new position after move
    note: str = ""  # that comments or attributes above the symbol moved with it


def get_ast_map_from_source(
    source_code: str,
    file_path: str,
    language: str | None = None,
) -> list[ASTNode]:
    """In-memory AST map using tree-sitter directly. No disk read, no daemon.

    Unlike :func:`get_ast_map`, which shells out to ``tldr structure`` and
    is subject to the daemon's salsa-cache invalidation race (stale line
    numbers after a recent write), this function parses ``source_code`` in
    process via tree-sitter — the authoritative view for any edit
    pipeline that already has the source text in hand.

    The returned list mirrors what ``tldr structure`` produces: top-level
    functions, classes (with methods nested as separate nodes whose
    ``parent`` points to the enclosing class), and top-level constants
    (Rust ``const``, TS/JS ``const``/``let``, etc — whatever a
    ``replace=`` or ``after=`` edit might legitimately target).

    B3: data/config/markup formats get symbols too, from the declarative
    per-format spec table ``_FORMAT_SYMBOL_SPECS`` (html elements with an
    id, XML elements, markdown sections, JSON/YAML keys, CSS rule sets,
    TOML tables, SQL CREATE objects, Dockerfile stages, bash functions).
    The per-format semantics are documented on that table.

    Args:
        source_code: Full source text to parse. Takes precedence over disk.
        file_path: Used only for extension-based language detection.
        language: B3 explicit language hint, consulted when the file's
            suffix does not resolve. The all-grammars extra languages
            (lua, scala, graphql, ...) are deliberately extension-unwired,
            so a caller that KNOWS the language (the pipeline threads the
            caller's ``language=`` through) can still get symbol anchoring
            — the same "resolve when requested explicitly" contract the
            grammar resolver honors. Wins over suffix detection when both
            resolve (the caller's explicit statement is authoritative).

    Returns:
        A list of :class:`ASTNode` matching :func:`get_ast_map`'s shape.
        Empty list if the language is unsupported or parsing fails.
    """
    from ..data_gen.ast_analyzer import (
        PATHOLOGICAL_RECOVERY_GRAMMARS,
        bounded_parse_diagnostics,
        canonical_language_name,
        declared_name,
        detect_language,
        parse_code,
    )
    from ..split_join import normalize_bare_cr_for_ast

    # The parser does not take a bare CR for a line end (issue #124).
    source_code = normalize_bare_cr_for_ast(source_code)
    if language is not None:
        language = canonical_language_name(language)
    else:
        language = detect_language(file_path)
    if language is None:
        return []

    try:
        if language in PATHOLOGICAL_RECOVERY_GRAMMARS:
            # Step G1a: guarded grammar — parse under the watchdog's hard
            # subprocess deadline first. A wedged error recovery (the
            # measured cobol behavior: invalid input loops forever) raises
            # ParseWatchdogTimeout — a RuntimeError, caught below — and
            # yields the SAME empty map an unresolvable grammar gets; it
            # must never hang the pipeline. Healthy input falls through to
            # the normal in-process parse (0.0s measured); the probe costs
            # one bounded subprocess parse, the price of a bounded verdict.
            bounded_parse_diagnostics(source_code, language)
        tree = parse_code(source_code, language)
    except (ValueError, RuntimeError, ImportError):
        return []

    source_bytes = source_code.encode("utf-8")
    root = tree.root_node
    if language in _PIECES_NEED_THEIR_CONTAINER and root.has_error:
        # A binding of Nix is no file. Read as one, it would give the names inside of it (issue #198).
        prefix, suffix = _MEMBER_SNIPPET_CONTAINERS[language]
        whole = prefix + source_code + suffix
        if not parse_code(whole, language).root_node.has_error:
            shift, width = prefix.count("\n"), len(prefix.encode())
            return [
                replace(
                    n, line_start=n.line_start - shift, line_end=n.line_end - shift,
                    span=n.span and (n.span[0] - width, n.span[1] - width),
                )
                for n in get_ast_map_from_source(whole, file_path, language) or []
            ]

    # Step D2 stress: the split-lines view the trailing-blank trim below
    # scans (one O(lines) pass, shared by every trimmed symbol span).
    trim_lines: list[str] | None = None
    surroundings: Surroundings | None = None

    nodes: list[ASTNode] = []
    seen_keys: set[tuple[int, int, str]] = set()

    def _identifier_text(node) -> str:
        """Extract the name identifier for a definition node."""
        if language in _NAME_FINDERS:
            return _NAME_FINDERS[language](node, source_bytes)
        # Tree-sitter conventional `name` field — works for most.
        name_child = node.child_by_field_name("name")
        if name_child is not None:
            return source_bytes[name_child.start_byte:name_child.end_byte].decode(
                "utf-8", errors="replace",
            )
        if declared := declared_name(node, source_bytes):
            return declared
        # Fallback: scan for common identifier node types.
        for child in node.children:
            if child.type in (
                "identifier", "type_identifier", "property_identifier",
                "field_identifier", "constant", "scoped_identifier",
            ):
                return source_bytes[child.start_byte:child.end_byte].decode(
                    "utf-8", errors="replace",
                )
        return ""

    def _extended_type(node) -> str:
        """The type whose methods a definition without a name holds: ``C`` for the Rust ``impl<T> C<T>`` (issue #192).

        The definition itself gets no name, or ``C`` would mean both the struct and the impl.
        """
        words = _WORDS_THAT_EXTEND_A_TYPE.get(language, ())
        extended = node.child_by_field_name("type") if any(c.type in words for c in node.children) else None
        while extended is not None and extended.type == "generic_type":
            extended = extended.child_by_field_name("type")
        if extended is not None and extended.type == "scoped_type_identifier":
            extended = extended.child_by_field_name("name")
        return _node_text(extended, source_bytes) if extended is not None and extended.type == "type_identifier" else ""

    def _definition(node) -> tuple[str, int | None]:
        """The word before the name of a class, and the line of the name.

        A Rust `struct` and an `impl` are both a class here.
        """
        name = node.child_by_field_name("name") or next(
            (c for c in node.children if c.type in ("identifier", "type_identifier", "constant")),
            None,
        )
        if name is None:
            return "", None
        # The keyword is a bare token; modifiers and attributes are named nodes.
        words = [
            c.type for c in node.children
            if c.start_byte < name.start_byte and not c.is_named and c.type.isalpha()
        ]
        return words[-1] if words else "", name.start_point[0] + 1

    def _add(
        name: str, kind: str, start: int, end: int, parent: str | None, node=None,
        definition: tuple[str, int | None] = ("", None), doubtful: bool = False, labelled: bool = False,
        below_line: int | None = None, span: tuple[int, int] | None = None, head_end: int | None = None,
    ) -> None:
        if not name or name == "<anonymous>":
            return
        key = (start, end, name)
        if key in seen_keys:
            return
        seen_keys.add(key)
        if span is None and node is not None:
            span = (node.start_byte, node.end_byte)
        nodes.append(ASTNode(
            name=name, kind=kind,
            line_start=start, line_end=end,
            signature="", parent=parent,
            start_col=node.start_point[1] if node is not None else None,
            end_col=(node.end_point[1] or None) if node is not None and node.end_point[0] + 1 == end else None,
            word=definition[0],
            name_line=definition[1],
            owner=_owner_of(node) if parent is None and node is not None else None,
            parent_is_label=labelled,
            below_line=below_line, span=span,
            head_end=head_end,
            end_known=not doubtful and (node is None or language not in _MISREADS_VALID_CODE or not _is_misread(node, end)),
        ))

    @functools.cache
    def lines_of_the_file() -> list[bytes]:
        return source_bytes.split(b"\n")  # once for all symbols (issue #233)

    def _is_misread(node, end: int) -> bool:
        """Whether the file has an error and the last line of *node* stands deeper than its first one, or one before it as far left.

        A line that goes on with the first one, as `) {` does, does not count. A definition by `=` has no closing line, so its
        last one can stand deeper.
        """
        if not root.has_error:
            return False
        first, *below = lines_of_the_file()[node.start_point[0]:end]
        below = [line for line in below if line.strip()]
        level = len(first) - len(first.lstrip())  # not where the node starts: `@inline function f()`
        at_its_level = [len(line) - len(line.lstrip()) <= level and line.lstrip()[:1] not in b"){" for line in below]
        return bool(below) and (any(at_its_level[:-1]) or not (at_its_level[-1] or node.type == "assignment"))

    def _line_end(node) -> int:
        """1-indexed last line of ``node`` (B3 end-point rule).

        tree-sitter's ``end_point`` sits AFTER the last byte. A node whose
        last byte is a newline — markdown sections, TOML tables and YAML
        block values swallow the blank line(s) before the next construct —
        lands its end_point at column 0 of the NEXT row, so the naive
        ``end_point[0] + 1`` reports one line PAST the node and a delete or
        insert-after spliced from that span eats (or lands inside) the
        following block. When the end column is 0 the node's real last line
        is the row before the end point; otherwise the last byte sits on
        the end row itself.
        """
        end_row, end_col = node.end_point
        # A Scala body without braces ends at the first word of the next definition: only blanks stand before its end on that
        # row. Then the last part that belongs to the node counts, not a comment that stands as far left as the node (issue #198).
        level = node.start_point[1]
        while (end_col or not format_spec) and not source_bytes[node.end_byte - end_col:node.end_byte].strip():
            inner = next((
                c for c in reversed(node.children)
                if source_bytes[c.start_byte:c.end_byte].strip() and not ("comment" in c.type and c.start_point[1] <= level)
            ), None)
            if inner is None:
                break
            node = inner
            end_row, end_col = node.end_point
        return end_row if end_col == 0 else end_row + 1

    func_types = _FUNCTION_LIKE_NODE_TYPES.get(language, set())
    class_types = _CLASS_LIKE_NODE_TYPES.get(language, set())
    named_types = _TYPES_NAMED_BY_A_CONSTANT.get(language, {})
    const_types = _CONST_LIKE_NODE_TYPES.get(language, set())
    format_spec = _FORMAT_SYMBOL_SPECS.get(language)
    call_spec = _CALL_SYMBOL_SPECS.get(language)
    import_node_types = _IMPORT_BLOCK_NODE_TYPES.get(language, set())
    import_spans: list[tuple[int, int]] = []
    call_name_counts: dict[str, int] = {}

    def _walk(node, parent_class: str | None) -> None:
        nonlocal trim_lines, surroundings
        nt = node.type

        # B3: data/config/markup formats — one declarative spec per
        # language (see _FORMAT_SYMBOL_SPECS for the per-format symbol
        # semantics). A matched node is added under its spec's kind and,
        # when the spec nests symbols, its children are walked with the
        # symbol as parent so dotted qualification can disambiguate
        # repeats.
        if format_spec is not None and nt in format_spec.node_types:
            name = format_spec.extract(node, language, source_bytes)
            start = node.start_point[0] + 1
            end = _line_end(node)
            below = node.next_named_sibling if format_spec.holds_what_follows else None
            while below is not None and below.type not in format_spec.node_types:
                if below.type != "comment":
                    end = _line_end(below)
                below = below.next_named_sibling
            if format_spec.trim_trailing_blank_lines:
                if trim_lines is None:
                    trim_lines = split_lines(source_code)
                while end > start and not trim_lines[end - 1].strip():
                    end -= 1
            by_text = below_line = None
            if format_spec.last_line_by_text:
                trim_lines = trim_lines or split_lines(source_code)
                by_text = format_spec.last_line_by_text(trim_lines, start)
            if format_spec.reaches_the_next:
                if surroundings is None:
                    surroundings = Surroundings(source_code, language, root)
                end, below_line = surroundings.tags_apart(start, end)
                end = surroundings.last_line(start, end, format_spec.deeper_inside)
            _add(
                name,
                format_spec.kind_by_node.get(nt, format_spec.kind),
                start, end, format_spec.owner(node, source_bytes) if format_spec.owner else parent_class,
                doubtful=by_text is not None and by_text != end, labelled=format_spec.owner is not None,
                below_line=below_line, head_end=getattr(node, "head_end", None),
                # A section put together here has no bytes in the tree; its lines are all its own (issue #249).
                span=(node.start_byte, node.end_byte) if hasattr(node, "start_byte") else None,
            )
            if format_spec.recurse:
                for child in node.children:
                    _walk(child, name if name else parent_class)
            return

        # Python: decorated_definition wraps the real definition. Use its
        # span (which covers the decorators) and the inner definition's name.
        if language == "python" and nt == "decorated_definition":
            inner = None
            for child in node.children:
                if child.type in ("function_definition", "class_definition"):
                    inner = child
                    break
            if inner is not None:
                name = _identifier_text(inner)
                start = node.start_point[0] + 1
                end = _line_end(node)
                if inner.type == "class_definition":
                    _add(name, "class", start, end, parent_class, node, _definition(inner))
                    # Recurse inside the class body looking for methods.
                    for child in inner.children:
                        _walk(child, name)
                else:
                    kind = "method" if parent_class else "function"
                    _add(name, kind, start, end, parent_class, node)
                return

        # Elixir: def/defp/defmacro live on `call` nodes — defer to the
        # existing elixir helpers for accurate detection.
        if language == "elixir" and nt == "call":
            from ..data_gen.ast_analyzer import (
                _elixir_definition_name,
                _is_elixir_function_node,
                _is_elixir_module_node,
            )
            if _is_elixir_module_node(node, source_bytes):
                name = _elixir_definition_name(node, source_bytes)
                start = node.start_point[0] + 1
                end = _line_end(node)
                _add(name, "class", start, end, parent_class, node)
                for child in node.children:
                    _walk(child, name)
                return
            if _is_elixir_function_node(node, source_bytes):
                name = _elixir_definition_name(node, source_bytes)
                start = node.start_point[0] + 1
                end = _line_end(node)
                kind = "method" if parent_class else "function"
                _add(name, kind, start, end, parent_class, node)
                return
            # Other `call` (e.g. import) — don't descend.
            return

        if nt in class_types and not (
            # In a class, `struct stat st;` only mentions a type (issue #115).
            # At the top level, a forward declaration stays a symbol.
            parent_class is not None
            and nt in _CLASS_NODE_TYPES_WITH_BODY.get(language, set())
            and node.child_by_field_name("body") is None
        ):
            if part_types := _CLASS_PART_NODE_TYPES.get(language, {}).get(nt):
                parts = [child for child in node.children if child.type in part_types]
                grouped = any(child.type == "(" for child in node.children)
                for part in parts:
                    whole = part if grouped else node
                    _add(
                        _identifier_text(part), "class", whole.start_point[0] + 1, _line_end(whole), parent_class,
                        whole, _definition(part),
                    )
                return
            name = _identifier_text(node)
            start = node.start_point[0] + 1
            end = _line_end(node)
            _add(name, "class", start, end, parent_class, node, _definition(node))
            # Recurse into this class's body so methods/nested classes
            # get populated with parent=<class name>. What an anonymous
            # `struct { ... } x;` holds belongs to the class around it (issue #120).
            for child in node.children:
                _walk(child, name or _extended_type(node) or parent_class or "")
            return

        held = next((c for c in node.children if c.type in named_types[nt]), None) if nt in named_types else None
        if held is not None:
            name = _identifier_text(node)
            _add(name, "class", node.start_point[0] + 1, _line_end(node), parent_class, node)
            for child in held.children:
                _walk(child, name)
            return

        if nt in func_types:
            if nt in _FUNCTION_NODE_TYPES_WITH_BODY.get(language, ()) and node.child_by_field_name("body") is None:
                return
            name = _identifier_text(node)
            start = node.start_point[0] + 1
            end = _line_end(node)
            kind = "method" if parent_class else "function"
            _add(name, kind, start, end, parent_class, node)
            # Don't recurse into function bodies looking for more defs
            # (rare; top-level entity enumeration is what callers want).
            return

        if nt in const_types:
            name = _const_name(node, language, source_bytes)
            if name:
                start = node.start_point[0] + 1
                end = _line_end(node)
                _add(name, "constant", start, end, parent_class, span=(node.start_byte, node.end_byte))
            for child in node.children:  # `class C { ... } first;` defines the class too (issue #120)
                if child.type in _CLASS_NODE_TYPES_WITH_BODY.get(language, set()) and all(
                    child.child_by_field_name(part) for part in ("name", "body")
                ):
                    _walk(child, parent_class)
            return

        # Issue #5: call-expression symbols — jest/vitest it()/test()/
        # describe() blocks, named the way the tldr structure pass already
        # prints them so read, resolve, and the error suggestions share one
        # vocabulary. Same-named calls get the daemon's #N suffix in file
        # order (the second `it("same")` prints as `it:same#2`), and the
        # matched call is walked with the symbol as parent so nested blocks
        # qualify (describe > it).
        if call_spec is not None and nt in call_spec.node_types:
            call_name = _call_symbol_name(node, call_spec, source_bytes)
            if call_name:
                call_name_counts[call_name] = call_name_counts.get(call_name, 0) + 1
                display = call_name
                if call_name_counts[call_name] > 1:
                    display = f"{call_name}#{call_name_counts[call_name]}"
                _add(
                    display,
                    call_spec.kind,
                    node.start_point[0] + 1,
                    _line_end(node),
                    parent_class,
                    span=(node.start_byte, node.end_byte),
                )
                for child in node.children:
                    _walk(child, display)
                return

        # Issue #5: collect the file's import statements; after the walk the
        # leading run becomes the one `imports` pseudo-symbol.
        if nt in import_node_types:
            # Only imports at the top level of the file count: a line below one in an `if` or `try` would be part of
            # that block (issue #248). A file with a syntax error can hold them in an ERROR node.
            if node.parent == root or node.parent.type == "ERROR" and not node.start_point[1]:
                import_spans.append((node.start_point[0] + 1, _line_end(node), node.start_byte, node.end_byte))
            return

        # Recurse structurally — needed for wrappers like TS
        # `export_statement` / `lexical_declaration` that contain the
        # actual definition one level down.
        for child in node.children:
            _walk(child, parent_class)

    own = format_spec.own_sections(source_code, root) if format_spec and format_spec.own_sections else None
    for top_child in root.children if own is None else own:
        _walk(top_child, None)

    # Issue #5: the LEADING import run becomes one pseudo-symbol named
    # `imports` — the --after-imports anchor and read's import-block row.
    # An import that starts at or after the first listed symbol (a deferred
    # import inside a function body) is layout, not part of the block.
    if import_spans:
        first_symbol_line = min(
            (n.line_start for n in nodes), default=None,
        )
        leading = [
            span for span in import_spans
            if first_symbol_line is None or span[0] < first_symbol_line
        ]
        if leading:
            _add(
                _IMPORTS_SYMBOL_NAME,
                _IMPORTS_SYMBOL_KIND,
                min(span[0] for span in leading),
                max(span[1] for span in leading),
                None,
                span=(leading[0][2], leading[-1][3]),
            )

    nodes.sort(key=lambda n: n.line_start)
    return nodes


# Function-like tree-sitter node types per language. Kept local to avoid
# import-time coupling with snippet_analysis (which has its own map).
_FUNCTION_LIKE_NODE_TYPES: dict[str, set[str]] = {
    "python": {"function_definition", "decorated_definition"},
    "javascript": {
        "function_declaration", "method_definition",
        "generator_function_declaration",
    },
    "typescript": {
        "function_declaration", "method_definition", "method_signature",
    },
    "tsx": {
        "function_declaration", "method_definition", "method_signature",
    },
    "rust": {"function_item"},
    "go": {"function_declaration", "method_declaration"},
    "java": {"method_declaration", "constructor_declaration"},
    "c": {"function_definition"},
    "cpp": {"function_definition"},
    "ruby": {"method", "singleton_method"},
    "swift": {"function_declaration", "initializer_declaration"},
    "kotlin": {"function_declaration"},
    "c_sharp": {
        "method_declaration", "constructor_declaration",
        # B3: a bare C# method (as the direct-swap snippet parse sees it)
        # is a top-level local function in this grammar. Real local
        # functions inside method bodies are never reached — the walker
        # stops at the enclosing method — so this extra kind only serves
        # top-level functions and snippet parses, which is exactly what
        # the direct-swap gate needs.
        "local_function_statement",
    },
    "php": {"function_definition", "method_declaration"},
    "elixir": {"call"},
    # B3: shell functions are the addressable symbols of a bash script
    # (the `name` field is conventional). Variable assignments are
    # deliberately not symbols — see _FORMAT_SYMBOL_SPECS notes.
    "bash": {"function_definition"},
    # B3: all-grammars extra languages sampled by the golden matrix. The
    # grammar resolver serves them on every install that has the extra;
    # these rows give their functions symbol semantics so `after=` /
    # `replace=` anchor on real definitions.
    "lua": {"function_declaration", "function_definition"},
    "scala": {"function_definition"},
    "perl": {"subroutine_declaration_statement", "method_declaration_statement"},
    "zig": {"function_declaration"},
    "julia": {"function_definition", "macro_definition", "assignment"},
}

# Languages whose grammar misreads some valid code, so that a definition can end far from its last line: 6 of 31,625 subs in
# the Perl files of macOS, 1 of 16,268 symbols in the library of Zig, and 2 Julia types with a `const` field. The error can
# stand far below the definition. When a file has one and the lines of a symbol look as if it ended elsewhere, it is refused
# by its name, as one without a known end.
_MISREADS_VALID_CODE = frozenset({"perl", "zig", "julia"})

# Function-like node types that without a body only announce the function: `sub copy;` in Perl. The definition is the symbol.
_FUNCTION_NODE_TYPES_WITH_BODY: dict[str, set[str]] = {
    "perl": {"subroutine_declaration_statement", "method_declaration_statement"},
}

# Types without a name of their own, which the constant that holds them names: `const S = struct { ... };` in Zig.
_TYPES_NAMED_BY_A_CONSTANT: dict[str, dict[str, frozenset[str]]] = {
    "zig": {"variable_declaration": frozenset({"struct_declaration", "enum_declaration", "union_declaration", "opaque_declaration"})},
}

# Class-like tree-sitter node types per language.
_CLASS_LIKE_NODE_TYPES: dict[str, set[str]] = {
    "python": {"class_definition"},
    "javascript": {"class_declaration"},
    "typescript": {
        "class_declaration", "interface_declaration", "type_alias_declaration",
    },
    "tsx": {
        "class_declaration", "interface_declaration", "type_alias_declaration",
    },
    "rust": {"struct_item", "enum_item", "trait_item", "impl_item", "union_item"},
    "go": {"type_declaration"},
    "java": {"class_declaration", "interface_declaration", "enum_declaration", "record_declaration"},
    "c": {"struct_specifier", "enum_specifier", "union_specifier"},
    "cpp": {"class_specifier", "struct_specifier", "enum_specifier", "union_specifier"},
    "ruby": {"class", "module"},
    "swift": {"class_declaration", "struct_declaration", "protocol_declaration"},
    "kotlin": {
        "class_declaration", "object_declaration",
    },
    "c_sharp": {
        "class_declaration", "interface_declaration", "struct_declaration",
        "enum_declaration", "record_declaration",
    },
    "php": {
        "class_declaration", "interface_declaration", "trait_declaration",
    },
    "elixir": {"call"},
    # B3: scala objects/classes (all-grammars extra, sampled by goldens).
    "scala": {"object_definition", "class_definition", "trait_definition"},
    "julia": {"struct_definition", "abstract_definition", "primitive_definition"},
}

# A class or object without a name, whose methods are no functions of the file: ``export default class { }``.
_NAMELESS_OWNER_NODE_TYPES = frozenset({"object", "class", "class_declaration", "object_creation_expression"})

# A declaration whose names stand on its parts, and may be several: ``type S struct { }`` and ``type ( ... )`` in Go
# (issue #188). With one part and no brackets around it the whole declaration is the symbol, else each part.
_CLASS_PART_NODE_TYPES: dict[str, dict[str, set[str]]] = {
    "go": {"type_declaration": {"type_spec", "type_alias"}},
}

# Class-like node types that also stand for a mere mention of the type. Inside
# a class, only one with a body is a nested type.
_CLASS_NODE_TYPES_WITH_BODY: dict[str, set[str]] = {
    "c": {"struct_specifier", "enum_specifier", "union_specifier"},
    "cpp": {"class_specifier", "struct_specifier", "enum_specifier", "union_specifier"},
}

# Words of a definition that adds to a type that something else defines (issue #120).
_WORDS_THAT_EXTEND_A_TYPE: dict[str, frozenset[str]] = {
    "rust": frozenset({"impl"}),
    "swift": frozenset({"extension"}),
}


# What can follow a definition on its last line without being lost with it: separators and a comment.
_AFTER_A_DEFINITION = re.compile(r"(?:[\s;,]|/\*(?:(?!\*/).)*\*/)*(?:(?://|#).*)?")


def code_behind(node: ASTNode, lines: list[str]) -> str:
    """The code after *node* on its last line, such as the variables of `struct C { ... } first, second;`."""
    after = lines[node.line_end - 1].encode()[node.end_col:].decode(errors="replace") if node.end_col else ""
    return "" if _AFTER_A_DEFINITION.fullmatch(after) else after.strip()


def extending_word(code: str, language: str | None) -> str:
    """The word with which the first definition in *code* adds to a type: `impl`. Empty when it defines the type."""
    words = _WORDS_THAT_EXTEND_A_TYPE.get(language or "")
    if not language or not words:
        return ""
    from ..data_gen.ast_analyzer import parse_code

    root = parse_code(code, language).root_node
    first = next((n for n in root.named_children if "comment" not in n.type and "attribute" not in n.type), None)
    return next((n.type for n in first.children if n.type in words), "") if first is not None else ""


# Constant/variable declaration node types — anything a caller might name
# as `replace=X` or `after=X` at the top level (e.g. Rust `const`, TS
# `const`/`let`, Go `var`/`const`).
_CONST_LIKE_NODE_TYPES: dict[str, set[str]] = {
    "rust": {"const_item", "static_item"},
    "typescript": {"lexical_declaration", "variable_declaration"},
    "tsx": {"lexical_declaration", "variable_declaration"},
    "javascript": {"lexical_declaration", "variable_declaration"},
    "go": {"var_declaration", "const_declaration"},
    "java": {"field_declaration"},
    "c": {"declaration"},
    "cpp": {"declaration"},
    "kotlin": {"property_declaration"},
    "swift": {"property_declaration"},
    "c_sharp": {"field_declaration"},
    "php": {"const_declaration"},
    # Python top-level assignments are exposed as `expression_statement`
    # containing an `assignment`; we omit them here because tldr only
    # surfaces module-level UPPER_SNAKE as a "constant" heuristically,
    # and this path rarely targets Python constants by name.
}


# ---------------------------------------------------------------------------
# Issue #5: call-expression symbols. Some languages address their test units
# through CALLS, not definitions — a jest/vitest `it("...", () => {...})`
# block is the addressable unit of a TS/JS test file exactly as a `def` is
# for Python. The tldr structure pass already prints those calls as symbols
# named ``<callee>:<slug>`` (so the error suggestions carry them), while the
# in-memory map the edit pipeline resolves against did not — suggested slugs
# returned "Symbol not found". One spec per grammar closes that gap: the
# in-memory map lists the calls under the SAME names, so read, resolve, and
# the error messages share one vocabulary.
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class _CallSymbolSpec:
    """Declarative symbol semantics for call-expression symbols (issue #5).

    Attributes:
        node_types: tree-sitter node kinds that may carry such a call.
        call_names: callee identifier names that count. A callee that is a
            member expression (``test.only``, ``it.each``) is NOT a bare
            identifier and is deliberately not a symbol — the declared
            names address the plain forms.
        kind: the ASTNode.kind label (``tldr structure`` reports ``call``;
            staying with it keeps the two surfaces interchangeable).
        callee_field / arguments_field: the grammar's conventional field
            names for the callee and the argument list.
        name_argument_index: which argument (0-based among the call's named
            children) names the symbol. It must be a string literal — the
            name is ``<callee>:<slug-of-text>``; when the argument is
            missing or not a string the symbol is the bare callee, the same
            spelling the daemon prints for nameless calls.
        definition_line_required: the call's FIRST line is the line that
            names it (``it("...", () => {``), so a ``replace=`` snippet
            omitting it would delete the naming line — same contract as the
            B3 format-spec flag of the same name.
    """

    node_types: tuple[str, ...]
    call_names: frozenset[str]
    kind: str = "call"
    callee_field: str = "function"
    arguments_field: str = "arguments"
    name_argument_index: int = 0
    definition_line_required: bool = True


# tsx is the JSX/React grammar — react test files are covered by the same
# row as plain typescript. No "javascript-react" grammar exists in the
# resolver's language set.
_JEST_CALL_NAMES = frozenset({"it", "test", "describe"})
_CALL_SYMBOL_SPECS: dict[str, _CallSymbolSpec] = {
    "typescript": _CallSymbolSpec(
        node_types=("call_expression",),
        call_names=_JEST_CALL_NAMES,
    ),
    "tsx": _CallSymbolSpec(
        node_types=("call_expression",),
        call_names=_JEST_CALL_NAMES,
    ),
    "javascript": _CallSymbolSpec(
        node_types=("call_expression",),
        call_names=_JEST_CALL_NAMES,
    ),
}

_SLUG_SEPARATOR_RE = re.compile(r"[^a-z0-9-]+")


def _call_slug(text: str) -> str:
    """The slug of a test name, in the shape ``tldr structure`` prints.

    Reverse-engineered from the daemon's own call-symbol names so both
    surfaces agree slug for slug: lowercase; every character outside
    ``[a-z0-9-]`` becomes a separator dash (non-ASCII included, ``_`` too);
    separator runs collapse; leading/trailing separators are trimmed.
    ``renders <Header /> correctly!`` -> ``renders-header-correctly``; a
    name that slugs to empty (``""``, ``"---"``) yields ``""``.
    """
    return _SLUG_SEPARATOR_RE.sub("-", text.lower()).strip("-")


def _call_symbol_name(node, spec: _CallSymbolSpec, source_bytes: bytes) -> str:
    """The addressable name of a call-expression symbol, or ``""``.

    The callee must be a bare identifier in ``spec.call_names``. The name
    comes from the string literal at ``spec.name_argument_index`` —
    ``<callee>:<slug>`` — falling back to the bare callee when the argument
    is missing or not a plain string literal (the daemon's nameless-call
    spelling).
    """
    callee = node.child_by_field_name(spec.callee_field)
    if callee is None or callee.type != "identifier":
        return ""
    callee_text = _node_text(callee, source_bytes)
    if callee_text not in spec.call_names:
        return ""
    arguments = node.child_by_field_name(spec.arguments_field)
    slug = ""
    if arguments is not None:
        named_args = [child for child in arguments.children if child.is_named]
        if len(named_args) > spec.name_argument_index:
            name_arg = named_args[spec.name_argument_index]
            if name_arg.type == "string":
                slug = _call_slug(
                    _strip_quote_pair(_node_text(name_arg, source_bytes)),
                )
    return f"{callee_text}:{slug}" if slug else callee_text


def _call_symbol_snippet_top_level_names(
    snippet: str,
    file_path: str,
    language: str | None,
) -> list[str]:
    """The snippet's PARENTLESS symbol names, in the file's own vocabulary.

    Issue #5 companion to the direct-swap completeness check: a call-symbol
    replacement snippet (``it("...", () => { ... })``) IS the whole new
    call, and the in-memory walker deliberately recurses INTO call bodies
    (nested describe > it) — so the snippet's inner constants/functions are
    the call's MEMBERS, not additional top-level symbols. The flat name
    list ``_try_tldr_snippet_parse`` returns therefore overcounts; the
    direct-swap "exactly one definition named ``replace``" proof must read
    the parentless names instead. Returns [] on any parse failure (the
    caller keeps its existing decline).
    """
    try:
        nodes = get_ast_map_from_source(snippet, file_path, language)
    except Exception:  # noqa: BLE001 -- arbitrary snippet text degrades to "declines"
        return []
    return [n.name for n in nodes if n.name and n.parent is None]


# ---------------------------------------------------------------------------
# Issue #5: the imports block as one addressable pseudo-symbol. Per-language
# import node types; the file's LEADING import run (everything before the
# first listed symbol — a deferred import inside a function body is layout,
# not part of the block) becomes a single ASTNode named ``imports`` so
# ``--after imports`` / ``--after-imports`` anchor next to the imports and
# `fastedit read` shows the block with its line span.
# ---------------------------------------------------------------------------

_IMPORTS_SYMBOL_NAME = "imports"
_IMPORTS_SYMBOL_KIND = "imports"
_IMPORT_BLOCK_NODE_TYPES: dict[str, set[str]] = {
    "python": {
        "import_statement", "import_from_statement", "future_import_statement",
    },
    "javascript": {"import_statement"},
    "typescript": {"import_statement"},
    "tsx": {"import_statement"},
}

# The same for languages whose symbol map does not list the block: it is looked up only when an edit names it (issue #256).
_IMPORT_STATEMENTS: dict[str, frozenset[str]] = {
    "c": frozenset({"preproc_include"}),
    "cpp": frozenset({"preproc_include"}),
    "c_sharp": frozenset({"using_directive"}),
    "css": frozenset({"import_statement"}),
    "go": frozenset({"import_declaration"}),
    "java": frozenset({"import_declaration"}),
    "julia": frozenset({"import_statement", "using_statement"}),
    "kotlin": frozenset({"import"}),
    "perl": frozenset({"use_statement"}),
    "php": frozenset({"namespace_use_declaration"}),
    "rust": frozenset({"extern_crate_declaration", "use_declaration"}),
    "scala": frozenset({"import_declaration"}),
    "swift": frozenset({"import_declaration"}),
}
# Languages that import with a call, and the names of these calls.
_IMPORT_CALLS: dict[str, frozenset[str]] = {
    "ruby": frozenset({"require", "require_relative"}),
}


def find_import_block(source: str, language: str | None) -> ASTNode | None:
    """The first run of imports at the top level of *source* as one symbol; None when there are none.

    It ends at the first statement that is none: a new import below that could come too late for it.
    """
    from ..data_gen.ast_analyzer import canonical_language_name, parse_code

    language = canonical_language_name(language) if language else ""
    statements, calls = _IMPORT_STATEMENTS.get(language, frozenset()), _IMPORT_CALLS.get(language, frozenset())
    if not statements and not calls:
        return None
    found = []
    for node in parse_code(source, language).root_node.named_children:
        if node.type in statements or node.type == "call" and node.children[0].text.decode() in calls:
            found.append(node)
        elif found and "comment" not in node.type:
            break
    if not found:
        return None
    row, column = found[-1].end_point  # an `#include` ends at the start of the next line
    return ASTNode(
        name=_IMPORTS_SYMBOL_NAME, kind=_IMPORTS_SYMBOL_KIND,
        line_start=found[0].start_point[0] + 1, line_end=row + (column > 0), signature="",
        span=(found[0].start_byte, found[-1].end_byte),
    )


# ---------------------------------------------------------------------------
# Issue #5: member-shaped snippets. A class constructor (a method shorthand,
# generally) is only grammatical INSIDE its container — a standalone
# ``constructor(...) {...}`` is a parse error at compilation-unit level, so
# every snippet-side parse (definition names, the standalone validate gate)
# judges a well-formed member replacement invalid. One row per language: a
# minimal container that turns a member snippet into a parseable compilation
# unit, so the snippet parsers can ask the grammar the question the snippet
# actually answers ("is this a well-formed member definition?").
# ---------------------------------------------------------------------------

_MEMBER_SNIPPET_CONTAINER_NAME = "__FastEditSnippetContainer__"
_MEMBER_SNIPPET_CONTAINERS: dict[str, tuple[str, str]] = {
    "go": ("package p\ntype (\n", ")\n"),  # one type of a group: `S struct {`
    "php": (f"<?php class {_MEMBER_SNIPPET_CONTAINER_NAME} {{\n", "}\n"),
    "typescript": (
        f"class {_MEMBER_SNIPPET_CONTAINER_NAME} {{\n", "}\n",
    ),
    "tsx": (
        f"class {_MEMBER_SNIPPET_CONTAINER_NAME} {{\n", "}\n",
    ),
    "javascript": (
        f"class {_MEMBER_SNIPPET_CONTAINER_NAME} {{\n", "}\n",
    ),
    "nix": ("{\n", "}\n"),
}
# Languages where a part of a file that stands alone is always read in its container.
_PIECES_NEED_THEIR_CONTAINER = frozenset({"nix"})


# ---------------------------------------------------------------------------
# B3: name extractors for the per-format symbol specs below. Each is a pure
# structural function (node, source_bytes) -> name, registered in a spec —
# never selected by an if-chain.
# ---------------------------------------------------------------------------

def _first_child_of_type(node, types: tuple[str, ...]):
    """First direct child whose type is in ``types``, or None."""
    for child in node.children:
        if child.type in types:
            return child
    return None


def _first_descendant_of_type(node, types: tuple[str, ...]):
    """First descendant (depth-first) whose type is in ``types``, or None."""
    for child in node.children:
        if child.type in types:
            return child
        found = _first_descendant_of_type(child, types)
        if found is not None:
            return found
    return None


def _node_text(node, source_bytes: bytes) -> str:
    if node is None:
        return ""
    return source_bytes[node.start_byte:node.end_byte].decode(
        "utf-8", errors="replace",
    )


def _strip_quote_pair(text: str) -> str:
    """Remove one wrapping pair of matching single/double quotes."""
    if len(text) >= 2 and text[0] == text[-1] and text[0] in ("'", '"'):
        return text[1:-1]
    return text


def _html_element_name(node, language: str, source_bytes: bytes) -> str:
    """Name of an HTML symbol element: the value of its ``id`` attribute.

    Both the open tag and a self-closing tag carry attributes. An element
    without an ``id`` gets no name (its node is simply not a symbol).
    """
    for container in node.children:
        if container.type not in ("start_tag", "self_closing_tag"):
            continue
        for attr in container.children:
            if attr.type != "attribute":
                continue
            name_node = _first_child_of_type(attr, ("attribute_name",))
            if _node_text(name_node, source_bytes) != "id":
                continue
            value_node = _first_descendant_of_type(attr, ("attribute_value",))
            return _node_text(value_node, source_bytes)
    return ""


def _xml_element_name(node, language: str, source_bytes: bytes) -> str:
    """Name of an XML element: its start tag's ``Name`` token."""
    stag = _first_child_of_type(node, ("STag",))
    if stag is None:
        return ""
    return _node_text(_first_child_of_type(stag, ("Name",)), source_bytes)


def _markdown_section_name(node, language: str, source_bytes: bytes) -> str:
    """Name of a markdown section: its heading text (markers stripped).

    An underlined heading can take several lines; they are one text (issue #249).
    """
    heading = _first_child_of_type(node, ("atx_heading", "setext_heading"))
    if heading is None:
        return ""
    if heading.type == "setext_heading":
        text = _node_text(_first_child_of_type(heading, ("paragraph",)), source_bytes)
        return " ".join(line.strip() for line in split_lines(text) if line.strip())
    first_line = _node_text(heading, source_bytes).split("\n", 1)[0]
    return first_line.lstrip("#").strip()


def _json_pair_name(node, language: str, source_bytes: bytes) -> str:
    """Name of a JSON pair: its key, unquoted."""
    key = node.child_by_field_name("key")
    return _strip_quote_pair(_node_text(key, source_bytes))


def _snippet_head_is_same_kind_definition(
    snippet: str,
    anchor: ASTNode,
    language: str,
    anchor_line: str | None = None,
) -> bool:
    """True when the snippet's first line is a definition line of the SAME
    kind as ``anchor`` (issue #16, defect 3).

    Decided declaratively from the format spec table — never per-format
    branches (repo no-hardcoding rule). ``definition_line_required`` marks
    exactly the formats whose symbol's FIRST line is its naming line (a
    markdown heading, a TOML ``[table]`` header, a JSON/YAML key line, an
    SQL ``CREATE TABLE``, an HTML open tag). For those formats the
    question "is the snippet's head a definition line of the same kind?"
    is answered by re-parsing the snippet's first non-blank line with the
    format's own extractor:

      * it must yield a NON-EMPTY name from the anchor's format extractor
        (same-kind definition head, any name — a new heading added after
        an existing one is the reported shape)
      * generic formats whose extractor reads the naming construct (the
        ``[table]`` header, the ``"key":`` line) satisfy the same
        property through the same parse: they must yield a NON-EMPTY
        name from the anchor's format extractor.

    Used by the ``after=`` fast path to distinguish the reported
    duplication shape — inserting a ``#### S001`` heading after the
    ``## Scenario`` symbol must land after the heading LINE, not after
    the section's 60-line span — from an ordinary non-definition insert,
    which keeps the span-end semantics.
    """
    spec = _FORMAT_SYMBOL_SPECS.get(language)
    if (
        spec is None
        or not spec.definition_line_required
        or not spec.after_insert_at_definition_line
    ):
        # Every format whose "after the symbol" reads as "after the SPAN
        # end" returns False BEFORE any parse — span-end semantics hold
        # regardless of snippet head shape (the declarative discriminator
        # is the spec row's ``after_insert_at_definition_line`` flag).
        return False
    head = next(
        (ln for ln in split_lines(snippet) if ln.strip()), ""
    )
    if not head.strip():
        return False
    try:
        from ..data_gen.ast_analyzer import parse_code

        source_bytes = head.encode("utf-8")
        tree = parse_code(head, language)
    except Exception:  # noqa: BLE001 -- a fragment parse is best-effort evidence: on any resolver/grammar failure the conservative span-end semantics apply
        return False

    def _walk(node):
        if node.start_point[0] == 0:
            name = spec.extract(node, language, source_bytes)
            # ANY non-empty name qualifies for the flagged format: the
            # reported shape is a NEW heading (#### S001) inserted after an
            # existing one (## Scenario) — the names differ, only the KIND
            # must match. This canonical check runs ONLY for the spec row
            # that declares ``after_insert_at_definition_line`` — every
            # other format returned False before reaching this parse.
            if name:
                return node
        for child in node.children:
            found = _walk(child)
            if found is not None:
                return found
        return None

    matched = _walk(tree.root_node)
    if matched is None:
        return False
    if spec.snippet_head_nests is not None:
        if anchor_line is None:
            return False
        # The head must NEST inside the anchor (markdown: a deeper heading
        # is a subsection landing right after the naming line). A
        # same-depth sibling head — the golden-pinned shape — keeps the
        # span-end semantics.
        return spec.snippet_head_nests(head, anchor_line)
    return True


def _json_pair_name(node, language: str, source_bytes: bytes) -> str:
    """Name of a JSON pair: its key, unquoted."""
    key = node.child_by_field_name("key")
    return _strip_quote_pair(_node_text(key, source_bytes))


def _yaml_key_name(node, language: str, source_bytes: bytes) -> str:
    """Name of a YAML block-mapping pair: its key, unquoted."""
    key = node.child_by_field_name("key")
    return _strip_quote_pair(_node_text(key, source_bytes))


def _css_rule_name(node, language: str, source_bytes: bytes) -> str:
    """Name of a CSS rule set: its full selector text (``.header, .nav``)."""
    return _node_text(
        _first_child_of_type(node, ("selectors",)), source_bytes,
    )


_TOML_KEY_TYPES = ("bare_key", "dotted_key", "quoted_key")


def _toml_table_name(node, language: str, source_bytes: bytes) -> str:
    """Name of a TOML table: its (possibly dotted) key text."""
    key = _first_child_of_type(node, _TOML_KEY_TYPES)
    return _strip_quote_pair(_node_text(key, source_bytes))


def _sql_object_name(node, language: str, source_bytes: bytes) -> str:
    """Name of a SQL CREATE statement's object.

    CREATE INDEX names the index with a direct ``identifier`` (its
    ``object_reference`` child is the ON target); CREATE TABLE/VIEW name
    the object through an ``object_reference``. Direct identifier first,
    object_reference fallback — order does the disambiguation.
    """
    direct = _first_child_of_type(node, ("identifier",))
    if direct is not None:
        return _node_text(direct, source_bytes)
    ref = _first_descendant_of_type(node, ("object_reference",))
    if ref is not None:
        return _node_text(
            _first_child_of_type(ref, ("identifier",)), source_bytes,
        )
    return ""


def _dockerfile_stage_name(node, language: str, source_bytes: bytes) -> str:
    """Name of a Dockerfile build stage: its ``AS`` alias, else its image."""
    alias = _first_child_of_type(node, ("image_alias",))
    if alias is not None:
        return _node_text(alias, source_bytes)
    return _node_text(
        _first_child_of_type(node, ("image_spec",)), source_bytes,
    )


def _cobol_symbol_name(node, language: str, source_bytes: bytes) -> str:
    """Name of a COBOL symbol (G1b).

    ``program_definition`` names by its ``program_name`` descendant (the
    PROGRAM-ID text — the grammar nests it inside the identification
    division, it is not a ``name`` field); ``paragraph_header`` names by the
    header text minus its terminating period (``MAIN-PARA.`` →
    ``MAIN-PARA`` — the same spelling a PERFORM statement addresses).
    """
    if node.type == "paragraph_header":
        text = _node_text(node, source_bytes).strip()
        return text.removesuffix(".")
    ident = _first_descendant_of_type(node, ("program_name",))
    return _node_text(ident, source_bytes) if ident is not None else ""


def _test_record_name(node, language: str, source_bytes: bytes) -> str:
    """Name of a ``test``-grammar record (G1b): its header's ``name`` line.

    The record node is ``test`` (header = separator/name/separator); the
    record's ``name`` line text is the key a same-record edit addresses.
    """
    header = _first_child_of_type(node, ("header",))
    if header is None:
        return ""
    name_node = _first_child_of_type(header, ("name",))
    return _node_text(name_node, source_bytes) if name_node is not None else ""


def _julia_name(node, source_bytes: bytes) -> str:
    """The name of a Julia definition, which has no field for it: ``f`` of ``f(x::T)::Int where T = 1``, ``Base.show``, ``@m``.

    Empty for an assignment that defines no function, for a function without a name, as in ``(c::C)(x)``, and for
    ``function f end``, which only announces the name.
    """
    called = node.type not in ("function_definition", "macro_definition", "assignment")
    head = node.named_children[0] if node.named_children else None
    while head is not None and head.type not in ("identifier", "field_expression"):
        called = called or head.type == "call_expression"
        known = head.type in ("signature", "where_expression", "typed_expression", "call_expression", "type_head", "parametrized_type_expression") or (
            # `struct S <: A`. In `@test mean(y) ≈ 0 atol=0.2` it is a comparison, which the parser takes for an assignment.
            head.type == "binary_expression" and head.parent.type == "type_head"
        )
        head = head.named_children[0] if known and head.named_children else None
    name = _node_text(head, source_bytes) if called else ""
    if "$" in name:  # `Base.$f(x) = 1` in a loop defines several functions
        return ""
    return f"@{name}" if name and node.type == "macro_definition" else name


# Languages whose definitions have no field for their name.
_NAME_FINDERS: dict[str, Callable[..., str]] = {"julia": _julia_name}


def _make_target(node, language: str, source_bytes: bytes) -> str:
    """The target of a rule; "" for a rule with several."""
    targets = _first_child_of_type(node, ("targets",))
    return _node_text(targets, source_bytes).strip() if targets is not None and len(targets.named_children) == 1 else ""


def _last_line_of_a_make_rule(lines: list[str], first: int) -> int:
    """The lines that begin with a tab belong to the rule above them, and a backslash continues a line."""
    last, inside = first, True
    for number in range(first, len(lines) + 1):
        line = lines[number - 1]
        continued = number > 1 and lines[number - 2].endswith("\\")
        inside = number == first or (inside and continued) or line.startswith("\t")
        if inside:
            last = number
        elif line.strip() and not line.startswith("#"):
            break
    return last


def _nix_binding_name(node, language: str, source_bytes: bytes) -> str:
    """The whole path of a binding: ``services.nginx`` of ``services.nginx = { ... };``."""
    return _node_text(node.child_by_field_name("attrpath"), source_bytes)


def _hcl_labels(node, source_bytes: bytes) -> list[str]:
    """The words of the first line of an HCL block without quotes: ``resource``, ``aws_vpc``, ``main``."""
    return [_node_text(c, source_bytes).strip('"') for c in node.named_children if c.type in ("identifier", "string_lit")]


def _hcl_block_name(node, language: str, source_bytes: bytes) -> str:
    """The last label of a block, or its type when it has none: ``main`` of ``resource "aws_vpc" "main"``, ``locals``."""
    return (_hcl_labels(node, source_bytes) or [""])[-1]


def _hcl_block_owner(node, source_bytes: bytes) -> str | None:
    """The words before the name, without ``resource``: ``aws_vpc`` of ``aws_vpc.main``, ``data.aws_ami`` of ``data.aws_ami.x``."""
    labels = _hcl_labels(node, source_bytes)
    return ".".join(labels[1:-1] if labels[0] == "resource" else labels[:-1]) or None


def _name_field_name(node, language: str, source_bytes: bytes) -> str:
    """Name of a definition node that uses the conventional ``name`` field.

    Falls back to a direct ``name``-typed child for grammars that leave the
    field untagged (graphql's ``object_type_definition`` carries a bare
    ``name`` child).
    """
    name_node = node.child_by_field_name("name")
    if name_node is None:
        name_node = _first_child_of_type(node, ("name",))
    return _node_text(name_node, source_bytes)


@dataclass(frozen=True)
class _FormatSymbolSpec:
    """Declarative symbol semantics for one data/config/markup format.

    Attributes:
        node_types: tree-sitter node kinds that ARE addressable symbols.
        kind: the ASTNode.kind label reported for those symbols.
        extract: name extractor — ``(node, language, source_bytes) -> str``;
            an empty name means the node is not a symbol after all.
        recurse: walk the node's children with the symbol as parent so
            nested symbols qualify (html/xml sections, json/yaml keys).
        kind_by_node: per-node-kind kind-label overrides (SQL's
            table/view/index family).
        trim_trailing_blank_lines: pull the symbol span's END up onto the
            last CONTENT line. Grammars whose node byte-range swallows the
            blank separator before the next construct (markdown's
            ``section`` extends to the next heading) would otherwise make
            every replace/delete splice eat that separator — a byte of
            layout the op never declared (Step D2 stress finding: a
            section replace at 100MB dropped the blank between sections).
            The trim is content-preserving: blank lines carry no symbol
            content, and the following construct's own leading layout is
            untouched.
        definition_line_required: the format symbol's FIRST line is its
            signature — the anchor line that names it (a markdown heading,
            a TOML ``[table]`` header, an SQL ``CREATE TABLE``, an HTML
            open tag) — so a ``replace=`` snippet that does not restate
            that line cannot be swapped over the symbol's span without
            deleting it (issue #1 part A: a heading-omitting markdown
            snippet spliced over the section span deleted the heading and
            every unlisted body line). Consumers of the AST map check this
            flag with the same voice the code-language definition-kind
            guard uses; ``False`` keeps code-language behavior governed by
            the consumer's own ``_DEFINITION_KINDS`` floor.
    """

    node_types: tuple[str, ...]
    kind: str
    extract: Callable[..., str]
    recurse: bool = False
    kind_by_node: dict[str, str] = field(default_factory=dict)
    trim_trailing_blank_lines: bool = False
    definition_line_required: bool = False
    # True only where "after the symbol" reads as "after the naming line" —
    # markdown headings — instead of the span end. Declarative; no
    # per-format branches.
    after_insert_at_definition_line: bool = False
    # Registered pure predicate ``(head_line, anchor_line) -> bool`` deciding
    # whether the snippet head's definition NESTS inside the anchor (a
    # deeper heading is a subsection that belongs right after the anchor's
    # naming line). ``None`` lets any same-kind head qualify.
    snippet_head_nests: Callable[[str, str], bool] | None = None
    # The parser lists what belongs to the symbol after its node, not inside it: the instructions of a Dockerfile
    # stage after its FROM. The symbol goes on to the last one before the next symbol (issue #179).
    holds_what_follows: bool = False
    # The parser ends the symbol at the next one, so a comment above that one
    # stands inside its range (issue #135).
    reaches_the_next: bool = False
    # The entries of a symbol stand deeper than the symbol, as in YAML, not in its column, as in a TOML table (issue #187).
    deeper_inside: bool = False
    # The opening of a symbol that may repeat a name (a TOML ``[[array]]``).
    repeatable_head: str = ""
    # What must stand between two symbols of one level: the comma of JSON.
    separator: str = ""
    # What must stand around a symbol to parse it without its file, each on a line of its own.
    alone: tuple[str, str] = ("", "")
    # The word before the name of a symbol that nests in nothing: ``aws_vpc`` of the block ``aws_vpc.main``.
    owner: Callable[..., str | None] | None = None
    # ``(lines, first line) -> last line``, for a parser that is often wrong about it. Where both differ the end is not known.
    last_line_by_text: Callable[[list[str], int], int] | None = None
    # ``(source, root)`` -> what to walk in place of the top nodes of the tree, or None. For symbols that the parser
    # does not make a node of (issue #249).
    own_sections: Callable[..., list | None] | None = None
    # What a text with such symbols holds: without a match in it there are none.
    own_sections_mark: re.Pattern | None = None
    # Lines that meet can be one text: a snippet glued to a last line without a line end, or text right above an
    # underlined heading (issue #249).
    joins_lines: bool = False


def with_what_follows(snippet: str, original: str, language: str | None) -> str:
    """A snippet of only the first instruction of a symbol, with the rest of *original*, the text of that symbol.

    ``FROM python:3.13 AS build`` for a stage changes the base image; the stage keeps its instructions (issue #179).
    """
    from ..data_gen.ast_analyzer import parse_code

    spec = _FORMAT_SYMBOL_SPECS.get(language or "")
    if spec is None or not spec.holds_what_follows:
        return snippet
    parts = [parse_code(text, language).root_node.named_children for text in (snippet, original)]
    if [c.type in spec.node_types for c in parts[0]] != [True] or len(parts[1]) < 2:
        return snippet
    first, lines = parts[1][0], split_lines_keepends(original)
    return snippet.rstrip("\r\n") + "\n" + "".join(lines[first.end_point[0] + (first.end_point[1] > 0):])


def definition_lines(lines: list[str], node: ASTNode) -> str:
    """The lines that name *node*: a heading can take several, and its level can stand on the last one (issue #249)."""
    return "".join(lines[node.line_start - 1:node.head_end or node.line_start])

def _markdown_heading_depth(heading: str) -> int:
    """The level of a heading, from its text: ``#`` marks, or the ``===`` or ``---`` below it."""
    lines = heading.strip().splitlines()
    if len(lines) > 1:
        return 1 if lines[-1].lstrip().startswith("=") else 2
    return len(lines[0]) - len(lines[0].lstrip("#")) if lines else 0

def _markdown_head_nests_in_anchor(head_line: str, anchor_line: str) -> bool:
    """Markdown nesting: the head heading is DEEPER than the anchor's.

    ``#### S001`` inserted after ``## Scenario`` is a subsection of the
    Scenario section — it belongs immediately after the naming line; a
    same-level ``## Troubleshooting`` is a sibling section that belongs
    after the whole span (the pinned golden semantics).
    """
    return _markdown_heading_depth(head_line) > _markdown_heading_depth(anchor_line)

# A line that can underline a heading, and the level in the name of the node of a heading mark. It is never the first line,
# and a pattern that starts with the line end before it is found without a try at every line: it runs for every file.
_UNDERLINE_LINE = re.compile(r"\n {0,3}(?:=+|-+)[ \t\r]*$", re.MULTILINE)
_HEADING_LEVEL = re.compile(r"_h([1-6])_")

@dataclass
class _HeadingSection:
    """A section put together from blocks of the tree, shaped like a node of it."""
    start_point: tuple[int, int]
    level: int
    head_end: int | None  # the last line of an underlined heading
    children: list = field(default_factory=list)
    end_point: tuple[int, int] = (0, 0)
    type: str = "section"

def _markdown_blocks(node):
    """``(row, block)`` for the blocks of the file itself, in order: not those inside of a list or a quote.

    ``(row, None)`` stands before and after a part that the parser could not read: no section goes on across it.
    """
    for child in node.children:
        if child.type == "ERROR":
            yield child.start_point[0], None
            yield from _markdown_blocks(child)
            yield child.end_point[0] + bool(child.end_point[1]), None
        elif child.type == "section":
            yield from _markdown_blocks(child)
        else:
            yield child.start_point[0], child

def _markdown_sections(source: str, root) -> list | None:
    """The top nodes to walk for a text with underlined headings; None keeps the tree of the parser.

    The parser begins a section only at a ``#`` heading, so an underlined one stayed inside the section above it, and a
    delete of that one took both (issue #249).
    """
    from ..data_gen.ast_analyzer import parse_code

    if not _UNDERLINE_LINE.search(source):
        return None
    if not source.endswith("\n"):  # without a last line end the parser sees no underline there
        root = parse_code(source + "\n", "markdown").root_node
    blocks = list(_markdown_blocks(root))
    if not any(block is not None and block.type == "setext_heading" for _, block in blocks):
        return None
    top: list = []
    opened: list[_HeadingSection] = []

    def close(level: int, row: int) -> None:
        while opened and opened[-1].level >= level:
            opened.pop().end_point = (row, 0)

    for row, block in blocks:
        if block is None:
            close(1, row)
            continue
        if block.type in ("atx_heading", "setext_heading"):
            marks = (_HEADING_LEVEL.search(child.type) for child in block.children)
            level = next((int(found[1]) for found in marks if found), None)
            if level is None:  # a grammar that names its marks in another way: its own tree is all there is
                return None
            close(level, row)
            head_end = block.end_point[0] + bool(block.end_point[1]) if block.type == "setext_heading" else None
            section = _HeadingSection((row, 0), level, head_end)
            (opened[-1].children if opened else top).append(section)
            opened.append(section)
        (opened[-1].children if opened else top).append(block)
    close(1, root.end_point[0] + bool(root.end_point[1]))
    return top


# ---------------------------------------------------------------------------
# B3: per-format symbol semantics for data/config/markup languages.
#
# The function/class/const tables above describe CODE languages. Data and
# markup formats anchor their edits on DIFFERENT constructs, so each format
# declares its own symbol semantics here: which tree-sitter node kinds count
# as an addressable symbol, what the symbol is named, and whether symbols
# nest (nested symbols get `parent=<enclosing symbol>` so the dotted
# qualification in _resolve_symbol can disambiguate repeats).
#
# Adding a format = one table row (declarative, no walker branches). The
# chosen semantics per format:
#
#   html       an element carrying an `id` attribute; named by the
#              attribute VALUE. `id` is HTML's naming mechanism — tag names
#              repeat and address nothing. Elements without an id are
#              content (still reachable via content anchors). Symbols nest.
#   xml        every `element`, named by its tag name. XML has no other
#              addressable construct; sibling repeats are refused as
#              ambiguous by _resolve_symbol (fail loud, never first-match).
#              Symbols nest (parent = enclosing element name).
#   markdown   `section` (heading + its body), named by the heading text.
#              Sections nest; a section's span covers its subsections, so
#              replace=/delete= of a parent section takes them with it —
#              target leaf sections for member edits.
#   json       `pair` (key: value), named by the key. Nested objects'
#              pairs become nested symbols (parent = enclosing key).
#   yaml       `block_mapping_pair`, named by the key (quotes stripped).
#              Nested mappings' pairs become nested symbols.
#   css        `rule_set`, named by its full selector text (`.header`,
#              `body`, `a:hover`). Rules inside @media blocks are found by
#              structural descent; @media itself is a container, not a
#              symbol.
#   toml       `table`/`table_array_element`, named by the key text
#              (dotted keys stay dotted, e.g. `tool.pytest`). Top-level
#              bare pairs are deliberately NOT symbols: the table is the
#              TOML addressing unit.
#   sql        CREATE statements that define a schema object
#              (create_table/view/materialized_view/index), named by the
#              object name; DML (SELECT/INSERT/UPDATE) is an operation, not
#              a definition, and is never a symbol.
#   dockerfile `from_instruction` (a build stage), named by its `AS` alias
#              when present, else by its image spec. Non-FROM instructions
#              are steps, not symbols.
#   graphql    (all-grammars extra, sampled by the goldens) schema type
#              definitions (object/interface/enum/union/input/scalar),
#              named by their `name` field.
#   bash       (in _FUNCTION_LIKE_NODE_TYPES) `function_definition`.
#              Shell variable assignments are deliberately not symbols.
# ---------------------------------------------------------------------------
# Every row carries definition_line_required=True: each listed symbol's
# first line IS the line that names it (heading, [table] header, CREATE
# TABLE, open tag, AS alias...), so a replace= snippet omitting it would
# delete the symbol's own signature — see the flag's docstring.
_FORMAT_SYMBOL_SPECS: dict[str, _FormatSymbolSpec] = {
    "html": _FormatSymbolSpec(
        node_types=("element",),
        kind="element",
        extract=_html_element_name,
        recurse=True,
        definition_line_required=True,
    ),
    "xml": _FormatSymbolSpec(
        node_types=("element",),
        kind="element",
        extract=_xml_element_name,
        recurse=True,
        definition_line_required=True,
    ),
    "markdown": _FormatSymbolSpec(
        reaches_the_next=True,
        node_types=("section",),
        kind="section",
        extract=_markdown_section_name,
        recurse=True,
        trim_trailing_blank_lines=True,
        definition_line_required=True,
        after_insert_at_definition_line=True,
        snippet_head_nests=_markdown_head_nests_in_anchor,
        own_sections=_markdown_sections,
        own_sections_mark=_UNDERLINE_LINE,
        joins_lines=True,
    ),
    "json": _FormatSymbolSpec(
        node_types=("pair",),
        kind="key",
        extract=_json_pair_name,
        separator=",",
        alone=("{\n", "}\n"),
        recurse=True,
        definition_line_required=True,
    ),
    "yaml": _FormatSymbolSpec(
        reaches_the_next=True,
        deeper_inside=True,
        node_types=("block_mapping_pair",),
        kind="key",
        extract=_yaml_key_name,
        recurse=True,
        definition_line_required=True,
    ),
    "css": _FormatSymbolSpec(
        node_types=("rule_set",),
        kind="rule",
        extract=_css_rule_name,
        definition_line_required=True,
    ),
    "toml": _FormatSymbolSpec(
        reaches_the_next=True,
        node_types=("table", "table_array_element"),
        kind="table",
        extract=_toml_table_name,
        trim_trailing_blank_lines=True,
        definition_line_required=True,
        repeatable_head="[[",
    ),
    "sql": _FormatSymbolSpec(
        node_types=(
            "create_table", "create_view", "create_materialized_view",
            "create_index",
        ),
        kind="table",
        kind_by_node={
            "create_table": "table",
            "create_view": "view",
            "create_materialized_view": "view",
            "create_index": "index",
        },
        extract=_sql_object_name,
        definition_line_required=True,
    ),
    "dockerfile": _FormatSymbolSpec(
        node_types=("from_instruction",),
        kind="stage",
        extract=_dockerfile_stage_name,
        definition_line_required=True,
        holds_what_follows=True,
    ),
    # B3: all-grammars extra, sampled by the golden matrix. Schema type
    # definitions are the addressable symbols of a GraphQL document.
    "graphql": _FormatSymbolSpec(
        node_types=(
            "object_type_definition", "interface_type_definition",
            "enum_type_definition", "union_type_definition",
            "input_object_type_definition", "scalar_type_definition",
        ),
        kind="type",
        extract=_name_field_name,
        definition_line_required=True,
    ),
    # The blocks of a Terraform file. A block inside of another one is part of that one (issue #198).
    "hcl": _FormatSymbolSpec(
        node_types=("block",),
        kind="block",
        extract=_hcl_block_name,
        definition_line_required=True,
        owner=_hcl_block_owner,
    ),
    # The rules of a Makefile with one target. The parser takes a conditional below a rule, and the rules in it, for a part
    # of the recipe. So a rule has a known end only where its tabs end too (issue #198).
    "make": _FormatSymbolSpec(
        node_types=("rule",),
        kind="rule",
        extract=_make_target,
        trim_trailing_blank_lines=True,
        definition_line_required=True,
        last_line_by_text=_last_line_of_a_make_rule,
    ),
    # The outermost bindings of a Nix file: the attributes of its set, and the names above it in `let` (issue #198).
    "nix": _FormatSymbolSpec(
        node_types=("binding",),
        kind="attribute",
        extract=_nix_binding_name,
        definition_line_required=True,
        alone=("{\n", "}\n"),
    ),
    # G1b: the two census languages whose grammar quirks G1a bounded (cobol
    # wedges its error recovery; test emits a systematic MISSING-at-EOF
    # artifact). Their golden dirs flip from declared holes to exercised ops
    # through these rows — the flip condition the F2/F3 fixtures recorded.
    #   cobol    program_definition (named by its PROGRAM-ID) and
    #            paragraph_header (named by the header text minus its
    #            period). The grammar brackets ONLY the header line of a
    #            paragraph — statements are siblings inside
    #            procedure_division — so a paragraph anchor spans its header
    #            line alone; the program spans the whole compilation unit,
    #            making after=<PROGRAM-ID> the append-at-EOF anchor.
    #   test     the `test` record (header + input + closing separator),
    #            named by its header's `name` line. The grammar models a
    #            whole file as one record whose input swallows inner
    #            separators, so the record span is the whole file and
    #            after=<record name> appends at EOF.
    "cobol": _FormatSymbolSpec(
        node_types=("program_definition", "paragraph_header"),
        kind="program",
        kind_by_node={
            "program_definition": "program",
            "paragraph_header": "paragraph",
        },
        extract=_cobol_symbol_name,
        recurse=True,
        definition_line_required=True,
    ),
    "test": _FormatSymbolSpec(
        node_types=("test",),
        kind="record",
        extract=_test_record_name,
        definition_line_required=True,
    ),
}


def _const_name(node, language: str, source_bytes: bytes) -> str:
    """Extract the declared name from a constant/variable declaration node.

    Returns the FIRST declared name — if the declaration binds multiple
    identifiers (e.g. ``const A = 1, B = 2;``), subsequent names are not
    surfaced individually (matches tldr's common behavior).
    """
    # Rust: const_item / static_item use a `name` field.
    # Java field_declaration / C(++) declaration / PHP const_declaration:
    # find the first identifier child.
    name_field = node.child_by_field_name("name")
    if name_field is not None:
        return source_bytes[name_field.start_byte:name_field.end_byte].decode(
            "utf-8", errors="replace",
        )

    # TS/JS lexical_declaration: variable_declarator -> identifier.
    # B3: c_sharp field_declaration wraps its declarator one level deeper
    # (variable_declaration -> variable_declarator -> identifier), so the
    # declarator scan descends through that wrapper too.
    for child in node.children:
        declarators = (
            [child] if child.type in ("variable_declarator", "init_declarator")
            else (
                [gc for gc in child.children if gc.type == "variable_declarator"]
                if child.type == "variable_declaration" else []
            )
        )
        for declarator in declarators:
            for gc in declarator.children:
                if gc.type in ("identifier", "property_identifier"):
                    return source_bytes[gc.start_byte:gc.end_byte].decode(
                        "utf-8", errors="replace",
                    )

    # Kotlin property_declaration: has a `variable_declaration` child
    # which contains a `simple_identifier` (older grammars) or a bare
    # `identifier` (current tree-sitter-kotlin).
    if language == "kotlin":
        for child in node.children:
            if child.type == "variable_declaration":
                for gc in child.children:
                    if gc.type in ("simple_identifier", "identifier"):
                        return source_bytes[gc.start_byte:gc.end_byte].decode(
                            "utf-8", errors="replace",
                        )

    # PHP const_declaration: `const ELEMENT = 10;` — the name sits in a
    # `const_element` child (its `name` field is untagged in this grammar,
    # so match the `name`-typed child node).
    if language == "php":
        for child in node.children:
            if child.type == "const_element":
                name_node = child.child_by_field_name("name")
                if name_node is None:
                    name_node = _first_child_of_type(child, ("name",))
                if name_node is not None:
                    return source_bytes[
                        name_node.start_byte:name_node.end_byte
                    ].decode("utf-8", errors="replace")

    # Go var_declaration / const_declaration: descend through var_spec /
    # const_spec to find the identifier.
    if language == "go":
        for child in node.children:
            if child.type in ("var_spec", "const_spec"):
                for gc in child.children:
                    if gc.type == "identifier":
                        return source_bytes[gc.start_byte:gc.end_byte].decode(
                            "utf-8", errors="replace",
                        )

    # Generic fallback: first identifier-ish descendant.
    for child in node.children:
        if child.type in ("identifier", "property_identifier", "field_identifier"):
            return source_bytes[child.start_byte:child.end_byte].decode(
                "utf-8", errors="replace",
            )

    return ""


class SymbolMap(list[ASTNode]):
    """The symbols that ``tldr`` finds. *failure* says why they, or their classes, are missing (issue #182)."""

    failure: str = ""


TLDR_IS_MISSING = "the program `tldr` is not installed. `fastedit doctor` says how to install it"


def ask_tldr(*arguments: str) -> tuple[dict | None, str]:
    """The answer of ``tldr`` as JSON, or None and what went wrong. A file that it does not know is no failure."""
    try:
        result = run_tldr(*arguments)
        if reason := why_no_answer(result):
            return None, f"it gave no answer ({reason})"
        return (json.loads(result.stdout) if result.returncode == 0 else None), ""
    except FileNotFoundError:
        return None, TLDR_IS_MISSING
    except OSError as exc:
        return None, f"it could not be started ({exc})"
    except json.JSONDecodeError:
        return None, "the answer of `tldr` could not be read"


def symbol_not_found(symbol: str, file_path, nodes: list[ASTNode], what: str = "Symbol") -> str:
    """The message for a name that is not among *nodes*; without an answer of ``tldr`` that is not known."""
    if failure := getattr(nodes, "failure", ""):
        return (
            f"Cannot look up '{symbol}' in {file_path}: for this type of file the symbols come from `tldr`, and "
            f"{failure}. To edit without the name, use `fastedit edit <file> --lines FROM:TO`."
        )
    return f"{what} '{symbol}' not found in {file_path}. Available: {_qualified_symbol_names(nodes)}"


def get_ast_map(file_path: str, total_lines: int = 0, source: str | None = None) -> SymbolMap:
    """Get AST definitions with line ranges and parent class info.

    Primary: tldr structure (has line_start + line_end for most languages),
    enriched with parent info from tldr extract (class->method hierarchy).
    Fallback: tldr extract only (has line_number + parent, end lines computed).

    .. note::
       This reads from disk and delegates to the tldr daemon, which
       has a well-known file-watcher invalidation race. For callers that
       already hold the source text, prefer get_ast_map_from_source
       -- it parses in-memory and is race-free.

    With *source*, tldr reads that text and not the file on the disk, which the earlier edits of a batch can have left behind.
    """
    import logging
    import re
    import tempfile
    from pathlib import Path

    _log = logging.getLogger("fastedit.chunked_merge")

    # tldr (like tree-sitter) counts rows by scanning for "\n" -- a bare CR
    # (classic-Mac line ending) is invisible to it, collapsing every line of
    # a CR-only or CR-mixed file into one, which silently corrupts the
    # returned line_start/line_end for every symbol. Point tldr at an
    # LF-normalized temp copy instead when a bare CR is present: swapping a
    # "\r" not followed by "\n" for "\n" is a same-length, same-position
    # substitution, so the line numbers it returns stay valid indices into
    # the real file's own line list -- callers always slice their own
    # in-memory original_lines, never this temp file's content.
    query_path = file_path
    folder = None
    try:
        raw = Path(file_path).read_bytes() if source is None else source.encode("utf-8", "surrogateescape")
        if source is not None or re.search(rb"\r(?!\n)", raw):
            folder = tempfile.TemporaryDirectory(prefix="fastedit-")
            copy = Path(folder.name, Path(file_path).name)  # its name can say the type of the file, as `Makefile` does
            copy.write_bytes(re.sub(rb"\r(?!\n)", b"\n", raw))
            query_path = str(copy)
    except OSError as exc:
        if source is not None:  # the file on the disk can be another text
            if folder is not None:
                folder.cleanup()
            nodes = SymbolMap()
            nodes.failure = f"the copy of the text for it could not be written ({exc})"
            return nodes

    try:
        nodes = _get_ast_via_structure(query_path)
        if nodes.failure:
            return nodes  # it would not answer the second question either
        if nodes:
            _enrich_parents_from_extract(nodes, query_path)
            _log.info("get_ast_map: %d nodes via structure for %s", len(nodes), file_path)
            return nodes
        _log.debug("get_ast_map: structure returned 0 nodes, trying extract for %s", file_path)
        nodes = _get_ast_via_extract(query_path, total_lines)
        _log.info("get_ast_map: %d nodes via extract for %s", len(nodes), file_path)
        return nodes
    finally:
        if folder is not None:
            folder.cleanup()


def _enrich_parents_from_extract(nodes: SymbolMap, file_path: str) -> None:
    """Set parent class names on method nodes using tldr extract hierarchy.

    tldr structure returns a flat list (no parent info). tldr extract nests
    methods under their class. We call extract, build a line→parent map,
    and apply it to the structure nodes.
    """
    data, nodes.failure = ask_tldr("extract", file_path, "--format", "json")
    if data is None:
        return

    # Build line_number → parent_class_name map from extract hierarchy
    line_to_parent: dict[int, str] = {}
    for cls in data.get("classes", []):
        cls_name = cls.get("name", "")
        if not cls_name:
            continue
        for method in cls.get("methods", []):
            line = method.get("line_number")
            if line:
                line_to_parent[line] = cls_name

    # Apply to nodes: match by line_start
    for node in nodes:
        if node.kind in ("method", "function") and node.line_start in line_to_parent:
            node.parent = line_to_parent[node.line_start]


_OPENED_QUOTE_RE = re.compile(r"""[^=:]*[=:]\s*(?P<quote>\"{3}|'{3}|["'])(?!.*(?P=quote))""")


def _is_one_line_key(defn: dict, lines: list[str]) -> bool:
    """Whether a definition is a key whose value ends on its line, as ``x = 1`` in an INI file.

    The next line with a value is not deeper: one can follow below blank lines and comments. The value does not
    start with a quote that stays open, and the line has no backslash at its end.
    """
    if defn.get("kind") != "key" or not defn["line_start"] <= len(lines):
        return False
    line, width = lines[defn["line_start"] - 1], _leading_width(lines[defn["line_start"] - 1])
    filled = (text for text in lines[defn["line_start"]:] if text.strip())
    below = next((text for text in filled if _leading_width(text) > width or not text.lstrip().startswith(("#", ";"))), "")
    goes_on = _leading_width(below) > width
    return not goes_on and not line.rstrip().endswith("\\") and not _OPENED_QUOTE_RE.match(line)


def _leading_width(line: str) -> int:
    return len(line) - len(line.lstrip())


_COMMENT_LINE_RE = re.compile(r"\s*(?:/|\*|#|--|\(\*)")
_CLOSING_LINE_RE = re.compile(r"\s*(?:[])}|;]|\[@|\"{3}|'{3}|end\b)")


def _can_end_there(defn: dict, lines: list[str]) -> bool:
    """Whether the last line that `tldr` gives for a definition can be its own (issue #230).

    It ends a Scala function without braces in the line of the next definition. A last line that stands further left than
    the line with the name is not its own, and one as far left only when it closes something. Above the name there can be
    comments and annotations.
    """
    start, end = defn["line_start"], defn["line_end"]
    if not start <= end <= len(lines):
        return False
    name = re.compile(rf"(?<!\w){re.escape(defn['name'].rsplit('.', 1)[-1])}(?!\w)")
    named = (k for k in range(start, end + 1) if name.search(lines[k - 1]) and not _COMMENT_LINE_RE.match(lines[k - 1]))
    head = next(named, start)
    deeper = _leading_width(lines[end - 1]) - _leading_width(lines[head - 1])
    return end == head or deeper > 0 or (deeper == 0 and _CLOSING_LINE_RE.match(lines[end - 1]) is not None)


def _get_ast_via_structure(file_path: str) -> SymbolMap:
    """Primary: tldr structure --format compact → definitions with line ranges.

    For a file that tldr reads as text (GraphQL, a Makefile, INI) the range is
    the line of the name, also when the definition goes on below it.
    """
    nodes = SymbolMap()
    data, nodes.failure = ask_tldr("structure", file_path, "--format", "compact")
    files = (data or {}).get("files", [])
    if not files:
        return nodes
    try:
        with open(file_path, encoding="utf-8", errors="replace") as handle:
            lines = split_lines(handle.read())
    except FileNotFoundError:
        return nodes
    end_is_known = _is_one_line_key if data.get("language") == "text" else _can_end_there
    for defn in files[0].get("definitions", []):
        if defn.get("line_start") and defn.get("line_end"):
            nodes.append(ASTNode(
                name=defn["name"],
                kind=defn.get("kind", "unknown"),
                line_start=defn["line_start"],
                line_end=defn["line_end"],
                signature=defn.get("signature", ""),
                end_known=end_is_known(defn, lines),
            ))
    return nodes


def _get_ast_via_extract(file_path: str, total_lines: int = 0) -> SymbolMap:
    """Fallback: tldr extract → line_number only, compute end lines."""
    nodes = SymbolMap()
    data, nodes.failure = ask_tldr("extract", file_path, "--format", "json")
    if data is None:
        return nodes

    # Collect all entries with line numbers
    # (name, kind, line, signature, parent_class_name_or_None)
    raw: list[tuple[str, str, int, str, str | None]] = []

    for fn in data.get("functions", []):
        if fn.get("name") and fn.get("line_number"):
            raw.append((fn["name"], "function", fn["line_number"], "", None))

    for cls in data.get("classes", []):
        cls_name = cls.get("name", "")
        cls_line = cls.get("line_number", 0)
        if cls_name and cls_line:
            raw.append((cls_name, "class", cls_line, "", None))
        for method in cls.get("methods", []):
            if method.get("name") and method.get("line_number"):
                raw.append((method["name"], "method", method["line_number"], "", cls_name))

    if not raw:
        return nodes

    raw.sort(key=lambda x: x[2])

    # Compute end lines from consecutive entries
    if not total_lines:
        try:
            with open(file_path) as f:
                total_lines = sum(1 for _ in f)
        except OSError:
            total_lines = raw[-1][2] + 50  # rough estimate

    # B36: the old `next_entry.line_start - 1` rule truncated a class to the
    # line above its first method (the method is nested INSIDE the class, but
    # the rule clamped to it anyway) and let a method's end swallow following
    # lines tldr extract never reported (module constants, comments, the next
    # symbol's header). Use real end positions from the in-memory tree-sitter
    # map where the grammar is available; entries it cannot match fall back
    # to an order-aware clamp: an entry ends just before the next entry that
    # is NOT nested inside it, so a class spans its body and a method cannot
    # cross a sibling's header.
    true_ends = _extract_true_end_lines(file_path, raw)

    for i, (name, kind, line_start, sig, parent) in enumerate(raw):
        line_end = true_ends.get((name, parent, line_start))
        if line_end is None:
            line_end = _clamped_extract_end(i, raw, total_lines)
        nodes.append(ASTNode(
            name=name, kind=kind,
            line_start=line_start, line_end=line_end,
            signature=sig, parent=parent,
        ))
    return nodes


def _extract_true_end_lines(
    file_path: str,
    raw: list[tuple[str, str, int, str, str | None]],
) -> dict[tuple[str, str | None, int], int]:
    """Map ``(name, parent, line_start)`` to the tree-sitter ``line_end``.

    tldr extract only reports start lines. Reading the file and parsing it
    in-memory yields exact end positions for every entry the grammar covers;
    the result is keyed so each extract entry can adopt its own node's end.
    Returns an empty dict when the file cannot be read or the language has
    no tree-sitter grammar — callers then fall back to the order-aware
    clamp. Line numbers stay valid against the original file either way:
    a bare CR is replaced with LF by a same-length, same-position
    substitution before parsing.
    """
    from pathlib import Path

    from ..split_join import normalize_bare_cr_for_ast

    try:
        source = Path(file_path).read_text(encoding="utf-8", errors="replace")
    except (OSError, ValueError):
        return {}

    reference = get_ast_map_from_source(normalize_bare_cr_for_ast(source), file_path)
    if not reference:
        return {}

    ends: dict[tuple[str, str | None, int], int] = {}
    for node in reference:
        ends.setdefault((node.name, node.parent, node.line_start), node.line_end)
    return ends


def _clamped_extract_end(
    index: int,
    raw: list[tuple[str, str, int, str, str | None]],
    total_lines: int,
) -> int:
    """Order-aware end line for extract entry ``index`` (B36 fallback).

    The entry ends immediately before the next entry that is NOT nested
    inside it — its own methods and inner definitions are skipped, so a
    class spans its body instead of stopping at its first member. When every
    following entry is nested inside it, the entry extends to EOF.
    """
    for j in range(index + 1, len(raw)):
        if not _extract_entry_nested_in(j, index, raw):
            return raw[j][2] - 1
    return total_lines


def _extract_entry_nested_in(
    entry_idx: int,
    ancestor_idx: int,
    raw: list[tuple[str, str, int, str, str | None]],
) -> bool:
    """True when ``raw[entry_idx]`` is (per its parent chain) inside
    ``raw[ancestor_idx]``.

    Walks the parent-name chain upward, at each step choosing the closest
    preceding entry with that name — the best available evidence when only
    start lines and immediate parent names are known. The ``seen`` set guards
    against parent-name cycles.
    """
    child = raw[entry_idx]
    ancestor = raw[ancestor_idx]
    if entry_idx == ancestor_idx or child[2] <= ancestor[2]:
        return False
    parent_name = child[4]
    cursor_line = child[2]
    seen: set[str] = set()
    while parent_name and parent_name not in seen:
        seen.add(parent_name)
        if parent_name == ancestor[0]:
            return True
        step = None
        for mid in raw:
            if (mid[0] == parent_name and mid[2] < cursor_line
                    and (step is None or mid[2] > step[2])):
                step = mid
        if step is None:
            return False
        parent_name = step[4]
        cursor_line = step[2]
    return False


def _contains_span(outer: ASTNode, inner: ASTNode) -> bool:
    """True when ``outer``'s line span strictly encloses ``inner``'s.

    Equal spans do not count as containment: two entries covering the same
    lines are duplicates of one symbol, not ancestor and descendant.
    """
    if (outer.line_start, outer.line_end) == (inner.line_start, inner.line_end):
        return False
    return outer.line_start <= inner.line_start and outer.line_end >= inner.line_end


def _owner_of(node) -> str | None:
    """The names around the definition *node*, outermost first, or None at the top of the file; see ``ASTNode.owner``.

    An ``if`` block, an ``export`` or a template around it is no owner.
    """
    def text(part) -> str:
        return part.text.decode(errors="replace").replace("::", ".")

    names: list[str] = []
    receiver = node.child_by_field_name("receiver")  # Go: ``func (k *K[T]) go()``
    if receiver is not None:
        kind = _first_descendant_of_type(receiver, ("type_identifier",))
        names.append(text(kind) if kind is not None else "?")
    singleton = node.child_by_field_name("object")  # Ruby: ``def K.go``
    if singleton is not None:
        names.append(text(singleton))
    scopes, declarator = [], node.child_by_field_name("declarator")  # C++: ``void N::K::go()``
    while declarator is not None:
        if (scope := declarator.child_by_field_name("scope")) is not None:
            scopes.append(text(scope).split("<")[0])
        declarator = declarator.child_by_field_name("declarator") or (
            declarator.child_by_field_name("name") if scope is not None else None
        )
    names[:0] = scopes
    child, around = node, node.parent
    while around is not None:
        name, body = around.child_by_field_name("name"), around.child_by_field_name("body")
        if name is not None and body is not None and body.start_byte <= child.start_byte:
            names.insert(0, text(name))
        elif around.type in _NAMELESS_OWNER_NODE_TYPES and name is None:
            names.insert(0, "?")
        child, around = around, around.parent
    return ".".join(names) or None


def _path_of(node: ASTNode, ast_nodes: list[ASTNode]) -> str:
    """:func:`_qualified_name` with the owner of the outermost symbol in front of it."""
    outermost = node
    while outermost.parent:
        around = next((
            n for n in ast_nodes
            if n is not outermost and n.name == outermost.parent and _contains_span(n, outermost)
        ), None)
        if around is None:
            break
        outermost = around
    owner = "?" if outermost.parent == "" else outermost.owner
    return f"{owner}." * bool(owner) + _qualified_name(node, ast_nodes)


def _qualified_name(node: ASTNode, ast_nodes: list[ASTNode]) -> str:
    """Full dotted path to ``node`` (e.g. ``Outer.Inner.save``).

    Walks the ``parent`` chain outward, verifying each step by line
    containment so two same-named ancestors in different scopes cannot be
    confused. Falls back to the raw parent name when the enclosing node is
    not present in the map (tldr occasionally lists methods without their
    class). Each step moves to a strictly larger span, so the walk cannot
    cycle.
    """
    labels = [node.name]
    current = node
    while current.parent:
        container = next(
            (n for n in ast_nodes
             if n is not current
             and n.name == current.parent
             and _contains_span(n, current)),
            None,
        )
        if container is None:
            labels.append(current.parent)
            break
        labels.append(container.name)
        current = container
    return ".".join(reversed(labels))


def _has_ancestor_chain(
    node: ASTNode,
    parts: list[str],
    ast_nodes: list[ASTNode],
) -> bool:
    """True when ``node``'s ancestry matches ``parts`` (outermost first).

    The immediate parent must equal the innermost segment (the ``parent``
    field, populated by both the tldr extract hierarchy and the in-memory
    tree-sitter walker). Every outer segment is verified by walking to the
    enclosing node — line containment disambiguates same-named ancestors.
    """
    if not parts:
        return True
    inner_name = parts[-1]
    if node.parent != inner_name:
        return False
    containers = [
        n for n in ast_nodes
        if n is not node
        and n.name == inner_name
        and _contains_span(n, node)
    ]
    if not containers:
        # The parent name matches but no enclosing node is present in the
        # map — accept on the name evidence available; outer segments cannot
        # be verified and are treated as satisfied.
        return True
    return any(_has_ancestor_chain(c, parts[:-1], ast_nodes) for c in containers)


# A form that starts the path at the top of the file, so that a name that members also have can
# still be named (issue #143). Not a leading dot: `.header` is a CSS class and `header` an element.
_TOP_SUFFIX = "@top"


def symbol_name(symbol: str) -> str:
    """*symbol* without the `@top` form: what the definition is called in the file."""
    return symbol.removesuffix(_TOP_SUFFIX)


def _matching(name: str, ast_nodes: list[ASTNode]) -> list[ASTNode]:
    """The definitions that *name* stands for. More than one makes it ambiguous."""
    # B3 literal pass: a symbol named exactly `name` wins over every other reading.
    found: dict[tuple[str | None, int, int], ASTNode] = {}
    names = {node.name for node in ast_nodes}
    for node in ast_nodes:
        # A parent that is no symbol itself is a part of the name: `aws_ami.x` is not also `data.aws_ami.x` (issue #198). A
        # label stays one beside a `variable "aws_ami"` (issue #232).
        qualified = node.parent and (node.parent_is_label or node.parent not in names) and f"{node.parent}.{node.name}" == name
        if node.name == name or qualified:
            found.setdefault((node.parent, node.line_start, node.line_end), node)
    # The name as it stands comes first: a key can be called `key@top`. Then the `@top` form.
    for path in dict.fromkeys((name, symbol_name(name))):
        if found:
            break
        parts = path.split(".")
        # Collapse map entries describing the SAME symbol twice (same name,
        # parent, and span) so duplicated maps cannot manufacture a false
        # ambiguity. Distinct spans mean distinct symbols — e.g. two overloaded
        # method signatures stay distinct and ambiguous.
        for node in ast_nodes:
            if node.name != parts[-1] and not path.endswith(f".{node.name}") and path != node.name:
                continue
            if path != name:
                matches = _path_of(node, ast_nodes) == path
            else:
                matches = node.name == parts[-1] and (
                    len(parts) == 1 or _has_ancestor_chain(node, parts[:-1], ast_nodes)
                    or f".{_path_of(node, ast_nodes)}".endswith(f".{path}")
                )
            if matches:
                found.setdefault((node.parent, node.line_start, node.line_end), node)
    # A match fully contained inside another match is a MEMBER of it — a
    # Java/Kotlin constructor sharing its class's name, a nested class with
    # the same name. For the bare name the outermost match is the target the
    # caller means (legacy first-match behaviour agreed: the class header
    # sorts first); the member stays reachable via its qualified path
    # (``Store.Store``). Only genuinely competing matches — siblings or
    # unrelated definitions — are ambiguous (B25).
    return [
        n for n in found.values()
        if not any(other is not n and _contains_span(other, n) for other in found.values())
    ]


def _ambiguity(name: str, matches: list[ASTNode], ast_nodes: list[ASTNode]) -> ValueError:
    """The refusal of *name*. It offers only forms that stand for exactly one definition."""
    forms, unnamed = set(), []
    for node in matches:
        qualified, whole = _qualified_name(node, ast_nodes), _path_of(node, ast_nodes)
        for form in (qualified, whole, whole + _TOP_SUFFIX):
            if "?" not in form and _matching(form, ast_nodes) == [node]:
                forms.add(form)
                break
        else:
            unnamed.append(node)
    message = f"Symbol '{name}' is ambiguous: {len(matches)} definitions match."
    if forms:
        message += f" Qualify it as one of: {', '.join(sorted(forms))}"
    if unnamed:
        spans = ", ".join(f"L{n.line_start}-{n.line_end}" for n in sorted(unnamed, key=lambda n: n.line_start))
        message += f"{'.' if forms else ''} No name tells apart the ones at {spans}: use `fastedit edit <file> --lines FROM:TO` with --snippet or --delete."
    return ValueError(message)


def _resolve_symbol(name: str, ast_nodes: list[ASTNode], *, goes_away: bool = False) -> ASTNode | None:
    """The node that :func:`_find_symbol` finds. ValueError when its end is not known (issue #178)."""
    node = _find_symbol(name, ast_nodes, goes_away=goes_away)
    if node is not None and not node.end_known:
        raise ValueError(
            f"fastedit cannot tell where the {node.kind} '{name}' ends in this type of file; it starts at line "
            f"{node.line_start}. Give the lines instead: `fastedit edit <file> --lines FROM:TO` with --snippet or --delete. "
            f"To change only that line, `--lines {node.line_start}:{node.line_start}` does it."
        )
    return node


def _find_symbol(name: str, ast_nodes: list[ASTNode], *, goes_away: bool = False) -> ASTNode | None:
    """Find an AST node by name, supporting dotted qualification.

    Grammar:
      - bare identifier: ``save``
      - dotted path, any depth: ``Class.method``, ``Class.Inner.method``
      - either one with ``@top``: the path starts at the top of the file,
        so ``save@top`` is the ``save`` that belongs to nothing

    A dotted path matches the node whose name is the last segment and whose
    ancestry matches the remaining segments (see
    :func:`_has_ancestor_chain`). A bare name that matches more than one
    DISTINCT node — two classes each defining ``save`` — raises ValueError
    listing every match's qualified name (B25): first-match-wins silently
    edited the wrong symbol. A dotted path that still matches several nodes
    (e.g. two same-named nested classes) is ambiguous too.

    A match fully contained inside another match (a constructor sharing its
    class's name) is not a competitor: the outermost match wins and the
    member stays reachable via its qualified path.

    B3: a node whose FULL name equals the query resolves first. Data and
    config formats name their symbols with dots baked in (CSS selectors,
    TOML dotted keys, Elixir dotted aliases), which the dotted-qualification
    grammar below would mis-split into ancestor segments; an exact literal
    name is the most specific reading of the query and wins whenever a
    single distinct symbol carries it. Multiple distinct literal matches are
    ambiguous (same B25 refusal as bare duplicates).

    The name of a type means its definition, not an ``impl`` or ``extension``
    that adds to it (issue #255). With *goes_away* it stays ambiguous: a
    delete, a move or a planned rename is about all of them.

    Returns None when nothing matches — callers keep their existing
    not-found refusal behaviour.
    """
    matches = _matching(name, ast_nodes)
    if len(matches) > 1 and not goes_away:
        adding = frozenset().union(*_WORDS_THAT_EXTEND_A_TYPE.values())
        defining = [node for node in matches if node.word not in adding]
        # `extension Date` beside a `Date` inside of another type is about a type that this file does not define.
        if len(defining) == 1 and len({_path_of(node, ast_nodes) for node in matches}) == 1:
            return defining[0]
    if len(matches) > 1:
        raise _ambiguity(name, matches, ast_nodes)
    return matches[0] if matches else None


def _qualified_symbol_names(ast_nodes: list[ASTNode]) -> list[str]:
    """Build qualified symbol names for error messages.

    Methods with a parent class become 'Class.method'.
    If a name appears only once, use the bare name.
    Duplicate names get qualified to help Claude disambiguate.
    """
    # Count occurrences of each name
    name_counts: dict[str, int] = {}
    for node in ast_nodes:
        name_counts[node.name] = name_counts.get(node.name, 0) + 1

    result = []
    for node in ast_nodes:
        if node.name == "__init__":
            # Always qualify __init__ — it's always a duplicate
            if node.parent:
                result.append(f"{node.parent}.{node.name}")
            continue
        if name_counts[node.name] > 1 and node.parent:
            result.append(f"{node.parent}.{node.name}")
        else:
            result.append(node.name)
    return result
