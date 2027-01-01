"""Issues 210 and 220: new lines that come with the line that closes the function, without its first line, mean the same in all languages."""
import textwrap

import pytest

from fastedit.inference.chunked_merge import chunked_merge
from fastedit.inference.merge import MergeResult

# file, before, head, one line, end, after, indentation of the body, a block
FORMS = {
    "java": ("A.java", "class C {\n", "    int a(int x) {\n", "%s(x);", "    }\n", "\n    int z() {\n        return 1;\n    }\n}\n", 8, "if (x > 0) {\n    %s\n}"),
    "c_sharp": ("a.cs", "class C\n{\n", "    int a(int x)\n    {\n", "%s(x);", "    }\n", "}\n", 8, "if (x > 0)\n{\n    %s\n}"),
    "typescript": ("a.ts", "class C {\n", "  a(x: number) {\n", "%s(x);", "  }\n", "}\n", 4, "if (x > 0) {\n  %s\n}"),
    "typescript, decorated": ("a.ts", "class C {\n  @D()\n", "  a(x: number) {\n", "%s(x);", "  }\n", "}\n", 4, "if (x > 0) {\n  %s\n}"),
    "javascript": ("a.js", "", "function a(x) {\n", "%s(x);", "}\n", "\nlet y = 1;\n", 2, "if (x > 0) {\n  %s\n}"),
    "scala": ("a.scala", "object O {\n", "  def a(x: Int): Unit = {\n", "%s(x)", "  }\n", "}\n", 4, "if (x > 0) {\n  %s\n}"),
    "go": ("a.go", "package p\n\n", "func a(x int) {\n", "%s(x)", "}\n", "\nvar y = 1\n", 4, "if x > 0 {\n    %s\n}"),
    "rust": ("a.rs", "", "fn a(x: i32) {\n", "%s(x);", "}\n", "\nstatic Y: i32 = 1;\n", 4, "if x > 0 {\n    %s\n}"),
    "kotlin": ("a.kt", "class C {\n", "    fun a(x: Int) {\n", "%s(x)", "    }\n", "}\n", 8, "if (x > 0) {\n    %s\n}"),
    "swift": ("a.swift", "struct C {\n", "    func a(x: Int) {\n", "%s(x)", "    }\n", "}\n", 8, "if x > 0 {\n    %s\n}"),
    "cpp": ("a.cpp", "", "int a(\n    int x\n) {\n", "%s(x);", "}\n", "int y = 1;\n", 4, "if (x > 0) {\n    %s\n}"),
    "perl": ("a.pl", "", "sub a {\n", "%s($x);", "}\n", "\n1;\n", 4, "if ($x) {\n    %s\n}"),
    "ruby": ("a.rb", "class C\n", "  def a(x)\n", "%s(x)", "  end\n", "end\n", 4, "if x\n  %s\nend"),
    "elixir": ("a.ex", "defmodule M do\n", "  def a(x) do\n", "%s(x)", "  end\n", "end\n", 4, "case x do\n  1 -> %s\nend"),
    "lua": ("a.lua", "", "local function a(x)\n", "%s(x)", "end\n", "\nreturn a\n", 2, "if x then\n  %s\nend"),
    "julia": ("a.jl", "", "function a(x)\n", "%s(x)", "end\n", "\nb() = 1\n", 4, "if x > 0\n    %s\nend"),
}
needs_the_extra = {"lua", "julia", "elixir", "scala", "perl"}


def _asked(*_args):
    raise ValueError("the model was asked")


def _parts(form, new):
    """The file, its language, the old lines, and the lines of *new*: words for calls, "#word" for a block with that call."""
    name, before, head, call, end, after, level, block = FORMS[form]
    def text(words):
        lines = [block % (call % word[1:]) if word.startswith("#") else call % word for word in words]
        return textwrap.indent("\n".join(lines) + "\n", " " * level)
    return name, form.split(",")[0], before + head, end, after, text, text(new)


@pytest.fixture(autouse=True)
def grammars(request):
    form = request.node.funcargs.get("form", "")
    if form in needs_the_extra:
        pytest.importorskip("tree_sitter_language_pack")


@pytest.mark.parametrize("depth", [None, 0])
@pytest.mark.parametrize(("old", "new"), [
    (["old"], ["fresh"]), (["old"], ["fresh", "other"]), (["old"], ["#fresh"]), (["old", "two"], ["fresh", "other"]),
    (["old", "two"], ["#fresh"]), (["old", "two"], ["other", "#fresh"]), (["old", "two", "three"], ["#fresh", "other"]),
], ids=str)
@pytest.mark.parametrize("form", FORMS)
def test_they_are_the_whole_new_body(form, old, new, depth):
    name, language, head, end, after, text, lines = _parts(form, new)
    snippet = lines + end if depth is None else textwrap.dedent(lines) + end.strip() + "\n"
    result = chunked_merge(head + text(old) + end + after, snippet, name, _asked, language=language, replace="a")
    assert (result.merged_code, result.parse_valid, result.model_tokens) == (head + lines + end + after, True, 0)
    if len(old) > 1:
        assert all(repr(line.strip()) in result.note for line in text(old).splitlines())


@pytest.mark.parametrize("depth", [None, 0])
@pytest.mark.parametrize("form", FORMS)
def test_one_statement_does_not_replace_several(form, depth):
    name, language, head, end, after, text, lines = _parts(form, ["fresh"])
    snippet = lines + end if depth is None else textwrap.dedent(lines) + end.strip() + "\n"
    result = chunked_merge(head + text(["old", "two"]) + end + after, snippet, name, _asked, language=language, replace="a")
    assert result.merged_code == head + text(["old", "two", "fresh"]) + end + after
    assert "the original lines stay" in result.note


@pytest.mark.parametrize("form", ["ruby", "elixir"])
@pytest.mark.parametrize("old", [["old"], ["old", "two"]], ids=str)
def test_a_block_that_closes_itself_is_no_end_of_the_function(form, old):
    """Issue 220: its `end` was read as that of the function, and the file stayed as it was."""
    name, language, head, end, after, text, lines = _parts(form, ["#fresh"])
    seen = []

    def model(_chunk, snippet, _language):
        seen.append(snippet)
        return MergeResult(head.splitlines(True)[-1] + lines + end, True, 1, 1.0, 1.0)

    result = chunked_merge(head + text(old) + end + after, lines, name, model, language=language, replace="a", max_validation_retries=1)
    assert (result.merged_code, result.chunks_rejected, len(seen)) == (head + lines + end + after, 0, 1)


OLD_OF = {"c": "    old(x);\n    return x;\n"}
JAVA = "class C {\n    int a(int x) {\n%s    }\n}\n"
RETURNS = "        old(x);\n        return x;\n"


@pytest.mark.parametrize("lines", [
    "        fresh(x);\n", "        fresh(x);\n        other(x);\n", "        if (x < 0) {\n            return 0;\n        }\n",
    "        fresh(x);\n        if (x < 0) {\n            return 0;\n        }\n",
    "        if (x > 0) {\n            return 1;\n        } else {\n            fresh(x);\n        }\n",
    "        if (x > 0) {\n            fresh(x);\n        } else {\n            return 1;\n        }\n",
    "        if (x > 0) {\n            return 1;\n        } else if (x < 0) {\n            return 2;\n        }\n",
    "        for (int y : z) {\n            return 1;\n        }\n",
    "        switch (x) {\n            case 1: return 1;\n        }\n",
], ids=["one line", "two lines", "a guard", "a line and a guard", "no return in else", "no return in if", "no last else", "a loop", "a switch"])
def test_without_the_return_of_the_old_body_it_is_not_clear(lines):
    """Added at the end they would stand below the `return`."""
    with pytest.raises(ValueError, match="the model was asked"):
        chunked_merge(JAVA % RETURNS, lines + "    }\n", "A.java", _asked, language="java", replace="a")


@pytest.mark.parametrize("lines", [
    "        fresh(x);\n        return 2;\n", "        return 2;\n",
    "        if (x > 0) {\n            return 1;\n        } else if (x < 0) {\n            return 2;\n        } else {\n            return 3;\n        }\n",
    "        if (x > 0) {\n            return 1;\n        } else {\n            return 2;\n        }\n",
])
def test_with_a_return_they_are_the_whole_body(lines):
    merged = chunked_merge(JAVA % RETURNS, lines + "    }\n", "A.java", _asked, language="java", replace="a").merged_code
    assert merged == JAVA % lines


@pytest.mark.parametrize(("name", "language", "head", "end", "lines"), [
    ("a.go", "go", "package p\n\nfunc a(x int) int {\n", "}\n", "\tif x > 0 {\n\t\treturn 1\n\t} else {\n\t\t%s\n\t}\n"),
    ("a.ts", "typescript", "function a(x: number) {\n", "}\n", "  if (x > 0) {\n    return 1;\n  } else {\n    %s;\n  }\n"),
    ("a.rs", "rust", "fn a(x: i32) -> i32 {\n", "}\n", "    if x > 0 {\n        return 1;\n    } else {\n        %s;\n    }\n"),
    ("a.rb", "ruby", "def a(x)\n", "end\n", "  if x\n    return 1\n  else\n    %s\n  end\n"),
    ("a.js", "javascript", "function a(x) {\n", "}\n", "  if (x) {\n    return 1;\n  } else if (y) {\n    return 2;\n  } else {\n    %s;\n  }\n"),
    ("a.cpp", "cpp", "int a(int x) {\n", "}\n", "    if (x) {\n        return 1;\n    } else {\n        %s;\n    }\n"),
    ("a.lua", "lua", "local function a(x)\n", "end\n", "  if x then\n    return 1\n  else\n    %s\n  end\n"),
])
def test_each_way_has_to_return(name, language, head, end, lines):
    if language == "lua":
        pytest.importorskip("tree_sitter_language_pack")
    lead = lines[:len(lines) - len(lines.lstrip())]
    stop = ";" if language in ("cpp", "rust") else ""
    source = f"{head}{lead}old(x){stop}\n{lead}return x{stop}\n{end}"
    want = head + lines % "return 2" + end
    assert chunked_merge(source, lines % "return 2" + end, name, _asked, language=language, replace="a").merged_code == want
    with pytest.raises(ValueError, match="the model was asked"):
        chunked_merge(source, lines % "fresh(x)" + end, name, _asked, language=language, replace="a")


@pytest.mark.parametrize(("name", "language", "head", "end", "lines"), [
    ("a.lua", "lua", "local function a(x)\n", "end\n", "  if x then\n    return 1\n  elseif y then\n    return 2\n  end\n"),
    ("a.lua", "lua", "local function a(x)\n", "end\n", "  if x then\n    return 1\n  elseif y then\n    return 2\n  else\n    fresh(x)\n  end\n"),
    ("a.swift", "swift", "func a(x: Int) -> Int {\n", "}\n", "    guard x > 0 else {\n        return 0\n    }\n"),
    ("a.rb", "ruby", "def a(x)\n", "end\n", "  if x\n    return 1\n  elsif y\n    return 2\n  end\n"),
    ("a.js", "javascript", "function a(x) {\n", "}\n", "  if (x) {\n    return 1;\n  } else if (y) {\n    return 2;\n  }\n"),
    ("a.kt", "kotlin", "fun a(x: Int): Int {\n", "}\n", "    if (x > 0) {\n        return 1\n    } else {\n        fresh(x)\n    }\n"),
    ("a.c", "c", "int a(int x) {\n", "}\n", "    while (x) {\n        return 1;\n    }\n"),
], ids=["lua elseif", "lua elseif and else", "swift guard", "ruby elsif", "javascript else if", "kotlin else", "c loop"])
def test_a_shape_that_can_go_on_asks_the_model(name, language, head, end, lines):
    if language == "lua":
        pytest.importorskip("tree_sitter_language_pack")
    with pytest.raises(ValueError, match="the model was asked"):
        chunked_merge(head + OLD_OF.get(language, "    old(x)\n    return x\n") + end, lines + end, name, _asked, language=language, replace="a")


@pytest.mark.parametrize(("name", "language", "source", "lines"), [
    ("a.rb", "ruby", "def a(x)\n  old(x)\n  x\nend\n", "  if y\n    return 1\n  end\nend\n"),
    ("a.rb", "ruby", "def a(x)\n  old(x)\n  x\nend\n", "  fresh(x)\n  return 1 if y\nend\n"),
    ("a.rs", "rust", "fn a(x: i32) -> i32 {\n    old(x);\n    x\n}\n", "    if x > 0 {\n        return 1;\n    }\n}\n"),
    ("a.rs", "rust", "fn a(x: i32) -> i32 {\n    old(x);\n    x\n}\n", "    fresh(x);\n    while x > 0 {\n        return 1;\n    }\n}\n"),
])
def test_the_value_of_the_old_body_does_not_go_for_a_return_with_a_condition(name, language, source, lines):
    with pytest.raises(ValueError, match="the model was asked"):
        chunked_merge(source, lines, name, _asked, language=language, replace="a")


@pytest.mark.parametrize(("name", "language", "head", "end", "old"), [
    ("a.ts", "typescript", "function a(x: number) {\n", "}\n", "  old(x);\n  if (x > 0) {\n    return 1;\n  } else {\n    return 2;\n  }\n"),
    ("A.java", "java", "class C {\n  int a(int x) {\n", "  }\n}\n", "    old(x);\n    switch (x) {\n      default: return 1;\n    }\n"),
    ("a.py.js", "javascript", "function a(x) {\n", "}\n", "  try {\n    return old(x);\n  } finally {\n    two(x);\n  }\n"),
    ("a.go", "go", "package p\n\nfunc a(x int) int {\n", "}\n", "\tfor {\n\t\treturn old(x)\n\t}\n"),
    ("a.rs", "rust", "fn a(x: i32) -> i32 {\n", "}\n", "    old(x);\n    if x > 0 { 1 } else { 2 }\n"),
    ("a.rs", "rust", "fn a(x: i32) -> i32 {\n", "}\n", "    match x {\n        1 => 2,\n        _ => 3,\n    }\n"),
])
def test_an_old_body_that_returns_inside_of_a_block(name, language, head, end, old):
    lines = " " * 4 + "fresh(x);\n" + " " * 4 + "other(x);\n"
    with pytest.raises(ValueError, match="the model was asked"):
        chunked_merge(head + old + end, lines + end.split("\n")[0] + "\n", name, _asked, language=language, replace="a")


@pytest.mark.parametrize(("name", "language", "head", "end", "old", "call"), [
    ("a.rb", "ruby", "def a(x)\n", "end\n", "  if x\n    1\n  else\n    2\n  end\n", "  fresh(x)\n  other(x)\n"),
    ("a.ex", "elixir", "def a(x) do\n", "end\n", "  case x do\n    1 -> 2\n  end\n", "  fresh(x)\n  other(x)\n"),
    ("a.pl", "perl", "sub a {\n", "}\n", "  old($x);\n  $x;\n", "  fresh($x);\n  other($x);\n"),
])
def test_a_last_call_is_a_value_where_all_is_one(name, language, head, end, old, call):
    if language == "perl":
        pytest.importorskip("tree_sitter_language_pack")
    assert chunked_merge(head + old + end, call + end, name, _asked, language=language, replace="a").merged_code == head + call + end


@pytest.mark.parametrize("value", ["$x;", "1", "$x + 1;", "$h->{a};", "@x;", "'s';"])
def test_the_value_of_a_perl_sub(value):
    pytest.importorskip("tree_sitter_language_pack")
    for lines in ("  if ($x) {\n    return 1;\n  }\n", "  fresh($x);\n"):
        with pytest.raises(ValueError, match="the model was asked"):
            chunked_merge(f"sub a {{\n  old($x);\n  {value}\n}}\n", lines + "}\n", "a.pl", _asked, language="perl", replace="a")


def test_a_return_without_a_value_returns_nothing():
    old, new = "        if (x > 0) {\n            return;\n        }\n        old(x);\n", "        fresh(x);\n        other(x);\n"
    source = JAVA.replace("int a", "void a")
    assert chunked_merge(source % old, new + "    }\n", "A.java", _asked, language="java", replace="a").merged_code == source % new


JULIA = "function a(x)\n    old(x)\n    %s\nend\n"
SCALA = "object O {\n  def a(x: Int): Int = {\n    old(x)\n    %s\n  }\n}\n"


@pytest.mark.parametrize("value", ["x", "1", "x + 1", "-x", "x[1]", "x.y", "(x, 1)", "[x]", "nothing", "x ? 1 : 2"])
@pytest.mark.parametrize("lines", ["    if x > 0\n        return 1\n    end\n", "    fresh(x)\n"], ids=["a guard", "a call"])
def test_the_value_of_a_julia_function(value, lines):
    pytest.importorskip("tree_sitter_language_pack")
    with pytest.raises(ValueError, match="the model was asked"):
        chunked_merge(JULIA % value, lines + "end\n", "a.jl", _asked, language="julia", replace="a")
    new = "    fresh(x)\n    x + 2\n"
    assert chunked_merge(JULIA % value, new + "end\n", "a.jl", _asked, language="julia", replace="a").merged_code == "function a(x)\n" + new + "end\n"


@pytest.mark.parametrize("value", ["x", "1", "x + 1", "-x", "x.y", "(x, 1)", "null"])
@pytest.mark.parametrize("lines", ["    if (x > 0) {\n      return 1\n    }\n", "    fresh(x)\n"], ids=["a guard", "a call"])
def test_the_value_of_a_scala_function(value, lines):
    pytest.importorskip("tree_sitter_language_pack")
    with pytest.raises(ValueError, match="the model was asked"):
        chunked_merge(SCALA % value, lines + "  }\n", "a.scala", _asked, language="scala", replace="a")


@pytest.mark.parametrize(("name", "language", "source", "lines"), [
    ("a.rb", "ruby", "def a(x)\n  old(x)\n  x\nend\n", "  nil\nend\n"),
    ("a.rb", "ruby", "def a(x)\n  old(x)\n  return x\nend\n", "  nil\nend\n"),
    ("a.rs", "rust", "fn a(x: i32) -> i32 {\n    old(x);\n    x\n}\n", "    x + 1\n}\n"),
    ("a.rs", "rust", "fn a(x: i32) -> i32 {\n    old(x);\n    return x;\n}\n", "    x + 1\n}\n"),
])
def test_one_value_does_not_go_below_what_returns(name, language, source, lines):
    """It would never run there, and two values one below the other do not compile in Rust."""
    with pytest.raises(ValueError, match="the model was asked"):
        chunked_merge(source, lines, name, _asked, language=language, replace="a")


@pytest.mark.parametrize(("name", "language", "source", "lines"), [
    ("a.rb", "ruby", "def a(x)\n  old(x)\n  x\nend\n", "  fresh(x)\n  nil\nend\n"),
    ("a.rb", "ruby", "def a(x)\n  old(x)\n  x\nend\n", "  fresh(x)\n  return 1\nend\n"),
    ("a.rs", "rust", "fn a(x: i32) -> i32 {\n    old(x);\n    x\n}\n", "    fresh(x);\n    x + 1\n}\n"),
])
def test_a_new_value_takes_the_place_of_the_old_one(name, language, source, lines):
    assert chunked_merge(source, lines, name, _asked, language=language, replace="a").merged_code == source.splitlines(True)[0] + lines


def test_an_old_body_that_does_not_parse_is_not_clear():
    """What it ends with is not known then."""
    source = "int a(int x) {\n    old(x)\n    return x\n}\n"
    with pytest.raises(ValueError, match="the model was asked"):
        chunked_merge(source, "    while (x) {\n        return 1;\n    }\n}\n", "a.c", _asked, language="c", replace="a")


def test_an_old_line_makes_them_a_part_of_the_body():
    """Issue 52: nothing that the snippet leaves out may go."""
    with pytest.raises(ValueError, match="the model was asked"):
        chunked_merge(JAVA % "        old(x);\n        two(x);\n", "        old(x);\n        fresh(x);\n    }\n", "A.java", _asked, language="java", replace="a")


def test_a_guard_does_not_replace_several_statements():
    source = "def a(x)\n  old(x)\n  two(x)\nend\n"
    with pytest.raises(ValueError, match="the model was asked"):
        chunked_merge(source, "  return nil if x.nil?\nend\n", "a.rb", _asked, language="ruby", replace="a")


@pytest.mark.parametrize("snippet", ["    }\n", "}", "\n    }\n\n"])
def test_the_closing_line_alone_is_refused(snippet):
    """Issue 235: it removed the whole body."""
    with pytest.raises(ValueError, match="only the line that closes it"):
        chunked_merge(JAVA % RETURNS, snippet, "A.java", _asked, language="java", replace="a")


def test_a_comment_is_added():
    old = "        old(x);\n        two(x);\n"
    merged = chunked_merge(JAVA % old, "        // note\n    }\n", "A.java", _asked, language="java", replace="a").merged_code
    assert merged == JAVA % (old + "        // note\n")


@pytest.mark.parametrize(("source", "snippet", "want"), [
    ("def a(x)\nend\n", "  fresh(x)\nend\n", "def a(x)\n  fresh(x)\nend\n"),
    ("class C\n  def a(x)\n  end\nend\n", "    fresh(x)\n  end\n", "class C\n  def a(x)\n    fresh(x)\n  end\nend\n"),
])
def test_an_empty_body_gets_the_indentation_of_the_snippet(source, snippet, want):
    assert chunked_merge(source, snippet, "a.rb", _asked, language="ruby", replace="a").merged_code == want


def test_the_line_ends_of_the_file_stay():
    old, new = "        old(x);\n        two(x);\n", "        fresh(x);\n        other(x);\n"
    merged = chunked_merge((JAVA % old).replace("\n", "\r\n"), new + "    }\n", "A.java", _asked, language="java", replace="a").merged_code
    assert merged == (JAVA % new).replace("\n", "\r\n")


def test_more_than_ten_lost_lines_are_counted():
    old = "".join(f"        old{k}(x);\n" for k in range(13))
    note = chunked_merge(JAVA % old, "        fresh(x);\n        other(x);\n    }\n", "A.java", _asked, language="java", replace="a").note
    assert "13 original lines are gone: 'old0(x);'" in note
    assert "'old9(x);' and 3 more" in note
