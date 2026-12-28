from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

from time_limit import ENOUGH_TIME

PROJECT_ROOT = Path(__file__).resolve().parent.parent

def run_cli(*args: str, cwd: Path, backup_dir: Path, timeout: int = ENOUGH_TIME):
    env = os.environ.copy()
    env["PYTHONPATH"] = str(PROJECT_ROOT / "src")
    env["FASTEDIT_BACKUP_DIR"] = str(backup_dir)
    env["FASTEDIT_NO_UPDATE_CHECK"] = "1"
    return subprocess.run(
        [sys.executable, "-m", "fastedit", *args],
        cwd=cwd,
        env=env,
        capture_output=True,
        text=True,
        timeout=timeout,
        check=False,
    )

def make_two_edits(path: Path, backup_dir: Path) -> None:
    path.write_text(chr(10).join(("one", "two", "three", "four", "")), encoding="utf-8")
    for old, new in (("one", "ONE"), ("four", "FOUR")):
        result = run_cli("edit", str(path), "--replace-literal", old, "--snippet", new,
                         cwd=path.parent, backup_dir=backup_dir)
        assert result.returncode == 0, result.stderr

def test_diff_default_is_last_and_all_shows_both_edits(tmp_path: Path):
    target = tmp_path / "sample.txt"
    backups = tmp_path / "backups"
    make_two_edits(target, backups)
    last = run_cli("diff", str(target), cwd=tmp_path, backup_dir=backups)
    assert last.returncode == 0
    assert "-four" in last.stdout and "+FOUR" in last.stdout
    assert "-one" not in last.stdout and "+ONE" not in last.stdout
    assert "Diff base: newest backup (last edit). Use --base all to see all retained edits." not in last.stdout
    assert "Diff base: newest backup (last edit). Use --base all to see all retained edits." in last.stderr
    all_edits = run_cli("diff", str(target), "--base", "all", cwd=tmp_path, backup_dir=backups)
    assert all_edits.returncode == 0
    assert "-one" in all_edits.stdout and "+ONE" in all_edits.stdout
    assert "-four" in all_edits.stdout and "+FOUR" in all_edits.stdout

def test_diff_closed_pipe_is_quiet_with_and_without_backup(tmp_path: Path):
    for with_backup in (True, False):
        target = tmp_path / ("backed.txt" if with_backup else "plain.txt")
        target.write_text("old\nnew\n", encoding="utf-8")
        backups = tmp_path / ("bk" if with_backup else "empty")
        if with_backup:
            result = run_cli("edit", str(target), "--replace-literal", "old", "--snippet", "OLD", cwd=tmp_path, backup_dir=backups)
            assert result.returncode == 0, result.stderr
        read_fd, write_fd = os.pipe()
        os.close(read_fd)
        try:
            env = os.environ.copy()
            env["PYTHONPATH"] = str(PROJECT_ROOT / "src")
            env["FASTEDIT_BACKUP_DIR"] = str(backups)
            env["FASTEDIT_NO_UPDATE_CHECK"] = "1"
            completed = subprocess.run(
                [sys.executable, "-m", "fastedit", "diff", str(target)],
                cwd=tmp_path, env=env, stdout=write_fd, stderr=subprocess.PIPE,
                text=True, timeout=ENOUGH_TIME, check=False,
            )
        finally:
            os.close(write_fd)
        assert completed.returncode == 0
        assert completed.stderr == ""
