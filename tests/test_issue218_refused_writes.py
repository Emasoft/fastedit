"""Issues 218 and 223: a write that is refused ends in one line, and `multi-edit` refuses before it writes the first file."""
import json

import pytest

from fastedit import cli, io_utils

LATIN = "# -*- coding: latin-1 -*-\ndef a():\n    return 'é'\n\n\ny = 1\n".encode("latin-1")
NEW = "def b():\n    return '€'\n"
LINE_EDITS = {
    "insert after": ["edit", "FILE", "--insert-after", "y = 1", "--snippet", "z = 'NEW'"],
    "insert before": ["edit", "FILE", "--insert-before", "y = 1", "--snippet", "z = 'NEW'"],
    "replace a line": ["edit", "FILE", "--replace-literal", "y = 1", "--snippet", "y = 'NEW'"],
    "replace lines": ["edit", "FILE", "--lines", "6:6", "--snippet", "y = 'NEW'"],
}
OTHER_EDITS = {
    "after": ["edit", "FILE", "--after", "a", "--snippet", NEW],
    "replace": ["edit", "FILE", "--replace", "a", "--snippet", "def a():\n    return '€'\n"],
    "batch-edit": ["batch-edit", "FILE", "--edits", json.dumps([{"after": "a", "snippet": NEW}])],
}


@pytest.fixture
def run(monkeypatch, capsys):
    def command(*arguments):
        monkeypatch.setattr("sys.argv", ["fastedit", *map(str, arguments)])
        with pytest.raises(SystemExit) as stopped:
            cli.main()
        assert stopped.value.code == 1
        return capsys.readouterr()

    return command


@pytest.mark.parametrize("edit", [*LINE_EDITS, *OTHER_EDITS])
def test_a_character_that_the_encoding_lacks_is_refused_in_one_line(run, tmp_path, edit):
    path = tmp_path / "a.py"
    path.write_bytes(LATIN)
    arguments = [str(path) if word == "FILE" else word.replace("NEW", "€") for word in {**LINE_EDITS, **OTHER_EDITS}[edit]]
    error = run(*arguments).err
    assert error.startswith(f"Error: {path}: content cannot be encoded with 'iso8859-1'")
    assert error.count("\n") == 1
    assert path.read_bytes() == LATIN


def test_a_changed_coding_line_is_refused_in_one_line(run, tmp_path):
    path = tmp_path / "a.py"
    path.write_bytes(LATIN)
    error = run("edit", path, "--lines", "1:1", "--snippet", "# -*- coding: utf-8 -*-").err
    assert error.startswith(f"Error: {path}: the text would be written as iso8859-1, but its coding line says utf-8")
    assert path.read_bytes() == LATIN


def test_create_refuses_in_one_line(run, tmp_path):
    path = tmp_path / "n.py"
    assert run("create", path, "--content", "# coding: latin-1\nx = '€'\n").err.startswith(f"Error: {path}: content cannot be encoded")
    assert not path.exists()


def test_multi_edit_writes_no_file_when_one_cannot_be_written(run, tmp_path):
    first, second = tmp_path / "b.py", tmp_path / "a.py"
    first.write_text("def a():\n    return 1\n")
    second.write_bytes(LATIN)
    said = run("multi-edit", "--file-edits", json.dumps([
        {"file_path": str(first), "edits": [{"after": "a", "snippet": "def c():\n    return 2\n"}]},
        {"file_path": str(second), "edits": [{"after": "a", "snippet": NEW}]},
    ]))
    assert said.err.startswith(f"Error: {second}: content cannot be encoded")
    assert said.err.endswith("Error: no files were modified.\n")
    assert said.out == ""
    assert (first.read_text(), second.read_bytes()) == ("def a():\n    return 1\n", LATIN)


@pytest.mark.parametrize(("source", "target"), [
    ("def a():\n    return 1\n# coding: latin-1\nx = 'é'\n", "y = 1\n"),
    ("x = 1\n\n\n# coding: latin-1\ndef a():\n    return 'é'\n", ""),
], ids=["in the source", "in the target"])
def test_a_move_that_makes_a_comment_the_coding_line_changes_no_file(run, tmp_path, source, target):
    """The source is written last. Refused there, the function stood in both files."""
    files = [tmp_path / "s.py", tmp_path / "t.py"]
    for path, text in zip(files, (source, target), strict=True):
        path.write_text(text, encoding="utf-8")
    error = run("move-to-file", "a", *files).err
    assert "its coding line says iso8859-1. Nothing was written." in error
    assert error.endswith("No file was changed.\n")
    assert [path.read_text(encoding="utf-8") for path in files] == [source, target]


def test_a_move_that_changes_the_coding_line_of_an_importer_changes_no_file(run, tmp_path):
    """The file requires the target already, so the old `require` goes away and the comment becomes line 1."""
    texts = {
        "s.rb": "def a\n  1\nend\n", "t.rb": "def q\n  2\nend\n",
        "i.rb": "require_relative 's'\n# coding: latin-1\nrequire_relative 't'\nx = 'é'\na\n",
    }
    (tmp_path / ".git").mkdir()
    for name, text in texts.items():
        (tmp_path / name).write_text(text, encoding="utf-8")
    error = run("move-to-file", "a", tmp_path / "s.rb", tmp_path / "t.rb").err
    assert "i.rb: the text would be written as utf-8, but its coding line says iso8859-1" in error
    assert {name: (tmp_path / name).read_text(encoding="utf-8") for name in texts} == texts


@pytest.mark.parametrize("edit", [*LINE_EDITS, "delete lines"])
def test_a_file_that_changes_during_a_line_edit_is_kept_and_named_in_one_line(run, tmp_path, monkeypatch, edit):
    path = tmp_path / "a.py"
    path.write_bytes(LATIN)
    read = io_utils.read_source

    def read_and_let_another_program_write(name, return_stat=False):
        result = read(name, return_stat)
        path.write_bytes(LATIN + b"# another program\n")
        return result

    monkeypatch.setattr(io_utils, "read_source", read_and_let_another_program_write)
    arguments = {**LINE_EDITS, "delete lines": ["edit", "FILE", "--lines", "6:6", "--delete"]}[edit]
    error = run(*[str(path) if word == "FILE" else word for word in arguments]).err
    assert error.startswith(f"Error: {path}: file changed on disk since it was read")
    assert error.count("\n") == 1
    assert path.read_bytes() == LATIN + b"# another program\n"


def test_another_error_keeps_its_traceback(monkeypatch):
    """Only a refused write is a message for the user. Anything else is a fault of fastedit."""
    monkeypatch.setattr(cli, "cmd_read", lambda _args: {}["fault"])
    monkeypatch.setattr("sys.argv", ["fastedit", "read", "a.py"])
    with pytest.raises(KeyError):
        cli.main()
