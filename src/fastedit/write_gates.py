"""Shared per-file write gates for the chunk-rejection convention.

Step 18 (B34) extracted the MCP edit tools' hallucination gate so every
fastedit surface — MCP ``fast_edit``/``fast_batch_edit``/``fast_multi_edit``
and the CLI's ``edit``/``batch-edit``/``multi-edit`` model paths — enforces
the SAME signal with the SAME message: a merge whose chunks were ALL
rejected as hallucinations is refused, the file is never written, and the
refusal names the size/split remedy.

The convention this gate consumes lives in ``chunked_merge``: on
retry-exhaustion the merge returns ``merged_code`` set to the ORIGINAL
file with ``parse_valid=False`` and ``chunks_rejected >= chunks_used`` —
error-shaped, so a parse gate alone cannot refuse it (the original parses
like the original, by definition). Only the chunk accounting can.
"""

from __future__ import annotations

_FAITHFULNESS_CLASS = {"faithfulness", "trait"}
"""Rejection categories that mean "the model could not produce a faithful
merge of this content" — neither the target's SIZE nor the model is at
fault, so splitting the function would not help (issue #24, defect C)."""


def _all_chunks_rejected(result) -> bool:
    """True when every chunk the merge used was rejected as a hallucination.

    The ``> 0`` guard matters: a zero-model batch (pure ``after=`` /
    ``preserve_siblings=`` splices report ``chunks_used == 0``) must not
    read as "everything rejected" via ``0 >= 0``.
    """
    rejected = getattr(result, "chunks_rejected", 0)
    return rejected > 0 and rejected >= result.chunks_used


def _rejection_cause_and_advice(result) -> tuple[str, str]:
    """The cause and advice of an all-chunks-rejected merge (issue 53).

    Shared by the single-edit refusal and the MCP batch line, so both name the
    same cause. The faithfulness class has two checks (``_rejection_category``):
    the content-faithfulness check (dropped, invented, re-indented and
    reordered lines, leaked markers) and the D1 text-trait check of a
    structureless file (line, word, character and byte counts). The cause names
    the check(s) that rejected the attempts and lists what each covers instead
    of claiming one violation; the specific reason of each attempt is logged as
    it is rejected.
    """
    categories = set(getattr(result, "rejection_categories", ()) or ())
    if categories and categories <= _FAITHFULNESS_CLASS:
        checks: list[str] = []
        covers: list[str] = []
        if "faithfulness" in categories:
            checks.append("content-faithfulness")
            covers.append(
                "a line was dropped, invented, re-indented or reordered, or a "
                "marker leaked"
            )
        if "trait" in categories:
            # The D1 gate compares counts, not lines: a text file has no
            # grammar, so the merge is checked by its line, blank-line, word,
            # character and byte counts against what the snippet allows.
            checks.append("text-trait")
            covers.append(
                "a count of lines, blank lines, words, characters or bytes "
                "left the range the snippet allows"
            )
        check_names = " or ".join(checks)
        covered = "; or ".join(covers)
        cause = (
            f"every merge attempt failed the {check_names} check: "
            f"{covered} ({result.chunks_rejected} chunk(s) rejected)"
        )
        # A text-trait rejection proves the file has no grammar, and in such a
        # file a keep marker leaked into the merge in testing (0.6.1 and 0.7.0:
        # the model echoed the normalized marker line and every attempt was
        # refused), so that advice offers restating and the anchored primitives
        # only. Code and Markdown files keep the marker advice.
        keep = (
            "Restate every original line the snippet keeps."
            if "trait" in categories
            else "Restate every original line the snippet keeps, or put a keep "
            "marker where unchanged lines belong."
        )
        advice = (
            f"{keep} Use the deterministic primitives for precise changes: "
            "--insert-after/--insert-before/--lines FROM:TO --delete/--replace-literal."
        )
    else:
        cause = f"model hallucinated on {result.chunks_rejected} chunk(s)"
        advice = (
            f"The function may be too large ({result.chunks_used} chunk(s)) "
            f"for the 1.7B model. Try a smaller edit or split the function."
        )
    return cause, advice


def _rejection_refusal(result, metrics: str) -> str:
    """Fail-loud refusal for an all-chunks-rejected merge. Never
    force-overridable: a hallucinated merge has no safe interpretation.

    Issue #12(5): the refusal also says what a follow-up ``fastedit diff``
    will show — nothing — so a diff after the refusal never reads as if the
    edit might have half-applied ("No backup recorded ..."). The clause
    lives HERE, in the shared refusal both the MCP tools and the CLI print
    verbatim, so the CLI/MCP wording stays byte-identical.

    Issue #24 (defect C): the advice is BRANCHED on the rejection
    categories the merge recorded (``rejection_categories``, threaded from
    chunked_merge). When every attempt was a faithfulness-class rejection
    (content fidelity, text traits), "the function may be too large for
    the 1.7B model" is factually wrong on a 10-line file — the size advice
    only applies when size/truncation-class categories appear (or when no
    category history exists, the conservative fallback).

    Issue 53: "model hallucinated" names the wrong cause for a faithfulness
    rejection: every merge attempt dropped (or changed) an original line the
    snippet does not restate, so the snippet, not the model, is what to fix.
    The result object carries only the rejection CATEGORIES (not the dropped
    line), so the text cannot name the line.
    """
    cause, advice = _rejection_cause_and_advice(result)
    return (
        f"Error: edit rejected — {cause}. File unchanged. {advice} {metrics}"
        f" — `fastedit diff` will show no changes."
    )


def no_change_message(path) -> str:
    """For a batch of edits that leaves *path* as it is: "Applied" would claim work that did not happen (issue #189)."""
    return f"No change resulted from the edits to {path} (the snippets match the current content). File untouched."
