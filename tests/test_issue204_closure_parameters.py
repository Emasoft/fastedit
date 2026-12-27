"""Issue 204: the type of a closure parameter in Swift is no second function."""
import pytest

from fastedit.inference.chunked_merge import chunked_merge

SOURCE = "func a(_ f: Int) {\n    old()\n}\n\nfunc k() {\n    keep()\n}\n"
PARAMETERS = ["_ f: () -> Void", "_ f: @escaping (Int) -> Int", "f: ((Int) -> Void)?, x: Int", "\n    _ f: () -> Void,\n    x: Int\n"]


def _no_model(*_args, **_kwargs):
    raise AssertionError("the model must not be called")


def _replace(source, snippet, name="a.swift", language="swift"):
    return chunked_merge(source, snippet, name, _no_model, language=language, replace="a").merged_code


@pytest.mark.parametrize("name", ["a", "c"])
@pytest.mark.parametrize("parameters", PARAMETERS)
def test_a_function_with_a_closure_is_replaced(name, parameters):
    snippet = f"func {name}({parameters}) -> Bool {{\n    fresh()\n}}\n"
    assert _replace(SOURCE, snippet) == snippet + "\nfunc k() {\n    keep()\n}\n"


def test_a_second_function_is_still_refused():
    with pytest.raises(ValueError, match="'k'"):
        _replace(SOURCE, "func a(_ f: () -> Void) {\n    fresh()\n}\n\nfunc k() {\n    other()\n}\n")


def test_an_arrow_function_with_a_function_type_is_still_seen():
    """Its signature begins with a bracket too, and it is a definition."""
    source = "const a = (f: () => void) => {\n  old();\n};\n"
    with pytest.raises(ValueError, match="additional symbol"):
        _replace(source, "const a = (f: () => void) => {\n  fresh();\n};\nconst b = (x: number) => {\n  other();\n};\n", "a.ts", "typescript")
