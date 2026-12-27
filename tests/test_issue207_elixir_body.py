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
