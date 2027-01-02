"""Issue 247: a symbol that shares its first or last line with other code. Issue 248: nested imports."""

from __future__ import annotations

import json
import subprocess
import sys

import pytest


def _run(tmp_path, monkeypatch, name, source, *arguments, command="edit"):
    monkeypatch.setenv("FASTEDIT_BACKUP_DIR", str(tmp_path / "backups"))
    path = tmp_path / name
    path.write_text(source)
    done = subprocess.run(
        [sys.executable, "-m", "fastedit", command, name, *arguments], cwd=tmp_path, capture_output=True, text=True, check=False,
    )
    return done, path.read_text()


def _replace(tmp_path, monkeypatch, name, source, symbol, snippet, command="edit"):
    arguments = (
        ["--replace", symbol, "--snippet", snippet] if command == "edit"
        else ["--edits", json.dumps([{"replace": symbol, "snippet": snippet}])]
    )
    return _run(tmp_path, monkeypatch, name, source, *arguments, command=command)


SHARED = {
    "class head": ("a.java", "class A { void f() {} }\n", "A.f", "void f() { g(); }", "class A { void f() { g(); } }\n"),
    "two constants": (
        "a.ts", "export const a = () => 1, b = () => 2;\n", "a", "a = () => 3",
        "export const a = () => 3, b = () => 2;\n",
    ),
    "restated keyword": (
        "a.ts", "export const a = () => 1, b = () => 2;\n", "a", "const a = () => 3;",
        "export const a = () => 3, b = () => 2;\n",
    ),
    "rust impl": (
        "a.rs", "struct S; impl S { fn f(&self) {} }\n", "f", "fn f(&self) { g(); }",
        "struct S; impl S { fn f(&self) { g(); } }\n",
    ),
    "a field": (
        "a.java", "class A {\n    int x; void f() {\n    }\n}\n", "A.f", "void f() {\n    g();\n}",
        "class A {\n    int x; void f() {\n        g();\n    }\n}\n",
    ),
    "a sibling": ("a.go", "package p\nfunc f() {}; func g() {}\n", "f", "func f() { h() }", "package p\nfunc f() { h() }; func g() {}\n"),
    "css rule": ("a.css", "a { color: red; } b { color: blue; }\n", "a", "a { color: green; }", "a { color: green; } b { color: blue; }\n"),
    "a test block": ("a.js", "it('x', () => {}); f();\n", "it:x", "it('x', () => { g(); });", "it('x', () => { g(); }); f();\n"),
}


@pytest.mark.parametrize("command", ["edit", "batch-edit"])
@pytest.mark.parametrize(("name", "source", "symbol", "snippet", "expected"), SHARED.values(), ids=SHARED)
def test_only_the_symbol_is_replaced(tmp_path, monkeypatch, command, name, source, symbol, snippet, expected):
    done, written = _replace(tmp_path, monkeypatch, name, source, symbol, snippet, command)
    assert done.returncode == 0, done.stderr
    assert written == expected


def test_a_snippet_that_restates_the_whole_line_keeps_everything(tmp_path, monkeypatch):
    source = "class A { void f() {} }\n"
    done, written = _replace(tmp_path, monkeypatch, "a.java", source, "A.f", "class A { void f() { g(); } }")
    assert done.returncode == 0, done.stderr
    assert written == "class A { void f() { g(); } }\n"


@pytest.mark.parametrize("command", ["edit", "batch-edit"])
@pytest.mark.parametrize("snippet", [
    "g();",  # a body
    "void f() {",  # does not parse
    "void f() {\n    // ... existing code ...\n}",
    "void f() {} void h() {}",  # more than the symbol
    "void f() { g(); } // note",  # the comment would take the brace behind
])
def test_a_snippet_that_is_not_the_symbol_is_refused(tmp_path, monkeypatch, command, snippet):
    source = "class A { void f() {} }\n"
    done, written = _replace(tmp_path, monkeypatch, "a.java", source, "A.f", snippet, command)
    assert done.returncode == 1
    assert "line 1" in done.stderr
    assert written == source


@pytest.mark.parametrize(("name", "source", "symbol", "snippet", "expected"), [
    ("a.java", "class A {\n  void f() {} // c\n}\n", "A.f", "  void f() { g(); }", "class A {\n  void f() { g(); }\n}\n"),
    ("a.ts", "export const a = 1;\n", "a", "export const a = 2;", "export const a = 2;\n"),
    ("a.py", "def f(): return 1\n", "f", "def f(): return 2", "def f(): return 2\n"),
    ("a.rs", "#[inline] fn f() {}\n", "f", "#[inline] fn f() { g(); }", "#[inline] fn f() { g(); }\n"),
], ids=["comment behind", "export const", "python one line", "attribute"])
def test_a_symbol_alone_on_its_lines_is_replaced_as_before(tmp_path, monkeypatch, name, source, symbol, snippet, expected):
    done, written = _replace(tmp_path, monkeypatch, name, source, symbol, snippet)
    assert done.returncode == 0, done.stderr
    assert written == expected


@pytest.mark.parametrize("command", ["edit", "batch-edit"])
@pytest.mark.parametrize(("name", "source", "anchor"), [
    ("a.java", "class A { void f() {} }\n", "A.f"),
    ("a.rb", "class A; def f; end; end\n", "A.f"),
    ("a.js", "function f() {} if (x) {\n}\n", "f"),
    ("a.php", "<?php function f() {} ?>\n", "f"),
], ids=["closes a class", "closes a ruby class", "opens a block", "ends the php code"])
def test_after_is_refused_when_the_line_behind_leaves_the_place(tmp_path, monkeypatch, command, name, source, anchor):
    snippet = "def h; end" if name.endswith(".rb") else "function h() {}" if name.endswith((".js", ".php")) else "void h() {}"
    arguments = (
        ["--after", anchor, "--snippet", snippet] if command == "edit"
        else ["--edits", json.dumps([{"after": anchor, "snippet": snippet}])]
    )
    done, written = _run(tmp_path, monkeypatch, name, source, *arguments, command=command)
    assert done.returncode == 1
    assert "line 1" in done.stderr
    assert written == source


def test_after_goes_below_a_line_with_a_sibling(tmp_path, monkeypatch):
    source = "class A {\n  void f() {} void g() {}\n}\n"
    done, written = _run(tmp_path, monkeypatch, "a.java", source, "--after", "A.f", "--snippet", "void h() {}")
    assert done.returncode == 0, done.stderr
    assert written.startswith("class A {\n  void f() {} void g() {}\n\n  void h() {}\n")
    assert written.replace("\n", "") == "class A {  void f() {} void g() {}  void h() {}}"


@pytest.mark.parametrize(("name", "source", "symbol"), [
    ("a.java", "class A { void f() {} }\n", "A.f"),
    ("a.ts", "export const a = () => 1, b = () => 2;\n", "a"),
    ("a.go", "package p\nfunc f() {}; func g() {}\n", "f"),
], ids=["class head", "two constants", "a sibling"])
def test_delete_leaves_the_other_code(tmp_path, monkeypatch, name, source, symbol):
    done, written = _run(tmp_path, monkeypatch, name, source, symbol, command="delete")
    assert done.returncode == 1
    assert "shares line" in done.stderr
    assert written == source


@pytest.mark.parametrize(("source", "symbol", "after"), [
    ("package p\nfunc f() {}; func g() {}\n\nfunc h() {}\n", "f", "h"),
    ("package p\nfunc f() {}\n\nfunc h() {}; var x = func() {\n}\n", "f", "h"),
], ids=["the symbol shares", "the target shares"])
def test_move_leaves_the_other_code(tmp_path, monkeypatch, source, symbol, after):
    done, written = _run(tmp_path, monkeypatch, "a.go", source, symbol, "--after", after, command="move")
    assert done.returncode == 1
    assert "line" in done.stderr
    assert written == source


NESTED = {
    "if": 'import os\n\nif __name__ == "__main__":\n    import sys\n    sys.exit(0)\n',
    "try": "import os\n\ntry:\n    import sys\nexcept ImportError:\n    sys = None\n",
    "def": "import os\nif os:\n    def f():\n        pass\n    import sys\n",
}


@pytest.mark.parametrize("command", ["edit", "batch-edit"])
@pytest.mark.parametrize("source", NESTED.values(), ids=NESTED)
def test_after_imports_counts_only_the_top_level(tmp_path, monkeypatch, command, source):
    arguments = (
        ["--after-imports", "--snippet", "import b"] if command == "edit"
        else ["--edits", json.dumps([{"after": "imports", "snippet": "import b"}])]
    )
    done, written = _run(tmp_path, monkeypatch, "a.py", source, *arguments, command=command)
    assert done.returncode == 0, done.stderr
    assert written.startswith("import os\n\nimport b\n")
    assert written.replace("\nimport b\n", "", 1).replace("\n", "") == source.replace("\n", "")


@pytest.mark.parametrize(("name", "source"), [
    ("a.py", "if x:\n    import sys\n"),
    ("a.py", "try:\n    import sys\nexcept ImportError:\n    sys = None\n"),
    ("a.ts", 'declare module "m" {\n  import a from "a";\n}\n'),
], ids=["if", "try", "declare module"])
def test_a_file_with_nested_imports_only_has_no_imports(tmp_path, monkeypatch, name, source):
    done, written = _run(tmp_path, monkeypatch, name, source, "--after-imports", "--snippet", "import b")
    assert done.returncode == 1
    assert "Symbol 'imports' not found" in done.stderr
    assert written == source


@pytest.mark.parametrize(("name", "source", "symbol", "snippet"), [
    ("a.js", "const h = 1; h();\n", "h", "const h = 2; // two"),
    ("a.sh", "f() { echo 1; }; f\n", "f", "f() { echo 2; } # two"),
    ("a.rb", "class C\n  private def f\n    1\n  end\nend\n", "C.f", "# doc\ndef f\n  2\nend"),
    ("a.js", "const a = 1, b = 2; go();\n", "a", "const a = 3, b = 4;"),
    ("a.js", "let x = 1, y = 2;\n", "x", "let x = 5, z = 3;"),
], ids=["comment takes the code behind", "shell", "comment above splits private", "statement shares its line", "name lost"])
def test_a_replacement_that_would_change_the_other_code_is_refused(tmp_path, monkeypatch, name, source, symbol, snippet):
    done, written = _replace(tmp_path, monkeypatch, name, source, symbol, snippet)
    assert done.returncode == 1
    assert "shares line" in done.stderr
    assert written == source


@pytest.mark.parametrize(("name", "source", "symbol", "snippet", "expected"), [
    ("a.js", "let x = 1, y = 2;\n", "x", "let x = 5, y = 3;", "let x = 5, y = 3;\n"),
    ("a.ts", "export const a = 1,\n  b = 2;\n", "a", "export const a = 3,\n  b = 4;", "export const a = 3,\n  b = 4;\n"),
    ("a.c", "static int n = 0, m = 1;\n", "n", "static int n = 5, m = 2;", "static int n = 5, m = 2;\n"),
    (
        "a.rb", "class C\n  private def f\n    a = 1\n    b = 2\n  end\nend\n", "C.f", "    a = 1\n    puts a\n    b = 2",
        "class C\n  private def f\n    a = 1\n    puts a\n    b = 2\n  end\nend\n",
    ),
    (
        "a.cpp", "extern \"C\" void f() {\n  q = 1;\n}\n", "f", "void f() {\n  q = 2;\n}",
        "extern \"C\" void f() {\n  q = 2;\n}\n",
    ),
], ids=["every name", "every name over two lines", "c declarators", "part of a private def", "extern c stays"])
def test_a_statement_or_modifier_that_stays_is_no_reason_to_refuse(tmp_path, monkeypatch, name, source, symbol, snippet, expected):
    done, written = _replace(tmp_path, monkeypatch, name, source, symbol, snippet)
    assert done.returncode == 0, done.stderr
    assert written == expected


@pytest.mark.parametrize(("name", "source", "symbol", "expected"), [
    ("a.rb", "class C\n  private def f\n    1\n  end\nend\n", "C.f", "class C\nend\n"),
    ("a.rb", "class C\n  memoize def f = 1\n  def g; end\nend\n", "C.f", "class C\n  def g; end\nend\n"),
    ("a.cpp", "int q;\nextern \"C\" void f() {}\n", "f", "int q;\n"),
    ("a.cpp", "template <class T> requires C<T> void f(T t) {}\nint q;\n", "f", "int q;\n"),
    ("a.rb", "class C\n  private(def f\n    1\n  end)\nend\n", "C.f", "class C\nend\n"),
], ids=["ruby private", "ruby call", "extern c", "requires clause", "ruby call with parentheses"])
def test_delete_takes_what_modifies_the_definition(tmp_path, monkeypatch, name, source, symbol, expected):
    done, written = _run(tmp_path, monkeypatch, name, source, symbol, "--force", command="delete")
    assert done.returncode == 0, done.stderr
    assert written == expected


@pytest.mark.parametrize(("name", "source", "anchor", "snippet"), [
    ("a.html", "<div>\n  <p id=\"x\">a</p></div>\n", "x", "<p>b</p>"),
    ("a.css", ".a { } /* x\n y */\n.b { }\n", ".a", ".c { }"),
    ("a.lua", "x(function()\n  local function f()\n  end end)\n", "f", "local function g() end"),
], ids=["a tag closes around", "a comment goes on", "a symbol without a span"])
def test_after_is_refused_before_a_closing_tag_or_into_a_comment(tmp_path, monkeypatch, name, source, anchor, snippet):
    done, written = _run(tmp_path, monkeypatch, name, source, "--after", anchor, "--snippet", snippet)
    assert done.returncode == 1
    assert "line " in done.stderr
    assert written == source


@pytest.mark.parametrize(("name", "source", "symbol", "snippet"), [
    ("a.go", "package p\nvar a, b = 1, 2\n", "a", "var a = 9"),
    ("a.swift", "let q = 1, r = 2\n", "q", "let q = 9"),
], ids=["go", "swift"])
def test_one_of_two_names_without_declarators_does_not_take_the_other(tmp_path, monkeypatch, name, source, symbol, snippet):
    done, written = _replace(tmp_path, monkeypatch, name, source, symbol, snippet)
    assert done.returncode == 1
    assert written == source
    done, written = _run(tmp_path, monkeypatch, name, source, symbol, "--force", command="delete")
    assert done.returncode == 1
    assert written == source


@pytest.mark.parametrize(("name", "source", "symbol", "snippet", "expected"), [
    ("a.go", "package p\nvar a, b = 1, 2\n", "a", "var a, b = 3, 4", "package p\nvar a, b = 3, 4\n"),
    (
        "a.rb", "if x\nelse def f; 2; end\nend\n", "f", "def f; 3; end",
        "if x\nelse def f; 3; end\nend\n",
    ),
], ids=["both go names", "a word that leads into a body stays"])
def test_the_other_name_and_the_branch_word_are_kept_or_restated(tmp_path, monkeypatch, name, source, symbol, snippet, expected):
    done, written = _replace(tmp_path, monkeypatch, name, source, symbol, snippet)
    assert done.returncode == 0, done.stderr
    assert written == expected


def test_after_goes_below_a_word_behind_that_closes_nothing(tmp_path, monkeypatch):
    source = "def f\n  1\nend if X\n"
    done, written = _run(tmp_path, monkeypatch, "a.rb", source, "--after", "f", "--snippet", "def g\nend")
    assert done.returncode == 0, done.stderr
    assert written.startswith(source) and "def g" in written
