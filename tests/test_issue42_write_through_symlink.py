"""Issue 42: a write through a symlink edits the target and keeps the link.

The atomic write renamed its temp file over the path it was given, so a
symlink became a regular file and its target was never edited: the file
was silently forked. Both writers now resolve the path first.
"""

from __future__ import annotations

import hashlib
import os
import subprocess
import sys
from pathlib import Path

import pytest

from fastedit.stream_commit import commit_insertion


@pytest.fixture
def backup_dir(tmp_path, monkeypatch) -> Path:
    """A backup folder private to this test, for the store and the CLI."""
    folder = tmp_path / "backups"
    folder.mkdir()
    monkeypatch.setenv("FASTEDIT_BACKUP_DIR", str(folder))
    return folder


def _run_cli(args: list[str], cwd: Path) -> subprocess.CompletedProcess:
    """Invoke the fastedit CLI via `python -m fastedit` with this test's env."""
    return subprocess.run(
        [sys.executable, "-m", "fastedit", *args],
        cwd=str(cwd),
        env=dict(os.environ),
        capture_output=True,
        text=True,
        check=False,
        timeout=120,
    )


def _linked_pair(tmp_path: Path, text: str) -> tuple[Path, Path]:
    """real.md holding *text*, and link.md, a symlink to it."""
    real = tmp_path / "real.md"
    real.write_text(text, encoding="utf-8")
    link = tmp_path / "link.md"
    link.symlink_to(real)
    return real, link


def test_lines_edit_through_a_link_edits_the_target(tmp_path, backup_dir):
    """`edit --lines` through a link keeps the link and changes the target."""
    real, link = _linked_pair(tmp_path, "one\ntwo\n")
    result = _run_cli(["edit", "link.md", "--lines", "2:2", "--snippet", "two changed"], cwd=tmp_path)
    assert result.returncode == 0, result.stderr
    assert link.is_symlink()
    assert real.read_text(encoding="utf-8") == "one\ntwo changed\n"


def test_append_through_a_link_edits_the_target(tmp_path, backup_dir):
    """`append` through a link keeps the link and changes the target."""
    real, link = _linked_pair(tmp_path, "one\ntwo\n")
    result = _run_cli(["append", "link.md", "--content", "three"], cwd=tmp_path)
    assert result.returncode == 0, result.stderr
    assert link.is_symlink()
    assert real.read_text(encoding="utf-8").endswith("three\n")


def test_replace_literal_through_a_link_edits_the_target(tmp_path, backup_dir):
    """`edit --replace-literal` through a link keeps the link and changes the target."""
    real, link = _linked_pair(tmp_path, "one\ntwo\n")
    result = _run_cli(
        ["edit", "link.md", "--replace-literal", "two", "--snippet", "TWO"], cwd=tmp_path,
    )
    assert result.returncode == 0, result.stderr
    assert link.is_symlink()
    assert real.read_text(encoding="utf-8") == "one\nTWO\n"


def test_stream_commit_through_a_link_edits_the_target(tmp_path, backup_dir):
    """The large-file stream commit through a link keeps the link."""
    original = b"0123456789\n" * 8
    real = tmp_path / "real.bin"
    real.write_bytes(original)
    link = tmp_path / "link.bin"
    link.symlink_to(real)
    commit_insertion(
        link, 11, b"inserted\n", hashlib.sha256(original).hexdigest(), os.stat(link),
    )
    assert link.is_symlink()
    assert real.read_bytes() == original[:11] + b"inserted\n" + original[11:]
