"""Issue 201: a new body for a function, given without its first line, in the library that the MCP and batch tools use."""
import json
import subprocess
import sys

import pytest
from time_limit import ENOUGH_TIME

from fastedit.inference.chunked_merge import chunked_merge

HEADS = {
    "function": ("{}", "def a(x):\n", 0), "method": ("class C:\n{}", "def a(self):\n", 4),
    "long head": ("class C:\n{}", "def a(\n    self,\n    x,\n):\n", 4),
}
BODIES = ["fresh()\nother()\n", "if x:\n    fresh()\n", "value = compute()\nreturn value\n", "return x\n"]


def _no_model(*_args, **_kwargs):
    raise AssertionError("the model must not be called")


def _pad(text, width):
    return "".join(" " * width + line for line in text.splitlines(True))


def _replace(source, snippet, name="a.py", language="python"):
    return chunked_merge(source, snippet, name, _no_model, language=language, replace="a")


@pytest.mark.parametrize("depth", [0, 4, 8, 12])
@pytest.mark.parametrize("body", BODIES)
@pytest.mark.parametrize("head", HEADS)
def test_a_new_python_body_goes_to_its_level(head, body, depth):
    around, first, level = HEADS[head]
    source, want = (around.format(_pad(first + _pad(text, 4), level)) + "\n\ny = 1\n" for text in ("old()\ntwo()\n", body))
    result = _replace(source, _pad(body, depth))
    assert result.merged_code == want
    assert "2 original lines are not in the snippet" in result.note  # A forgotten keep-marker looks the same.


@pytest.mark.parametrize("depth", [0, 4, 8])
@pytest.mark.parametrize(("first", "body"), [
    ("def a(\n    self,\n    x,\n):\n", "guard()\n"), ("@cache\n@log(lambda: 1)\ndef a(self, x):\n", "guard()\n"),
    ("@cache\ndef a(self, x):\n", "if not x:\n    return 0\n"), ("@cache\ndef a(\n    self,\n):\n", "return 5\n"),
])
def test_the_model_places_what_did_not_remove_the_old_body(first, body, depth):
    """Without a word about the old lines such a snippet can be a guard to put above them."""
    source, seen = "class C:\n" + _pad(first + "    old()\n    two()\n", 4), []

    def model(chunk, snippet, _language):
        seen.append(chunk)
        raise ValueError("seen")

    with pytest.raises(ValueError, match="seen"):
        chunked_merge(source, _pad(body, depth), "a.py", model, language="python", replace="a")
    assert "old()" in seen[0]


@pytest.mark.parametrize("depth", [0, 4, 8])
def test_a_new_body_keeps_the_value_of_its_string(depth):
    """Before issue #205 the closing quotes moved with the body, and the string got their spaces."""
    lead = " " * depth
    result = _replace("class C:\n    def a(self):\n        old()\n        two()\n", f"{lead}x = '''\none\n  two\n'''\n{lead}return x\n")
    assert result.merged_code == "class C:\n    def a(self):\n        x = '''\none\n  two\n'''\n        return x\n"


@pytest.mark.parametrize(("source", "want"), [
    ("def a(): old()\n", "def a():\n    fresh()\n"),
    ("def a():\r    old()\r\rx = 1\r", "def a():\r    fresh()\r\rx = 1\r"),
    ("def a():  # Note.\n    old()  # why\n", "def a():  # Note.\n    fresh()\n"),
    ("class C:\n\tdef a(self):\n\t\told()\n", "class C:\n\tdef a(self):\n\t\tfresh()\n"),
    ("# é日本語 é日本語 é日本語\nclass C:\n    def a(self):\n        old()\n", "# é日本語 é日本語 é日本語\nclass C:\n    def a(self):\n        fresh()\n"),
], ids=["one line", "bare CR", "comments", "tabs", "other characters above"])
def test_the_first_line_stays_as_it_is(source, want):
    assert _replace(source, "fresh()\n").merged_code == want


def test_a_class_inside_the_new_body():
    """Deeper than the function it is a line of the body, also with the name of the function (issue #197)."""
    result = _replace("class C:\n    def a(self):\n        old()\n", "            class a:\n                pass\n            return a\n")
    assert result.merged_code == "class C:\n    def a(self):\n        class a:\n            pass\n        return a\n"


@pytest.mark.parametrize("snippet", ["class b:\n    pass\n", "def b():\n    pass\n\n\ndef c():\n    pass\n"])
def test_what_defines_something_is_no_body(snippet):
    with pytest.raises((AssertionError, ValueError)):
        _replace("def a():\n    old()\n", snippet)


KOTLIN = "// é\nclass C {\n    fun a(x: Int): Int {\n        old()\n        two()\n    }\n}\n"


def test_a_kotlin_function_keeps_its_brace():
    """The head ended before the brace. The braces of the function were gone, and nothing parsed."""
    seen = []

    def model(chunk, snippet, _language):
        seen.append(snippet)
        raise ValueError("seen")

    with pytest.raises(ValueError, match="seen"):
        chunked_merge(KOTLIN, "if (x > 0) {\n    fresh()\n}\n", "a.kt", model, language="kotlin", replace="a")
    assert "    fun a(x: Int): Int {\n" in seen[0]


def test_a_kotlin_body_with_a_marker_is_merged():
    snippet = "        fresh()\n        // ... existing code ...\n"
    assert _replace(KOTLIN, snippet, "a.kt", "kotlin").merged_code == KOTLIN.replace("        old()\n", "        fresh()\n        old()\n")


@pytest.mark.parametrize(("name", "language", "source"), [
    ("a.kt", "kotlin", "fun a(x: Int) = old(x)\n"), ("a.rb", "ruby", "def a(x) = old(x)\n"),
])
def test_a_function_that_is_one_expression_is_refused(name, language, source):
    with pytest.raises(ValueError, match="Give the whole function"):
        _replace(source, "fresh(x)\n", name, language)


def test_the_example_of_the_issue(tmp_path):
    path = tmp_path / "a.py"
    path.write_text("class C:\n    def a(self):\n        old()\n        two()\n")
    done = subprocess.run(
        [sys.executable, "-m", "fastedit", "batch-edit", "a.py", "--edits", json.dumps([{"replace": "a", "snippet": "    fresh()\n    other()\n"}])],
        cwd=tmp_path, capture_output=True, text=True, timeout=ENOUGH_TIME, check=False,
    )
    assert done.returncode == 0, done.stderr
    assert path.read_text() == "class C:\n    def a(self):\n        fresh()\n        other()\n"
