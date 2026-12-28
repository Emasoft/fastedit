"""Issue 98: --indent sets the level in the line modes and is never ignored."""
import json
import subprocess
import sys

import pytest
from time_limit import ENOUGH_TIME

SOURCE = "def a():\n    return 1\n\n\n    def b():\n        return 2\n"
DEDENTED = "def a():\n    return 1\n\n\ndef b():\n    return 2\n"


def _run(*args):
    return subprocess.run(
        [sys.executable, "-m", "fastedit", *args],
        capture_output=True, text=True, timeout=ENOUGH_TIME, check=False,
    )


@pytest.fixture
def source(tmp_path, monkeypatch):
    monkeypatch.setenv("FASTEDIT_BACKUP_DIR", str(tmp_path / "backups"))
    path = tmp_path / "a.py"
    path.write_text(SOURCE, encoding="utf-8")
    return path


def test_lines_indent_0_removes_the_indentation(source):
    # The report: exit 1 with "the replacement matches the current content".
    r = _run("edit", str(source), "--lines", "5:5", "--snippet", "def b():", "--indent", "0")
    assert r.returncode == 0, r.stderr
    assert source.read_text(encoding="utf-8").split("\n")[4] == "def b():"


def test_lines_indent_shifts_the_whole_block(source):
    r = _run(
        "edit", str(source), "--lines", "5:6", "--indent", "0",
        "--snippet", "    def b():\n        return 2",
    )
    assert r.returncode == 0, r.stderr
    assert source.read_text(encoding="utf-8") == DEDENTED


def test_noop_names_the_inherited_indentation(source):
    r = _run("edit", str(source), "--lines", "5:5", "--snippet", "def b():")
    assert r.returncode == 1
    assert "took the indentation of the line it replaces" in r.stderr
    assert "--indent 0" in r.stderr
    assert source.read_text(encoding="utf-8") == SOURCE


def test_a_true_noop_has_no_indentation_hint(source):
    r = _run("edit", str(source), "--lines", "5:5", "--snippet", "    def b():")
    assert r.returncode == 1
    assert "No change resulted" in r.stderr
    assert "took the indentation" not in r.stderr


@pytest.mark.parametrize(("flags", "expected"), [
    (["--replace-literal", "b"], "a\nX\n"),
    (["--insert-after", "b"], "a\n    b\nX\n"),
    (["--insert-before", "b"], "a\nX\n    b\n"),
])
def test_literal_modes_take_indent(tmp_path, monkeypatch, flags, expected):
    monkeypatch.setenv("FASTEDIT_BACKUP_DIR", str(tmp_path / "backups"))
    path = tmp_path / "n.txt"
    path.write_text("a\n    b\n", encoding="utf-8")
    r = _run("edit", str(path), *flags, "--snippet", "X", "--indent", "0")
    assert r.returncode == 0, r.stderr
    assert path.read_text(encoding="utf-8") == expected


def test_lines_edit_takes_an_indent_key(source):
    edits = json.dumps([
        {"lines": "5:5", "snippet": "def b():", "indent": 0},
        {"lines": "6:6", "snippet": "return 2", "indent": 4},
    ])
    r = _run("lines-edit", str(source), "--edits", edits)
    assert r.returncode == 0, r.stderr
    assert source.read_text(encoding="utf-8") == DEDENTED


@pytest.mark.parametrize("item", [
    {"lines": "5:5", "snippet": "x", "indent": -1},
    {"lines": "5:5", "snippet": "x", "indent": True},
    {"lines": "5:5", "snippet": "x", "indent": "0"},
    {"lines": "5:5", "delete": True, "indent": 0},
])
def test_lines_edit_refuses_a_bad_indent(source, item):
    r = _run("lines-edit", str(source), "--edits", json.dumps([item]))
    assert r.returncode == 1
    assert '"indent"' in r.stderr
    assert source.read_text(encoding="utf-8") == SOURCE


KLASS = "class K:\n    def b(self):\n        x = 2\n        return x\n"


def test_replace_indent_0_moves_the_symbol_to_column_0(source):
    source.write_text(KLASS.replace("K:\n", "K:\n    n = 1\n\n"), encoding="utf-8")
    r = _run(
        "edit", str(source), "--replace", "b", "--indent", "0",
        "--snippet", "def b(arg):\n    y = 3\n    return y",
    )
    assert r.returncode == 0, r.stderr
    assert source.read_text(encoding="utf-8") == (
        "class K:\n    n = 1\n\ndef b(arg):\n    y = 3\n    return y\n"
    )


@pytest.mark.parametrize("flags", [
    ["--after", "a", "--snippet", "def c():\n    return 3"],
    ["--snippet", "def c():\n    return 3"],
    ["--lines", "5:5", "--delete"],
])
def test_indent_is_refused_where_it_has_no_effect(source, flags):
    r = _run("edit", str(source), *flags, "--indent", "0")
    assert r.returncode == 1
    assert "it has no effect here" in r.stderr
    assert source.read_text(encoding="utf-8") == SOURCE


def test_indent_is_refused_when_the_snippet_is_merged(source):
    source.write_text(KLASS, encoding="utf-8")
    snippet = "    def b(self):\n        x = 2\n        # ... existing code ...\n        x += 1\n        return x"
    r = _run("edit", str(source), "--replace", "b", "--snippet", snippet, "--indent", "0")
    assert r.returncode == 1
    assert "only when the snippet is the whole new symbol" in r.stderr
    assert source.read_text(encoding="utf-8") == KLASS
    # The symbol's own level is not a conflict.
    r = _run("edit", str(source), "--replace", "b", "--snippet", snippet, "--indent", "4")
    assert r.returncode == 0, r.stderr
    assert "        x += 1\n        return x\n" in source.read_text(encoding="utf-8")


def test_a_negative_indent_is_refused(source):
    r = _run("edit", str(source), "--lines", "5:5", "--snippet", "x", "--indent", "-1")
    assert r.returncode == 2
    assert "0 or more" in r.stderr


def test_tab_files_take_tabs_and_refuse_a_partial_level(tmp_path, monkeypatch):
    monkeypatch.setenv("FASTEDIT_BACKUP_DIR", str(tmp_path / "backups"))
    path = tmp_path / "m.txt"
    source = "a\n\tb\n\t\tc\n"
    path.write_text(source, encoding="utf-8")
    r = _run("edit", str(path), "--lines", "3:3", "--snippet", "c", "--indent", "2")
    assert r.returncode == 1
    assert "multiple of 4" in r.stderr
    assert path.read_text(encoding="utf-8") == source
    r = _run("edit", str(path), "--lines", "3:3", "--snippet", "c", "--indent", "4")
    assert r.returncode == 0, r.stderr
    assert path.read_text(encoding="utf-8") == "a\n\tb\n\tc\n"


def test_crlf_is_kept(tmp_path, monkeypatch):
    monkeypatch.setenv("FASTEDIT_BACKUP_DIR", str(tmp_path / "backups"))
    path = tmp_path / "w.txt"
    path.write_bytes(b"a\r\n    b\r\nc\r\n")
    r = _run("edit", str(path), "--lines", "2:2", "--snippet", "b\n  d", "--indent", "0")
    assert r.returncode == 0, r.stderr
    assert path.read_bytes() == b"a\r\nb\r\n  d\r\nc\r\n"


def test_an_unprintable_path_does_not_fail_a_finished_write(tmp_path, monkeypatch):
    # The general case behind issue 87's message fix: any writing command.
    monkeypatch.setenv("FASTEDIT_BACKUP_DIR", str(tmp_path / "backups"))
    monkeypatch.setenv("PYTHONIOENCODING", "ascii")
    path = tmp_path / "not\u00e9.py"
    path.write_text("def a():\n    return 1\n", encoding="utf-8")
    r = _run("rename", str(path), "a", "b")
    assert r.returncode == 0, r.stderr
    assert path.read_text(encoding="utf-8") == "def b():\n    return 1\n"


def test_indent_is_refused_for_a_json_value_swap(tmp_path, monkeypatch):
    monkeypatch.setenv("FASTEDIT_BACKUP_DIR", str(tmp_path / "backups"))
    path = tmp_path / "c.json"
    path.write_text('{\n  "a": 1\n}\n', encoding="utf-8")
    r = _run("edit", str(path), "--replace", "a", "--snippet", "2", "--snippet-is-literal", "--indent", "0")
    assert r.returncode == 1
    assert "only when the snippet is the whole new symbol" in r.stderr
    assert path.read_text(encoding="utf-8") == '{\n  "a": 1\n}\n'


def test_a_level_that_breaks_the_parse_is_named_as_the_cause(source):
    # Column 0 for a method in the middle of a class leaves the next one
    # over-indented; the caller did pass the whole symbol.
    text = KLASS + "\n    def c(self):\n        return 3\n"
    source.write_text(text, encoding="utf-8")
    r = _run(
        "edit", str(source), "--replace", "b", "--indent", "0",
        "--snippet", "def b(arg):\n    y = 3\n    return y",
    )
    assert r.returncode == 1
    assert "at --indent 0 gives a file that does not parse" in r.stderr
    assert source.read_text(encoding="utf-8") == text


def test_replace_in_a_tab_file_refuses_a_partial_level(source):
    text = "class K:\n\tn = 1\n\n\tdef b(self):\n\t\tx = 2\n\t\treturn x\n"
    source.write_text(text, encoding="utf-8")
    r = _run(
        "edit", str(source), "--replace", "b", "--indent", "2",
        "--snippet", "def b(arg):\n\ty = 3\n\treturn y",
    )
    assert r.returncode == 1
    assert "multiple of 4" in r.stderr
    assert source.read_text(encoding="utf-8") == text


@pytest.mark.parametrize("args", [
    ["create", "{p}", "--content", "a", "--force"],
    ["append", "{p}", "--content", "b"],
    ["edit", "{p}", "--replace", "f", "--snippet", "def f():\n    y = 5\n    return y"],
    ["delete", "{p}", "f"],
])
def test_writing_commands_survive_an_ascii_output(tmp_path, monkeypatch, args):
    monkeypatch.setenv("FASTEDIT_BACKUP_DIR", str(tmp_path / "backups"))
    monkeypatch.setenv("PYTHONIOENCODING", "ascii")
    path = tmp_path / "not\u00e9.py"
    before = "def f():\n    x = 1\n    return x\n\n\ndef g():\n    return 2\n"
    path.write_text(before, encoding="utf-8")
    r = _run(*[a.replace("{p}", str(path)) for a in args])
    assert r.returncode == 0, r.stderr
    assert path.read_text(encoding="utf-8") != before


@pytest.mark.parametrize("snippet", [
    "    def b(self):\n        x = 2\n        return x",
    "def b(self):\n    x = 2\n    return x",
])
def test_an_unchanged_whole_symbol_can_be_moved(source, snippet):
    # The text-match recognised every line and kept the old indentation.
    source.write_text(KLASS.replace("K:\n", "K:\n    n = 1\n\n"), encoding="utf-8")
    r = _run("edit", str(source), "--replace", "b", "--indent", "0", "--snippet", snippet)
    assert r.returncode == 0, r.stderr
    assert source.read_text(encoding="utf-8") == (
        "class K:\n    n = 1\n\ndef b(self):\n    x = 2\n    return x\n"
    )


@pytest.mark.parametrize(("snippet", "indent"), [
    ("  new", "4"),  # reported on PR 99: exit 0 with the line at column 2
    ("  new\n\t  more", "0"),
    ("  new\n\tmore", "0"),
])
def test_a_shift_that_needs_part_of_a_tab_is_refused(source, snippet, indent):
    text = "a\n\told\n\tz\n"
    path = source.with_suffix(".txt")
    path.write_text(text, encoding="utf-8")
    r = _run("edit", str(path), "--lines", "2:2", "--indent", indent, "--snippet", snippet)
    assert r.returncode == 1
    assert "part of a tab" in r.stderr
    assert path.read_text(encoding="utf-8") == text


def test_a_shift_left_of_column_0_is_refused(source):
    # Both lines landed at column 0 with exit 0: the structure was lost.
    text = "a\n    b\nc\n"
    path = source.with_suffix(".txt")
    path.write_text(text, encoding="utf-8")
    r = _run("edit", str(path), "--lines", "2:2", "--indent", "0", "--snippet", "        x\n    y")
    assert r.returncode == 1
    assert "left of column 0" in r.stderr
    assert path.read_text(encoding="utf-8") == text


def test_a_symbol_can_lose_a_line_and_move(source):
    source.write_text(
        "class K:\n    n = 1\n\n    def b(self):\n        x = 2\n        log(x)\n        return x\n",
        encoding="utf-8",
    )
    r = _run(
        "edit", str(source), "--replace", "b", "--indent", "0",
        "--snippet", "def b(self):\n    x = 2\n    return x",
    )
    assert r.returncode == 0, r.stderr
    assert source.read_text(encoding="utf-8") == (
        "class K:\n    n = 1\n\ndef b(self):\n    x = 2\n    return x\n"
    )
