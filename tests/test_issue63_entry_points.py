"""Issue 63: every batch entry point refuses an unknown key before writing any file."""

import asyncio
import json
import subprocess
import sys
from collections import defaultdict
from types import SimpleNamespace

import pytest

from fastedit.mcp import tools_edit

ORIGINAL = "def a():\n    return 1\n"
GOOD = {"after": "a", "snippet": "def b():\n    return 2\n"}
BAD = {"lines": "1:1", "snippet": "x = 1"}


@pytest.fixture
def two_files(tmp_path):
    first, second = tmp_path / "first.py", tmp_path / "second.py"
    first.write_text(ORIGINAL)
    second.write_text(ORIGINAL)
    return first, second


@pytest.fixture
def fake_server(monkeypatch):
    """The refusal returns before any backend use, so the context holds placeholders."""
    lifespan = {
        "backend_kind": "mlx",
        "backend": None,
        "snapshots": {},
        "backups": {},
        "file_locks": defaultdict(asyncio.Lock),
    }
    context = SimpleNamespace(request_context=SimpleNamespace(lifespan_context=lifespan))
    monkeypatch.setattr(tools_edit, "mcp", SimpleNamespace(get_context=lambda: context))


def _file_edits(first, second):
    return json.dumps([
        {"file_path": str(first), "edits": [GOOD]},
        {"file_path": str(second), "edits": [BAD]},
    ])


def test_cli_multi_edit_writes_nothing(two_files):
    first, second = two_files
    run = subprocess.run(
        [sys.executable, "-m", "fastedit.cli", "multi-edit", "--file-edits", _file_edits(first, second)],
        capture_output=True,
        text=True,
        timeout=660,  # multi-edit queues up to 600 s for the model slot before it checks keys
        check=False,
    )
    assert run.returncode == 1
    assert "unknown key(s): lines" in run.stderr
    assert first.read_text() == ORIGINAL and second.read_text() == ORIGINAL


def test_mcp_batch_edit_writes_nothing(two_files, fake_server):
    first, _ = two_files
    reply = asyncio.run(tools_edit.fast_batch_edit(str(first), json.dumps([GOOD, BAD])))
    assert "unknown key(s): lines" in reply
    assert first.read_text() == ORIGINAL


def test_mcp_multi_edit_writes_nothing(two_files, fake_server):
    first, second = two_files
    reply = asyncio.run(tools_edit.fast_multi_edit(_file_edits(first, second)))
    assert "unknown key(s): lines" in reply
    assert first.read_text() == ORIGINAL and second.read_text() == ORIGINAL
