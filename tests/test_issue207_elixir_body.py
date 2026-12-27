"""Issue 207: a function that ends with `end` keeps it when only its new body is given."""
import pytest

from fastedit.inference.chunked_merge import chunked_merge

SOURCES = {
    "elixir": ("a.ex", "defmodule M do\n  def a(x) do\n    old(x)\n    two(x)\n  end\nend\n", "def a(x) do\n"),
    "ruby": ("a.rb", "class M\n  def a(x)\n    old(x)\n    two(x)\n  end\nend\n", "def a(x)\n"),
}


@pytest.mark.parametrize("depth", [0, 2, 4])
@pytest.mark.parametrize("body", ["fresh(x)\n", "y = fresh(x)\nother(y)\n"])
@pytest.mark.parametrize("language", SOURCES)
def test_the_model_is_asked_with_the_whole_first_line(language, body, depth):
    name, source, head = SOURCES[language]
    seen = []

    def model(_chunk, snippet, _language):
        seen.append(snippet)
        raise ValueError("asked")

    snippet = "".join(" " * depth + line for line in body.splitlines(True))
    with pytest.raises(ValueError, match="asked"):
        chunked_merge(source, snippet, name, model, language=language, replace="a")
    assert head in seen[0]


def test_an_elixir_body_with_a_marker_needs_no_model():
    name, source, _head = SOURCES["elixir"]
    snippet = "    fresh(x)\n    # ... existing code ...\n"
    merged = chunked_merge(source, snippet, name, None, language="elixir", replace="a").merged_code
    assert merged == source.replace("    old(x)\n", "    fresh(x)\n    old(x)\n")


def test_a_taken_name_is_refused_in_elixir():
    """The first line now ends with `do`, also where two functions are compared."""
    source = "defmodule M do\n  def a(x) do\n    old(x)\n  end\n\n  def b(x) do\n    keep(x)\n  end\nend\n"
    with pytest.raises(ValueError, match="'b', which the file has at line 6 already"):
        chunked_merge(source, "  def b(x) do\n    fresh(x)\n  end\n", "a.ex", None, language="elixir", replace="a")


def test_a_whole_elixir_function_needs_no_model():
    name, source, _head = SOURCES["elixir"]
    snippet = "  def a(x) do\n    fresh(x)\n    other(x)\n  end\n"
    merged = chunked_merge(source, snippet, name, None, language="elixir", replace="a").merged_code
    assert merged == f"defmodule M do\n{snippet}end\n"


BRACES = {
    "c_sharp": ("a.cs", "class C\n{\n", "    int a(int x)\n    {\n", "    }\n", "}\n"),
    "java": ("A.java", "class C {\n", "    int a(int x) {\n", "    }\n", "}\n"),
    "swift": ("a.swift", "class C {\n", "    func a(x: Int) {\n", "    }\n", "}\n"),
    "javascript": ("a.js", "", "function a(x) {\n", "}\n", "let y = 1;\n"),
    "go": ("a.go", "package p\n\n", "func a(x int) {\n", "}\n", "\nvar y = 1\n"),
    "rust": ("a.rs", "", "fn a(x: i32) {\n", "}\n", "static Y: i32 = 1;\n"),
}


@pytest.mark.parametrize("body", ["        fresh(x);\n", "        if (x > 0) {\n            fresh(x);\n        }\n"])
@pytest.mark.parametrize("language", BRACES)
def test_a_body_with_its_closing_brace_needs_no_model(language, body):
    """The caller gave the end of the function, so it is the whole body. Without the brace the model is asked."""
    name, before, first, end, after = BRACES[language]
    source, want = (before + first + text + end + after for text in ("        old(x);\n", body))
    assert chunked_merge(source, body + end, name, None, language=language, replace="a").merged_code == want

    def model(*_args):
        raise ValueError("asked")

    with pytest.raises(ValueError, match="asked"):
        chunked_merge(source, body, name, model, language=language, replace="a")


def test_lines_above_the_closing_brace_do_not_remove_the_old_body():
    """The closing brace is a line of the old function too, so the new line can be meant to stand above it."""
    source = "class C {\n    int a(int x) {\n        old(x);\n        two(x);\n    }\n}\n"
    merged = chunked_merge(source, "        fresh(x);\n    }\n", "A.java", None, language="java", replace="a").merged_code
    assert merged == source.replace("        two(x);\n", "        two(x);\n        fresh(x);\n")


@pytest.mark.parametrize(("name", "language", "source", "end"), [
    ("a.kt", "kotlin", "class C {\n    fun a(x: Int) {\n        old(x)\n        two(x)\n    }\n}\n", "    }\n"),
    ("a.ex", "elixir", "defmodule M do\n  def a(x) do\n    old(x)\n    two(x)\n  end\nend\n", "  end\n"),
])
@pytest.mark.parametrize("body", ["    fresh(x)\n", "    fresh(x)\n    other(x)\n"])
def test_the_model_reads_new_lines_with_the_end_in_kotlin_and_elixir(name, language, source, end, body):
    """Written without it, the old lines stood above the new ones."""
    def model(*_args):
        raise ValueError("asked")

    with pytest.raises(ValueError, match="asked"):
        chunked_merge(source, body + end, name, model, language=language, replace="a")
