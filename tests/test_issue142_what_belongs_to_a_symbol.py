"""Issues 135, 142, 144 and 145: comments, attributes and blank lines around a symbol.

What stands right above a symbol goes with it in delete, move and move-to-file. It is not part of the symbol
above. The gap towards the end of a class or a file stays, and an insert below the last symbol uses the gap that
the file has between its symbols.
"""

from __future__ import annotations

import shutil
import subprocess
import sys

import pytest
from time_limit import ENOUGH_TIME

from fastedit.inference.ast_utils import get_ast_map_from_source
from fastedit.inference.chunked_merge import chunked_merge
from fastedit.inference.symbols import delete_symbol, move_symbol

LANGUAGES = {
    "py": "python", "rs": "rust", "ts": "typescript", "js": "javascript", "ex": "elixir", "java": "java", "cs": "c_sharp",
    "php": "php", "go": "go", "c": "c", "cpp": "cpp", "kt": "kotlin", "swift": "swift", "rb": "ruby", "sh": "bash", "css": "css",
    "html": "html", "yaml": "yaml", "toml": "toml", "md": "markdown", "sql": "sql",
}
# ending: the text before the symbol `b`, what stands above it, `b`, the text after it
ABOVE = {
    "py": ("def a():\n    pass\n\n\n", "# about b\n# more\n", "@dec\ndef b():\n    pass\n", "\n\n# about c\ndef c():\n    pass\n"),
    "rs": ("fn a() {}\n\n", "/// about b\n#[test]\n#[ignore]\n", "fn b() {}\n", "\nfn c() {}\n"),
    "ts": ("class K {\n  a() {}\n\n", "  /** about b */\n  @dec()\n", "  b() {}\n", "\n  c() {}\n}\n"),
    "js": ("function a() {}\n\n", "/**\n * about b\n */\n", "function b() {}\n", "\nfunction c() {}\n"),
    "ex": ("defmodule M do\n  def a, do: 1\n\n", '  # note\n  @doc "b"\n  @spec b() :: integer\n', "  def b, do: 2\n", "\n  def c, do: 3\nend\n"),
    "java": ("class K {\n  void a() {}\n\n", "  /** about b */\n", "  @Override\n  void b() {}\n", "\n  void c() {}\n}\n"),
    "cs": ("class K {\n  void a() {}\n\n", "  /// about b\n", "  [Test]\n  void b() {}\n", "\n  void c() {}\n}\n"),
    "php": ("<?php\nfunction a() {}\n\n", "/** about b */\n", "#[Pure]\nfunction b() {}\n", "\nfunction c() {}\n"),
    "go": ("package p\n\nfunc a() {}\n\n", "// b is\n//go:noinline\n", "func b() {}\n", "\nfunc c() {}\n"),
    "c": ("int a(void) { return 1; }\n\n", "/* about b */\n", "static int b(void) { return 2; }\n", "\nint c(void) { return 3; }\n"),
    "cpp": ("template <typename T>\nclass K {\n public:\n  void a() {}\n\n", "  // about b\n  template <typename U>\n", "  void b(U u) {}\n", "\n  void c() {}\n};\n"),
    "kt": ("fun a() {}\n\n", "/** about b */\n", "@Test\nfun b() {}\n", "\nfun c() {}\n"),
    "swift": ("func a() {}\n\n", "/// about b\n", "@inlinable\nfunc b() {}\n", "\nfunc c() {}\n"),
    "rb": ("def a\nend\n\n", "# about b\n", "def b\nend\n", "\ndef c\nend\n"),
    "sh": ("a() {\n  :\n}\n\n", "# about b\n", "b() {\n  :\n}\n", "\nc() {\n  :\n}\n"),
    "css": ("a {\n  x: 1;\n}\n\n", "/* about b */\n", "b {\n  y: 2;\n}\n", "\nc {\n  z: 3;\n}\n"),
    "html": ('<p id="a">\n</p>\n\n', "<!-- about b -->\n", '<p id="b">\n</p>\n', '\n<p id="c">\n</p>\n'),
    "yaml": ("a:\n  x: 1\n\n", "# about b\n", "b:\n  y: 2\n", "\n# about c\nc:\n  z: 3\n"),
    "toml": ("[a]\nx = 1\n\n", "# about b\n", "[b]\ny = 2\n", "\n# about c\n[c]\nz = 3\n"),
    "md": ("## a\n\nx\n\n", "<!-- about b -->\n", "## b\n\ny\n", "\n<!-- about c -->\n## c\n\nz\n"),
    "sql": ("CREATE TABLE a (x int);\n\n", "-- about b\n", "CREATE TABLE b (y int);\n", "\nCREATE TABLE c (z int);\n"),
}


def _file(tmp_path, ending, text):
    path = tmp_path / f"f.{ending}"
    path.write_bytes(text.encode())
    return str(path)


@pytest.mark.parametrize("ending", ABOVE)
@pytest.mark.parametrize("line_end", ["\n", "\r\n", "\r"])
def test_delete_takes_what_stands_right_above(tmp_path, ending, line_end):
    before, above, symbol, after = (part.replace("\n", line_end) for part in ABOVE[ending])
    result = delete_symbol(_file(tmp_path, ending, before + above + symbol + after), "b", LANGUAGES[ending])
    # The gap above stays and the one below goes, so the text after it loses its leading blank lines.
    assert result.merged_code == before + after.lstrip("\r\n")
    first = before.count(line_end) + 1
    assert result.deleted_lines[0] == first
    assert f"{first}" in result.note
    assert "right above it" in result.note


@pytest.mark.parametrize("ending", ABOVE)
def test_move_takes_it_along(tmp_path, ending):
    before, above, symbol, after = ABOVE[ending]
    result = move_symbol(_file(tmp_path, ending, before + above + symbol + after), "b", "c", LANGUAGES[ending])
    assert above + symbol in result.merged_code
    assert result.merged_code.index("c", result.merged_code.index(after.strip("\n").splitlines()[0])) < result.merged_code.index(above)
    assert sorted(result.merged_code.split("\n")) == sorted((before + above + symbol + after).split("\n"))
    assert "right above it" in result.note


@pytest.mark.parametrize(("ending", "text", "symbol", "expected"), [
    ("py", "def a():\n    pass\n\n\n# loose\n\ndef b():\n    pass\n", "b", "def a():\n    pass\n\n\n# loose\n"),
    ("py", "#!/usr/bin/env python\n# -*- coding: utf-8 -*-\ndef b():\n    pass\n", "b", "#!/usr/bin/env python\n# -*- coding: utf-8 -*-\n"),
    ("py", "x = 1  # about x\ndef b():\n    pass\n", "b", "x = 1  # about x\n"),
    ("py", "class K:\n    pass\n# left edge\n    def b(self):\n        pass\n", "K.b", "class K:\n    pass\n# left edge\n"),
    ("js", "x(); /* tail\n of x */\nfunction b() {}\n", "b", "x(); /* tail\n of x */\n"),
    ("ts", "// @ts-check\nfunction b() {}\n", "b", "// @ts-check\n"),
], ids=["a blank line between", "coding line", "a comment behind code", "another indentation", "a comment that starts behind code", "file comment"])
def test_what_does_not_belong_to_it_stays(tmp_path, ending, text, symbol, expected):
    result = delete_symbol(_file(tmp_path, ending, text), symbol, LANGUAGES[ending])
    assert result.merged_code == expected
    assert result.note == ""


@pytest.mark.parametrize(("text", "symbol", "expected"), [
    ("//! crate\n//! more\nfn b() {}\n\nfn c() {}\n", "b", "//! crate\n//! more\nfn c() {}\n"),
    ("/*! crate */\nfn b() {}\n\nfn c() {}\n", "b", "/*! crate */\nfn c() {}\n"),
    ("//! crate\n/// about b\nfn b() {}\n\nfn c() {}\n", "b", "//! crate\nfn c() {}\n"),
    ("mod m {\n    //! about m\n    fn b() {}\n\n    fn c() {}\n}\n", "b", "mod m {\n    //! about m\n    fn c() {}\n}\n"),
], ids=["lines", "block", "above the comment of b", "module"])
def test_a_rust_comment_about_the_whole_module_stays(tmp_path, text, symbol, expected):
    path = _file(tmp_path, "rs", text)
    assert delete_symbol(path, symbol, "rust").merged_code == expected
    moved = move_symbol(path, symbol, "c", "rust").merged_code
    assert moved.index("rate" if "crate" in text else "about m") < moved.index("fn c") < moved.index("fn b")


def test_without_a_language_the_file_name_gives_it(tmp_path):
    path = _file(tmp_path, "rs", "fn a() {}\n\n#[test]\nfn b() {}\n\nfn c() {}\n")
    assert delete_symbol(path, "b").merged_code == "fn a() {}\n\nfn c() {}\n"
    assert move_symbol(path, "b", "c").merged_code == "fn a() {}\n\nfn c() {}\n\n#[test]\nfn b() {}\n"


TEMPLATE_CLASS = "template <typename T>\nclass K {\n public:\n  void a() {}\n\n  void b() {}\n\n  void c() {}\n};\n"


def test_a_method_does_not_take_the_template_line_of_its_class(tmp_path):
    path = _file(tmp_path, "cpp", TEMPLATE_CLASS)
    result = delete_symbol(path, "K.b", "cpp")
    assert (result.merged_code, result.note) == (TEMPLATE_CLASS.replace("  void b() {}\n\n", ""), "")
    moved = move_symbol(path, "K.a", "K.b", "cpp").merged_code
    assert moved == TEMPLATE_CLASS.replace("  void a() {}\n\n  void b() {}", "  void b() {}\n\n  void a() {}")
    # The class and a function take theirs.
    text = "int x() { return 1; }\n\n" + TEMPLATE_CLASS + "\ntemplate <typename T>\nT f(T t) { return t; }\n"
    path = _file(tmp_path, "cpp", text)
    assert delete_symbol(path, "K", "cpp").merged_code == text.replace(TEMPLATE_CLASS + "\n", "")
    assert delete_symbol(path, "f", "cpp").merged_code == "int x() { return 1; }\n\n" + TEMPLATE_CLASS


@pytest.mark.skipif(shutil.which("tldr") is None, reason="needs tldr")
def test_move_to_file_takes_it_along(tmp_path):
    from fastedit.inference.move_to_file import move_to_file

    subprocess.run(["git", "init", "-q", str(tmp_path)], check=True, timeout=ENOUGH_TIME)
    source, target = tmp_path / "s.rs", tmp_path / "t.rs"
    source.write_text("//! crate\n\nfn a() {}\n\n/// about b\n#[inline]\nfn b() {}\n\nfn c() {}\n")
    target.write_text("fn x() {}\n")
    move_to_file("b", str(source), str(target), None, tmp_path)
    assert source.read_text() == "//! crate\n\nfn a() {}\n\nfn c() {}\n"
    assert target.read_text().rstrip("\n") == "fn x() {}\n\n/// about b\n#[inline]\nfn b() {}"


# --- 135: the comment above the next table, key or section ---

DATA = {
    "toml": ("[a]\nx = 1\n", "\n# about b\n", "[b]\ny = 2\n", "[n]\nq = 5\n"),
    "yaml": ("a:\n  x: 1\n", "\n# about b\n", "b:\n  y: 2\n", "n:\n  q: 5\n"),
    "md": ("# a\n\nx\n", "\n<!-- about b -->\n", "# b\n\ny\n", "# n\n\nz\n"),
}


def _no_model(*_args, **_kwargs):
    raise AssertionError("the model must not be called")


@pytest.mark.parametrize("ending", DATA)
def test_the_comment_above_the_next_symbol_is_not_part_of_the_one_above(tmp_path, ending):
    first, comment, second, new = DATA[ending]
    text, language = first + comment + second, LANGUAGES[ending]
    assert delete_symbol(_file(tmp_path, ending, text), "a", language).merged_code == comment.lstrip("\n") + second
    inserted = chunked_merge(text, new, f"f.{ending}", _no_model, language=language, after="a").merged_code
    assert inserted == first + "\n" + new + comment + second
    changed = first.replace("x", "w")
    for snippet in (changed, changed + comment):  # with the comment repeated, it stands there once
        assert chunked_merge(text, snippet, f"f.{ending}", _no_model, language=language, replace="a").merged_code == changed + comment + second


@pytest.mark.parametrize(("ending", "source", "snippet", "target", "expected"), [
    ("java", "class K {\n  int go() {\n    return 1;\n  }\n}\nclass J {\n}\n", "int go() {\n  return 9;\n}\n", "K.go", "class K {\n  int go() {\n    return 9;\n  }\n}\nclass J {\n}\n"),
    ("py", "def a():\n    return 1\n\n\nx = 1\ndef b():\n    pass\n", "def a():\n    x = 1\n", "a", "def a():\n    x = 1\n\n\nx = 1\ndef b():\n    pass\n"),
    ("py", "def a():\n    return 1\n\n\n# loose\n\n# about b\ndef b():\n    pass\n", "def a():\n    return 9\n\n\n# loose\n\n# about b\n", "a", "def a():\n    return 9\n\n\n# loose\n\n# about b\ndef b():\n    pass\n"),
    ("toml", "[a]\nx = 1\ny = 2\n\n# loose\n\n# about b\n[b]\nz = 3\n", "[a]\nx = 9\ny = 2\n\n# about b\n", "a", "[a]\nx = 9\ny = 2\n\n# loose\n\n# about b\n[b]\nz = 3\n"),
], ids=["a closing brace", "a statement", "two comments", "the last of two comments"])
def test_only_a_repeated_comment_is_left_out_of_the_snippet(ending, source, snippet, target, expected):
    assert chunked_merge(source, snippet, f"f.{ending}", _no_model, language=LANGUAGES[ending], replace=target).merged_code == expected


@pytest.mark.parametrize(("text", "spans"), [
    ("[a]\nx = 1\n# y = 2\n[b]\nz = 3\n", [("a", 1, 3), ("b", 4, 5)]),
    ("[a]\nx = 1\n\n# old\n\n# about b\n[b]\nz = 3\n", [("a", 1, 2), ("b", 7, 8)]),
    ("[a]\nx = 1\n# y = 2\n\n# section\n\n[b]\nz = 3\n", [("a", 1, 3), ("b", 7, 8)]),
    ("[a]\nx = 1\n\n# the end\n", [("a", 1, 2)]), ("[a]\n\n# only a comment\n[b]\nz = 3\n", [("a", 1, 1), ("b", 4, 5)]),
], ids=["right below a value", "two comments", "both", "end of the file", "an empty table"])
def test_a_comment_below_a_blank_line_is_not_part_of_the_table_above(text, spans):
    assert [(n.name, n.line_start, n.line_end) for n in get_ast_map_from_source(text, "f.toml", "toml")] == spans


def test_a_deeper_yaml_comment_belongs_to_the_key():
    text = "a:\n  x: 1\n\n  # more of a\n\n# loose\n\nb: 2\n"
    assert [(n.name, n.line_start, n.line_end) for n in get_ast_map_from_source(text, "f.yaml", "yaml")] == [("a", 1, 4), ("x", 2, 2), ("b", 8, 8)]


# --- 144: the gap towards the end of a block and of the file ---

GO, ON = "    def go(self):\n        return 1\n", "    def on(self):\n        return 2\n"
LAST = "def last():\n    return 3\n"
CODE = f"class K:\n{GO}\n{ON}\n\n{LAST}"


@pytest.mark.parametrize(("ending", "text", "symbol", "expected"), [
    ("py", CODE, "K.on", f"class K:\n{GO}\n\n{LAST}"), ("py", CODE, "last", f"class K:\n{GO}\n{ON}"), ("py", CODE, "K.go", f"class K:\n{ON}\n\n{LAST}"),
    ("py", CODE[:-1], "last", f"class K:\n{GO}\n{ON}"[:-1]), ("py", CODE + "\n\n", "last", f"class K:\n{GO}\n{ON}\n\n"),
    ("toml", "[a]\nx = 1\n\n[b]\ny = 2\n", "b", "[a]\nx = 1\n"), ("yaml", "aa:\n  x: 1\n\nbb:\n  x: 1\n\n\n", "bb", "aa:\n  x: 1\n\n\n"),
    ("py", f"class K:\n{GO}\n{ON}# TODO\n    def off(self):\n        return 3\n", "K.on", f"class K:\n{GO}\n# TODO\n    def off(self):\n        return 3\n"),
    ("yaml", "a: |+\n  text\n\n\nb: 1\n", "b", "a: |+\n  text\n\n\n"), ("yaml", "top:\n  a: |+\n    text\n\n  b: 1\nz: 2\n", "top.b", "top:\n  a: |+\n    text\n\nz: 2\n"),
], ids=["last method", "last function", "first method", "no final line end", "blank lines at the end", "toml", "yaml", "a comment at the left edge", "a yaml text", "a nested yaml text"])
def test_delete_keeps_the_gap_towards_the_end(tmp_path, ending, text, symbol, expected):
    assert delete_symbol(_file(tmp_path, ending, text), symbol, LANGUAGES[ending]).merged_code == expected


# --- 145: insert below the last symbol ---

@pytest.mark.parametrize(("after", "expected"), [
    ("last", f"{CODE}\n\ndef new():\n    pass\n"),
    ("K.on", f"class K:\n{GO}\n{ON}\n    def new():\n        pass\n\n\n{LAST}"),
    ("K.go", f"class K:\n{GO}\n    def new():\n        pass\n\n{ON}\n\n{LAST}"),
    ("K", f"class K:\n{GO}\n{ON}\n\ndef new():\n    pass\n\n\n{LAST}"),
])
def test_insert_uses_the_gap_of_the_level(after, expected):
    assert chunked_merge(CODE, "def new():\n    pass\n", "f.py", _no_model, language="python", after=after).merged_code == expected


@pytest.mark.parametrize("source", ["def a():\n    pass\n", "x = 1\ndef a():\n    pass\n"])
def test_insert_below_the_only_symbol_leaves_one_blank_line(source):
    assert chunked_merge(source, "def new():\n    pass\n", "f.py", _no_model, language="python", after="a").merged_code == source + "\ndef new():\n    pass\n"


def test_the_command_line_names_the_lines(tmp_path, monkeypatch):
    monkeypatch.setenv("FASTEDIT_BACKUP_DIR", str(tmp_path / "backups"))
    before, above, symbol, after = ABOVE["rs"]
    path = _file(tmp_path, "rs", before + above + symbol + after)

    def fastedit(*arguments):
        return subprocess.run([sys.executable, "-m", "fastedit", *arguments], capture_output=True, text=True, timeout=ENOUGH_TIME, check=True).stdout

    assert "The comment or attribute right above it (lines 3-5) went with it." in fastedit("move", path, "b", "--after", "c")
    assert "right above it (lines 5-7) went with it." in fastedit("delete", path, "b", "--force")
