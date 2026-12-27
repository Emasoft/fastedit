"""Issue 206: a function in a constant gets a new name in the library too, as with `edit`."""
from pathlib import Path

import pytest

from fastedit.cli import _try_deterministic_replace
from fastedit.inference.chunked_merge import chunked_merge
from fastedit.split_join import split_lines_keepends

ARROW = "const a = (x) => {\n  old();\n  two();\n};\n\nconst k = 1;\n"
NEW = "const b = (x) => {\n  fresh();\n};\n"


def _no_model(*_args, **_kwargs):
    raise AssertionError("the model must not be called")


def _replace(route, source, snippet, name="a.js", language="javascript"):
    if route == "edit":
        done = _try_deterministic_replace(Path(name), source, split_lines_keepends(source), snippet, "a", language, None)
        if done is not None:
            return done.merged_code
    return chunked_merge(source, snippet, name, _no_model, language=language, replace="a").merged_code


both_routes = pytest.mark.parametrize("route", ["edit", "library"])


@both_routes
@pytest.mark.parametrize(("source", "snippet"), [
    (ARROW, NEW),
    ("export const a = memo((x) => {\n  old();\n});\n\nconst k = 1;\n", "export const b = memo((x) => {\n  fresh();\n});\n"),
    ("const a = function (x) {\n  old();\n};\n\nconst k = 1;\n", "const b = function (x) {\n  fresh();\n};\n"),
], ids=["arrow", "wrapped and exported", "function expression"])
def test_a_function_in_a_constant_is_written_under_a_new_name(route, source, snippet):
    assert _replace(route, source, snippet) == snippet + "\nconst k = 1;\n"


@both_routes
def test_a_name_that_the_file_has_is_refused(route):
    with pytest.raises(ValueError, match="'b'"):
        _replace(route, ARROW + "\n" + NEW, "const b = (y) => {\n  other();\n};\n")


@pytest.mark.parametrize("snippet", ["const b = 1;\n", "const b = (x) => {\n  fresh();\n};\nconst c = 2;\n", "function b(x) {\n  fresh();\n}\n"])
def test_another_kind_is_no_new_name(snippet):
    """The library asks or refuses, as before."""
    with pytest.raises((AssertionError, ValueError)):
        _replace("library", ARROW, snippet)


BLOCKS = "it('one', () => {\n  a();\n});\n\nit('two', () => {\n  b();\n});\n"


@both_routes
@pytest.mark.parametrize("title", ["two", "three"])
def test_a_test_block_may_have_the_title_of_another_one(route, title):
    snippet = f"it('{title}', () => {{\n  c();\n}});\n"
    if route == "edit":
        done = _try_deterministic_replace(Path("a.test.js"), BLOCKS, split_lines_keepends(BLOCKS), snippet, "it:one", "javascript", None)
    else:
        done = chunked_merge(BLOCKS, snippet, "a.test.js", _no_model, language="javascript", replace="it:one")
    assert done.merged_code == snippet + "\nit('two', () => {\n  b();\n});\n"
