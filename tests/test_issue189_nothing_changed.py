"""Issue 189: a batch of edits that changes nothing says so, and does not write the file."""

from __future__ import annotations

import json
import subprocess
import sys

import pytest
from time_limit import ENOUGH_TIME

CODE = "def f():\n    return 1\n"
SAME = {"replace": "f", "snippet": CODE}
CHANGE = {"replace": "f", "snippet": "def f():\n    return 2\n"}
UNCHANGED = "No change resulted from the edits to"


@pytest.fixture
def fastedit(tmp_path, monkeypatch):
    monkeypatch.setenv("FASTEDIT_BACKUP_DIR", str(tmp_path / "backups"))

    def run(*arguments):
        return subprocess.run([sys.executable, "-m", "fastedit", *arguments], capture_output=True, text=True, timeout=ENOUGH_TIME, check=True).stdout

    return run


def test_batch_edit(tmp_path, fastedit):
    path = tmp_path / "a.py"
    path.write_text(CODE)
    before = path.stat()
    output = fastedit("batch-edit", str(path), "--edits", json.dumps([SAME]))
    assert output.startswith(UNCHANGED), output
    assert "Applied" not in output
    assert (path.stat().st_mtime_ns, path.stat().st_ino) == (before.st_mtime_ns, before.st_ino)
    assert fastedit("batch-edit", str(path), "--edits", json.dumps([CHANGE])).startswith("Applied 1 edits to")


def test_multi_edit_tells_the_files_apart(tmp_path, fastedit):
    same, changed = tmp_path / "same.py", tmp_path / "changed.py"
    for path in (same, changed):
        path.write_text(CODE)
    files = [{"file_path": str(same), "edits": [SAME]}, {"file_path": str(changed), "edits": [CHANGE]}]
    lines = fastedit("multi-edit", "--file-edits", json.dumps(files)).splitlines()
    assert lines[0].startswith(f"{UNCHANGED} {same}")
    assert lines[1].startswith(f"Applied 1 edits to {changed}")
    assert (same.read_text(), changed.read_text()) == (CODE, CHANGE["snippet"])
