"""Issue 49: the undo-history limits live in one module and every drop is counted."""

from __future__ import annotations

import os
import time
from types import SimpleNamespace

import pytest

from fastedit import backup_limits
from fastedit.mcp import backup as backup_module
from fastedit.mcp import tools_read
from fastedit.mcp.backup import (
    BackupStore,
    diff_history_notice,
    diff_without_history_message,
)

# Older than backup_limits.MAX_BACKUP_AGE_SECS (24 h), with a margin.
_AGED_SECS = backup_limits.MAX_BACKUP_AGE_SECS + 3600


@pytest.fixture
def backup_dir(tmp_path, monkeypatch):
    """A private FASTEDIT_BACKUP_DIR for every store the test opens."""
    directory = tmp_path / "backups"
    monkeypatch.setenv("FASTEDIT_BACKUP_DIR", str(directory))
    return directory


def _age(backup_file):
    """Set a backup's mtime to more than 24 hours ago."""
    old = time.time() - _AGED_SECS
    os.utime(backup_file, (old, old))


def _baks(store, path):
    """The file's backups, OLDEST first."""
    return sorted(store._key_paths(str(path)), key=lambda p: p.name)


def test_the_store_reads_its_limits_from_backup_limits():
    """The store's old names are the shared constants, so help and store cannot drift."""
    assert backup_limits.MAX_BACKUPS_PER_FILE == 5
    assert backup_limits.MAX_BACKUP_AGE_SECS == 86400
    assert backup_module._MAX_BACKUPS_PER_FILE == backup_limits.MAX_BACKUPS_PER_FILE
    assert BackupStore._MAX_AGE_SECS == backup_limits.MAX_BACKUP_AGE_SECS


def test_an_expired_backup_is_counted_when_a_newer_one_survives(tmp_path, backup_dir):
    """Opening a store prunes the 24 h-old backup and records it: pruned_steps becomes 1."""
    target = tmp_path / "a.txt"
    store = BackupStore()
    store[str(target)] = b"old"
    store[str(target)] = b"new"
    _age(_baks(store, target)[0])
    reopened = BackupStore()
    assert reopened.pruned_steps(str(target)) == 1
    assert len(_baks(reopened, target)) == 1
    assert reopened.peek(str(target)) == b"new"


def test_expiry_adds_to_the_count_the_cap_already_recorded(tmp_path, backup_dir):
    """Two steps dropped by the cap plus one by expiry read as 3."""
    target = tmp_path / "a.txt"
    store = BackupStore()
    for i in range(backup_limits.MAX_BACKUPS_PER_FILE + 2):
        store[str(target)] = f"v{i}".encode()
    assert store.pruned_steps(str(target)) == 2
    _age(_baks(store, target)[0])
    assert BackupStore().pruned_steps(str(target)) == 3


def test_a_file_whose_backups_all_expired_starts_fresh(tmp_path, backup_dir):
    """Nothing survives: the whole history expired, a fresh start. No .pruned record is
    written, and one left by the cap goes with the .meta and the .bak files."""
    target = tmp_path / "a.txt"
    store = BackupStore()
    store[str(target)] = b"old"
    _age(_baks(store, target)[0])
    reopened = BackupStore()
    assert reopened.pruned_steps(str(target)) == 0
    assert list(backup_dir.glob("*.pruned")) == []
    assert list(backup_dir.glob("*.meta")) == []
    assert list(backup_dir.glob("*.bak")) == []


def test_a_cap_record_goes_when_every_backup_then_expires(tmp_path, backup_dir):
    """Edits dropped by the cap are recorded; when every surviving backup later expires too,
    the file starts fresh and the record is deleted."""
    target = tmp_path / "a.txt"
    store = BackupStore()
    for i in range(backup_limits.MAX_BACKUPS_PER_FILE + 1):
        store[str(target)] = f"v{i}".encode()
    assert store.pruned_steps(str(target)) == 1
    for backup in _baks(store, target):
        _age(backup)
    assert BackupStore().pruned_steps(str(target)) == 0
    assert list(backup_dir.glob("*.pruned")) == []


def test_undoing_every_backup_keeps_the_cap_record(tmp_path, backup_dir):
    """Nothing expired: popping the last backup leaves the cap record (issue 33)."""
    target = tmp_path / "a.txt"
    store = BackupStore()
    for i in range(backup_limits.MAX_BACKUPS_PER_FILE + 1):
        store[str(target)] = f"v{i}".encode()
    for _ in range(backup_limits.MAX_BACKUPS_PER_FILE):
        store.pop(str(target))
    assert BackupStore().pruned_steps(str(target)) == 1


def test_diff_history_notice_text(tmp_path, backup_dir):
    """The note says N earlier edit(s) left the history, with the cap and the hours."""
    target = tmp_path / "a.txt"
    store = BackupStore()
    assert diff_history_notice(store, str(target)) is None
    for i in range(backup_limits.MAX_BACKUPS_PER_FILE + 1):
        store[str(target)] = f"v{i}".encode()
    assert diff_history_notice(store, str(target)) == (
        f"note: 1 earlier edit(s) of {target} are no longer in the undo history "
        "(fastedit keeps the newest 5 backups of a file, for 24 hours), "
        "so this diff does not show them."
    )


def test_diff_without_history_message_text(tmp_path, backup_dir):
    """With no backup left and dropped steps recorded, the message says so; otherwise None."""
    target = tmp_path / "a.txt"
    store = BackupStore()
    assert diff_without_history_message(store, str(target)) is None
    for i in range(backup_limits.MAX_BACKUPS_PER_FILE + 1):
        store[str(target)] = f"v{i}".encode()
    for _ in range(backup_limits.MAX_BACKUPS_PER_FILE):
        store.pop(str(target))
    assert str(target) not in store
    assert diff_without_history_message(store, str(target)) == (
        f"No backup left for {target} to diff against; 1 earlier edit(s) of it are "
        "no longer in the undo history (fastedit keeps the newest 5 backups of a "
        "file, for 24 hours)."
    )


def _fast_diff_with(monkeypatch, store, target, base):
    """Call the real fast_diff against *store* with a minimal MCP context."""
    ctx = SimpleNamespace(
        request_context=SimpleNamespace(
            lifespan_context={"snapshots": {}, "backups": store},
        ),
    )
    monkeypatch.setattr(tools_read.mcp, "get_context", lambda: ctx)
    return tools_read.fast_diff(str(target), base=base)


def test_fast_diff_base_all_appends_the_note(tmp_path, backup_dir, monkeypatch):
    """fast_diff base='all' ends with the note when the history lost a step; base='last' has none."""
    target = tmp_path / "a.txt"
    target.write_text("current\n")
    store = BackupStore()
    for i in range(backup_limits.MAX_BACKUPS_PER_FILE + 1):
        store[str(target)] = f"v{i}\n".encode()
    result = _fast_diff_with(monkeypatch, store, target, "all")
    assert "-v1" in result and "+current" in result
    assert result.rstrip("\n").endswith(diff_history_notice(store, str(target)))
    assert "note:" not in _fast_diff_with(monkeypatch, store, target, "last")


def test_fast_diff_with_no_backup_left_says_the_history_aged_out(tmp_path, backup_dir, monkeypatch):
    """No backup left plus a record: fast_diff explains it; a never-edited file keeps 'No prior edit'."""
    target = tmp_path / "a.txt"
    target.write_text("current\n")
    store = BackupStore()
    never_edited = _fast_diff_with(monkeypatch, store, target, "all")
    assert never_edited.startswith(f"No prior edit recorded for {target}")
    for i in range(backup_limits.MAX_BACKUPS_PER_FILE + 1):
        store[str(target)] = f"v{i}\n".encode()
    for _ in range(backup_limits.MAX_BACKUPS_PER_FILE):
        store.pop(str(target))
    assert _fast_diff_with(monkeypatch, store, target, "all") == diff_without_history_message(
        store, str(target),
    )
