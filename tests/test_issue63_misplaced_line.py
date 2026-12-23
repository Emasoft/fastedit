"""Issue 63: a new snippet line placed outside the anchors the snippet wrote
around it is refused; anything the snippet's own order allows passes."""

import pytest

from fastedit.inference.chunked_merge import _refuse_misplaced_snippet_line

ORIGINAL = "a = f(1)\nb = g(2)\nc = h(3)\nd = k(4)\n"
SNIPPET = "b = g(2)\nlog(1)\nc = h(3)\n"


def test_new_line_between_its_anchors_passes():
    _refuse_misplaced_snippet_line(
        ORIGINAL, SNIPPET, "a = f(1)\nb = g(2)\nlog(1)\nc = h(3)\nd = k(4)\n",
    )


@pytest.mark.parametrize("merged", [
    "a = f(1)\nlog(1)\nb = g(2)\nc = h(3)\nd = k(4)\n",  # before the first anchor
    "a = f(1)\nb = g(2)\nc = h(3)\nlog(1)\nd = k(4)\n",  # after the second anchor
    "a = f(1)\nb = g(2)\nc = h(3)\nd = k(4)\nlog(1)\n",  # far away
])
def test_new_line_outside_its_anchors_is_refused(merged):
    with pytest.raises(ValueError, match="outside the lines the snippet wrote around it"):
        _refuse_misplaced_snippet_line(ORIGINAL, SNIPPET, merged)


def test_a_repeated_new_line_is_not_judged():
    snippet = "b = g(2)\nlog(1)\nc = h(3)\nlog(1)\n"
    _refuse_misplaced_snippet_line(
        ORIGINAL, snippet, "a = f(1)\nb = g(2)\nlog(1)\nc = h(3)\nlog(1)\nd = k(4)\n",
    )


def test_an_anchor_that_repeats_in_the_original_is_not_used():
    original = "x = 1\nx = 1\ny = 2\n"
    _refuse_misplaced_snippet_line(original, "x = 1\nlog(1)\n", "x = 1\nx = 1\nlog(1)\ny = 2\n")


def test_a_new_line_with_one_anchor_is_judged_on_that_side_only():
    _refuse_misplaced_snippet_line(ORIGINAL, "b = g(2)\nlog(1)\n", "a = f(1)\nb = g(2)\nlog(1)\nc = h(3)\n")
    with pytest.raises(ValueError):
        _refuse_misplaced_snippet_line(ORIGINAL, "b = g(2)\nlog(1)\n", "a = f(1)\nlog(1)\nb = g(2)\n")


def test_reordered_anchors_are_not_judged():
    _refuse_misplaced_snippet_line(
        ORIGINAL, "c = h(3)\nlog(1)\nb = g(2)\n", "a = f(1)\nb = g(2)\nlog(1)\nc = h(3)\n",
    )


def _wrapped(merged):
    from types import SimpleNamespace

    from fastedit.inference.chunked_merge import _guard_snippet_fan_out

    def fake_merge(original_code, snippet, file_path, merge_fn):
        merge_fn(original_code, snippet, None)
        return SimpleNamespace(model_tokens=5, merged_code=merged)

    return _guard_snippet_fan_out(fake_merge)(ORIGINAL, SNIPPET, "m.py", lambda *_: None)


def test_the_merge_wrapper_refuses_a_misplaced_line():
    with pytest.raises(ValueError, match="outside the lines"):
        _wrapped("a = f(1)\nb = g(2)\nc = h(3)\nlog(1)\nd = k(4)\n")


def test_the_merge_wrapper_passes_a_well_placed_line():
    _wrapped("a = f(1)\nb = g(2)\nlog(1)\nc = h(3)\nd = k(4)\n")


def _model_returning(merged, calls):
    from fastedit.inference.merge import MergeResult

    def model(original_chunk, snippet, language, **_):
        calls.append(None)
        return MergeResult(
            merged_code=merged, parse_valid=True, tokens_generated=5,
            latency_ms=1.0, tokens_per_second=1.0,
        )

    return model


def _real_merge(merged, snippet):
    from fastedit.inference.chunked_merge import chunked_merge

    calls: list = []
    outcome = None
    try:
        outcome = chunked_merge(ORIGINAL, snippet, "m.py", _model_returning(merged, calls), language="python")
    except ValueError as exc:
        outcome = exc
    return outcome, calls


def test_the_real_merge_path_never_accepts_a_misplaced_line():
    """The per-chunk order check already rejects the misplaced chunk (the original is
    kept); the final guard backs it up. Either way the misplaced merge is not written."""
    outcome, calls = _real_merge("a = f(1)\nb = g(2)\nc = h(3)\nlog(1)\nd = k(4)\n", SNIPPET)
    assert calls, "the model must have been called, or this test proves nothing"
    if isinstance(outcome, ValueError):
        assert "outside the lines" in str(outcome) or "failed" in str(outcome)
    else:
        assert outcome.chunks_rejected == 1
        assert outcome.merged_code == ORIGINAL


def test_anchors_do_not_reach_across_a_keep_marker():
    """A marker ends a section: the lines after it may belong earlier in the file."""
    marker = "# ... existing " + "code ..."
    snippet = f"c = h(3)\nlog(1)\n{marker}\nlog(2)\n"
    _refuse_misplaced_snippet_line(
        ORIGINAL, snippet, "log(2)\na = f(1)\nb = g(2)\nc = h(3)\nlog(1)\nd = k(4)\n",
    )


def test_anchors_in_file_order_still_bound_a_line_between_two_keep_markers():
    marker = "# ... existing " + "code ..."
    snippet = f"b = g(2)\n{marker}\nlog(1)\n{marker}\nd = k(4)\n"
    _refuse_misplaced_snippet_line(
        ORIGINAL, snippet, "a = f(1)\nb = g(2)\nc = h(3)\nlog(1)\nd = k(4)\n",
    )
    with pytest.raises(ValueError, match="outside the lines"):
        _refuse_misplaced_snippet_line(
            ORIGINAL, snippet, "a = f(1)\nlog(1)\nb = g(2)\nc = h(3)\nd = k(4)\n",
        )


@pytest.mark.parametrize(("snippet_lines", "misplaced"), [
    # marker after the new line: the upper anchor is in the next section
    (["b = g(2)", "log(1)", None, "d = k(4)"], "a = f(1)\nb = g(2)\nc = h(3)\nd = k(4)\nlog(1)\n"),
    # marker before the new line: the lower anchor is in the previous section
    (["b = g(2)", None, "log(1)", "d = k(4)"], "a = f(1)\nlog(1)\nb = g(2)\nc = h(3)\nd = k(4)\n"),
])
def test_one_keep_marker_does_not_drop_the_anchor_beyond_it(snippet_lines, misplaced):
    marker = "# ... existing " + "code ..."
    snippet = "".join(f"{marker if line is None else line}\n" for line in snippet_lines)
    _refuse_misplaced_snippet_line(
        ORIGINAL, snippet, "a = f(1)\nb = g(2)\nlog(1)\nc = h(3)\nd = k(4)\n",
    )
    with pytest.raises(ValueError, match="outside the lines"):
        _refuse_misplaced_snippet_line(ORIGINAL, snippet, misplaced)


def test_the_batch_path_surfaces_a_misplaced_line(monkeypatch):
    from types import SimpleNamespace

    from fastedit.inference import chunked_merge as module
    from fastedit.inference.chunked_merge import BatchEdit, batch_chunked_merge

    def fake_merge(original_code, snippet, file_path, merge_fn, **_):
        merge_fn(original_code, snippet, None)
        return SimpleNamespace(
            model_tokens=5, latency_ms=1.0, chunks_rejected=0, retries=0, chunk_regions=[(1, 4)],
            merged_code="a = f(1)\nb = g(2)\nc = h(3)\nlog(1)\nd = k(4)\n",
        )

    def guarded(original_code, snippet, file_path, merge_fn, **kwargs):
        return module._guard_snippet_fan_out(fake_merge)(original_code, snippet, file_path, merge_fn)

    monkeypatch.setattr(module, "chunked_merge", guarded)
    with pytest.raises(ValueError, match="outside the lines"):
        batch_chunked_merge(
            original_code=ORIGINAL, edits=[BatchEdit(snippet=SNIPPET)], file_path="m.py",
            merge_fn=lambda *a, **kw: None, language="python",
        )


def test_the_real_batch_path_never_writes_a_misplaced_line():
    """The real merge with one keep-marker; only the model is a stand-in."""
    from fastedit.inference.chunked_merge import BatchEdit, batch_chunked_merge

    marker = "# ... existing " + "code ..."
    edits = [BatchEdit(snippet=f"b = g(2)\nlog(1)\n{marker}\nd = k(4)\n")]
    calls: list = []

    def batch(merged):
        return batch_chunked_merge(ORIGINAL, edits, "m.py", _model_returning(merged, calls), language="python")

    placed = "a = f(1)\nb = g(2)\nlog(1)\nc = h(3)\nd = k(4)\n"
    assert batch(placed).merged_code == placed
    calls.clear()
    refused = batch("a = f(1)\nb = g(2)\nc = h(3)\nd = k(4)\nlog(1)\n")
    assert calls, "the model must have been called, or this test proves nothing"
    assert (refused.merged_code, refused.chunks_rejected) == (ORIGINAL, 1)


def test_a_refused_edit_does_not_leave_the_one_before_it_in_a_batch():
    from fastedit.inference.chunked_merge import BatchEdit, batch_chunked_merge
    from fastedit.inference.merge import MergeResult

    good = ORIGINAL.replace("a = f(1)", "a = f(10)")
    answers = {"a = f(10)\n": good, SNIPPET: good + "log(1)\n"}
    asked = []

    def model(_chunk, snippet, _language):
        first = next(key for key in answers if snippet.startswith(key.rstrip("\n")))
        asked.append(first)
        return MergeResult(answers[first], True, 5, 1.0, 1.0)

    edits = [BatchEdit(snippet=snippet) for snippet in answers]
    assert batch_chunked_merge(ORIGINAL, edits[:1], "m.py", model, language="python").merged_code == good
    with pytest.raises(ValueError, match=r"edit\(s\) 1, counting from 0\), so nothing was written"):
        batch_chunked_merge(ORIGINAL, edits, "m.py", model, language="python")
    assert set(asked) == set(answers)
