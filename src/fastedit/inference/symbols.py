"""Deterministic symbol operations: delete and move.

Pure AST-based operations that require no model inference.
Uses tldr to find exact line ranges and splices code.
"""

from __future__ import annotations

import tempfile
from collections import Counter
from pathlib import Path

from ..data_gen.ast_analyzer import detect_language
from .ast_utils import (
    _IMPORTS_SYMBOL_KIND,
    ASTNode,
    BatchEdit,
    ChunkedMergeResult,
    DeleteResult,
    MoveResult,
    _resolve_symbol,
    code_behind,
    get_ast_map,
    get_ast_map_from_source,
    symbol_not_found,
)
from .surroundings import (
    Surroundings,
    blank_lines_around,
    gap_to_sibling_above,
    header_length,
    indentation,
    is_last_in_its_block,
    note_on_attached,
    parent_lines,
)


def delete_symbol(
    file_path: str,
    symbol: str,
    language: str | None = None,
) -> DeleteResult:
    """Delete a function, method, or class from a file using AST line ranges.

    Pure deterministic operation -- no model inference. Uses in-memory
    tree-sitter (via get_ast_map_from_source) for authoritative line
    ranges. Works across all 16 languages supported by tree-sitter.

    Prefers the in-memory path over get_ast_map (which shells out to
    tldr structure) because tldr's structure extractor has a known
    bug where @decorator-wrapped Python functions are mis-reported:
    the decorated function's span is missing and the NEXT function
    inherits its line numbers, silently corrupting deletes. See
    docs/testing-matrix.md for the repro. The in-memory walker correctly
    spans the decorated_definition AST node including the decorator.

    Args:
        file_path: Path to the source file.
        symbol: Name of the function, method, or class to delete.
        language: Optional language for parse validation.

    Returns:
        DeleteResult with the modified code.

    Raises:
        ValueError: If the symbol is not found in the file's AST.
    """
    # io_utils/split_join are deliberately function-body imports (kept out
    # of the module import surface); get_ast_map_from_source itself needs no
    # local import -- it is already imported at module level above.
    from ..io_utils import read_source
    from ..split_join import (
        detect_line_ending,
        normalize_bare_cr_for_ast,
        split_lines_keepends,
    )

    path = Path(file_path)
    # B21: strict decode -- an undecodable byte must never become U+FFFD in
    # the spliced output. UnsupportedEncodingError (a ValueError) propagates
    # to the caller's existing refusal handling. The codec is the caller's
    # write concern: the writer re-reads/holds the encoding for _atomic_write.
    original_code, _ = read_source(path)
    # Issue 36: spans come from tree-sitter rows (CRLF/LF/CR only), so the line view uses the same splitter.
    original_lines = split_lines_keepends(original_code)
    total_lines = len(original_lines)

    # In-memory AST -- bypasses tldr's decorator-span bug. Feed it an
    # LF-normalized copy so a lone CR (invisible to tree-sitter's row
    # counting) does not collapse the whole file into one line; the
    # returned line numbers stay valid against original_lines either way.
    # B3: the caller's `language` rides along as an explicit hint so
    # extension-unwired languages (all-grammars extras) still resolve.
    ast_nodes = get_ast_map_from_source(
        normalize_bare_cr_for_ast(original_code), file_path, language,
    )
    if not ast_nodes:
        ast_nodes = get_ast_map(file_path, total_lines)

    # Find the target node (supports 'Class.method' qualification)
    target = _resolve_symbol(symbol, ast_nodes, goes_away=True)

    if target is None:
        raise ValueError(symbol_not_found(symbol, file_path, ast_nodes))

    # For methods, delete just the method. For top-level items, find
    # enclosing boundaries to clean up properly.
    from .shared_lines import refuse_shared_lines

    refuse_shared_lines(original_code, target, file_path, language, "deleting it")
    around = Surroundings(original_code, language or detect_language(file_path))
    first_line = around.first_line(target.line_start, header_length(file_path, original_lines), target.line_end)
    start_idx, end_idx = first_line - 1, target.line_end  # 0-indexed, exclusive end
    while end_idx > target.line_start and not original_lines[end_idx - 1].strip():
        end_idx -= 1  # the range of a YAML key can hold the blank lines below it

    # One side's blank lines leave with the symbol, so that the gap to what follows stays as it was.
    gap = _gap_that_goes(around, original_lines, start_idx, end_idx)
    leaving = {*gap, *range(start_idx, end_idx)}
    order = [index for index in range(total_lines) if index not in leaving]
    result_lines = [original_lines[index] for index in order]
    # A file without a final line end stays without one when its last line leaves.
    if result_lines and total_lines - 1 in leaving and not original_lines[-1].endswith(("\n", "\r")):
        result_lines[-1] = result_lines[-1].rstrip("\r\n")
    _part_headings(result_lines, order, ast_nodes, detect_line_ending(original_code), file_path, language)
    merged_code = "".join(result_lines)
    lines_removed = len(leaving)

    parse_valid = True
    if language:
        from ..data_gen.ast_analyzer import validate_parse
        parse_valid = validate_parse(merged_code, language)

    return DeleteResult(
        merged_code=merged_code,
        parse_valid=parse_valid,
        deleted_symbol=target.name,
        deleted_kind=target.kind,
        deleted_lines=(first_line, target.line_end),
        lines_removed=lines_removed,
        note=note_on_attached(first_line, target.line_start) + _note_on_tags(target) + (
            f"\nnote: {behind!r} stood behind '{target.name}' on line {target.line_end} and is gone too."
            if (behind := code_behind(target, original_lines)) else ""
        ),
    )


def _note_on_tags(section: ASTNode) -> str:
    """A sentence for the answer when a block of tags around a Markdown section stays, which can be empty then."""
    if section.insert_line <= section.line_end:
        return ""
    return f" The tags around it stay, line {section.insert_line} of the old file closes them."


def _part_headings(
    lines: list[str], order: list, nodes: list[ASTNode], line_ending: str, file_path: str, language: str | None,
) -> None:
    """Put a blank line where an edit brought other text right above an underlined heading: it would join it (issue #249).

    *order* holds for each of *lines* its index in the file before the edit, and None for a line the edit added.
    ValueError when a heading that stays would be none in the new place, as an indented one below a list.
    """
    headings = {node.line_start - 1 for node in nodes if node.head_end}
    if not headings:
        return
    seams, seam = [], None  # seam: where lines came together in the run of text that a line stands in
    for place, old in enumerate(order):
        if not lines[place].strip():
            seam = None
            continue
        if place and lines[place - 1].strip() and order[place - 1] != old - 1:
            seam = place
        if old in headings and seam is not None:
            seams.append(seam)
            seam = None
    for place in reversed(seams):
        lines.insert(place, line_ending)
        order.insert(place, None)
    from ..split_join import normalize_bare_cr_for_ast

    after = get_ast_map_from_source(normalize_bare_cr_for_ast("".join(lines)), file_path, language)
    still = {node.line_start - 1 for node in after if node.head_end}
    stays = [node for node in nodes if node.head_end and node.line_start - 1 in order]
    if lost := [node.name for node in stays if order.index(node.line_start - 1) not in still]:
        raise ValueError(
            f"the underlined heading '{lost[0]}' would be no heading after this edit, as an indented one below a list is. "
            f"Nothing was changed. Remove its indentation first, or use `fastedit edit <file> --lines FROM:TO`."
        )


def _gap_that_goes(around: Surroundings, lines: list[str], start: int, end: int) -> range:
    """The blank lines that leave with ``lines[start:end]``; the gap towards the end of its block stays."""
    above, below = blank_lines_around(lines, start, end)
    following = below
    while following < len(lines) and (not lines[following].strip() or around.attached_at(following)):
        following += 1  # a comment can have any indentation, so it does not end a block
    last = is_last_in_its_block(lines, start, following)
    return range(above, start) if last and not around.ends_a_text(start) else range(end, below)


def move_symbol(
    file_path: str,
    symbol: str,
    after: str,
    language: str | None = None,
) -> MoveResult:
    """Move a function, method, or class to after another symbol.

    Pure deterministic operation -- no model inference. Uses the in-memory
    tree-sitter map (get_ast_map_from_source, same as delete_symbol) to find
    the exact line ranges and splices the code. Handles decorators, trailing
    blank lines, and proper spacing.

    Args:
        file_path: Path to the source file.
        symbol: Name of the symbol to move.
        after: Name of the symbol to insert after.
        language: Optional language for parse validation.

    Returns:
        MoveResult with the modified code.

    Raises:
        ValueError: If either symbol is not found, they are the same, the target
            is a part of the symbol, their indentation differs, or the move would
            change the structure.
    """
    from ..io_utils import read_source
    from ..split_join import (
        detect_line_ending,
        normalize_bare_cr_for_ast,
        split_lines_keepends,
    )

    if symbol == after:
        raise ValueError(f"Cannot move '{symbol}' after itself.")

    path = Path(file_path)
    # B21: strict decode -- see delete_symbol. For a UTF-8-BOM file the
    # utf-8-sig codec strips the BOM here; the writer restores it at the
    # true start of the file via the codec/BOM policy in _atomic_write.
    original_code, _ = read_source(path)
    # A UTF-8 BOM is a file-level marker, not part of line 1's content.
    # Strip it before splitting into lines so it can never ride along as
    # embedded text on whichever symbol happens to occupy line 1 -- _atomic_write
    # restores it at the true start of the file once the move is written.
    # (No-op on the normal read_source path -- utf-8-sig already stripped
    # it -- but kept for text that still carries a leading U+FEFF.)
    had_bom = original_code.startswith("﻿")
    if had_bom:
        original_code = original_code[1:]
    # Issue 36: spans come from tree-sitter rows (CRLF/LF/CR only), so the line view uses the same splitter.
    original_lines = split_lines_keepends(original_code)
    total_lines = len(original_lines)
    line_ending = detect_line_ending(original_code)

    # B35: in-memory AST — the same authoritative source delete_symbol uses.
    # The disk-based get_ast_map consults the tldr daemon, whose cache can
    # hold pre-write line numbers for a file that was just rewritten; a move
    # spliced from stale coordinates corrupts both the moved span and its
    # neighbours. A bare CR is swapped for LF by a same-length, same-position
    # substitution first (tree-sitter counts rows by scanning for "\n"), so
    # the returned line numbers stay valid against original_lines. B3: the
    # caller's `language` rides along as an explicit hint.
    ast_nodes = get_ast_map_from_source(
        normalize_bare_cr_for_ast(original_code), file_path, language,
    )
    parsed = bool(ast_nodes)
    if not ast_nodes:
        # Unsupported extension / missing grammar — fall back to the tldr
        # path as delete_symbol does.
        ast_nodes = get_ast_map(file_path, total_lines)

    # Find both nodes (supports 'Class.method' qualification)
    source_node = _resolve_symbol(symbol, ast_nodes, goes_away=True)
    target_node = _resolve_symbol(after, ast_nodes)

    if source_node is None:
        raise ValueError(symbol_not_found(symbol, file_path, ast_nodes))
    if target_node is None:
        raise ValueError(symbol_not_found(after, file_path, ast_nodes, "Target"))

    # The symbol moves without blank lines; the gaps are decided apart (issue #136).
    src_start, src_end = source_node.line_start - 1, source_node.line_end  # 0-indexed, exclusive end
    if src_start < target_node.line_start <= target_node.line_end <= src_end:
        raise ValueError(f"Cannot move '{symbol}' after '{after}', which is a part of it.")
    # With another indentation the code changes its meaning, and lines below the target that are no
    # symbols, such as a call in the same `if` block, would fall into the moved function.
    if indentation(original_lines[src_start]) != indentation(original_lines[target_node.line_start - 1]):
        raise ValueError(
            f"Cannot move '{symbol}' after '{after}': their indentation differs, and move does not change it. "
            "Delete it first, then insert its code with `edit --after`."
        )
    from .shared_lines import refuse_insert_below, refuse_shared_lines

    refuse_shared_lines(original_code, source_node, file_path, language, "moving it")
    refuse_insert_below(original_code, target_node, file_path, language)
    around = Surroundings(original_code, language or detect_language(file_path))
    first_line = around.first_line(source_node.line_start, header_length(file_path, original_lines), source_node.line_end)
    src_start = first_line - 1
    moved = original_lines[src_start:src_end]
    # Line numbers of the original, so that every line can be found again in the result.
    gap = _gap_that_goes(around, original_lines, src_start, src_end)
    leaving = {*gap, *range(src_start, src_end)}
    order = [line for line in range(total_lines) if line not in leaving]
    remaining = [original_lines[line] for line in order]
    if not gap and source_node.insert_line != source_node.line_end:  # a closing tag touches the section (issue #240)
        gap = range(blank_lines_around(original_lines, src_start, src_start)[0], src_start)

    target_start, target_end = order.index(target_node.line_start - 1), target_node.insert_line
    if target_end >= src_end:  # also when the target holds the symbol
        target_end -= total_lines - len(order)
    _, below = blank_lines_around(remaining, target_start, target_end)
    parents = parent_lines(ast_nodes)
    if not is_last_in_its_block(remaining, target_start, below):
        gap = order[target_end:below]
    else:  # where that tells nothing, the gap of the old place stays
        found_gap = gap_to_sibling_above(original_lines, ast_nodes, target_node, range(src_start, src_end))
        gap = gap if found_gap is None else found_gap
    gap = [original_lines[line] for line in gap]
    if not gap and target_node.insert_line > target_node.line_end:
        gap = [line_ending]  # right below a closing tag a heading is a part of the HTML (issue #246)

    # Only the last line of a file can lack its line end. Without one the line spliced
    # below it would be glued to it, exit code 0. The end of the file keeps its state.
    unterminated = bool(original_lines) and not original_lines[-1].endswith(("\n", "\r"))
    head, tail = remaining[:target_end], remaining[target_end:]
    order = [*order[:target_end], *[None] * len(gap), *range(src_start, src_end), *order[target_end:]]
    result_lines = [
        line if line.endswith(("\n", "\r")) else line + line_ending for line in [*head, *gap, *moved, *tail]
    ]
    _part_headings(result_lines, order, ast_nodes, line_ending, file_path, language)
    if unterminated:
        result_lines[-1] = result_lines[-1].rstrip("\r\n")
    merged_code = "".join(result_lines)

    # The moved symbol must stand beside its target, and every other one where it was. Equal indentation
    # does not tell this: Markdown headings have none, and a function in an `if` block has that of a method.
    # Names do not tell it either: a repeated one has a number that depends on the order in the file.
    after_nodes = get_ast_map_from_source(normalize_bare_cr_for_ast(merged_code), file_path, language)
    new_line = {old + 1: new + 1 for new, old in enumerate(order) if old is not None}
    source_parent, target_parent = parents[id(source_node)], parents[id(target_node)]
    # The import block is only listed at the top of a file, so another symbol can bring it in or out of the list.
    # When it is the one that moves, it must stay listed: else it stands below code that can need it.
    left_out = {_IMPORTS_SYMBOL_KIND} - {source_node.kind}
    wanted = Counter(
        (new_line[node.line_start], new_line.get(target_parent if node is source_node else parents[id(node)]))
        for node in ast_nodes if node.kind not in left_out
    )
    found = parent_lines(after_nodes)
    after_nodes = [node for node in after_nodes if node.kind not in left_out]
    one_is_a_member = (source_parent is None) != (target_parent is None)
    if one_is_a_member or (parsed and wanted != Counter((node.line_start, found[id(node)]) for node in after_nodes)):
        raise ValueError(
            f"Cannot move '{symbol}' after '{after}': there it would not stand beside '{after}', or another symbol "
            "would get another parent. Choose a target on the same level."
        )
    if had_bom:
        merged_code = "﻿" + merged_code

    # Calculate new position
    new_start = order.index(src_start) + 1  # 1-indexed
    new_end = new_start + (source_node.line_end - first_line)

    parse_valid = True
    if language:
        from ..data_gen.ast_analyzer import validate_parse
        parse_valid = validate_parse(merged_code, language)

    return MoveResult(
        merged_code=merged_code,
        parse_valid=parse_valid,
        moved_symbol=source_node.name,
        moved_kind=source_node.kind,
        note=note_on_attached(first_line, source_node.line_start) + _note_on_tags(source_node),
        from_lines=(first_line, source_node.line_end),
        after_symbol=target_node.name,
        new_lines=(new_start, new_end),
    )


def batch_chunked_merge(
    original_code: str,
    edits: list[BatchEdit],
    file_path: str,
    merge_fn,
    language: str | None = None,
    padding: int = 30,
) -> ChunkedMergeResult:
    """Apply multiple edits to a file sequentially in one call.

    Each edit is applied via chunked_merge, with the result fed into the
    next edit. A temp file is used for AST analysis between edits so the
    original file is untouched until all edits succeed.

    Args:
        original_code: Full original file content.
        edits: List of BatchEdit operations to apply in order.
        file_path: Path to the file (for language detection / suffix).
        merge_fn: Callable(original_chunk, snippet, language) -> MergeResult.
        language: Optional language for validation.
        padding: Lines of context padding around edit regions.

    Returns:
        ChunkedMergeResult with all edits applied. ``chunks_rejected``
        accumulates every per-edit hallucination rejection so batch
        callers (MCP fast_batch_edit/fast_multi_edit, CLI) can apply the
        same fail-loud gates a single fast_edit applies.
    """
    # Import here to avoid circular import
    from .chunked_merge import _normalize_merged_eol, chunked_merge

    if not edits:
        return ChunkedMergeResult(
            merged_code=original_code,
            parse_valid=True,
            chunks_used=0,
            chunk_regions=[],
            model_tokens=0,
            latency_ms=0.0,
            chunks_rejected=0,
        )

    current_code = original_code
    total_tokens = 0
    total_latency = 0.0
    total_rejected = 0
    total_retries = 0
    rejected_edits: list[int] = []
    all_regions: list[tuple[int, int]] = []

    notes = ""

    # Temp file for AST analysis between edits
    suffix = Path(file_path).suffix
    with tempfile.NamedTemporaryFile(
        mode="w", suffix=suffix, delete=False, encoding="utf-8",
    ) as f:
        tmp_path = f.name
        f.write(current_code)

    try:
        for i, edit in enumerate(edits):
            result = chunked_merge(
                original_code=current_code,
                snippet=edit.snippet,
                file_path=tmp_path,
                merge_fn=merge_fn,
                language=language,
                padding=padding,
                after=edit.after,
                replace=edit.replace,
                preserve_siblings=edit.preserve_siblings,
            )
            current_code = result.merged_code
            total_tokens += result.model_tokens
            total_latency += result.latency_ms
            total_rejected += result.chunks_rejected
            if result.chunks_rejected:
                rejected_edits.append(i)
            total_retries += result.retries
            notes += result.note
            all_regions.extend(result.chunk_regions)

            # Update temp file for next edit's AST analysis
            if i < len(edits) - 1:
                Path(tmp_path).write_text(current_code, encoding="utf-8")
    finally:
        Path(tmp_path).unlink(missing_ok=True)

    # Issue 63: writing the chunks that passed while dropping the ones that
    # failed reports success for a half-done batch. When every edit failed,
    # return as before: the callers' all-rejected gates report that.
    if 0 < total_rejected < len(all_regions):
        failed = ", ".join(map(str, rejected_edits))
        raise ValueError(
            f"{total_rejected} of {len(all_regions)} chunk(s) failed validation (edit(s) {failed}, counting from 0), "
            "so nothing was written. Fix or drop them, or use "
            "`fastedit edit FILE --lines FROM:TO`"
        )

    # Step 14 (B41): single choke point for every batch caller (CLI
    # batch-edit/multi-edit and MCP fast_batch_edit/fast_multi_edit all
    # compose chunked_merge through here). Each per-edit result is already
    # funneled inside chunked_merge against ITS input; this final funnel
    # guarantees the assembled output is EOL- and trailing-newline-consistent
    # with the ORIGINAL file the batch started from — bare-LF pieces a
    # merge dropped can no longer survive to the write path. Idempotent on
    # an already-consistent result.
    current_code = _normalize_merged_eol(current_code, original_code)

    parse_valid = True
    if language:
        from ..data_gen.ast_analyzer import validate_parse
        parse_valid = validate_parse(current_code, language)

    return ChunkedMergeResult(
        merged_code=current_code,
        parse_valid=parse_valid,
        chunks_used=len(all_regions),
        chunk_regions=all_regions,
        model_tokens=total_tokens,
        latency_ms=total_latency,
        chunks_rejected=total_rejected,
        retries=total_retries,
        note=notes,
    )
