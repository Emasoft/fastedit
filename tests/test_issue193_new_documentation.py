"""Issue 193: a new doc comment takes the place of the old one, and everything else above the function stays."""

from __future__ import annotations

from pathlib import Path

import pytest
from test_issue193_comment_above_a_function import (
    FORMS,
    NEW,
    OLD,
    _indented,
    _no_model,
    _replace,
)

from fastedit.cli import _try_deterministic_replace
from fastedit.inference.chunked_merge import chunked_merge
from fastedit.split_join import split_lines_keepends


@pytest.mark.parametrize("form", FORMS)
@pytest.mark.parametrize("body", [NEW, OLD, "    fresh();\n    // ... existing code ...\n"], ids=["new", "same", "marker"])
def test_a_doc_comment_takes_the_place_of_the_old_one(form, body):
    name, language, around, doc, head, width = FORMS[form]
    source = around.format(_indented(doc.format("Old.") + head.format(OLD), width))
    merged = _replace(source, doc.format("New.") + head.format(body), name, language)
    body = "    fresh();\n" + OLD if "existing" in body else body
    assert merged == around.format(_indented(doc.format("New.") + head.format(body), width))


@pytest.mark.parametrize(("source", "snippet", "expected"), [
    # An attribute between the documentation and the function stays.
    ("/// Old.\n#[inline]\nfn a() {\n    old();\n}\n", "/// New.\nfn a() {\n    fresh();\n}\n", "/// New.\n#[inline]\nfn a() {\n    fresh();\n}\n"),
    # An ordinary comment can be the heading of a group of functions.
    ("// Helpers\nfn a() {\n    old();\n}\n", "/// New.\nfn a() {\n    fresh();\n}\n", "// Helpers\n/// New.\nfn a() {\n    fresh();\n}\n"),
    # A blank line parts it from the function, so it belongs to something else.
    ("/// Old.\n\nfn a() {\n    old();\n}\n", "/// New.\nfn a() {\n    fresh();\n}\n", "/// Old.\n\n/// New.\nfn a() {\n    fresh();\n}\n"),
    # Text that only looks like one.
    (
        'const S: &str = "\n/// Old.\n// x";\nfn a() {\n    old();\n}\n', "/// New.\nfn a() {\n    fresh();\n}\n",
        'const S: &str = "\n/// Old.\n// x";\n/// New.\nfn a() {\n    fresh();\n}\n',
    ),
], ids=["attribute", "ordinary comment", "blank line", "text"])
def test_what_is_no_documentation_of_it_stays(source, snippet, expected):
    assert _replace(source, snippet, "a.rs", "rust") == expected


def test_a_go_heading_stays_and_a_replaced_comment_is_named():
    """Go has one form for all comments. One that documents a function starts with its name."""
    snippet = "// a is new.\nfunc a() {\n\tfresh()\n}\n"
    for above, stays in (("// Helpers\n", True), ("// a is old.\n", False)):
        result = chunked_merge(f"package p\n\n{above}func a() {{\n\told()\n}}\n", snippet, "a.go", _no_model, language="go", replace="a")
        assert result.merged_code == "package p\n\n" + above * stays + snippet
        assert ("'// a is old.'" in result.note) is not stays


def test_a_go_comment_that_is_no_documentation_replaces_none():
    source = "package p\n\n// a is old.\nfunc a() {\n\told()\n}\n"
    merged = _replace(source, "// Faster now.\nfunc a() {\n\tfresh()\n}\n", "a.go", "go")
    assert merged == "package p\n\n// a is old.\n// Faster now.\nfunc a() {\n\tfresh()\n}\n"


def test_a_go_comment_that_starts_with_a_parameter_is_no_documentation():
    source = "package p\n\n// x is checked elsewhere.\nfunc (r R) a(x int) {\n\told()\n}\n"
    merged = _replace(source, "// a is new.\nfunc (r R) a(x int) {\n\tfresh()\n}\n", "a.go", "go")
    assert "// x is checked elsewhere.\n// a is new.\n" in merged


@pytest.mark.parametrize(("old", "new", "name"), [
    ("// a is old.\n", "// b is new.\n", "b"), ("// The a is old.\n", "// A b is new.\n", "b"), ("// a is old.\n", "// The a is new.\n", "a"),
])
def test_go_documentation_goes_with_a_new_name(old, new, name):
    source = f"package p\n\n{old}func a() {{\n\told()\n}}\n"
    snippet = f"{new}func {name}() {{\n\tfresh()\n}}\n"
    # The library asks the model for a function under a new name, so this takes the route of `edit`.
    done = _try_deterministic_replace(Path("a.go"), source, split_lines_keepends(source), snippet, "a", "go", None)
    merged = done.merged_code if done is not None else _replace(source, snippet, "a.go", "go")
    assert merged == "package p\n\n" + snippet


@pytest.mark.parametrize("name", ["A", "An", "The"])
def test_go_documentation_of_a_name_that_is_an_article(name):
    source = f"package p\n\n// {name} is old.\nfunc {name}() {{\n\told()\n}}\n"
    snippet = f"// {name} is new.\nfunc {name}() {{\n\tfresh()\n}}\n"
    merged = chunked_merge(source, snippet, "a.go", _no_model, language="go", replace=name).merged_code
    assert merged == "package p\n\n" + snippet


def test_a_go_directive_is_no_documentation():
    source = "package p\n\n//go:noinline\nfunc a() {\n\told()\n}\n"
    merged = _replace(source, "// a is new.\nfunc a() {\n\tfresh()\n}\n", "a.go", "go")
    assert "//go:noinline\n" in merged
    assert "old()" not in merged


@pytest.mark.parametrize("directive", ["//nolint:errcheck\n", "//nolint\n", "//go:noinline\n", "//export a\n"])
@pytest.mark.parametrize("gap", ["", "//\n"])
@pytest.mark.parametrize("again", [False, True])
@pytest.mark.parametrize("route", ["edit", "library"])
def test_a_go_directive_below_the_documentation_stays(directive, gap, again, route):
    source = f"package p\n\n// a is old.\n{gap}{directive}func a() {{\n\told()\n}}\n"
    snippet = f"// a is new.\n{gap}{directive if again else ''}func a() {{\n\tfresh()\n}}\n"
    expected = f"package p\n\n// a is new.\n{gap}{directive}func a() {{\n\tfresh()\n}}\n"
    done = None
    if route == "edit":
        done = _try_deterministic_replace(Path("a.go"), source, split_lines_keepends(source), snippet, "a", "go", None)
    assert (done.merged_code if done is not None else _replace(source, snippet, "a.go", "go")) == expected


def test_another_go_directive_is_added():
    source = "package p\n\n// a is old.\n//go:noinline\nfunc a() {\n\told()\n}\n"
    merged = _replace(source, "// a is new.\n//nolint:errcheck\nfunc a() {\n\tfresh()\n}\n", "a.go", "go")
    assert merged == "package p\n\n// a is new.\n//go:noinline\n//nolint:errcheck\nfunc a() {\n\tfresh()\n}\n"


def test_go_documentation_without_a_space():
    source = "package p\n\n//a is old.\nfunc a() {\n\told()\n}\n"
    snippet = "//a is new.\nfunc a() {\n\tfresh()\n}\n"
    assert _replace(source, snippet, "a.go", "go") == "package p\n\n" + snippet
