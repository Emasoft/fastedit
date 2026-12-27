"""Issue 196: a complete function under a new name went to the merge model in the MCP and batch tools."""

from __future__ import annotations

from pathlib import Path

import pytest

from fastedit.cli import _try_deterministic_replace
from fastedit.inference.chunked_merge import chunked_merge
from fastedit.split_join import split_lines_keepends


def _no_model(*_args, **_kwargs):
    raise AssertionError("the model must not be called")


def _replace(route: str, source: str, snippet: str, name: str, language: str, target: str = "a") -> str:
    if route == "edit":
        done = _try_deterministic_replace(Path(name), source, split_lines_keepends(source), snippet, target, language, None)
        if done is not None:
            return done.merged_code
    return chunked_merge(source, snippet, name, _no_model, language=language, replace=target).merged_code


both_routes = pytest.mark.parametrize("route", ["edit", "library"])

# file name, language, what is around the function, the function
FORMS = {
    "go": ("a.go", "go", "package p\n\n{}", "func {}(x int) int {{\n{}}}\n"),
    "javascript": ("a.js", "javascript", "{}", "function {}(x) {{\n{}}}\n"),
    "python": ("a.py", "python", "{}", "def {}(x):\n{}"),
    "rust": ("a.rs", "rust", "{}", "fn {}(x: i32) -> i32 {{\n{}}}\n"),
    "java": ("a.java", "java", "class C {{\n{}}}\n", "    int {}(int x) {{\n{}    }}\n"),
    "php": ("a.php", "php", "<?php\n{}", "function {}($x): int {{\n{}}}\n"),
    "typescript": ("a.ts", "typescript", "class C {{\n{}}}\n", "    {}(x: number): number {{\n{}    }}\n"),
}
OLD, NEW = "        old();\n        two();\n", "        fresh();\n        other();\n"


@both_routes
@pytest.mark.parametrize("form", FORMS)
def test_a_function_under_a_new_name_is_written_without_the_model(route, form):
    name, language, around, function = FORMS[form]
    snippet = function.format("b", NEW)
    merged = _replace(route, around.format(function.format("a", OLD)), snippet, name, language)
    assert merged == around.format(snippet)


@both_routes
@pytest.mark.parametrize(("name", "language", "method"), [
    ("a.php", "php", "    private function {}(): int {{\n        {}();\n    }}\n"),
    ("a.ts", "typescript", "    private async {}(): Promise<void> {{\n        {}();\n    }}\n"),
    ("a.java", "java", "    public static int {}() throws E {{\n        {}();\n    }}\n"),
], ids=["php", "typescript", "java"])
def test_a_method_with_words_before_its_name(route, name, language, method):
    around = ("<?php\n" if language == "php" else "") + "class C {{\n{}}}\n"
    merged = _replace(route, around.format(method.format("a", "old")), method.format("b", "fresh"), name, language)
    assert merged == around.format(method.format("b", "fresh"))


def test_a_class_or_a_second_function_is_no_new_name():
    """`edit` refuses a class for a Python function, and the library asked the model before. It still does."""
    source = "def a(x):\n    old()\n    two()\n"
    with pytest.raises(AssertionError, match="the model must not be called"):
        _replace("library", source, "class B:\n    x = 1\n", "a.py", "python")
    with pytest.raises(ValueError, match="additional symbol"):
        _replace("library", source, "def b(x):\n    fresh()\n\n\ndef c(x):\n    other()\n", "a.py", "python")
