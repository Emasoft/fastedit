"""Issue 201: where something closes the function, the merge model says whether new lines are the whole body."""
import json
import textwrap

import pytest

from fastedit.inference.chunked_merge import chunked_merge
from fastedit.inference.merge import MergeResult

# file, before, head, one old line, end, after, indentation, a comment
FORMS = {
    "java": ("A.java", "class C {\n", "    int a(int x) {\n", "old(x);", "    }\n", "}\n", 8, "// why"),
    "typescript": ("a.ts", "class C {\n", "    a(x: number) {\n", "old(x);", "    }\n", "}\n", 8, "// why"),
    "javascript": ("a.js", "", "function a(x) {  // Note.\n", "old(x);", "}\n", "let y = 1;\n", 4, "// why"),
    "go": ("a.go", "package p\n\n", "func a(x int) int {\n", "old(x)", "}\n", "\nvar y = 1\n", 4, "// why"),
    "rust": ("a.rs", "", "fn a(x: i32) {\n", "old(x);", "}\n", "static Y: i32 = 1;\n", 4, "// why"),
    "kotlin": ("a.kt", "class C {\n", "    fun a(x: Int): Int {\n", "old(x)", "    }\n", "}\n", 8, "// why"),
    "swift": ("a.swift", "struct C {\n", "    func a(x: Int) {\n", "old(x)", "    }\n", "}\n", 8, "// why"),
    "c_sharp": ("a.cs", "class C\n{\n", "    int a(int x)\n    {\n", "old(x);", "    }\n", "}\n", 8, "// why"),
    "ruby": ("a.rb", "class C\n", "  def a(x)\n", "old(x)", "  end\n", "end\n", 4, "# why"),
    "elixir": ("a.ex", "defmodule M do\n", "  def a(x) do\n", "old(x)", "  end\n", "end\n", 4, "# why"),
    "python": ("a.py", "", "@deco\ndef a(x):\n", "old(x)", "", "", 4, "# why"),
}
WITH_RETURN = [language for language in FORMS if language != "elixir"]
IF = {"go": "if x > 0 {\n    %s\n}", "rust": "if x > 0 {\n    %s\n}", "swift": "if x > 0 {\n    %s\n}", "ruby": "if x\n  %s\nend", "python": "if x:\n    %s"}


def _replace(language, old, new, answer=None, depth=None):
    """The file with *new* for the function `a`, and the file as it is meant. The stand-in reads *new* as the whole body."""
    name, before, head, _line, end, after, level, _comment = FORMS[language]
    old, body = (textwrap.indent("\n".join(lines) + "\n", " " * level) for lines in (old, new))
    seen = []

    def model(_chunk, snippet, _language):
        seen.append(snippet)
        return MergeResult(answer or head + body + end + "\nextra()\n", True, 1, 1.0, 1.0)

    source = before + head + old + end + after
    snippet = body if depth is None else textwrap.indent(textwrap.dedent(body), " " * depth)
    result = chunked_merge(source, snippet, name, model, language=language, replace="a", max_validation_retries=1)
    return result, source, before + head + body + end + after, seen


def _lines(language):
    line = FORMS[language][3]
    return line, line.replace("old", "fresh"), line.replace("old", "other")


@pytest.mark.parametrize("depth", [None, 0, 12])
@pytest.mark.parametrize("language", FORMS)
def test_the_body_that_the_model_confirms_is_written_with_a_note(language, depth):
    old, fresh, other = _lines(language)
    result, _source, want, seen = _replace(language, [old, old.replace("old", "two")], [fresh, other], depth=depth)
    assert (result.merged_code, result.parse_valid, result.chunks_rejected, len(seen)) == (want, True, 0, 1)
    assert "2 original lines are not in the snippet" in result.note


@pytest.mark.parametrize("language", FORMS)
@pytest.mark.parametrize("form", ["one call", "a comment and a call", "a call over three lines"])
def test_one_plain_statement_never_removes_the_old_body(language, form):
    """The real model once read `guard()` as the whole body."""
    old, fresh, _other = _lines(language)
    new = {"one call": [fresh], "a comment and a call": [FORMS[language][7], fresh],
           "a call over three lines": [fresh.partition("(")[0] + "(", "    x", ")" + fresh.partition(")")[2]]}[form]
    result, source, _want, _seen = _replace(language, [old, old.replace("old", "two")], new)
    assert result.merged_code == source


@pytest.mark.parametrize("language", WITH_RETURN)
def test_a_guard_never_removes_the_old_body(language):
    old, fresh, _other = _lines(language)
    guard = IF.get(language, "if (x > 0) {\n    %s\n}") % ("return;" if ";" in old else "return")
    for new in ([guard], [fresh, guard]):
        result, source, _want, _seen = _replace(language, [old, old.replace("old", "two")], new)
        assert result.merged_code == source


@pytest.mark.parametrize("above", [[], ["fresh(x)"]], ids=["alone", "below another line"])
@pytest.mark.parametrize("guard", [
    "return nil if x.nil?", "return if x.nil?", "return nil unless x", "return f(x) rescue nil", "return x while y",
    "raise ArgumentError, 'x' if x.nil?", "raise(ArgumentError) unless x", "raise if x.nil?", "throw :done if x",
])
def test_a_ruby_guard_with_its_condition_behind_never_removes_the_old_body(guard, above):
    result, source, _want, seen = _replace("ruby", ["old(x)", "two(x)"], [*above, guard])
    assert (result.merged_code, result.note, bool(seen)) == (source, "", True)


@pytest.mark.parametrize(("language", "last"), [
    ("ruby", "return (x if y)"), ("ruby", "return x ? 1 : 2"), ("ruby", "raise ArgumentError, 'if'"),
    ("python", "return 1 if x else 2"), ("python", "raise ValueError(x) from None"), ("python", "return [y for y in x if y]"),
])
def test_an_exit_with_a_condition_in_its_value_can_end_a_whole_body(language, last):
    result, _source, want, _seen = _replace(language, ["old(x)", "two(x)"], [last])
    assert result.merged_code == want


@pytest.mark.parametrize("language", WITH_RETURN)
def test_a_body_without_the_return_of_the_old_one_is_no_whole_body(language):
    old, fresh, other = _lines(language)
    back = "return x;" if ";" in old else "return x"
    result, source, _want, _seen = _replace(language, [old, back], [fresh, other])
    assert result.merged_code == source
    result, _source, want, _seen = _replace(language, [old, back], [fresh, back.replace("x", "5")])
    assert result.merged_code == want


def test_an_answer_that_keeps_the_old_lines_is_written_as_it_is():
    head, end = FORMS["go"][2], FORMS["go"][4]
    answer = head + "    fresh(x)\n    other(x)\n    old(x)\n    two(x)\n" + end
    result, source, _want, _seen = _replace("go", ["old(x)", "two(x)"], ["fresh(x)", "other(x)"], answer)
    assert result.merged_code == source.replace("    old(x)\n", "    fresh(x)\n    other(x)\n    old(x)\n")
    assert result.note == ""


def test_another_answer_is_refused():
    result, source, _want, _seen = _replace("go", ["old(x)", "two(x)"], ["fresh(x)", "other(x)"], "func a(x int) int {\n    fresh(x)\n}\n")
    assert result.merged_code == source
    assert result.chunks_rejected == 1


def test_an_answer_that_only_starts_like_the_new_body_does_not_remove_the_old_one():
    """Nothing closes a Python function. Here the model put the lines above the old ones and lost one of those."""
    answer = "@deco\ndef a(x):\n    fresh(x)\n    other(x)\n    old(x)\n"
    result, source, _want, _seen = _replace("python", ["old(x)", "two(x)"], ["fresh(x)", "other(x)"], answer)
    assert (result.merged_code, result.chunks_rejected, result.note) == (source, 1, "")


@pytest.mark.parametrize("language", ["python", "go"])
def test_an_answer_that_was_cut_off_does_not_remove_the_old_body(language):
    old, fresh, other = _lines(language)
    name, before, head, _line, end, after, level, _comment = FORMS[language]
    lines, body = (textwrap.indent("\n".join(part) + "\n", " " * level) for part in ([old, old.replace("old", "two")], [fresh, other]))
    source = before + head + lines + end + after
    result = chunked_merge(
        source, body, name, lambda *_a: MergeResult(head + body + end, True, 1, 1.0, 1.0, truncated=True),
        language=language, replace="a", max_validation_retries=1,
    )
    assert result.merged_code == source


@pytest.mark.parametrize(("language", "value", "new_value"), [("rust", "x", "x + 1"), ("ruby", "@n", "[x]"), ("elixir", "{:ok, x}", ":ok")])
def test_a_body_without_the_last_value_of_the_old_one_is_no_whole_body(language, value, new_value):
    """The last expression is what the function returns there."""
    old, fresh, other = _lines(language)
    result, source, _want, _seen = _replace(language, [old, value], [fresh, other])
    assert result.merged_code == source
    result, _source, want, _seen = _replace(language, [old, value], [fresh, new_value])
    assert result.merged_code == want


@pytest.mark.parametrize("snippet", [
    "    fresh(x)\n    other(x)\n", "    def i():\n        pass\n    fresh(x)\n",
], ids=["new lines", "with an inner function"])
@pytest.mark.parametrize("above", ["@deco\n", "@deco(lambda: 1)\n@other\n"])
def test_the_model_sees_the_first_line_below_a_decorator(above, snippet):
    """Issue 219: it saw only the decorator."""
    seen = []

    def model(_chunk, text, _language):
        seen.append(text)
        raise ValueError("seen")

    source = above + "def a(x):\n    old(x)\n    two(x)\n    return x\n"
    with pytest.raises(ValueError, match="seen"):
        chunked_merge(source, snippet, "a.py", model, language="python", replace="a")
    assert seen[0].startswith(above + "def a(x):\n" + snippet)


def test_a_line_of_the_old_body_places_the_new_ones_as_without_a_decorator():
    plain = "def a(x):\n    old(x)\n    two(x)\n    return x\n"
    one, two = (chunked_merge(above + plain, "    old(x)\n    fresh(x)\n", "a.py", None, language="python", replace="a") for above in ("", "@deco\n"))
    assert two.merged_code == "@deco\n" + one.merged_code
    assert two.note == one.note


def test_a_marker_in_a_decorated_function_keeps_the_old_lines():
    source = "@deco\ndef a(x):\n    old(x)\n    two(x)\n"
    result = chunked_merge(source, "    fresh(x)\n    # ... existing code ...\n", "a.py", None, language="python", replace="a")
    assert result.merged_code == source.replace("    old(x)\n", "    fresh(x)\n    old(x)\n")


def test_the_kotlin_example_of_the_issue_with_batch_edit(tmp_path, monkeypatch):
    from types import SimpleNamespace

    from fastedit import cli

    path = tmp_path / "a.kt"
    path.write_text("class C {\n    fun a(x: Int): Int {\n        old()\n        two()\n    }\n}\n")
    new = "        if (x > 0) {\n            fresh()\n        }\n"

    def model(_chunk, _snippet, _language):  # What the real model answered, shortened.
        return MergeResult("    fun a(x: Int): Int {\n" + new + "    }\n\n    private fun old() {\n    }\n", True, 1, 1.0, 1.0)

    monkeypatch.setenv("FASTEDIT_BACKUP_DIR", str(tmp_path / "backups"))
    monkeypatch.setattr(cli, "_make_backend_with_overrides", lambda *_a, **_k: ("mlx", SimpleNamespace(merge_auto=model)))
    monkeypatch.setattr("sys.argv", ["fastedit", "batch-edit", str(path), "--edits", json.dumps([{"replace": "a", "snippet": new}])])
    cli.main()
    assert path.read_text() == "class C {\n    fun a(x: Int): Int {\n" + new + "    }\n}\n"
