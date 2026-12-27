"""Issue 197: a replace under a name that the file already has, or by lines that only look like the function."""

from __future__ import annotations

import json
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
def test_a_name_that_the_file_has_is_refused(route, form):
    name, language, around, function = FORMS[form]
    source = around.format(function.format("a", OLD) + "\n" + function.format("b", "        keep();\n"))
    with pytest.raises(ValueError, match="'b', which the file has at line .* already"):
        _replace(route, source, function.format("b", NEW), name, language)


@both_routes
def test_a_comment_above_the_new_function_does_not_hide_the_name(route):
    source = "/** A. */\nfunction a() {\n  keep();\n}\n\n/** B. */\nfunction b() {\n  old();\n}\n"
    with pytest.raises(ValueError, match="'a', which the file has at line 2 already"):
        _replace(route, source, "/** New. */\nfunction a() {\n  fresh();\n}\n", "a.js", "javascript", "b")


# `b` or `f` is there already, and nothing lets a second one stand beside it.
TAKEN = {
    "rust pub": ("a.rs", "rust", "fn a() {\n    old();\n}\n\npub fn b() {\n    keep();\n}\n", "fn b() {\n    fresh();\n}\n"),
    "rust pub(crate) in the snippet": ("a.rs", "rust", "fn a() {\n    old();\n}\n\nfn b() {\n    keep();\n}\n", "pub(crate) fn b() {\n    fresh();\n}\n"),
    "rust inline": ("a.rs", "rust", "fn a() {\n    old();\n}\n\n#[inline]\nfn b() {\n    keep();\n}\n", "fn b() {\n    fresh();\n}\n"),
    "js export": ("a.js", "javascript", "function a() {\n  old();\n}\n\nexport function b() {\n  keep();\n}\n", "function b() {\n  fresh();\n}\n"),
    "js async": ("a.js", "javascript", "function a() {\n  old();\n}\n\nfunction b() {\n  keep();\n}\n", "async function b() {\n  fresh();\n}\n"),
    "python async": ("a.py", "python", "def a():\n    old()\n\n\nasync def b():\n    keep()\n", "def b():\n    fresh()\n"),
    "python decorated": ("a.py", "python", "def a():\n    old()\n\n\n@cache\ndef b():\n    keep()\n", "def b():\n    fresh()\n"),
    "java modifier": ("a.java", "java", "class C {\n    int a(int x) {\n        old();\n    }\n    public int b(int x) {\n        keep();\n    }\n}\n",
                      "    int b(int x) {\n        fresh();\n    }\n"),
    "ts method": ("a.ts", "typescript", "class C {\n  a(x: number) {\n    old();\n  }\n  b(y: string) {\n    keep();\n  }\n}\n", "  b(x: number) {\n    fresh();\n  }\n"),
    "go one letter": ("a.go", "go", "package p\n\nfunc a() {\n\told()\n}\n\nfunc f() {\n\tkeep()\n}\n", "func f() {\n\tfresh()\n}\n"),
    "go same receiver": ("a.go", "go", "package p\n\nfunc (r *R) a() {\n\told()\n}\n\nfunc (x R) f() {}\n", "func (r *R) f() {\n\tfresh()\n}\n"),
    "ruby one letter": ("a.rb", "ruby", "class C\n  def a\n    old\n  end\n\n  def f\n    keep\n  end\nend\n", "  def f\n    fresh\n  end\n"),
    "kotlin attribute on the line": ("a.kt", "kotlin", "fun a() {\n    old()\n}\n\n@Test fun b() {\n    keep()\n}\n", "fun b() {\n    fresh()\n}\n"),
    "swift attribute on the line": ("a.swift", "swift", "class C {\n    func a() {\n        old()\n    }\n    @objc func b() {\n        keep()\n    }\n}\n", "    func b() {\n        fresh()\n    }\n"),
    "rust attribute on the line": ("a.rs", "rust", "fn a() {\n    old();\n}\n\n#[inline] fn b() {\n    keep();\n}\n", "fn b() {\n    fresh();\n}\n"),
    "c static": ("a.c", "c", "int a(void) {\n    old();\n}\n\nstatic int b(void) {\n    keep();\n}\n", "int b(void) {\n    fresh();\n}\n"),
    "java static": ("a.java", "java", "class C {\n    int a(int x) {\n        old();\n    }\n    static int b(int x) {\n        keep();\n    }\n}\n", "    int b(int x) {\n        fresh();\n    }\n"),
    "java parameter name": ("a.java", "java", "class C {\n    int a(int x) {\n        old();\n    }\n    int b(List<String> y, int... z) {\n        keep();\n    }\n}\n", "    int b(List<String> x, int... w) {\n        fresh();\n    }\n"),
    "kotlin parameter name": ("a.kt", "kotlin", "fun a() {\n    old()\n}\n\nfun b(y: Map<Int, Int>) {\n    keep()\n}\n", "fun b(x: Map<Int, Int>) {\n    fresh()\n}\n"),
    "cpp parameter name": ("a.cpp", "cpp", "int a() {\n    old();\n}\n\nint b(const Foo &x, unsigned int n) {\n    keep();\n}\n", "int b(const Foo &y, unsigned int) {\n    fresh();\n}\n"),
    "php visibility": ("a.php", "php", "<?php\nclass C {\n    function a() {\n        old();\n    }\n    private function b() {\n        keep();\n    }\n}\n", "    public function b() {\n        fresh();\n    }\n"),
    "ruby same class method": ("a.rb", "ruby", "class C\n  def self.a\n    old\n  end\n\n  def self.b\n    keep\n  end\nend\n", "  def self.b\n    fresh\n  end\n"),
}
# Two functions that may have one name.
SHARED = {
    "go other receiver, one letter": ("a.go", "go", "package p\n\nfunc (f F) a() {\n\told()\n}\n\nfunc (g G) f() {}\n", "func (f F) f() {\n\tfresh()\n}\n"),
    "go generic receiver": ("a.go", "go", "package p\n\nfunc (r R[T]) a() {\n\told()\n}\n\nfunc (s S[T]) b() {}\n", "func (r R[T]) b() {\n\tfresh()\n}\n"),
    "go function and method": ("a.go", "go", "package p\n\nfunc a() {\n\told()\n}\n\nfunc (s S) b() {}\n", "func b() {\n\tfresh()\n}\n"),
    "ruby self, one letter": ("a.rb", "ruby", "class C\n  def a\n    old\n  end\n\n  def self.f\n    keep\n  end\nend\n", "  def f\n    fresh\n  end\n"),
    "js getter and setter": ("a.js", "javascript", "class C {\n  a() {\n    old();\n  }\n  get b() {\n    return 1;\n  }\n}\n", "  set b(v) {\n    fresh();\n  }\n"),
    "js static": ("a.js", "javascript", "class C {\n  a() {\n    old();\n  }\n  static b() {\n    keep();\n  }\n}\n", "  b() {\n    fresh();\n  }\n"),
    "java overload": ("a.java", "java", "class C {\n    int a(int x) {\n        old();\n    }\n    int b(String s) {\n        keep();\n    }\n}\n", "    int b(int x) {\n        fresh();\n    }\n"),
    "kotlin extension": ("a.kt", "kotlin", "fun a(): Int {\n    old()\n}\n\nfun String.b(): Int {\n    keep()\n}\n", "fun b(): Int {\n    fresh()\n}\n"),
    "swift labels": ("a.swift", "swift", "func a() {\n    old()\n}\n\nfunc b(x: Int) {\n    keep()\n}\n", "func b(y: Int) {\n    fresh()\n}\n"),
    "cpp const": ("a.cpp", "cpp", "struct C {\n    int a() {\n        old();\n    }\n    int b() const {\n        keep();\n    }\n};\n", "    int b() {\n        fresh();\n    }\n"),
    "rust cfg": ("a.rs", "rust", "#[cfg(unix)]\nfn b() {\n    keep();\n}\n\n#[cfg(windows)]\nfn a() {\n    old();\n}\n", "fn b() {\n    fresh();\n}\n"),
    "rust cfg above another attribute": ("a.rs", "rust", "#[cfg(unix)]\n#[inline]\nfn b() {\n    keep();\n}\n\nfn a() {\n    old();\n}\n", "fn b() {\n    fresh();\n}\n"),
    "python setter": ("a.py", "python", "class C:\n    def a(self):\n        old()\n\n    @property\n    def b(self):\n        return 1\n", "    @b.setter\n    def b(self, v):\n        fresh()\n"),
    "python overload": ("a.py", "python", "def a():\n    old()\n\n\n@typing.overload\ndef b(x: int): ...\n", "def b(x):\n    fresh()\n"),
    "elixir clause": ("a.ex", "elixir", "defmodule M do\n  def a(1) do\n    old()\n  end\n\n  def b(2) do\n    keep()\n  end\nend\n", "  def b(3) do\n    fresh()\n  end\n"),
    "kotlin overload": ("a.kt", "kotlin", "fun a() {\n    old()\n}\n\nfun b(y: String) {\n    keep()\n}\n", "fun b(y: Int) {\n    fresh()\n}\n"),
    "cpp builtin types": ("a.cpp", "cpp", "int a() {\n    old();\n}\n\nint b(unsigned int) {\n    keep();\n}\n", "int b(unsigned char) {\n    fresh();\n}\n"),
    "java array": ("a.java", "java", "class C {\n    int a(int x) {\n        old();\n    }\n    int b(int[] x) {\n        keep();\n    }\n}\n", "    int b(int x) {\n        fresh();\n    }\n"),
    "ts overload declaration": ("a.ts", "typescript", "class C {\n  a(x: any) {\n    old();\n  }\n  b(x: string): void;\n}\n", "  b(x: any) {\n    fresh();\n  }\n"),
    "swift static": ("a.swift", "swift", "class C {\n    func a() {\n        old()\n    }\n    static func b() {\n        keep()\n    }\n}\n", "    func b() {\n        fresh()\n    }\n"),
    "csharp ref": ("a.cs", "c_sharp", "class C {\n    int a(int x) {\n        old();\n    }\n    int b(ref int x) {\n        keep();\n    }\n}\n", "    int b(int x) {\n        fresh();\n    }\n"),
}


@both_routes
@pytest.mark.parametrize("pair", TAKEN)
def test_a_name_that_is_taken(route, pair):
    name, language, source, snippet = TAKEN[pair]
    with pytest.raises(ValueError, match="which the file has at line .* already"):
        _replace(route, source, snippet, name, language)


@both_routes
@pytest.mark.parametrize("pair", SHARED)
def test_a_name_that_two_functions_may_have(route, pair):
    name, language, source, snippet = SHARED[pair]
    merged = _replace(route, source, snippet, name, language)
    assert merged.count("fresh") == 1
    assert "old" not in merged
    assert merged.count("keep") == source.count("keep")


@both_routes
@pytest.mark.parametrize(("name", "language", "source", "snippet"), [
    ("a.py", "python", "def a(x):\n    def inner(y):\n        old()\n    return inner\n", "def inner(y):\n    fresh()\n"),
    ("a.js", "javascript", "function a(x) {\n  const inner = (y) => { old(); };\n  return inner;\n}\n", "const inner = (y) => {\n  fresh();\n};\n"),
    ("a.rs", "rust", "fn a() {\n    fn inner() {\n        old();\n    }\n    inner();\n}\n", "fn inner() {\n    fresh();\n}\n"),
    ("a.php", "php", "<?php\nfunction a() {\n  function inner() {\n    old();\n  }\n}\n", "function inner() {\n  fresh();\n}\n"),
    ("a.kt", "kotlin", "fun a() {\n    fun inner() {\n        old()\n    }\n    inner()\n}\n", "fun inner() {\n    fresh()\n}\n"),
    ("a.swift", "swift", "func a() {\n    func inner() {\n        old()\n    }\n    inner()\n}\n", "func inner() {\n    fresh()\n}\n"),
], ids=["python", "javascript", "rust", "php", "kotlin", "swift"])
def test_a_function_inside_the_target_does_not_take_its_place(route, name, language, source, snippet):
    """The swap lost the rest of the target. The text match kept the old line beside the new one."""
    # The library refuses a constant beside the target before it looks where that stands.
    with pytest.raises(ValueError, match=r"'inner' stands inside 'a' at lines [23]:|additional symbol\(s\) \['inner'\]"):
        _replace(route, source, snippet, name, language)


@both_routes
@pytest.mark.parametrize(("name", "language", "head", "end", "tail", "outer", "last"), [
    ("a.rs", "rust", "fn inner() {", ";", "    }\n", "fn a() {", "}\n"),
    ("a.kt", "kotlin", "fun inner() {", "", "    }\n", "fun a() {", "}\n"),
    ("a.py", "python", "def inner():", "", "", "def a():", ""),
], ids=["rust", "kotlin", "python"])
def test_a_line_that_is_added_to_the_inner_function_is_still_written(route, name, language, head, end, tail, outer, last):
    inner = f"    {head}\n        one(){end}\n        two(){end}\n{tail}"
    source, snippet = f"{outer}\n{inner}    inner(){end}\n{last}", inner.replace("        two()", f"        new(){end}\n        two()")
    assert _replace(route, source, snippet, name, language) == source.replace(inner, snippet)


@pytest.mark.parametrize("line", ["const a = compute();", "let a = 1;"])
def test_a_variable_in_the_body_does_not_replace_the_function(line):
    source = "function a() {\n  old();\n  return 1;\n}\n"
    with pytest.raises(ValueError, match="no definition line of its own"):
        _replace("edit", source, f"  {line}\n", "a.js", "javascript")
    with pytest.raises(AssertionError, match="the model must not be called"):
        _replace("library", source, f"  {line}\n", "a.js", "javascript")


def test_a_class_in_the_body_does_not_replace_the_function():
    source, body = "def a():\n    old()\n    return 1\n", "    class a:\n        x = 1\n"
    with pytest.raises(ValueError, match="no definition line of its own"):
        _replace("edit", source, body, "a.py", "python")
    assert _replace("library", source, body, "a.py", "python") == "def a():\n" + body


@pytest.mark.parametrize(("name", "language", "source", "snippet"), [
    ("a.md", "markdown", "## A\n\nold\n\n## B\n\nkeep\n", "## C\n\nnew\n"),
    ("a.css", "css", "#a {\n  x: 1;\n}\n#b {\n  y: 1;\n}\n", "#c {\n  x: 2;\n}\n"),
], ids=["markdown", "css"])
def test_a_heading_or_a_rule_is_not_taken_for_a_comment(name, language, source, snippet):
    """Both start with `#`. The check for a name that the file has is one for code, and leaves them as they were."""
    with pytest.raises(AssertionError, match="the model must not be called"):
        _replace("library", source, snippet, name, language, "A" if language == "markdown" else "#a")


def test_the_commands_refuse_and_leave_the_file(tmp_path, monkeypatch, capsys):
    from fastedit.cli import main

    monkeypatch.setenv("FASTEDIT_BACKUP_DIR", str(tmp_path / "backups"))
    path = tmp_path / "a.py"
    source = "def a(x):\n    old()\n\n\ndef b():\n    keep()\n"
    snippet = "def b(x):\n    fresh()\n"
    for arguments in (
        ["edit", str(path), "--replace", "a", "--snippet", snippet, "--snippet-is-literal"],
        ["batch-edit", str(path), "--edits", json.dumps([{"replace": "a", "snippet": snippet}])],
    ):
        path.write_text(source)
        monkeypatch.setattr("sys.argv", ["fastedit", *arguments])
        with pytest.raises(SystemExit) as stopped:
            main()
        assert stopped.value.code == 1
        assert "which the file has at line 5 already" in capsys.readouterr().err
        assert path.read_text() == source


METHODS = {
    "typescript": ("a.ts", "typescript", "class C {\n    a(x: number): number {\n        old();\n        return 1;\n    }\n}\n"),
    "javascript": ("a.js", "javascript", "class C {\n    a(x) {\n        old();\n        return 1;\n    }\n}\n"),
}


@pytest.mark.parametrize("language", METHODS)
@pytest.mark.parametrize("indent", ["", "        "])
@pytest.mark.parametrize("body", ["fresh();\n", "if (x) {\n    fresh();\n}\n", "fresh();\nother(1, 2);\n"])
def test_a_body_that_reads_like_a_member_does_not_replace_the_method(language, indent, body):
    """In a class `fresh();` declares a method and `if (x) {...}` defines one."""
    name, grammar, source = METHODS[language]
    snippet = "".join(indent + line for line in body.splitlines(True))
    with pytest.raises(ValueError, match="no definition line of its own"):
        _replace("edit", source, snippet, name, grammar)
    try:
        merged = _replace("library", source, snippet, name, grammar)
    except AssertionError as exc:
        assert "the model must not be called" in str(exc)  # it is asked about a body
    else:
        assert merged.splitlines()[:2] == source.splitlines()[:2]
        assert "fresh();" in merged


@both_routes
@pytest.mark.parametrize("language", METHODS)
@pytest.mark.parametrize("head", ["a(x, y)", "a()"])
def test_a_method_with_its_brace_on_the_next_line_is_one(route, language, head):
    """By itself it is a call and a block."""
    name, grammar, _source = METHODS[language]
    around = "class C {{\n{}}}\n"
    method = "    {}\n    {{\n        {}();\n    }}\n"
    merged = _replace(route, around.format(method.format("a(x, y)", "old")), method.format(head, "fresh"), name, grammar)
    assert merged == around.format(method.format(head, "fresh"))


def test_an_impl_that_becomes_generic_is_not_only_its_method():
    source = "impl C {\n    fn get(&self) -> u8 {\n        1\n    }\n}\n"
    snippet = "impl<T> C<T> {\n    fn get(&self) -> u8 {\n        1\n    }\n}\n"
    assert _replace("edit", source, snippet, "a.rs", "rust", "C") == snippet


@pytest.mark.parametrize(("source", "indent"), [
    ("function a(x) {\n    old()\n    return 1\n}\n", ""), ("function a(x) {\n    old()\n    return 1\n}\n", "    "),
    ("class C {\n    a(x) {\n        old()\n        return 1\n    }\n}\n", "        "),
], ids=["function", "function, indented", "method"])
def test_a_call_and_a_block_are_a_body(source, indent):
    """Without semicolons `init(x)` with a block below it reads like a method with the name `init`."""
    snippet = "".join(indent + line for line in "init(x)\n{\n    fresh()\n}\n".splitlines(True))
    with pytest.raises(ValueError, match="no definition line of its own"):
        _replace("edit", source, snippet, "a.js", "javascript")
    with pytest.raises(AssertionError, match="the model must not be called"):
        _replace("library", source, snippet, "a.js", "javascript")


BRACE_BELOW = "class C {\n    a(x)\n    {\n        old()\n        return 1\n    }\n}\n"


@both_routes
@pytest.mark.parametrize("indent", ["", "    ", "        "], ids=["column 0", "its level", "deeper"])
def test_a_method_with_its_brace_below_is_whole_under_its_own_name(route, indent):
    snippet = "".join(indent + line for line in "a(x)\n{\n    fresh()\n}\n".splitlines(True))
    want = "class C {\n    a(x)\n    {\n        fresh()\n    }\n}\n"
    assert _replace(route, BRACE_BELOW, snippet, "a.js", "javascript") == want


@pytest.mark.parametrize("indent", ["", "    "], ids=["column 0", "its level"])
def test_a_call_and_a_block_do_not_rename_a_method_unasked(indent):
    """`init(x)` and a block can be the new body of `a` or a method `init`. The library leaves that to the model."""
    source = "class C {\n    a(x) {\n        old()\n        return 1\n    }\n}\n"
    snippet = "".join(indent + line for line in "init(x)\n{\n    fresh()\n}\n".splitlines(True))
    with pytest.raises(AssertionError, match="the model must not be called"):
        _replace("library", source, snippet, "a.js", "javascript")
    # `edit` has always read this as the method `init`.
    assert "    init(x)\n    {\n        fresh()\n    }\n" in _replace("edit", source, snippet, "a.js", "javascript")


# What stands above the name is no other function, and the lines of the new symbol begin there.
ABOVE = {
    "python decorator": ("a.py", "python", "def a():\n    old()\n\n\ndef b():\n    keep()\n", "@cache\n@log(1)\ndef b():\n    fresh()\n"),
    "python comment and decorator": (
        "a.py", "python", "def a():\n    old()\n\n\n@cache\ndef b():\n    keep()\n", "# Note.\n@cache\ndef b():\n    fresh()\n"),
    "java annotation": (
        "a.java", "java", "class C {\n    int a(int x) {\n        old();\n    }\n\n    int b(int x) {\n        keep();\n    }\n}\n",
        "    @Override\n    int b(int y) {\n        fresh();\n    }\n"),
}


@both_routes
@pytest.mark.parametrize("case", ABOVE)
def test_a_decorator_does_not_hide_the_name(route, case):
    name, language, source, snippet = ABOVE[case]
    with pytest.raises(ValueError, match="'b', which the file has at line .* already"):
        _replace(route, source, snippet, name, language)


@both_routes
def test_a_second_overload_is_written(route):
    source = "def a():\n    old()\n\n\n@overload\ndef b(): ...\n"
    snippet = "@overload\ndef b(v):\n    fresh()\n"
    assert _replace(route, source, snippet, "a.py", "python") == source.replace("def a():\n    old()\n", snippet)


# The function in the file, the one in the snippet, and whether Swift takes both.
SWIFT = [
    ("b(_ x: Int)", "b(_ y: Int)", False), ("b(at x: Int)", "b(at y: Int)", False), ("b(x: Int)", "b(x y: Int)", False),
    ("b(x: Int)", "b(x: Int = 2)", False), ("b(x: [Int] = [1, 2])", "b(x: [Int] = [3, 4])", False),
    ("b(x: Int, y: Int)", "b(x:Int,y:Int)", False),
    ("b(x: Int)", "b(x: Int) throws", False), ("b(x: Int)", "b(x: Int) async", True),
    ("b(at x: Int)", "b(to x: Int)", True), ("b(_ x: Int)", "b(_ x: String)", True), ("b(_ x: Int)", "b(_ x: inout Int)", True),
    ("b<T>(_ x: T) where T: Equatable", "b<T>(_ x: T) where T: Hashable", True),
    ("b(_ x: Int) -> Int", "b(_ x: Int) -> String", True), ("b(x: Int)", "b(x: Int, y: Int)", True),
]


@both_routes
@pytest.mark.parametrize(("old", "new", "both"), SWIFT)
def test_swift_tells_functions_apart_by_labels_and_types(route, old, new, both):
    source = f"func a() {{\n    old()\n}}\n\nfunc {old} {{\n    keep()\n}}\n"
    snippet = f"func {new} {{\n    fresh()\n}}\n"
    if both:
        assert _replace(route, source, snippet, "a.swift", "swift") == source.replace("func a() {\n    old()\n}\n", snippet)
    else:
        with pytest.raises(ValueError, match="'b', which the file has at line 5 already"):
            _replace(route, source, snippet, "a.swift", "swift")


def test_an_attribute_of_a_swift_type_is_no_other_function():
    """Only `edit`: the library refuses a closure as a parameter for another reason."""
    source = "func a() {\n    old()\n}\n\nfunc b(_ f: () -> Void) {\n    keep()\n}\n"
    with pytest.raises(ValueError, match="'b', which the file has at line 5 already"):
        _replace("edit", source, "func b(_ f: @escaping () -> Void) {\n    fresh()\n}\n", "a.swift", "swift")
