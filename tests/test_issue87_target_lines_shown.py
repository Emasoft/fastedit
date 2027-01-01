"""Issue 87: a line edit shows the text it targeted, so a wrong range is visible.

The report is reproduced with a range that is off by one: the header of the
target test is one line above the number the caller used.
"""
import json
import subprocess
import sys

import pytest
from time_limit import ENOUGH_TIME

SOURCE = """describe('suite', () => {
  test('before', () => {
    expect(1).toBe(1)
  })

  test('header', () => {
    const v = 1
    expect(v).toBe(1)
  })
})
"""
NEW_TEST = "  test('new', () => {\n    expect(2).toBe(2)\n  })\n"


def _run(*args):
    return subprocess.run(
        [sys.executable, "-m", "fastedit", *args],
        capture_output=True, text=True, timeout=ENOUGH_TIME, check=False,
    )


@pytest.fixture
def target(tmp_path, monkeypatch):
    monkeypatch.setenv("FASTEDIT_BACKUP_DIR", str(tmp_path / "backups"))
    path = tmp_path / "a.test.ts"
    path.write_text(SOURCE, encoding="utf-8")
    return path


def test_off_by_one_replace_shows_the_line_it_replaced(target):
    # The caller meant line 6 (the header) but passed 7.
    snippet = NEW_TEST + "\n    const v = 1\n"
    r = _run("edit", str(target), "--lines", "7:7", "--snippet", snippet)
    assert r.returncode == 0, r.stderr
    assert "line 7 was: const v = 1" in r.stdout
    text = target.read_text(encoding="utf-8")
    assert text.index("test('header'") < text.index("test('new'")


def test_parse_refusal_shows_the_targeted_range(target):
    snippet = "  })\n\n" + NEW_TEST
    r = _run("edit", str(target), "--lines", "5:6", "--snippet", snippet)
    assert r.returncode == 1
    assert "lines 5-6 were: (blank) ... test('header', () => {" in r.stderr
    assert target.read_text(encoding="utf-8") == SOURCE


def test_delete_shows_the_deleted_line(target):
    r = _run("edit", str(target), "--lines", "7:7", "--delete")
    assert r.returncode == 0, r.stderr
    assert "line 7 was: const v = 1" in r.stdout


def test_lines_edit_shows_every_range(target):
    edits = json.dumps([
        {"lines": "3:3", "snippet": "    expect(3).toBe(3)"},
        {"lines": "7:8", "delete": True},
    ])
    r = _run("lines-edit", str(target), "--edits", edits)
    assert r.returncode == 0, r.stderr
    assert "line 3 was: expect(1).toBe(1)" in r.stdout
    assert "lines 7-8 were: const v = 1 ... expect(v).toBe(1)" in r.stdout


def test_a_long_line_is_shortened(target):
    target.write_text("const a = '" + "x" * 300 + "'\n" + SOURCE, encoding="utf-8")
    r = _run("edit", str(target), "--lines", "1:1", "--snippet", "const a = 1")
    assert r.returncode == 0, r.stderr
    row = next(ln for ln in r.stdout.splitlines() if ln.startswith("  line 1 was: "))
    assert row.endswith("...")
    assert len(row) == len("  line 1 was: ") + 100


def test_a_saved_edit_does_not_fail_on_an_ascii_output(tmp_path, monkeypatch):
    # The row is printed after the write: an encoding error there would report
    # a saved edit as failed, and a retried delete would remove another line.
    monkeypatch.setenv("FASTEDIT_BACKUP_DIR", str(tmp_path / "backups"))
    monkeypatch.setenv("PYTHONIOENCODING", "ascii")
    path = tmp_path / "notes.txt"
    path.write_text("one\ncaf\u00e9\nthree\n", encoding="utf-8")
    r = _run("edit", str(path), "--lines", "2:2", "--delete")
    assert r.returncode == 0, r.stderr
    assert "line 2 was: caf\\xe9" in r.stdout
    assert path.read_text(encoding="utf-8") == "one\nthree\n"


def test_control_characters_are_shown_as_text(tmp_path, monkeypatch):
    monkeypatch.setenv("FASTEDIT_BACKUP_DIR", str(tmp_path / "backups"))
    path = tmp_path / "notes.txt"
    path.write_text("one\nx\x1b[2Jy\nthree\n", encoding="utf-8")
    r = _run("edit", str(path), "--lines", "2:2", "--snippet", "two")
    assert r.returncode == 0, r.stderr
    assert "\x1b" not in r.stdout
    assert "line 2 was: x\\x1b[2Jy" in r.stdout


@pytest.mark.parametrize(("args", "expected"), [
    (["--replace-literal", "caf\u00e9", "--snippet", "two"], "one\ntwo\nthree\n"),
    (["--insert-after", "caf\u00e9", "--snippet", "two"], "one\ncaf\u00e9\ntwo\nthree\n"),
    (["--insert-before", "caf\u00e9", "--snippet", "two"], "one\ntwo\ncaf\u00e9\nthree\n"),
    (["--lines", "2:2", "--snippet", "two"], "one\ntwo\nthree\n"),
])
def test_an_accented_line_and_path_do_not_fail_a_saved_edit(
    tmp_path, monkeypatch, args, expected,
):
    monkeypatch.setenv("FASTEDIT_BACKUP_DIR", str(tmp_path / "backups"))
    monkeypatch.setenv("PYTHONIOENCODING", "ascii")
    path = tmp_path / "not\u00e9s.txt"
    path.write_text("one\ncaf\u00e9\nthree\n", encoding="utf-8")
    r = _run("edit", str(path), *args)
    assert r.returncode == 0, r.stderr
    assert "\\xe9" in r.stdout
    assert path.read_text(encoding="utf-8") == expected
