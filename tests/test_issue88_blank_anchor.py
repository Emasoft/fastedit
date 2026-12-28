"""Issue #88: an empty or whitespace-only anchor or symbol is refused.

An empty value is falsy, so it was read as an omitted option and the edit fell
through to the whole-file merge model.
"""

from __future__ import annotations

import asyncio
import json
import subprocess
import sys
from pathlib import Path
from unittest.mock import MagicMock

import pytest
from time_limit import ENOUGH_TIME

from fastedit.inference.ast_utils import batch_edit_key_error

ORIGINAL = "# Title\n\nbody\n"


def run_cli(tmp_path: Path, monkeypatch, *args: str):
    monkeypatch.setenv("HOME", str(tmp_path))
    # A regression that reaches the model path hits a dead endpoint instead of
    # loading or downloading a model.
    monkeypatch.setenv("FASTEDIT_BACKEND", "vllm")
    monkeypatch.setenv("FASTEDIT_VLLM_API_BASE", "http://127.0.0.1:9/v1")
    return subprocess.run(
        [sys.executable, "-m", "fastedit", *args],
        capture_output=True, text=True, check=False, timeout=ENOUGH_TIME,
    )


@pytest.fixture
def target(tmp_path: Path) -> Path:
    path = tmp_path / "a.md"
    path.write_text(ORIGINAL, encoding="utf-8")
    return path


@pytest.mark.parametrize("flag", ["--insert-after", "--insert-before", "--replace-literal"])
@pytest.mark.parametrize("anchor", ["", "  \t "])
def test_blank_anchor_refuses_without_model(tmp_path, monkeypatch, target, flag, anchor):
    result = run_cli(tmp_path, monkeypatch, "edit", str(target), flag, anchor, "--snippet", "x")

    assert result.returncode == 1
    assert f"{flag} needs a non-blank anchor line" in result.stderr
    assert target.read_text(encoding="utf-8") == ORIGINAL


@pytest.mark.parametrize("flag", ["--after", "--replace"])
@pytest.mark.parametrize("symbol", ["", "  \t "])
def test_blank_symbol_refuses_without_model(tmp_path, monkeypatch, target, flag, symbol):
    result = run_cli(tmp_path, monkeypatch, "edit", str(target), flag, symbol, "--snippet", "x")

    assert result.returncode == 2
    assert f"argument {flag}: needs a non-blank symbol name" in result.stderr
    assert target.read_text(encoding="utf-8") == ORIGINAL


@pytest.mark.parametrize("key", ["after", "replace"])
@pytest.mark.parametrize("symbol", ["", "  \t "])
@pytest.mark.parametrize("command", ["batch-edit", "multi-edit"])
def test_blank_symbol_key_refuses_batch(tmp_path, monkeypatch, target, command, key, symbol):
    edits = [{"snippet": "x", key: symbol}]
    if command == "batch-edit":
        args = [str(target), "--edits", json.dumps(edits)]
    else:
        args = ["--file-edits", json.dumps([{"file_path": str(target), "edits": edits}])]

    result = run_cli(tmp_path, monkeypatch, command, *args)

    assert result.returncode == 1
    assert f"'{key}' needs a non-blank symbol name" in result.stderr
    assert target.read_text(encoding="utf-8") == ORIGINAL


def test_null_batch_keys_stay_omitted():
    assert batch_edit_key_error({"snippet": "x", "after": None, "replace": None}) is None


def test_after_imports_still_applies(tmp_path, monkeypatch):
    source = tmp_path / "a.py"
    source.write_text("import os\n\n\ndef f():\n    return os\n", encoding="utf-8")

    result = run_cli(
        tmp_path, monkeypatch, "edit", str(source), "--after-imports", "--snippet", "X = 1",
    )

    assert result.returncode == 0, result.stderr
    merged = source.read_text(encoding="utf-8")
    assert merged.index("import os") < merged.index("X = 1") < merged.index("def f():")
    assert merged.endswith("def f():\n    return os\n")

def test_omitted_flags_still_apply(tmp_path, monkeypatch):
    source = tmp_path / "a.py"
    source.write_text("import os\n", encoding="utf-8")

    result = run_cli(
        tmp_path, monkeypatch,
        "edit", str(source), "--replace-literal", "import os", "--snippet", "import sys",
    )

    assert result.returncode == 0, result.stderr
    assert source.read_text(encoding="utf-8") == "import sys\n"


@pytest.mark.parametrize("key", ["after", "replace"])
@pytest.mark.parametrize("value", [False, 0, [], {}])
def test_non_string_batch_keys_are_refused(key, value):
    error = batch_edit_key_error({"snippet": "x", key: value})

    assert error is not None
    assert f"'{key}' needs a non-blank symbol name" in error


@pytest.mark.parametrize("key", ["after", "replace"])
def test_mcp_fast_edit_refuses_blank_symbol(monkeypatch, target, key):
    pytest.importorskip("mcp")
    from fastedit.mcp import tools_edit

    server = MagicMock()
    monkeypatch.setattr(tools_edit, "mcp", server)

    result = asyncio.run(tools_edit.fast_edit(str(target), "x", **{key: "  \t "}))

    assert f"'{key}' needs a non-blank symbol name" in result
    server.get_context.assert_not_called()
    assert target.read_text(encoding="utf-8") == ORIGINAL


def test_mcp_fast_edit_empty_string_stays_omitted(monkeypatch, tmp_path):
    pytest.importorskip("mcp")
    from fastedit.mcp import tools_edit

    monkeypatch.setattr(tools_edit, "mcp", MagicMock())

    result = asyncio.run(
        tools_edit.fast_edit(str(tmp_path / "missing.py"), "x", after="", replace="")
    )

    assert result.startswith("Error: file not found")
