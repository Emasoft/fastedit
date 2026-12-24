"""Deterministic symbol operations: delete and move.

Pure AST-based operations that require no model inference.
Uses tldr to find exact line ranges and splices code.
"""

from __future__ import annotations

import tempfile
from collections import Counter
from itertools import takewhile
from pathlib import Path

from .ast_utils import (
    _IMPORTS_SYMBOL_KIND,
    BatchEdit,
    ChunkedMergeResult,
    DeleteResult,
    MoveResult,
    _qualified_symbol_names,
    _resolve_symbol,
    get_ast_map,
    get_ast_map_from_source,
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
    from ..split_join import normalize_bare_cr_for_ast, split_lines_keepends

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
    target = _resolve_symbol(symbol, ast_nodes)

    if target is None:
        available = _qualified_symbol_names(ast_nodes)
        raise ValueError(
            f"Symbol '{symbol}' not found in {file_path}. "
            f"Available: {available}"
        )

    # For methods, delete just the method. For top-level items, find
    # enclosing boundaries to clean up properly.
    start_idx = target.line_start - 1  # 0-indexed
    end_idx = target.line_end           # exclusive

    # Strip ALL trailing blank lines that separated the deleted symbol from
    # whatever follows it. Consuming only a single blank line (the previous
    # behavior) left a stray extra blank line behind whenever the file used
    # a 2-blank-line separator style (e.g. PEP 8 top-level defs): the
    # leading blank lines already preserved before start_idx become the new
    # separator, so any trailing blanks left uncollapsed are pure surplus.
    # This was a silent, deterministic (exit 0) formatting corruption.
    while end_idx < total_lines and original_lines[end_idx].strip() == "":
        end_idx += 1

    result_lines = original_lines[:start_idx] + original_lines[end_idx:]
    merged_code = "".join(result_lines)
    lines_removed = end_idx - start_idx

    parse_valid = True
    if language:
        from ..data_gen.ast_analyzer import validate_parse
        parse_valid = validate_parse(merged_code, language)

    return DeleteResult(
        merged_code=merged_code,
        parse_valid=parse_valid,
        deleted_symbol=target.name,
        deleted_kind=target.kind,
        deleted_lines=(target.line_start, target.line_end),
        lines_removed=lines_removed,
    )


def _indentation(line: str) -> str:
    return line[:len(line) - len(line.lstrip(" \t"))]


def _blank_lines_around(lines: list[str], start: int, end: int) -> tuple[int, int]:
    """Where the blank lines above ``lines[start:end]`` begin and where those below it end."""
    while start > 0 and not lines[start - 1].strip():
        start -= 1
    while end < len(lines) and not lines[end].strip():
        end += 1
    return start, end


def _is_last_in_its_block(lines: list[str], start: int, following: int) -> bool:
    """True when the symbol at *start* is followed by a line with less indentation, or by nothing."""
    return following >= len(lines) or len(_indentation(lines[following])) < len(_indentation(lines[start]))


def _parent_lines(nodes: list) -> dict[int, int | None]:
    """For each node, by its id, the first line of the smallest other node around it."""
    parents, around = {}, []
    for node in sorted(nodes, key=lambda node: (node.line_start, -node.line_end)):
        while around and around[-1].line_end < node.line_end:
            around.pop()
        parents[id(node)] = around[-1].line_start if around else None
        around.append(node)
    return parents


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
    if not ast_nodes:
        # Unsupported extension / missing grammar — fall back to the tldr
        # path as delete_symbol does.
        ast_nodes = get_ast_map(file_path, total_lines)

    # Find both nodes (supports 'Class.method' qualification)
    source_node = _resolve_symbol(symbol, ast_nodes)
    target_node = _resolve_symbol(after, ast_nodes)

    if source_node is None:
        available = _qualified_symbol_names(ast_nodes)
        raise ValueError(
            f"Symbol '{symbol}' not found in {file_path}. "
            f"Available: {available}"
        )
    if target_node is None:
        available = _qualified_symbol_names(ast_nodes)
        raise ValueError(
            f"Target '{after}' not found in {file_path}. "
            f"Available: {available}"
        )

    # The symbol moves without blank lines; the gaps are decided apart (issue #136).
    src_start, src_end = source_node.line_start - 1, source_node.line_end  # 0-indexed, exclusive end
    if src_start < target_node.line_start <= target_node.line_end <= src_end:
        raise ValueError(f"Cannot move '{symbol}' after '{after}', which is a part of it.")
    # With another indentation the code changes its meaning, and lines below the target that are no
    # symbols, such as a call in the same `if` block, would fall into the moved function.
    if _indentation(original_lines[src_start]) != _indentation(original_lines[target_node.line_start - 1]):
        raise ValueError(
            f"Cannot move '{symbol}' after '{after}': their indentation differs, and move does not change it. "
            "Delete it first, then insert its code with `edit --after`."
        )
    moved = original_lines[src_start:src_end]
    above, below = _blank_lines_around(original_lines, src_start, src_end)
    # Line numbers of the original, so that every line can be found again in the result.
    if _is_last_in_its_block(original_lines, src_start, below):
        gap, order = range(above, src_start), [*range(above), *range(src_end, total_lines)]
    else:
        gap, order = range(src_end, below), [*range(src_start), *range(below, total_lines)]
    remaining = [original_lines[line] for line in order]

    target_start, target_end = order.index(target_node.line_start - 1), target_node.line_end
    if target_end >= src_end:  # also when the target holds the symbol
        target_end -= total_lines - len(order)
    _, below = _blank_lines_around(remaining, target_start, target_end)
    parents = _parent_lines(ast_nodes)
    siblings = [
        node.line_end for node in ast_nodes
        if node.line_end < target_node.line_start and parents[id(node)] == parents[id(target_node)] and node is not source_node
    ]
    if not _is_last_in_its_block(remaining, target_start, below):
        gap = order[target_end:below]
    elif siblings:
        # A call can stand below the one before it, a comment above the target: the wider gap of the two ends.
        # Blank lines further inside do not count, they can be part of a string or of a block.
        between = range(max(siblings), target_node.line_start - 1)

        def is_gap(line: int) -> bool:
            return not original_lines[line].strip() and not src_start <= line < src_end

        widest = max((sorted(takewhile(is_gap, lines)) for lines in (between, reversed(between))), key=len)
        if widest or not between:  # with lines but no blank one at either end, the gap of the old place stays
            gap = widest
    gap = [original_lines[line] for line in gap]

    # Only the last line of a file can lack its line end. Without one the line spliced
    # below it would be glued to it, exit code 0. The end of the file keeps its state.
    unterminated = bool(original_lines) and not original_lines[-1].endswith(("\n", "\r"))
    head, tail = remaining[:target_end], remaining[target_end:]
    order = [*order[:target_end], *[None] * len(gap), *range(src_start, src_end), *order[target_end:]]
    result_lines = [
        line if line.endswith(("\n", "\r")) else line + line_ending for line in [*head, *gap, *moved, *tail]
    ]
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
    found = _parent_lines(after_nodes)
    after_nodes = [node for node in after_nodes if node.kind not in left_out]
    one_is_a_member = (source_parent is None) != (target_parent is None)
    if one_is_a_member or ((after_nodes or source_node.kind == _IMPORTS_SYMBOL_KIND) and wanted != Counter((node.line_start, found[id(node)]) for node in after_nodes)):
        raise ValueError(
            f"Cannot move '{symbol}' after '{after}': there it would not stand beside '{after}', or another symbol "
            "would get another parent. Choose a target on the same level."
        )
    if had_bom:
        merged_code = "﻿" + merged_code

    # Calculate new position
    new_start = target_end + len(gap) + 1  # 1-indexed
    new_end = new_start + (source_node.line_end - source_node.line_start)

    parse_valid = True
    if language:
        from ..data_gen.ast_analyzer import validate_parse
        parse_valid = validate_parse(merged_code, language)

    return MoveResult(
        merged_code=merged_code,
        parse_valid=parse_valid,
        moved_symbol=source_node.name,
        moved_kind=source_node.kind,
        from_lines=(source_node.line_start, source_node.line_end),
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
