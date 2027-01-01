"""Issue 41: backups are keyed by the resolved path, not the typed string.

`fastedit diff a.md`, run from the folder of a file edited as
`fastedit edit /abs/a.md`, reported "No backup recorded" because the backup
key was the path string as typed. The same flaw made two different files
typed as the same relative name share one undo history.

Every test gets its OWN backup folder. The suite-wide store set up in
conftest is shared by all tests, so a backup stored under the bare name
`a.md` by one test would answer another test's lookup of `a.md` under the
old keying, and the CLI reproducer passed against the unfixed code that way.
"""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

import pytest
from time_limit import ENOUGH_TIME

from fastedit.mcp.backup import BackupStore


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


def test_relative_lookup_finds_backup_stored_by_absolute_path(tmp_path, monkeypatch, backup_dir):
    """A backup stored under the absolute path is found by the relative path."""
    target = tmp_path / "a.md"
    target.write_text("one\n", encoding="utf-8")
    store = BackupStore()
    store[str(target)] = b"one\n"
    monkeypatch.chdir(tmp_path)
    assert "a.md" in store
    assert store.peek("a.md") == b"one\n"


def test_same_relative_name_in_two_folders_has_two_histories(tmp_path, monkeypatch, backup_dir):
    """Two files typed as the same relative name never share a backup history."""
    first = tmp_path / "first"
    second = tmp_path / "second"
    for folder in (first, second):
        folder.mkdir()
        (folder / "a.md").write_text("x\n", encoding="utf-8")
    store = BackupStore()
    monkeypatch.chdir(first)
    store["a.md"] = b"first\n"
    monkeypatch.chdir(second)
    assert "a.md" not in store
    store["a.md"] = b"second\n"
    assert store.peek(str(first / "a.md")) == b"first\n"
    assert store.peek(str(second / "a.md")) == b"second\n"


def test_symlinked_folder_and_real_path_share_one_history(tmp_path, backup_dir):
    """A path through a symlinked folder and its real path are one key."""
    real = tmp_path / "real"
    real.mkdir()
    (real / "a.md").write_text("x\n", encoding="utf-8")
    link = tmp_path / "link"
    link.symlink_to(real, target_is_directory=True)
    store = BackupStore()
    store[str(link / "a.md")] = b"x\n"
    assert str(real / "a.md") in store
    assert store.peek(str(real / "a.md")) == b"x\n"


def test_cli_diff_by_relative_path_after_edit_by_absolute_path(tmp_path, backup_dir):
    """The issue 41 reproducer: edit by absolute path, diff by relative path."""
    target = tmp_path / "a.md"
    target.write_text("# Title\n\nline two\nline three\n", encoding="utf-8")
    edit = _run_cli(
        ["edit", str(target), "--lines", "4:4", "--snippet", "line three changed"],
        cwd=tmp_path,
    )
    assert edit.returncode == 0, edit.stderr
    diff = _run_cli(["diff", "a.md"], cwd=tmp_path)
    assert diff.returncode == 0, diff.stderr
    assert "No backup recorded" not in diff.stdout
    assert "-line three\n" in diff.stdout
    assert "+line three changed" in diff.stdout


def test_cli_undo_by_relative_path_after_edit_by_absolute_path(tmp_path, backup_dir):
    """Undo by the relative path restores an edit made by the absolute path."""
    target = tmp_path / "a.md"
    target.write_text("one\ntwo\n", encoding="utf-8")
    edit = _run_cli(
        ["edit", str(target), "--lines", "2:2", "--snippet", "two changed"],
        cwd=tmp_path,
    )
    assert edit.returncode == 0, edit.stderr
    undo = _run_cli(["undo", "a.md"], cwd=tmp_path)
    assert undo.returncode == 0, undo.stdout + undo.stderr
    assert target.read_text(encoding="utf-8") == "one\ntwo\n"


def test_cli_undo_never_restores_another_folder_file(tmp_path, backup_dir):
    """Undo of `a.md` in one folder never writes the other folder's backup.

    The second folder is edited first and the first folder last, so under the
    old shared key the newest backup belonged to the OTHER file.
    """
    first = tmp_path / "first"
    second = tmp_path / "second"
    first.mkdir()
    second.mkdir()
    (first / "a.md").write_text("first\n", encoding="utf-8")
    (second / "a.md").write_text("second\n", encoding="utf-8")
    for folder in (second, first):
        edit = _run_cli(["edit", "a.md", "--lines", "1:1", "--snippet", "changed"], cwd=folder)
        assert edit.returncode == 0, edit.stderr
    undo = _run_cli(["undo", "a.md"], cwd=second)
    assert undo.returncode == 0, undo.stdout + undo.stderr
    assert (second / "a.md").read_text(encoding="utf-8") == "second\n"
    assert (first / "a.md").read_text(encoding="utf-8") == "changed\n"


def test_cli_diff_and_undo_through_a_symlinked_file(tmp_path, backup_dir):
    """An edit through a symlink writes the target; diff and undo agree.

    Edits write THROUGH a link (issue 42), so the link and its target are
    one file with one backup history, reachable under either name.
    """
    real = tmp_path / "real.md"
    real.write_text("one\ntwo\n", encoding="utf-8")
    link = tmp_path / "link.md"
    link.symlink_to(real)
    edit = _run_cli(["edit", "link.md", "--lines", "2:2", "--snippet", "two changed"], cwd=tmp_path)
    assert edit.returncode == 0, edit.stderr
    assert link.is_symlink()
    assert real.read_text(encoding="utf-8") == "one\ntwo changed\n"
    for name in ("link.md", "real.md"):
        diff = _run_cli(["diff", name], cwd=tmp_path)
        assert diff.returncode == 0, diff.stderr
        assert "No backup recorded" not in diff.stdout
        assert "+two changed" in diff.stdout
    undo = _run_cli(["undo", "link.md"], cwd=tmp_path)
    assert undo.returncode == 0, undo.stdout + undo.stderr
    assert link.is_symlink()
    assert real.read_text(encoding="utf-8") == "one\ntwo\n"
