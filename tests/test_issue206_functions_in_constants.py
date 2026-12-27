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


TAKEN = {
    "a value": "const b = 1;\n", "one line": "const b = (y) => y;\n", "let": "let b;\n", "a class": "class b {\n}\n", "exported": "export const b = 1;\n",
    "two at once": "const c = 1, b = 2;\n", "taken apart": "const { b } = c;\n", "taken apart, renamed": "const { d: b = 1, ...e } = c;\n",
    "a list": "const [d, [b]] = c;\n", "import": "import { b } from './c.js';\n", "import renamed": "import { d as b } from './c.js';\n",
    "default import": "import b from './c.js';\n", "all of a module": "import * as b from './c.js';\n",
}


@both_routes
@pytest.mark.parametrize("snippet", [NEW, "function b(x) {\n  fresh();\n}\n"], ids=["constant", "function"])
@pytest.mark.parametrize("other", TAKEN.values(), ids=TAKEN)
def test_a_name_that_anything_beside_it_has_is_refused(route, other, snippet):
    """A name declared twice parses, but no engine loads the file. The review of pull request 213 found it."""
    with pytest.raises(ValueError, match="'b', which the file has at line 8 already"):
        _replace(route, ARROW + "\n" + other, snippet)


@pytest.mark.parametrize("snippet", ["const b = (x) => x;\n", "const b = 5;\n", "// why\nexport const b = 5;\n"], ids=["one line", "a value", "a comment above"])
@pytest.mark.parametrize("other", [TAKEN["a value"], TAKEN["import"], NEW, "async function b() {\n  z();\n}\n", "export function* b() {\n  z();\n}\n"], ids=["a value", "import", "a function in a constant", "a function", "a generator"])
def test_a_short_constant_is_refused_too(other, snippet):
    with pytest.raises(ValueError, match="'b', which the file has at line 8 already"):
        _replace("edit", ARROW + "\n" + other, snippet)


def test_a_line_of_a_new_body_may_have_the_name():
    """Without its indentation the body looks like statements beside the function. The merge model places it."""
    with pytest.raises(AssertionError, match="the model must not be called"):
        _replace("library", ARROW, "const k = 2;\nfresh(k);\n")


@both_routes
@pytest.mark.parametrize("other", [
    "function z() {\n  const b = 1;\n  return b;\n}\n", "const o = {\n  b: 1,\n};\n", "const { b: d } = c;\n", "import { b as d } from './c.js';\n",
    "export { k as b };\n", "z(b);\n",
], ids=["inside a function", "a key", "taken apart under another name", "imported under another name", "exported under it", "used"])
def test_a_name_that_is_free_beside_it_is_written(route, other):
    assert _replace(route, ARROW + "\n" + other, NEW) == NEW + "\nconst k = 1;\n\n" + other


def test_var_may_stand_beside_a_function_but_not_beside_a_constant():
    """A script loads `function b() {}` and `var b`, so `edit` writes it as before."""
    source, function = ARROW + "\nvar b = 1;\n", "function b(x) {\n  fresh();\n}\n"
    assert _replace("edit", source, function) == function + "\nconst k = 1;\n\nvar b = 1;\n"
    with pytest.raises(ValueError, match="'b', which the file has at line 8 already"):
        _replace("edit", source, NEW)


@pytest.mark.parametrize(("other", "free"), [("interface b {}\n", True), ("type b = 1;\n", True), ("enum b {}\n", False), ("declare const b: number;\n", False), ("abstract class b {}\n", False)])
def test_a_type_may_have_the_name_of_a_value(other, free):
    source, snippet = "const a = (x: number) => {\n  old();\n};\n\n" + other, "const b = (x: number) => {\n  fresh();\n};\n"
    if free:
        assert _replace("library", source, snippet, "a.ts", "typescript") == snippet + "\n" + other
    else:
        with pytest.raises(ValueError, match="'b', which the file has at line 5 already"):
            _replace("library", source, snippet, "a.ts", "typescript")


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
