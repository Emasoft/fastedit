"""Issue 194: with a return type behind the parameters a complete new method went to the merge model."""

from __future__ import annotations

import pytest

from fastedit.inference.chunked_merge import chunked_merge
from fastedit.inference.symbols import BatchEdit, batch_chunked_merge

HEADS = {
    "typescript": ("a.ts", "typescript", "a(x: number): number"),
    "typescript, words before it": ("a.ts", "typescript", "public static async a(x: number): Promise<number>"),
    "java": ("a.java", "java", "public int a(int x) throws Exception"),
    "kotlin": ("a.kt", "kotlin", "override fun a(x: Int): Int"),
    "swift": ("a.swift", "swift", "public func a(x: Int) -> Int"),
    "c#": ("a.cs", "c_sharp", "public T a<T>(T x) where T : new()"),
    "c++": ("a.cpp", "cpp", "int a(int x) const"),
    "scala": ("a.scala", "scala", "override def a(x: Int): Int ="),
}


def _no_model(*_args, **_kwargs):
    raise AssertionError("the model must not be called")


def _class(language: str, head: str, body: str) -> str:
    return f"class C {{\n    {head} {{\n{body}    }}\n}}{';' if language == 'cpp' else ''}\n"


@pytest.mark.parametrize("form", HEADS)
@pytest.mark.parametrize("indented", [True, False])
def test_the_method_is_replaced_without_the_model(form, indented):
    name, language, head = HEADS[form]
    source = _class(language, head, "        old();\n        return 1;\n")
    expected = _class(language, head, "        fresh();\n        other();\n")
    snippet = f"    {head} {{\n        fresh();\n        other();\n    }}\n"
    snippet = snippet if indented else snippet.replace("\n    ", "\n")[4:]
    assert chunked_merge(source, snippet, name, _no_model, language=language, replace="a").merged_code == expected
    batch = batch_chunked_merge(source, [BatchEdit(snippet=snippet, replace="C.a")], name, _no_model, language=language)
    assert batch.merged_code == expected


def test_a_body_still_gets_the_old_signature():
    source = _class("typescript", "a(x: number): number", "        old();\n        return 1;\n")
    merged = chunked_merge(source, "        fresh();\n        return 1;\n", "a.ts", _no_model, language="typescript", replace="a").merged_code
    assert merged.count("a(x: number): number {") == 1
    assert "fresh();" in merged

@pytest.mark.parametrize(("name", "language", "source"), [
    ("a.js", "javascript", "function a(x) {\n    old();\n    return 1;\n}\n"),
    ("a.ts", "typescript", _class("typescript", "a(x: number): number", "        old();\n        return 1;\n")),
], ids=["function", "method"])
def test_a_variable_with_the_name_of_the_function_is_no_definition_of_it(name, language, source):
    """Taken for the definition, `const a = ...` replaced the whole function. As a line of the body it goes to the model."""
    with pytest.raises(AssertionError, match="the model must not be called"):
        chunked_merge(source, "    const a = compute();\n", name, _no_model, language=language, replace="a")


def test_a_variable_that_holds_a_function_is_one():
    source = "function a(x) {\n  old();\n  return 1;\n}\n"
    snippet = "const a = (x) => {\n  fresh();\n  other();\n};\n"
    assert chunked_merge(source, snippet, "a.js", _no_model, language="javascript", replace="a").merged_code == snippet
