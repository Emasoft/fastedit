"""Issues 48 and 49: first-line indent inheritance and the diff-history note."""

from __future__ import annotations

import os
import subprocess
import sys

from fastedit.mcp.backup import BackupStore, diff_history_notice

TS_SOURCE = (
    "function f() {\n"
    "    const a = 1;\n"
    "    const b = a * 2;\n"
    "    return b;\n"
    "}\n"
)


def _env(tmp_path):
    env = os.environ.copy()
    env["FASTEDIT_BACKUP_DIR"] = str(tmp_path / "backups")
    return env


def _fe(tmp_path, *args):
    return subprocess.run(
        [sys.executable, "-m", "fastedit", *args],
        cwd=tmp_path,
        env=_env(tmp_path),
        capture_output=True,
        text=True,
        timeout=120,
        check=False,
    )


def _ts(tmp_path):
    target = tmp_path / "a.ts"
    target.write_text(TS_SOURCE)
    return target


def test_issue48_mixed_snippet_first_line_takes_anchor_indent(tmp_path):
    """A column-0 first line under an indented anchor gets 4 spaces, later lines stay, note printed."""
    target = _ts(tmp_path)
    result = _fe(
        tmp_path, "edit", "a.ts", "--replace-literal", "const b = a * 2;",
        "--snippet", "const b = a * 2;\n    const c = b + 1;",
    )
    assert result.returncode == 0, result.stderr
    lines = target.read_text().splitlines()
    assert lines[2] == "    const b = a * 2;"
    assert lines[3] == "    const c = b + 1;"
    assert "note: the first snippet line was at column 0" in result.stderr


def test_issue48_relative_block_is_shifted_as_a_whole(tmp_path):
    """A relative block under a 4-space anchor lands at 4/6/4 and the note names the shift."""
    target = _ts(tmp_path)
    result = _fe(
        tmp_path, "edit", "a.ts", "--replace-literal", "const b = a * 2;",
        "--snippet", "if (a > 2) {\n  return 0;\n}",
    )
    assert result.returncode == 0, result.stderr
    lines = target.read_text().splitlines()
    assert lines[2:5] == ["    if (a > 2) {", "      return 0;", "    }"]
    assert "the whole snippet was shifted by 4 column(s)" in result.stderr


def test_issue48_all_column_zero_snippet_is_uniform_without_note(tmp_path):
    """An all-column-0 two-line snippet gets 4/4 and prints no mixed-snippet note."""
    target = _ts(tmp_path)
    result = _fe(
        tmp_path, "edit", "a.ts", "--replace-literal", "const b = a * 2;",
        "--snippet", "const c = 1;\nconst d = 2;",
    )
    assert result.returncode == 0, result.stderr
    lines = target.read_text().splitlines()
    assert lines[2:4] == ["    const c = 1;", "    const d = 2;"]
    assert "note:" not in result.stderr


def test_issue48_indented_first_line_stays_verbatim(tmp_path):
    """A snippet whose first line is already indented is written exactly as given."""
    target = _ts(tmp_path)
    result = _fe(
        tmp_path, "edit", "a.ts", "--replace-literal", "const b = a * 2;",
        "--snippet", "  const c = 1;\n    const d = 2;",
    )
    assert result.returncode == 0, result.stderr
    lines = target.read_text().splitlines()
    assert lines[2:4] == ["  const c = 1;", "    const d = 2;"]
    assert "note:" not in result.stderr


def test_issue48_insert_after_uses_the_same_absolute_rule(tmp_path):
    """--insert-after applies the first-line rule: 4 and 4 spaces plus the note."""
    target = _ts(tmp_path)
    result = _fe(
        tmp_path, "edit", "a.ts", "--insert-after", "const a = 1;",
        "--snippet", "const x = 0;\n    const y = x;",
    )
    assert result.returncode == 0, result.stderr
    lines = target.read_text().splitlines()
    assert lines[1:4] == ["    const a = 1;", "    const x = 0;", "    const y = x;"]
    assert "note: the first snippet line was at column 0" in result.stderr


def _edit_n_lines(tmp_path, count):
    target = tmp_path / "data.py"
    target.write_text("".join(f"x{i} = {i}\n" for i in range(1, 8)))
    for i in range(1, count + 1):
        result = _fe(
            tmp_path, "edit", "data.py", "--lines", f"{i}:{i}",
            "--snippet", f"x{i} = {i}00",
        )
        assert result.returncode == 0, result.stderr
    return target


def test_issue49_diff_base_all_notes_dropped_edits(tmp_path):
    """After six edits, diff --base all keeps the diff on stdout and notes 1 dropped edit on stderr."""
    _edit_n_lines(tmp_path, 6)
    result = _fe(tmp_path, "diff", "data.py", "--base", "all")
    assert result.returncode == 0, result.stderr
    assert "+x6 = 600" in result.stdout
    assert "note:" not in result.stdout
    assert "1 earlier edit" in result.stderr
    assert "newest 5 backups" in result.stderr
    assert "24 hours" in result.stderr


def test_issue49_diff_base_all_without_pruning_prints_no_note(tmp_path):
    """After two edits, diff --base all prints the diff and no note."""
    _edit_n_lines(tmp_path, 2)
    result = _fe(tmp_path, "diff", "data.py", "--base", "all")
    assert result.returncode == 0, result.stderr
    assert "+x2 = 200" in result.stdout
    assert "note:" not in result.stderr


def test_issue49_notice_is_none_for_a_fresh_store(tmp_path, monkeypatch):
    """diff_history_notice returns None when the cap dropped nothing."""
    monkeypatch.setenv("FASTEDIT_BACKUP_DIR", str(tmp_path / "backups"))
    store = BackupStore()
    assert diff_history_notice(store, str(tmp_path / "never-edited.py")) is None
