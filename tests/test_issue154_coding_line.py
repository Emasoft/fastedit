"""Issue 154: a new character is written in the encoding that the coding line of the file names."""
import asyncio
import json
import os
import runpy
import subprocess
import sys

import pytest
from time_limit import ENOUGH_TIME

from fastedit.io_utils import UnsupportedEncodingError, read_source, write_source

LATIN = "# -*- coding: latin-1 -*-\n"
NEW = "def b():\n    return 'café'\n"


def _fastedit(folder, *arguments, content=None):
    return subprocess.run(
        [sys.executable, "-m", "fastedit", *arguments], cwd=folder, input=content, capture_output=True, text=True,
        encoding="utf-8", env={**os.environ, "PYTHONIOENCODING": "utf-8"}, timeout=ENOUGH_TIME, check=False,
    )


def _value(path, name):
    """What Python reads: the file is compiled from its bytes, with its coding line."""
    return runpy.run_path(str(path))[name]()


@pytest.mark.parametrize("arguments", [
    ["edit", "a.py", "--after", "a", "--snippet", NEW],
    ["edit", "a.py", "--replace", "a", "--snippet", NEW],
    ["edit", "a.py", "--lines", "2:3", "--snippet", NEW],
    ["batch-edit", "a.py", "--edits", json.dumps([{"after": "a", "snippet": NEW}])],
    ["multi-edit", "--file-edits", json.dumps([{"file_path": "a.py", "edits": [{"after": "a", "snippet": NEW}]}])],
    ["append", "a.py", "--content", "\n\n" + NEW],
    ["prepend", "a.py", "--after-prologue", "--content", NEW + "\n\n"],
], ids=["after", "replace", "lines", "batch-edit", "multi-edit", "append", "prepend"])
@pytest.mark.parametrize("old", ["1", "'é'"], ids=["ASCII file", "Latin-1 file"])
def test_a_new_character_is_written_as_the_coding_line_says(tmp_path, arguments, old):
    path = tmp_path / "a.py"
    path.write_bytes(f"{LATIN}def a():\n    return {old}\n".encode("latin-1"))
    done = _fastedit(tmp_path, *arguments)
    assert done.returncode == 0, done.stderr
    assert _value(path, "b") == "café"


def test_a_created_file_is_written_as_its_coding_line_says(tmp_path):
    assert _fastedit(tmp_path, "create", "a.py", content=LATIN + NEW).returncode == 0
    assert _value(tmp_path / "a.py", "b") == "café"


@pytest.mark.parametrize(("line", "character"), [
    ("# coding: iso-8859-2", "ń"), ("#!/usr/bin/python\n# vim: set fileencoding=cp1251 :", "ж"), ("\n# coding: koi8-r", "ж"),
    ("# coding: shift_jis", "日"), ("# coding: utf-8", "日"), ("# no such line", "日"),
])
def test_the_coding_line_is_found_as_python_finds_it(tmp_path, line, character):
    path = tmp_path / "a.py"
    path.write_bytes(f"{line}\ndef a():\n    return 1\n".encode("ascii"))
    text, encoding, *_stat = read_source(path)
    write_source(path, text.replace("return 1", f"return '{character}'"), encoding)
    assert _value(path, "a") == character


@pytest.mark.parametrize("head", [
    "x = 1  # coding: latin-1\n", "x = 1\n# coding: latin-1\n", "# one\n# two\n# coding: latin-1\n", "# coding: no-such-codec\n",
    "# coding: utf-16\n", "# coding: rot13\n",
])
def test_what_is_no_coding_line_leaves_the_file_utf_8(tmp_path, head):
    path = tmp_path / "a.py"
    path.write_text(head, encoding="ascii")
    assert read_source(path) == (head, "utf-8")


@pytest.mark.parametrize(("head", "encoding"), [
    ("# coding: iso-8859-1\n", "iso8859-1"), ("# -*- mode: ruby; Coding: iso-8859-1 -*-\n", "iso8859-1"),
    ("#!/usr/bin/ruby\n# encoding : iso-8859-1\n", "iso8859-1"),
    ("# decoding: iso-8859-1\n", "utf-8"), ("# hello\n# coding: iso-8859-1\n", "utf-8"),
])
def test_ruby_has_its_own_rule(tmp_path, head, encoding):
    """Compared with what Ruby 4.0 prints for `__ENCODING__`."""
    path = tmp_path / "a.rb"
    path.write_text(head, encoding="ascii")
    assert read_source(path)[1] == encoding


def test_other_languages_have_no_coding_line(tmp_path):
    (tmp_path / "a.js").write_text("# coding: latin-1\n", encoding="ascii")
    assert read_source(tmp_path / "a.js")[1] == "utf-8"


def test_a_character_that_the_encoding_does_not_have_is_refused(tmp_path):
    path = tmp_path / "a.py"
    path.write_text(LATIN + "def a():\n    return 1\n", encoding="ascii")
    before = path.read_bytes()
    done = _fastedit(tmp_path, "edit", "a.py", "--after", "a", "--snippet", "def b():\n    return '日'\n")
    assert (done.returncode, path.read_bytes()) == (1, before)
    assert "iso8859-1" in done.stderr


@pytest.mark.parametrize("new_line", ["# coding: utf-8", "x = 0"], ids=["another encoding", "no coding line"])
def test_an_edit_of_the_coding_line_itself_is_refused(tmp_path, new_line):
    """The bytes of the other lines would stay, and be read as something else."""
    path = tmp_path / "a.py"
    path.write_bytes((LATIN + "y = 'é'\n").encode("latin-1"))
    before = path.read_bytes()
    done = _fastedit(tmp_path, "edit", "a.py", "--lines", "1:1", "--snippet", new_line)
    assert (done.returncode, path.read_bytes()) == (1, before)
    assert "utf-8" in done.stderr


def test_a_file_that_never_fitted_its_coding_line_stays_editable(tmp_path):
    path = tmp_path / "a.py"
    path.write_bytes("# coding: utf-8\nx = 1\ny = 'é'\n".encode("latin-1"))
    done = _fastedit(tmp_path, "edit", "a.py", "--lines", "2:2", "--snippet", "x = 2")
    assert done.returncode == 0, done.stderr
    assert path.read_bytes() == "# coding: utf-8\nx = 2\ny = 'é'\n".encode("latin-1")


def test_bytes_that_would_not_come_back_are_refused(tmp_path):
    """In cp932 the bytes 87 90 and 81 E0 are the same character."""
    path = tmp_path / "a.py"
    path.write_bytes(b"# coding: cp932\nx = '\x87\x90'\n")
    with pytest.raises(UnsupportedEncodingError, match="does not give its bytes back"):
        read_source(path)


def test_move_to_file_converts_between_two_known_encodings(tmp_path):
    (tmp_path / "s.py").write_bytes("# coding: iso-8859-2\ndef a():\n    return 'é'\n\n\ndef k():\n    return 1\n".encode("iso-8859-2"))
    (tmp_path / "t.py").write_bytes("# coding: cp437\nx = 1\n".encode("cp437"))
    done = _fastedit(tmp_path, "move-to-file", "a", "s.py", "t.py")
    assert done.returncode == 0, done.stderr
    assert _value(tmp_path / "t.py", "a") == "é"


def test_move_to_file_says_that_it_assumed_the_encoding(tmp_path):
    """A coding line that names the encoding ends the guess, and the warning."""
    for head, warned in (("", True), (LATIN, False)):
        folder = tmp_path / str(warned)
        folder.mkdir()
        (folder / "s.py").write_bytes(f"{head}def a():\n    return 'é'\n\n\ndef k():\n    return 1\n".encode("latin-1"))
        (folder / "t.py").write_bytes(f"{head}x = 'é'\n".encode("latin-1"))
        done = _fastedit(folder, "move-to-file", "a", "s.py", "t.py")
        assert done.returncode == 0, done.stderr
        assert ("same one" in done.stderr + done.stdout) is warned


@pytest.mark.parametrize("arguments", [
    ["edit", "a.py", "--replace", "a", "--snippet", "def a():\n    # très\n    return 'café'\n"],
    ["edit", "a.py", "--after", "a", "--snippet", NEW],
    ["append", "a.py", "--content", "\n\n" + NEW],
], ids=["replace", "after", "append"])
def test_an_outdated_coding_line_does_not_mix_two_encodings(tmp_path, arguments):
    """Saved as UTF-8 long ago, and the line was forgotten. The new character is written like the old ones."""
    path = tmp_path / "a.py"
    path.write_text(LATIN + "def a():\n    # très\n    return 1\n", encoding="utf-8")
    assert read_source(path)[1] == "utf-8"
    done = _fastedit(tmp_path, *arguments)
    assert done.returncode == 0, done.stderr
    text = path.read_text(encoding="utf-8")
    assert text.count("# très") == 1
    assert "café" in text


def test_append_does_not_cut_a_character_of_two_bytes(tmp_path):
    path = tmp_path / "a.py"
    path.write_bytes("# coding: shift_jis\nx = '日'\n".encode("shift_jis"))
    before = path.read_bytes()
    done = _fastedit(tmp_path, "append", "a.py", "--content", "y = '本'\n")
    assert (done.returncode != 0, path.read_bytes()) == (True, before)
    assert "use edit --lines" in done.stderr
    assert _fastedit(tmp_path, "append", "a.py", "--content", "y = 1\n").returncode == 0
    assert path.read_bytes() == before + b"y = 1\n"


def test_rename_in_a_file_with_an_outdated_coding_line(tmp_path):
    path = tmp_path / "a.py"
    path.write_bytes(b"# coding: latin-1\ndef old():\n    return 1\n\n\ny = '\xc3\xa9', old(), 'old'\n")
    done = _fastedit(tmp_path, "rename", "a.py", "old", "new")
    assert done.returncode == 0, done.stderr
    assert path.read_bytes() == b"# coding: latin-1\ndef new():\n    return 1\n\n\ny = '\xc3\xa9', new(), 'old'\n"


def test_rename_to_a_name_that_the_coding_line_allows(tmp_path):
    path = tmp_path / "a.py"
    path.write_bytes((LATIN + "def old():\n    return 'é'\n").encode("latin-1"))
    assert _fastedit(tmp_path, "rename", "a.py", "old", "né").returncode == 0
    assert _value(path, "né") == "é"


@pytest.fixture
def tools(tmp_path, monkeypatch):
    pytest.importorskip("mcp")
    from test_mcp_fast_edit_parse_gate import _install_fake_mcp

    from fastedit.mcp import tools_edit

    monkeypatch.setenv("FASTEDIT_BACKUP_DIR", str(tmp_path / "backups"))
    _install_fake_mcp(monkeypatch)
    for name, head in (("a", ""), ("b", LATIN), ("c", "")):
        (tmp_path / f"{name}.py").write_text(head + "def a():\n    return 1\n", encoding="ascii")
    return tools_edit


JAPANESE = "def b():\n    return '日'\n"


def test_mcp_multi_edit_reports_the_files_beside_a_refused_one(tmp_path, tools):
    """The second file cannot hold the character. The call ended there, with the first file written and no report."""
    edits = [{"file_path": str(tmp_path / f"{name}.py"), "edits": [{"after": "a", "snippet": JAPANESE}]} for name in "abc"]
    answer = asyncio.run(tools.fast_multi_edit(json.dumps(edits)))
    assert ["日" in (tmp_path / f"{name}.py").read_text(encoding="utf-8") for name in "abc"] == [True, False, True]
    assert "content cannot be encoded with 'iso8859-1'" in answer


@pytest.mark.parametrize("tool", ["fast_edit", "fast_batch_edit"])
def test_the_other_mcp_tools_answer_with_the_reason(tmp_path, tools, tool):
    path = tmp_path / "b.py"
    before = path.read_bytes()
    arguments = {"after": "a", "edit_snippet": JAPANESE}
    if tool == "fast_batch_edit":
        arguments = {"edits": json.dumps([{"after": "a", "snippet": JAPANESE}])}
    answer = asyncio.run(getattr(tools, tool)(file_path=str(path), **arguments))
    assert answer.startswith("Error: ")
    assert "cannot be encoded" in answer
    assert path.read_bytes() == before


def test_a_rename_that_does_not_fit_one_file_changes_none(tmp_path):
    (tmp_path / "a.py").write_text("def old():\n    return 1\n", encoding="ascii")
    (tmp_path / "b.py").write_text(LATIN + "from a import old\n\nold()\n", encoding="ascii")
    (tmp_path / "c.py").write_text("from a import old\n\nold()\n", encoding="ascii")
    before = {path.name: path.read_bytes() for path in tmp_path.glob("*.py")}
    done = _fastedit(tmp_path, "rename-all", ".", "old", "日本")
    assert done.returncode != 0
    assert "No file was changed" in done.stderr + done.stdout
    assert {path.name: path.read_bytes() for path in tmp_path.glob("*.py")} == before
    assert _fastedit(tmp_path, "rename-all", ".", "old", "né").returncode == 0
    assert (tmp_path / "b.py").read_bytes() == (LATIN + "from a import né\n\nné()\n").encode("latin-1")


def test_a_copied_file_keeps_its_bytes(tmp_path):
    """The coding line is outdated, and the file holds a character that latin-1 does not have."""
    data = (LATIN + "# très 日\n").encode("utf-8")
    (tmp_path / "old.txt").write_bytes(data)
    done = _fastedit(tmp_path, "create", "a.py", "--content-file", "old.txt")
    assert done.returncode == 0, done.stderr
    assert (tmp_path / "a.py").read_bytes() == data


@pytest.mark.parametrize(("source", "content", "encoding"), [
    ("# coding: latin-1\nx = '\xe9'\n".encode("latin-1"), "x = '\xe9'\n", "iso8859-1"),  # The coding line is gone.
    ("# coding: latin-1\nx = '\xe9'\n".encode("latin-1"), "# coding: latin-1\nx = '\u20ac'\n", "iso8859-1"),  # The encoding has no such character.
], ids=["coding line removed", "no such character"])
def test_a_refused_write_takes_no_place_in_the_undo_history(tmp_path, source, content, encoding):
    """The backup was saved first, so each refusal pushed an older state out. The review of pull request 213 found it."""
    from fastedit.mcp.backup import _atomic_write

    path, saved = tmp_path / "a.py", {}
    path.write_bytes(source)
    with pytest.raises(UnsupportedEncodingError):
        _atomic_write(path, content, backups=saved, encoding=encoding)
    assert saved == {}
    assert path.read_bytes() == source
