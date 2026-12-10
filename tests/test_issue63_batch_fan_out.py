"""Issue 63: unknown batch keys are refused, and a model merge that writes a
snippet line into several places is refused."""

import json
import subprocess
import sys
from types import SimpleNamespace

import pytest

from fastedit.inference.ast_utils import batch_edit_key_error
from fastedit.inference.chunked_merge import (
    _guard_snippet_fan_out,
    _refuse_snippet_fan_out,
    chunked_merge,
)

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
        capture_output=True, text=True, timeout=60, check=False,
    )
    assert run.returncode == 1
    assert "unknown key(s): lines" in run.stderr
    assert target.read_text() == ORIGINAL


def test_snippet_line_written_twice_is_refused():
    with pytest.raises(ValueError, match="2 times"):
        _refuse_snippet_fan_out(ORIGINAL, "a = f(10)\n", "a = f(10)\na = f(10)\nc = h(3)\n")


def test_snippet_line_written_once_passes():
    _refuse_snippet_fan_out(ORIGINAL, "a = f(10)\n", "a = f(10)\nb = g(2)\nc = h(3)\n")


def test_chunked_merge_is_guarded():
    assert hasattr(chunked_merge, "__wrapped__")


def test_a_model_merge_that_fans_out_is_refused():
    def fake_merge(original_code, snippet):
        return SimpleNamespace(model_tokens=5, merged_code="a = f(10)\na = f(10)\nc = h(3)\n")

    with pytest.raises(ValueError, match="2 times"):
        _guard_snippet_fan_out(fake_merge)(ORIGINAL, "a = f(10)\n")
