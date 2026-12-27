"""Issue 222: `--insert-after`, `--insert-before` and `--lines --delete` do not write a file that no longer parses."""
import pytest

from fastedit import cli

PYTHON = "def a(x):\n    if x:\n        return 1\n    return 2\n\n\ny = 1\n"
SCRIPT = "function a(x) {\n  return 1;\n}\nlet y = 1;\n"
BROKEN = {
    "insert after": ("a.py", PYTHON, ["--insert-after", "y = 1", "--snippet", "z = ("]),
    "insert before": ("a.py", PYTHON, ["--insert-before", "y = 1", "--snippet", "z = ("]),
    "delete the body of an if": ("a.py", PYTHON, ["--lines", "3:3", "--delete"]),
    "delete a brace": ("a.js", SCRIPT, ["--lines", "3:3", "--delete"]),
    "insert a brace": ("a.js", SCRIPT, ["--insert-after", "let y = 1;", "--snippet", "if (y) {"]),
}


@pytest.fixture
def edit(tmp_path, monkeypatch, capsys):
    def run(name, text, arguments):
        path = tmp_path / name
        path.write_text(text)
        monkeypatch.setattr("sys.argv", ["fastedit", "edit", str(path), *arguments])
        code = 0
        try:
            cli.main()
        except SystemExit as stopped:
            code = stopped.code
        said = capsys.readouterr()
        return code, said.out + said.err, path.read_text()

    return run


@pytest.mark.parametrize("case", BROKEN)
def test_an_edit_that_breaks_the_file_is_refused_with_the_way_out(edit, case):
    name, text, arguments = BROKEN[case]
    code, said, now = edit(name, text, arguments)
    assert (code, now) == (1, text)
    assert said.startswith("Error: merged output for this edit has parse errors; refusing to write.")
    assert "give both in one `fastedit lines-edit`" in said


def test_the_refusal_of_a_deletion_shows_the_lines(edit):
    assert "line 3 was: return 1" in edit("a.py", PYTHON, ["--lines", "3:3", "--delete"])[1]


@pytest.mark.parametrize("arguments", [
    ["--insert-after", "return 2", "--snippet", "# more"], ["--insert-before", "y = 1", "--snippet", "x = 1"],
    ["--lines", "2:3", "--delete"],
])
def test_a_good_edit_is_written(edit, arguments):
    code, _said, now = edit("a.py", PYTHON, arguments)
    assert code == 0
    assert now != PYTHON


@pytest.mark.parametrize("arguments", [["--insert-after", "y = 1", "--snippet", "z = 2"], ["--lines", "2:2", "--delete"]])
def test_a_file_that_was_broken_before_can_still_be_edited(edit, arguments):
    code, _said, now = edit("a.py", "x = (\n# note\ny = 1\n", arguments)
    assert (code, now != "x = (\n# note\ny = 1\n") == (0, True)


def test_a_file_without_a_grammar_is_not_checked(edit):
    assert edit("a.txt", "one {\ntwo }\n", ["--lines", "2:2", "--delete"])[0::2] == (0, "one {\n")
