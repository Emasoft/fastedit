"""Issue 199: a repeated comment was doubled when an attribute stands between it and the function."""

from __future__ import annotations

from pathlib import Path

import pytest

from fastedit.cli import _try_deterministic_replace
from fastedit.inference.chunked_merge import chunked_merge
from fastedit.split_join import split_lines_keepends


def _no_model(*_args, **_kwargs):
    raise AssertionError("the model must not be called")


def _replace(route: str, source: str, snippet: str, name: str, language: str) -> str:
    if route == "edit":
        done = _try_deterministic_replace(Path(name), source, split_lines_keepends(source), snippet, "a", language, None)
        if done is not None:
            return done.merged_code
    return chunked_merge(source, snippet, name, _no_model, language=language, replace="a").merged_code


RUST = ("a.rs", "rust", "fn b() {{\n    keep();\n}}\n\n{}fn a() {{\n    {}();\n}}\n")
TS = ("a.ts", "typescript", "class C {{\n    b() {{\n        keep();\n    }}\n\n{}    a() {{\n        {}();\n    }}\n}}\n")
GO = ("a.go", "go", "package p\n\nfunc b() {{\n\tkeep()\n}}\n\n{}func a() {{\n\t{}()\n}}\n")


@pytest.mark.parametrize("route", ["edit", "library"])
@pytest.mark.parametrize(("form", "comment", "attribute"), [
    (RUST, "// Note.\n", "#[inline]\n"), (RUST, "// Note.\n// More.\n", "#[inline]\n#[must_use]\n"), (RUST, "/* Note. */\n", "#[inline]\n"),
    (GO, "// Note.\n", "//go:noinline\n"), (GO, "// Note.\n", "//nolint:errcheck\n"),
    (TS, "    // Note.\n", "    @Deco()\n"),
], ids=["rust", "two of each", "block comment", "go", "nolint", "typescript"])
def test_the_comment_is_there_once(route, form, comment, attribute):
    name, language, text = form
    snippet = comment + text.format("", "fresh").split("\n\n")[-1]
    if form is TS:  # without the end of the class
        snippet = snippet.removesuffix("}\n")
    merged = _replace(route, text.format(comment + attribute, "old"), snippet, name, language)
    assert merged == text.format(comment + attribute, "fresh")


@pytest.mark.parametrize("route", ["edit", "library"])
def test_another_comment_is_still_added(route):
    name, language, text = RUST
    snippet = "// Other.\n" + text.format("", "fresh").split("\n\n")[-1]
    merged = _replace(route, text.format("// Note.\n#[inline]\n", "old"), snippet, name, language)
    assert merged == text.format("// Note.\n#[inline]\n// Other.\n", "fresh")


@pytest.mark.parametrize("route", ["edit", "library"])
def test_a_new_attribute_is_kept(route):
    name, language, text = RUST
    snippet = "// Note.\n#[cold]\n" + text.format("", "fresh").split("\n\n")[-1]
    merged = _replace(route, text.format("// Note.\n#[inline]\n", "old"), snippet, name, language)
    assert merged == text.format("// Note.\n#[inline]\n#[cold]\n", "fresh")
