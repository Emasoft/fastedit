"""Issue 205: moving a function to another indentation keeps the value of its strings."""
import runpy
from pathlib import Path

import pytest

from fastedit.cli import _try_deterministic_replace
from fastedit.inference.chunked_merge import chunked_merge
from fastedit.inference.indent import _string_interior_flags
from fastedit.split_join import split_lines_keepends

OLD = "class C:\n    def a(self):\n        return 1\n"
STRINGS = {
    "closing quotes": "'''\none\n  two\n'''", "indented closing quotes": '"""\none\n  """',
    "a line with an escape first": "'''\n\\tone\n'''", "two strings": '"""\na\n""" + """\nb\n"""',
}


def _replace(route, old, new, name, language):
    if route == "edit":
        done = _try_deterministic_replace(Path(name), old, split_lines_keepends(old), new, "a", language, None)
        if done is not None:
            return done.merged_code
    return chunked_merge(old, new, name, None, language=language, replace="a").merged_code


@pytest.mark.parametrize("route", ["edit", "library"])
@pytest.mark.parametrize("string", STRINGS)
def test_a_moved_function_keeps_the_value_of_its_string(tmp_path, route, string):
    path = tmp_path / "a.py"
    path.write_text(_replace(route, OLD, f"def a(self):\n    return {STRINGS[string]}\n", "a.py", "python"))
    wanted = tmp_path / "wanted.py"
    wanted.write_text(f"value = {STRINGS[string]}\n")
    assert runpy.run_path(str(path))["C"]().a() == runpy.run_path(str(wanted))["value"]


@pytest.mark.parametrize("route", ["edit", "library"])
def test_a_template_literal_keeps_its_last_line(route):
    old = "class C {\n    a() {\n        return 1;\n    }\n}\n"
    merged = _replace(route, old, "a() {\n    return `\none\n`;\n}\n", "a.js", "javascript")
    assert merged == "class C {\n    a() {\n        return `\none\n`;\n    }\n}\n"


def test_the_lines_that_begin_in_a_string():
    text = "a = '''\none\n\\n\n\n'''\nb = 1\nc = 'x'\n"
    assert _string_interior_flags(text) == [False, True, True, True, True, False, False]
