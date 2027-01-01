"""Issue 63: unknown batch keys are refused, and a model merge that writes a
snippet line into several places is refused."""

import json
import subprocess
import sys
from types import SimpleNamespace

import pytest
from time_limit import ENOUGH_TIME

from fastedit.inference import chunked_merge as chunked_merge_module
from fastedit.inference.ast_utils import ChunkedMergeResult, batch_edit_key_error
from fastedit.inference.chunked_merge import (
    BatchEdit,
    _finish_documented_replace,
    _guard_snippet_fan_out,
    _refuse_snippet_fan_out,
    batch_chunked_merge,
    chunked_merge,
)
from fastedit.inference.doc_prefix import DocReplacement
from fastedit.inference.merge import MergeResult

ORIGINAL = "a = f(1)\nb = g(2)\nc = h(3)\n"


def test_unknown_batch_key_is_named_with_a_way_out():
    error = batch_edit_key_error({"lines": "1:1", "snippet": "a = f(10)"})
    assert "lines" in error and "--lines FROM:TO" in error


def test_known_batch_keys_pass():
    assert batch_edit_key_error({"snippet": "x", "after": "y"}) is None


def test_batch_edit_with_unknown_key_writes_nothing(tmp_path):
    target = tmp_path / "m.py"
    target.write_text(ORIGINAL)
    edits = json.dumps([{"lines": "1:1", "snippet": "a = f(10)"}])
    run = subprocess.run(
        [sys.executable, "-m", "fastedit.cli", "batch-edit", str(target), "--edits", edits],
        capture_output=True, text=True, timeout=ENOUGH_TIME, check=False,
    )
    assert run.returncode == 1
    assert "unknown key(s): lines" in run.stderr
    assert target.read_text() == ORIGINAL


def test_snippet_line_written_twice_is_refused():
    with pytest.raises(ValueError, match="2 times"):
        _refuse_snippet_fan_out(ORIGINAL, "a = f(10)\n", "a = f(10)\na = f(10)\nc = h(3)\n")


def test_snippet_line_written_once_passes():
    _refuse_snippet_fan_out(ORIGINAL, "a = f(10)\n", "a = f(10)\nb = g(2)\nc = h(3)\n")


def _merge_alone(model):
    return chunked_merge(ORIGINAL, "a = f(10)\n", "m.py", model, language="python")


def _merge_in_a_batch(model):
    return batch_chunked_merge(ORIGINAL, [BatchEdit(snippet="a = f(10)\n")], "m.py", model, language="python")


@pytest.mark.parametrize("merge", [_merge_alone, _merge_in_a_batch])
def test_the_real_merge_asks_both_guards(monkeypatch, merge):
    """Only the model is a stand-in, so a merge that loses its guards fails here."""
    asked = []
    for name in ("_refuse_snippet_fan_out", "_refuse_misplaced_snippet_line"):
        monkeypatch.setattr(chunked_merge_module, name, lambda *_, name=name: asked.append(name))
    merged = ORIGINAL.replace("a = f(1)", "a = f(10)")
    result = merge(lambda *_: MergeResult(merged, True, 5, 1.0, 1.0))
    assert result.merged_code == merged
    assert asked == ["_refuse_snippet_fan_out", "_refuse_misplaced_snippet_line"]


@pytest.mark.parametrize("tokens", [5, 0])
def test_a_model_merge_that_fans_out_is_refused(tokens):
    def fake_merge(original_code, snippet, file_path, merge_fn):
        merge_fn(original_code, snippet, None)
        return SimpleNamespace(model_tokens=tokens, merged_code="a = f(10)\na = f(10)\nc = h(3)\n")

    with pytest.raises(ValueError, match="2 times"):
        _guard_snippet_fan_out(fake_merge)(ORIGINAL, "a = f(10)\n", "m.py", lambda *_: None)


def test_a_merge_without_a_model_call_is_not_checked():
    def fake_merge(original_code, snippet, file_path, merge_fn):
        return SimpleNamespace(merged_code="a = f(10)\na = f(10)\n")

    _guard_snippet_fan_out(fake_merge)(ORIGINAL, "a = f(10)\n", "m.py", None)


def test_doc_splice_keeps_parse_validity_when_the_file_was_already_broken():
    merged = "def f():\n    return 1\n\n\ndef broken(:\n    pass\n"
    accepted = ChunkedMergeResult(
        merged_code=merged, parse_valid=True, chunks_used=1,
        chunk_regions=[(1, 2)], model_tokens=0, latency_ms=0.0,
    )

    result = _finish_documented_replace(accepted, "python", DocReplacement("", "", "# doc\n"))

    assert result.merged_code == "# doc\n" + merged
    assert result.parse_valid
