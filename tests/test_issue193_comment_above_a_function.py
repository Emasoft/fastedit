"""Issue 193: a comment or decorator above a complete new function kept old lines of the body."""

from __future__ import annotations

import subprocess
import sys

import pytest
from time_limit import ENOUGH_TIME

from fastedit.inference.chunked_merge import chunked_merge

BLOCK, SLASHES = "/**\n * {}\n */\n", "/// {}\n/// More.\n"
OLD, NEW = "    old();\n    return 1;\n", "    fresh();\n    other();\n"
# file name, language, what is around the function, its documentation, the function, its indentation
FORMS = {
    "java": ("a.java", "java", "class C {{\n{}}}\n", BLOCK, "@Override\npublic int a(int x) {{\n{}}}\n", 4),
    "kotlin": ("a.kt", "kotlin", "class C {{\n{}}}\n", BLOCK, "fun a(x: Int): Int {{\n{}}}\n", 4),
    "scala": ("a.scala", "scala", "class C {{\n{}}}\n", BLOCK, "def a(x: Int): Int = {{\n{}}}\n", 2),
    "c": ("a.c", "c", "{}", BLOCK, "int a(int x) {{\n{}}}\n", 0),
    "cpp": ("a.cpp", "cpp", "{}", SLASHES, "int a(int x) {{\n{}}}\n", 0),
    "swift": ("a.swift", "swift", "struct C {{\n{}}}\n", SLASHES, "func a(x: Int) -> Int {{\n{}}}\n", 4),
    "rust": ("a.rs", "rust", "impl C {{\n{}}}\n", SLASHES, "fn a(x: i32) -> i32 {{\n{}}}\n", 4),
    "c#": ("a.cs", "c_sharp", "class C {{\n{}}}\n", SLASHES, "[Attr]\npublic int a(int x) {{\n{}}}\n", 4),
    "go": ("a.go", "go", "package p\n\n{}", "// a {}\n// More.\n", "func a(x int) int {{\n{}}}\n", 0),
    "php": ("a.php", "php", "<?php\nclass C {{\n{}}}\n", BLOCK, "public function a(int $x): int {{\n{}}}\n", 4),
    "javascript": ("a.js", "javascript", "class C {{\n{}}}\n", BLOCK, "a(x) {{\n{}}}\n", 2),
}


def _indented(text: str, width: int) -> str:
    return "".join(" " * width + line for line in text.splitlines(True))


def _no_model(*_args, **_kwargs):
    raise AssertionError("the model must not be called")


def _replace(source: str, snippet: str, name: str, language: str) -> str:
    return chunked_merge(source, snippet, name, _no_model, language=language, replace="a").merged_code


@pytest.mark.parametrize("form", FORMS)
def test_a_new_doc_comment_does_not_keep_the_old_body(form):
    name, language, around, doc, head, width = FORMS[form]
    snippet = doc.format("New.") + head.format(NEW)
    merged = _replace(around.format(_indented(head.format(OLD), width)), snippet, name, language)
    assert merged == around.format(_indented(snippet, width))


@pytest.mark.parametrize("above", ["# note\n", "@deco\n", "@deco\n# note\n"])
@pytest.mark.parametrize("line", ["    fresh()\n", ""])
def test_with_a_marker_it_goes_above_the_signature(above, line):
    """In Python it went into the body. That result was discarded, and the model was asked."""
    source = "class C:\n    def a(self):\n        \"\"\"Doc.\"\"\"\n        old()\n"
    snippet = f"{above}def a(self):\n{line}    # ... existing code ...\n"
    expected = "class C:\n" + _indented(above, 4) + "    def a(self):\n        \"\"\"Doc.\"\"\"\n" + _indented(line, 4) + "        old()\n"
    assert _replace(source, snippet, "a.py", "python") == expected
    assert _replace(source, _indented(snippet, 4), "a.py", "python") == expected


def test_a_tab_stays_a_tab_above_the_signature():
    source = "class C:\n\tdef a(self):\n\t\told()\n"
    for snippet in ("@deco\ndef a(self):\n\tfresh()\n\t# ... existing code ...\n", "\t@deco\n\tdef a(self):\n\t\tfresh()\n\t\t# ... existing code ...\n"):
        assert _replace(source, snippet, "a.py", "python") == "class C:\n\t@deco\n\tdef a(self):\n\t\tfresh()\n\t\told()\n"


@pytest.mark.parametrize("width", [0, 4])
def test_the_text_in_a_decorator_keeps_its_spaces(width):
    """Each line above the signature was stripped and indented again, which changed the text of a long string."""
    around = "class C:\n{}" if width else "{}"
    above = '@deco("""\n    value   \n\n  two""")\n'
    source = around.format(_indented("def a(x):\n    old()\n", width))
    merged = _replace(source, above + "def a(x):\n    # ... existing code ...\n", "a.py", "python")
    assert merged == around.format(" " * width + above + _indented("def a(x):\n    old()\n", width))


@pytest.mark.parametrize(("name", "source", "above"), [
    ("a.py", "def a(x):\n    old()\n    return x\n", "# note\n"), ("a.py", "def a(x):\n    old()\n    return x\n", "@deco\n"),
    ("a.js", "function a(x) {\n  old();\n  return x;\n}\n", "/** New. */\n"),
], ids=["comment", "decorator", "doc comment"])
def test_the_command_line(tmp_path, monkeypatch, name, source, above):
    monkeypatch.setenv("FASTEDIT_BACKUP_DIR", str(tmp_path / "backups"))
    path = tmp_path / name
    path.write_text(source)
    snippet = above + source.replace("old", "fresh")
    done = subprocess.run(
        [sys.executable, "-m", "fastedit", "edit", str(path), "--replace", "a", "--snippet", snippet, "--snippet-is-literal"],
        capture_output=True, text=True, timeout=ENOUGH_TIME, check=False,
    )
    assert done.returncode == 0, done.stderr
    assert path.read_text() == snippet
