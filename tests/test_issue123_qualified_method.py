"""Issue 123: replace='K.go' takes the same snippet as replace='go'."""

from __future__ import annotations

import pytest

from fastedit.inference.chunked_merge import (
    BatchEdit,
    batch_chunked_merge,
    chunked_merge,
)

LANGUAGES = {
    "python": ("py", "class {}:\n", "    def {}(self):\n        a()\n        return {}\n", ""),
    "java": ("java", "class {} {{\n", "  int {}() {{\n    a();\n    return {};\n  }}\n", "}\n"),
    "ruby": ("rb", "class {}\n", "  def {}\n    a()\n    {}\n  end\n", "end\n"),
    "typescript": ("ts", "class {} {{\n", "  {}() {{\n    a()\n    return {}\n  }}\n", "}\n"),
}


def _no_model(*_args, **_kwargs):
    raise AssertionError("the model must not be called")


def _two_classes(language: str) -> tuple[str, str, str]:
    """A file in which `K` and `J` have a method `go`, that of `K`, and its new text."""
    _suffix, head, method, end = LANGUAGES[language]
    source = "".join(
        head.format(name) + method.format("go", value) + end for name, value in (("K", 1), ("J", 3))
    )
    return source, method.format("go", 1), method.format("go", 9)


@pytest.mark.parametrize("indented", [True, False], ids=["at its level", "at column 0"])
@pytest.mark.parametrize("language", LANGUAGES)
def test_a_whole_method_of_one_of_two_classes_is_written(language, indented):
    source, old, new = _two_classes(language)
    level = len(new) - len(new.lstrip())
    snippet = new if indented else "".join(line[level:] for line in new.splitlines(True))
    result = chunked_merge(
        source, snippet, f"a.{LANGUAGES[language][0]}", _no_model, language=language, replace="K.go",
    )
    assert result.merged_code == source.replace(old, new)


def test_a_method_of_a_nested_class_is_written():
    source = "class K:\n    class In:\n        def go(self):\n            a()\n            return 1\n"
    result = chunked_merge(
        source, "def go(self):\n    a()\n    return 9\n", "a.py", _no_model, language="python",
        replace="K.In.go",
    )
    assert result.merged_code == source.replace("return 1", "return 9")


def test_a_batch_edits_the_same_method_of_two_classes():
    source, old, new = _two_classes("java")
    result = batch_chunked_merge(
        source, [BatchEdit(snippet=new, replace="K.go"), BatchEdit(snippet=new.replace("9", "8"), replace="J.go")],
        "a.java", _no_model, language="java",
    )
    assert result.merged_code == source.replace(old, new).replace("return 3", "return 8")


def test_a_second_method_is_still_refused():
    source, _old, new = _two_classes("python")
    with pytest.raises(ValueError, match=r"additional symbol\(s\) \['more'\]"):
        chunked_merge(
            source, new + new.replace("go", "more"), "a.py", _no_model, language="python", replace="K.go",
        )


@pytest.mark.parametrize("target", ["go", "K.go"])
@pytest.mark.parametrize("marker", ["", "    # ... existing code ...\n"])
def test_a_class_around_the_method_is_refused(marker, target):
    """Swapped in for the method, the class would stand inside its own class."""
    _source, old, new = _two_classes("python")
    source = "class K:\n" + old
    with pytest.raises(ValueError, match=r"defines member\(s\) \['go'\] of 'K'"):
        chunked_merge(
            source, "class K:\n" + marker + new, "a.py", _no_model, language="python", replace=target,
        )


@pytest.mark.parametrize("marker", ["", "  // ... existing code ...\n"])
def test_a_class_around_the_constructor_is_refused(marker):
    """For `K.K` the class and the constructor in it have the same name."""
    source = "class K {\n  int x;\n  K() {\n    x = 1;\n  }\n}\n"
    snippet = "class K {\n" + marker + "  K() {\n    x = 9;\n  }\n}\n"
    with pytest.raises(ValueError, match=r"defines member\(s\) \['K'\] of 'K'"):
        chunked_merge(source, snippet, "a.java", _no_model, language="java", replace="K.K")


def test_a_keep_marker_works_with_the_qualified_name():
    source, _old, _new = _two_classes("python")
    result = chunked_merge(
        source, "def go(self):\n    # ... existing code ...\n    b()\n    return 1\n", "a.py", _no_model,
        language="python", replace="K.go",
    )
    assert result.merged_code == source.replace("        return 1\n", "        b()\n        return 1\n")


def test_a_module_with_a_dot_in_its_own_name():
    source = "defmodule Foo.Bar do\n  def a() do\n    1\n  end\nend\n"
    changed = source.replace("    1\n", "    9\n")
    kwargs = {"language": "elixir", "replace": "Foo.Bar"}
    assert chunked_merge(source, changed, "a.ex", _no_model, **kwargs).merged_code == changed
    with pytest.raises(ValueError, match="of 'Bar'"):
        chunked_merge(source, changed.replace("Foo.Bar", "Bar"), "a.ex", _no_model, **kwargs)


def test_a_table_with_a_dot_in_its_name_is_not_replaced_by_its_last_part():
    source = "[tool.ruff]\nline = 1\nb = 2\n"
    with pytest.raises(AssertionError, match="the model must not be called"):
        chunked_merge(source, "[ruff]\nline = 9\nb = 2\n", "a.toml", _no_model, language="toml", replace="tool.ruff")
