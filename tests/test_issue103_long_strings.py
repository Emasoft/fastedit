"""Issue 103: a string that runs over lines does not hide a bracket from the marker edit."""
import subprocess
import sys

import pytest
from time_limit import ENOUGH_TIME

from fastedit.inference.chunked_merge import chunked_merge
from fastedit.inference.text_match import deterministic_edit


def _py(value: str) -> tuple[str, str, str]:
    """``(original, snippet, merged)`` of a marker edit that sets ``x`` to *value*."""
    original = "def f(a):\n    go(a)\n    x = 1\n    return x\n"
    snippet = f"def f(a):\n    go(a)\n    #...\n    x = {value}\n    return x\n"
    return original, snippet, original.replace("x = 1", f"x = {value}")


@pytest.mark.parametrize("value", [
    'dedent("""\n    text\n    """)',
    "dedent('''\n    text\n    ''')",
    'dedent("""\n    it\'s\n    """)',
    'dedent("""\n    # text\n    """)',
    'dedent("""\n    see https://host/a\n    """)',
    'go("""\n    a\n    """, [\n        1,\n    ])',
    'run(dedent("""\n    a\n    """), 2)',
])
def test_a_call_that_opens_a_long_string_is_written(value):
    original, snippet, merged = _py(value)
    assert deterministic_edit(original, snippet) == merged


def test_a_call_that_opens_a_template_string_is_written():
    original = "function f(a) {\n  go(a)\n  x = 1\n  return x\n}\n"
    value = "dedent(`\n  text\n  `)"
    snippet = f"function f(a) {{\n  go(a)\n  //...\n  x = {value}\n  return x\n}}\n"
    assert deterministic_edit(original, snippet) == original.replace("x = 1", f"x = {value}")


@pytest.mark.parametrize("value", [
    # A bracket really is missing or left over.
    'dedent("""\n    text\n    """',
    'dedent("""\n    text\n    """))',
    'go(  # """\n    ',
    # The string never closes, so the lines are counted one by one.
    'dedent("""\n    text\n    )',
])
def test_an_unbalanced_value_is_still_declined(value):
    original, snippet, _merged = _py(value)
    assert deterministic_edit(original, snippet) is None


@pytest.mark.parametrize("comment", ['# """', "# a ` here", "# don't"])
def test_quotes_in_a_comment_open_no_string(comment):
    original = f"def f(a):\n    {comment}\n    go(a)\n    x = 1\n    {comment}\n    return x\n"
    snippet = "def f(a):\n    #...\n    go(a)\n    x = (1\n    return x\n"
    assert deterministic_edit(original, snippet) is None


DOCUMENT = "def f(a):\n    go(a)\n    x = 1\n    return x\n"
CALL = 'dedent("""\n    text\n    """)'


@pytest.mark.parametrize(("original", "new"), [
    ("func f(s string) {\n\ta := `\\`\n\tgo1(s)\n\tb := `\\`\n\tuse(a, b)\n}\n", "\tc := `(`\n"),
    ('function f(s) {\n  a = s.replace(/`/g, "")\n  go1(s)\n  b = s.split(/`/)\n  return a\n}\n', "  c = `(`\n"),
], ids=["go raw string", "javascript regex"])
def test_a_quote_that_opens_no_long_string_changes_nothing(original, new):
    lines = original.splitlines(True)
    snippet = "".join([*lines[:2], lines[2][:1] + "//...\n", lines[2], new, *lines[3:]])
    assert deterministic_edit(original, snippet) == "".join([*lines[:3], new, *lines[3:]])


def test_the_cli_writes_it(tmp_path, monkeypatch):
    monkeypatch.setenv("FASTEDIT_BACKUP_DIR", str(tmp_path / "backups"))
    original, snippet, merged = _py(CALL)
    path = tmp_path / "a.py"
    path.write_text(original, encoding="utf-8")
    result = subprocess.run(
        [sys.executable, "-m", "fastedit", "edit", str(path), "--replace", "f", "--snippet", "-"],
        input=snippet, capture_output=True, text=True, timeout=ENOUGH_TIME, check=False,
    )
    assert result.returncode == 0, result.stderr
    assert path.read_text(encoding="utf-8") == merged


def test_the_mcp_path_writes_it_without_the_model(tmp_path):
    def model(*_args, **_kwargs):
        raise AssertionError("the merge model must not be called")

    original, snippet, merged = _py(CALL)
    result = chunked_merge(
        original_code=original, snippet=snippet, file_path=str(tmp_path / "a.py"),
        merge_fn=model, language="python", replace="f",
    )
    assert result.merged_code == merged


ELSE_IF = "if (y) {\n  x = 1\n} else if x > 0 {\n  x = 2\n}\n"


def test_new_lines_above_the_first_kept_line_are_still_declined():
    # Not a count error: with no anchor above them the editor would write the
    # new lines in place of everything above, `if (y) {` included.
    snippet = "  //...\n  x = 5\n} else if x > 0 {\n  x = 2\n"
    assert deterministic_edit(ELSE_IF, snippet) is None
