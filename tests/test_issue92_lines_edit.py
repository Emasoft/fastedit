"""Issue 92 symptom 2: `lines-edit` applies several --lines ranges all or nothing."""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

from time_limit import ENOUGH_TIME

HOOK = "on(\"x\", async (a, e, next) => {\n  const v = 1\n  await next()\n})\n"
NAMED = "async function hook(a, e, next) {\n  const v = 1\n  await next()\n}\n"
PAIR = [
    {"lines": "1:1", "snippet": "async function hook(a, e, next) {"},
    {"lines": "4:4", "snippet": "}"},
]


def _run(tmp_path: Path, *argv: str, stdin: str | None = None):
    env = dict(os.environ)
    env["FASTEDIT_BACKUP_DIR"] = str(tmp_path / "backups")
    return subprocess.run(
        [sys.executable, "-m", "fastedit", *argv],
        input=stdin, capture_output=True, text=True, env=env,
        cwd=tmp_path, timeout=ENOUGH_TIME, check=False,
    )


def _lines_edit(tmp_path: Path, f: Path, edits, stdin: str | None = None):
    spec = "-" if stdin is not None else json.dumps(edits)
    return _run(tmp_path, "lines-edit", str(f), "--edits", spec, stdin=stdin)


def _hook_file(tmp_path: Path, text: str = HOOK, name: str = "h.ts") -> Path:
    f = tmp_path / name
    f.write_bytes(text.encode())
    return f


def test_paired_open_and_close_lines_change_together(tmp_path):
    f = _hook_file(tmp_path)
    proc = _lines_edit(tmp_path, f, PAIR)
    assert proc.returncode == 0, proc.stdout + proc.stderr
    assert "Applied 2 line edit(s)" in proc.stdout
    assert f.read_text() == NAMED


def test_each_line_alone_is_still_refused(tmp_path):
    """The reason the pair is needed: either single edit leaves the file unparsable."""
    for spec, snip in (("1:1", PAIR[0]["snippet"]), ("4:4", "}")):
        f = _hook_file(tmp_path)
        proc = _run(tmp_path, "edit", str(f), "--lines", spec, "--snippet", snip)
        assert proc.returncode == 1, proc.stdout + proc.stderr
        assert f.read_text() == HOOK


def test_ranges_are_numbered_in_the_file_as_read(tmp_path):
    """A delete above a replace does not shift the replace: both use original numbers."""
    f = _hook_file(tmp_path, "a = 1\nb = 2\nc = 3\nd = 4\n", "m.py")
    proc = _lines_edit(tmp_path, f, [
        {"lines": "4:4", "snippet": "d = 40"},
        {"lines": "1:2", "delete": True},
    ])
    assert proc.returncode == 0, proc.stdout + proc.stderr
    assert f.read_text() == "c = 3\nd = 40\n"


def test_overlapping_ranges_are_refused(tmp_path):
    f = _hook_file(tmp_path, "a = 1\nb = 2\nc = 3\n", "m.py")
    proc = _lines_edit(tmp_path, f, [
        {"lines": "1:2", "snippet": "x = 1"},
        {"lines": "2:3", "snippet": "y = 2"},
    ])
    assert proc.returncode == 1
    assert "overlap" in proc.stderr
    assert f.read_text() == "a = 1\nb = 2\nc = 3\n"


def test_a_result_that_does_not_parse_writes_nothing(tmp_path):
    """Only the open line changes: the pair is incomplete, so the file stays as read."""
    f = _hook_file(tmp_path)
    proc = _lines_edit(tmp_path, f, [PAIR[0]])
    assert proc.returncode == 1, proc.stdout + proc.stderr
    assert "parse errors" in proc.stderr
    assert f.read_text() == HOOK


def test_edits_can_come_from_stdin(tmp_path):
    f = _hook_file(tmp_path)
    proc = _lines_edit(tmp_path, f, None, stdin=json.dumps(PAIR))
    assert proc.returncode == 0, proc.stdout + proc.stderr
    assert f.read_text() == NAMED


def test_crlf_file_keeps_crlf(tmp_path):
    f = _hook_file(tmp_path, HOOK.replace("\n", "\r\n"))
    proc = _lines_edit(tmp_path, f, PAIR)
    assert proc.returncode == 0, proc.stdout + proc.stderr
    assert f.read_bytes() == NAMED.replace("\n", "\r\n").encode()


def test_indentation_of_the_range_is_inherited(tmp_path):
    f = _hook_file(tmp_path, "def f():\n    a = 1\n    b = 2\n", "m.py")
    proc = _lines_edit(tmp_path, f, [{"lines": "2:2", "snippet": "a = 10"}])
    assert proc.returncode == 0, proc.stdout + proc.stderr
    assert f.read_text() == "def f():\n    a = 10\n    b = 2\n"


def test_malformed_edits_are_refused_and_leave_the_file(tmp_path):
    f = _hook_file(tmp_path, "a = 1\nb = 2\n", "m.py")
    bad = [
        [],
        {"lines": "1:1", "snippet": "x"},
        [{"snippet": "x"}],
        [{"lines": "1:1"}],
        [{"lines": "1:1", "snippet": "x", "delete": True}],
        [{"lines": "1:1", "snippet": "x", "extra": 1}],
        [{"lines": "1:1", "snippet": ""}],
        [{"lines": "1:9", "snippet": "x"}],
        [{"lines": "2:1", "snippet": "x"}],
        [{"lines": "1:1", "snippet": "a = 1"}],
    ]
    for edits in bad:
        proc = _lines_edit(tmp_path, f, edits)
        assert proc.returncode == 1, (edits, proc.stdout + proc.stderr)
        assert f.read_text() == "a = 1\nb = 2\n", edits


def test_invalid_json_and_missing_file_are_refused(tmp_path):
    f = _hook_file(tmp_path, "a = 1\n", "m.py")
    proc = _run(tmp_path, "lines-edit", str(f), "--edits", "[not json")
    assert proc.returncode == 1
    assert "invalid JSON" in proc.stderr
    proc = _lines_edit(tmp_path, tmp_path / "missing.py", PAIR)
    assert proc.returncode == 1
    assert "file not found" in proc.stderr


def test_explicit_final_newlines_survive_a_later_delete_to_the_end(tmp_path):
    """Review finding on PR 93: a snippet that ends the file keeps its final newlines."""
    f = _hook_file(tmp_path, "a\nb", "m.py")
    proc = _lines_edit(tmp_path, f, [
        {"lines": "1:1", "snippet": "c\n\n"},
        {"lines": "2:2", "delete": True},
    ])
    assert proc.returncode == 0, proc.stdout + proc.stderr
    assert f.read_text() == "c\n\n"


def test_kept_original_lines_after_a_snippet_keep_the_files_own_ending(tmp_path):
    f = _hook_file(tmp_path, "a\nb\nc", "m.py")
    proc = _lines_edit(tmp_path, f, [{"lines": "1:1", "snippet": "x\n\n"}])
    assert proc.returncode == 0, proc.stdout + proc.stderr
    assert f.read_text() == "x\n\nb\nc"
