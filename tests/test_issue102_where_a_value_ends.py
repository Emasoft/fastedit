"""Issue 102: where the value of an assignment ends decides whether it reads the variable it sets.

A line that reads its own variable depends on the old one, so it must not replace that (issue 101).
"""

from __future__ import annotations

import pytest

from fastedit.inference.chunked_merge import _check_hallucinations, chunked_merge
from fastedit.inference.text_match import _reads_own_target

MARKER = "// ... existing code ..."


@pytest.mark.parametrize("lines", [
    ["if let x =", "    clean(x) {"], ["let x =", "clean(x);"], ["let x =", "", "    clean(x);"], ["if let x = f(x) && b {"],
    ["if let x = x && b {"], ["if x := a && x {"], ["y = it's(y)"], ["let y = 'a", "b y'"], ["y = r'a", "y'"],
    ["if let x = c ? x : 1 {"], ["if x := !x {"], ["if let x = f(a && x) {"], ["x = y' + x"],
], ids=str)
def test_it_reads_its_variable(lines):
    assert _reads_own_target(lines, 0)


@pytest.mark.parametrize("lines", [
    ["if let x = read(a)? {", "    x.go();"], ["if let x = a.b! {", "    x.go()"], ["if let x = a[0]? {", "    x.go()"], ["y = it's(x)", "return y"],
    ["if let x = read(a) && x.ok {"], ["while let Some(x) = it.next() && x > 1 {"], ["if let x = read(a)", "    && x.ok {"],
    ["let x =", "    clean(a);", "go(x);"], ["if let x =", "    clean(a) {", "    x.go();"],
], ids=str)
def test_it_does_not(lines):
    assert not _reads_own_target(lines, 0)


def _no_model(*_args, **_kwargs):
    raise AssertionError("the model must not be called")


def _function(*lines):
    return "fn f(a: u8) {\n    let q = 1;\n    " + "\n    ".join(lines) + "\n    done();\n}\n"


OLD = _function("if let x = load(a) {", "    use_it();", "}")


@pytest.mark.parametrize(("header", "name", "language", "word"), [
    ("if let x = read(a)? {", "a.rs", "rust", "fn"), ("if let x = read(a) && x.ok {", "a.rs", "rust", "fn"), ("if let x = a.b! {", "a.swift", "swift", "func"),
])
def test_a_header_that_does_not_read_it_replaces_the_old_one(header, name, language, word):
    old = OLD.replace("fn f", f"{word} f")
    snippet = f"{word} f(a: u8) {{\n    let q = 1;\n    {header}\n    {MARKER}\n    done();\n}}\n"
    merged = chunked_merge(old, snippet, name, _no_model, language=language, replace="f").merged_code
    assert merged == old.replace("if let x = load(a) {", header)


def test_a_header_that_breaks_after_the_equals_sign_is_refused():
    snippet = f"fn f(a: u8) {{\n    let q = 1;\n    if let x =\n        clean(x) {{\n    {MARKER}\n    done();\n}}\n"
    with pytest.raises(ValueError, match="names the variable that 'if let x = load"):
        chunked_merge(OLD, snippet, "a.rs", _no_model, language="rust", replace="f")


def test_a_merge_of_the_model_that_drops_the_old_line_is_rejected():
    old = "fn f() {\n    let x = load(a);\n    go(x);\n}\n"
    snippet = f"fn f() {{\n    let x =\n        VALUE;\n    {MARKER}\n}}\n"
    for value, score in (("clean(x)", 0.0), ("clean(a)", 1.0)):
        merged = old.replace("let x = load(a);", f"let x =\n        {value};")
        assert _check_hallucinations(old, merged, snippet.replace("VALUE", value)) == score
