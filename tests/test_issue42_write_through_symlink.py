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
from time_limit import ENOUGH_TIME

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
        timeout=ENOUGH_TIME,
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


def test_write_through_a_link_prints_a_note(tmp_path, backup_dir):
    """A CLI write through a link says on stderr that the link's target is written."""
    real, _link = _linked_pair(tmp_path, "one\ntwo\n")
    result = _run_cli(["edit", "link.md", "--lines", "2:2", "--snippet", "two changed"], cwd=tmp_path)
    assert result.returncode == 0, result.stderr
    assert "is a symlink; writing its target" in result.stderr
    assert str(real.resolve()) in result.stderr


def test_create_through_a_dangling_link_into_a_missing_folder_is_refused(tmp_path, backup_dir):
    """`create` on a link whose target folder is missing exits 1 with the usual message."""
    link = tmp_path / "link.md"
    link.symlink_to(tmp_path / "missing" / "target.md")
    result = _run_cli(["create", "link.md", "--content", "hello"], cwd=tmp_path)
    assert result.returncode == 1
    assert "parent directory not found" in result.stderr
    assert "Traceback" not in result.stderr
    assert str((tmp_path / "missing").resolve()) in result.stderr
    assert not (tmp_path / "missing").exists()
    assert link.is_symlink()


def test_create_through_a_dangling_link_with_parents_creates_the_target(tmp_path, backup_dir):
    """`create --parents` on a dangling link makes the target's folder and file, and keeps the link."""
    link = tmp_path / "link.md"
    target = tmp_path / "missing" / "target.md"
    link.symlink_to(target)
    result = _run_cli(["create", "link.md", "--parents", "--content", "hello"], cwd=tmp_path)
    assert result.returncode == 0, result.stderr
    assert link.is_symlink()
    assert target.read_text(encoding="utf-8") == "hello\n"
