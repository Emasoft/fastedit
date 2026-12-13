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
