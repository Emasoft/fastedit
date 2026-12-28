"""Issues 48 and 49: first-line indent inheritance and the diff-history note."""

from __future__ import annotations

import os
import subprocess
import sys
from types import SimpleNamespace

import pytest
from time_limit import ENOUGH_TIME

from fastedit import backup_limits
from fastedit.mcp import tools_read
from fastedit.mcp.backup import (
    BackupStore,
    diff_history_notice,
    diff_without_history_message,
)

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
        timeout=ENOUGH_TIME,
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


def _tab_ts(tmp_path):
    target = tmp_path / "t.ts"
    target.write_text("function f() {\n\tconst a = 1;\n\tconst b = a * 2;\n\treturn b;\n}\n")
    return target


def test_issue48_later_lines_at_the_anchor_indent_are_read_as_already_placed(tmp_path):
    """A later line at exactly the anchor's indent (4) keeps its column; the note names the anchor and both readings."""
    target = _ts(tmp_path)
    result = _fe(
        tmp_path, "edit", "a.ts", "--replace-literal", "const b = a * 2;",
        "--snippet", "const c = 1;\n    const d = 2;",
    )
    assert result.returncode == 0, result.stderr
    lines = target.read_text().splitlines()
    assert lines[2:4] == ["    const c = 1;", "    const d = 2;"]
    assert "'const b = a * 2;'" in result.stderr
    assert "read as already placed" in result.stderr
    assert "relative to the first line, indent the whole snippet yourself" in result.stderr


def test_issue48_relative_note_names_the_anchor_and_the_other_reading(tmp_path):
    """The shifted-block note names the anchor text and says what to do when the lines were already placed."""
    _ts(tmp_path)
    result = _fe(
        tmp_path, "edit", "a.ts", "--replace-literal", "const b = a * 2;",
        "--snippet", "if (a > 2) {\n  return 0;\n}",
    )
    assert result.returncode == 0, result.stderr
    assert "'const b = a * 2;'" in result.stderr
    assert "indent only the first line yourself" in result.stderr


def test_issue48_tab_anchor_with_tab_later_lines_is_shifted_by_tabs(tmp_path):
    """A tab anchor and tab-indented later lines are compared by length, so a relative block lands on tabs."""
    target = _tab_ts(tmp_path)
    result = _fe(
        tmp_path, "edit", "t.ts", "--replace-literal", "const b = a * 2;",
        "--snippet", "if (a > 2) {\n\treturn 0;\n}",
    )
    assert result.returncode == 0, result.stderr
    lines = target.read_text().splitlines()
    assert lines[2:5] == ["\tif (a > 2) {", "\t\treturn 0;", "\t}"]


@pytest.mark.parametrize(
    ("flag", "value"),
    [
        ("--replace-literal", "const b = a * 2;"),
        ("--insert-after", "const b = a * 2;"),
        ("--lines", "3:3"),
    ],
)
def test_issue48_tab_anchor_with_space_later_lines_is_refused(tmp_path, flag, value):
    """A tab anchor with space-indented later lines is refused with exit 1; the file is byte-identical."""
    target = _tab_ts(tmp_path)
    before = target.read_bytes()
    result = _fe(
        tmp_path, "edit", "t.ts", flag, value,
        "--snippet", "const c = 1;\n    const d = 2;",
    )
    assert result.returncode == 1, result.stdout + result.stderr
    assert target.read_bytes() == before
    assert "'const b = a * 2;'" in result.stderr
    assert "indented with tabs but the snippet's later lines are indented with spaces" in result.stderr
    assert "Indent the snippet with the file's own indentation characters" in result.stderr


def test_issue48_space_anchor_with_tab_later_lines_is_refused(tmp_path):
    """The reverse mismatch (spaces in the file, a tab in the snippet) is refused the same way."""
    target = _ts(tmp_path)
    before = target.read_bytes()
    result = _fe(
        tmp_path, "edit", "a.ts", "--insert-after", "const a = 1;",
        "--snippet", "const x = 0;\n\tconst y = x;",
    )
    assert result.returncode == 1, result.stdout + result.stderr
    assert target.read_bytes() == before
    assert "indented with spaces but the snippet's later lines are indented with tabs" in result.stderr


def test_issue48_crlf_file_gets_crlf_on_every_inserted_line(tmp_path):
    """A mixed snippet in a CRLF file lands with CRLF on every inserted line and no bare LF."""
    target = tmp_path / "c.ts"
    target.write_bytes(TS_SOURCE.replace("\n", "\r\n").encode())
    result = _fe(
        tmp_path, "edit", "c.ts", "--replace-literal", "const b = a * 2;",
        "--snippet", "const c = 1;\n    const d = 2;",
    )
    assert result.returncode == 0, result.stderr
    data = target.read_bytes()
    assert data.count(b"\n") == data.count(b"\r\n")
    assert b"    const c = 1;\r\n    const d = 2;\r\n" in data


def _store_with_pruned_history(tmp_path, monkeypatch):
    """data.py edited six times (the cap dropped one) and its store, opened in-process."""
    monkeypatch.setenv("FASTEDIT_BACKUP_DIR", str(tmp_path / "backups"))
    target = _edit_n_lines(tmp_path, 6)
    return target, BackupStore()


def test_issue49_cli_diff_with_no_backup_left_prints_the_history_message(tmp_path, monkeypatch):
    """With every backup consumed but a pruned record kept, `diff` prints diff_without_history_message."""
    target, store = _store_with_pruned_history(tmp_path, monkeypatch)
    for _ in range(backup_limits.MAX_BACKUPS_PER_FILE):
        store.pop(str(target))
    expected = diff_without_history_message(store, str(target))
    assert expected is not None
    result = _fe(tmp_path, "diff", str(target))
    assert result.returncode == 0, result.stderr
    assert result.stdout.strip() == expected
    assert "No backup recorded" not in result.stdout


def test_issue49_cli_diff_of_a_never_edited_file_keeps_the_plain_message(tmp_path):
    """A file with no backup and no pruned record keeps 'No backup recorded'."""
    target = tmp_path / "never.py"
    target.write_text("x = 1\n")
    result = _fe(tmp_path, "diff", str(target))
    assert result.returncode == 0, result.stderr
    assert "No backup recorded" in result.stdout


def test_issue49_cli_diff_base_all_with_no_changes_prints_the_notice(tmp_path, monkeypatch):
    """`diff --base all` that finds no change still prints the dropped-edits note on stderr."""
    target, store = _store_with_pruned_history(tmp_path, monkeypatch)
    target.write_bytes(store.oldest(str(target)))
    result = _fe(tmp_path, "diff", str(target), "--base", "all")
    assert result.returncode == 0, result.stderr
    assert "No changes detected" in result.stdout
    assert result.stderr.strip() == diff_history_notice(store, str(target))


def test_issue49_fast_diff_base_all_with_no_changes_ends_with_the_notice(tmp_path, monkeypatch):
    """fast_diff base='all' with no change says so and ends with the note; base='last' adds none."""
    monkeypatch.setenv("FASTEDIT_BACKUP_DIR", str(tmp_path / "backups"))
    target = tmp_path / "a.txt"
    store = BackupStore()
    for i in range(backup_limits.MAX_BACKUPS_PER_FILE + 1):
        store[str(target)] = f"v{i}\n".encode()
    target.write_bytes(store.oldest(str(target)))
    ctx = SimpleNamespace(
        request_context=SimpleNamespace(
            lifespan_context={"snapshots": {}, "backups": store},
        ),
    )
    monkeypatch.setattr(tools_read.mcp, "get_context", lambda: ctx)
    notice = diff_history_notice(store, str(target))
    assert notice is not None
    result = tools_read.fast_diff(str(target), base="all")
    assert result == f"No changes detected in {target}.\n{notice}"
    assert "note:" not in tools_read.fast_diff(str(target), base="last")
