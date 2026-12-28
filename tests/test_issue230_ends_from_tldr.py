"""Issue 230: without a grammar the ends come from `tldr`, and one that cannot be right is not used."""
import shutil

import pytest

from fastedit import cli
from fastedit.data_gen import ast_analyzer
from fastedit.inference.ast_utils import _can_end_there

SCALA = "object A {\n  def one(s: String): Int =\n    s.length\n\n  def two(s: String): Int = {\n    s.size\n  }\n\n  def three = 3\n}\n"


@pytest.fixture
def run(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("FASTEDIT_MODEL_PATH", str(tmp_path / "no-model"))
    monkeypatch.setattr(ast_analyzer, "_has_grammar", lambda _language: False)

    def command(*arguments):
        path = tmp_path / "a.scala"
        path.write_text(SCALA)
        monkeypatch.setattr("sys.argv", ["fastedit", arguments[0], str(path), *arguments[1:]])
        code = 0
        try:
            cli.main()
        except SystemExit as stopped:
            code = stopped.code
        return code, path.read_text(), capsys.readouterr().err

    return command


needs_tldr = pytest.mark.skipif(shutil.which("tldr") is None, reason="tldr gives the symbols")


@needs_tldr
@pytest.mark.parametrize("arguments", [
    ("delete", "one", "--force"), ("edit", "--replace", "one", "--snippet", "  def one(s: String): Int =\n    1"),
    ("edit", "--after", "one", "--snippet", "  def four = 4"), ("move", "one", "--after", "two"),
], ids=lambda value: " ".join(value[:2]))
def test_an_end_in_the_next_definition_is_not_used(run, arguments):
    code, now, said = run(*arguments)
    assert (code, now) == (1, SCALA)
    assert "cannot tell where the function 'one' ends" in said


@needs_tldr
def test_the_other_functions_are_still_edited(run):
    code, now, _said = run("delete", "two", "--force")
    assert (code, now) == (0, SCALA.replace("  def two(s: String): Int = {\n    s.size\n  }\n\n", ""))


@pytest.mark.parametrize(("text", "right"), [
    ("def one =\n  1\n", True),
    ("def one =\n  1\ndef two = 2\n", False),
    ("  def one =\n    1\n}\n", False),
    ("def one = 1\n", True),
    ("/** Says one. */\n@tag\ndef one = 1\n", True),
    ("-- one\nfunction one()\n  x()\nend\n", True),
    ("-- one\nfunction one()\n  x()\nendless = 1\n", False),
    ("let one = function\n| 1 -> 2\n| _ -> 3\n", True),
    ("type one =\n  | A\n[@@deriving sexp]\n", True),
    ('one = """\\\n  text\n"""\n', True),
])
def test_which_last_line_can_be_right(text, right):
    lines = text.splitlines()
    assert _can_end_there({"name": "A.one", "line_start": 1, "line_end": len(lines)}, lines) is right


def test_an_end_outside_of_the_file_is_not_right():
    assert _can_end_there({"name": "one", "line_start": 1, "line_end": 3}, ["def one =", "  1"]) is False
