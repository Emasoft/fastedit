"""Issues 250, 251 and 252: the new name of a rename, a symbol that has it already, and other things of the old name."""

from __future__ import annotations

import asyncio
import shutil
import subprocess
import sys
from collections import defaultdict
from types import SimpleNamespace

import pytest
from time_limit import ENOUGH_TIME

from fastedit.inference.rename import RenameAnalysisError, do_rename_ast

pytestmark = pytest.mark.skipif(shutil.which("tldr") is None, reason="needs tldr")

PY = "def f():\n    return 1\n\n\ndef g2():\n    return f()\n"
LIMIT = "goes by the name alone"


@pytest.fixture
def root(tmp_path, monkeypatch):
    monkeypatch.setenv("FASTEDIT_BACKUP_DIR", str(tmp_path / "backups"))
    folder = tmp_path / "project"
    folder.mkdir()
    subprocess.run(["git", "init", "-q", str(folder)], check=True, timeout=ENOUGH_TIME)
    return folder


def _write(root, files):
    for name, text in files.items():
        (root / name).write_text(text)


def _unchanged(root, files):
    return {name: (root / name).read_text() for name in files} == files


def _cli(*arguments):
    command = [sys.executable, "-m", "fastedit", *map(str, arguments)]
    done = subprocess.run(command, capture_output=True, text=True, timeout=ENOUGH_TIME, check=False)
    return done.returncode, done.stdout + done.stderr


def _mcp(tool, path, old, new, **options):
    tools_ast = pytest.importorskip("fastedit.mcp.tools_ast")
    from fastedit.mcp.backup import BackupStore

    state = {"file_locks": defaultdict(asyncio.Lock), "backups": BackupStore()}
    context = SimpleNamespace(request_context=SimpleNamespace(lifespan_context=state))
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(tools_ast, "mcp", SimpleNamespace(get_context=lambda: context))
        return asyncio.run(getattr(tools_ast, tool)(str(path), old, new, **options))


NO_NAMES = {
    "a.py": (PY, ["class", "None", "await", "a b", "a-b", "1a", "$x", ""]),
    "a.js": ("function f() {\n  return f();\n}\n", ["class", "null", "await", "a-b", "enum"]),
    "a.ts": ("function f(): number {\n  return f();\n}\n", ["if", "this", "a-b"]),
    "a.go": ("package p\n\nfunc f() int {\n\treturn f()\n}\n", ["type", "nil", "$x"]),
    "a.rs": ("fn f() -> i32 {\n    f()\n}\n", ["fn", "self", "in", "mut", "a-b"]),
    "A.java": ("class A {\n  int f() {\n    return f();\n  }\n}\n", ["class", "goto", "new", "a-b"]),
    "a.c": ("int f(int a) {\n  return f(a);\n}\n", ["int", "struct", "return", "a-b"]),
    "a.rb": ("def f\n  f\nend\n", ["class", "end", "$x"]),
    "a.kt": ("fun f(): Int {\n    return f()\n}\n", ["class", "val"]),
    "a.swift": ("func f() -> Int {\n    return f()\n}\n", ["class", "func", "let"]),
    "a.php": ("<?php\nfunction f() {\n    return f();\n}\n", ["class", "List", "a-b"]),
}


@pytest.mark.parametrize("file,new", [(file, new) for file, (_text, names) in NO_NAMES.items() for new in names])
def test_a_name_that_is_no_identifier_is_refused(root, file, new):
    files = {file: NO_NAMES[file][0]}
    _write(root, files)
    status, answer = _cli("rename", root / file, "f", new)
    assert status == 1 and "Error:" in answer and "No file was changed" in answer, answer
    assert _unchanged(root, files)


@pytest.mark.parametrize("file,new", [
    ("a.py", "print"), ("a.py", "match"), ("a.js", "$x"), ("a.js", "get"), ("a.ts", "type"), ("a.rs", "union"),
    ("a.rb", "h?"), ("a.c", "new"), ("a.go", "len"),
])
def test_a_name_that_the_language_allows_is_written(root, file, new):
    _write(root, {file: NO_NAMES[file][0]})
    status, answer = _cli("rename", root / file, "f", new)
    assert status == 0, answer
    assert new in (root / file).read_text()


def test_a_method_may_have_a_keyword_of_javascript(root):
    _write(root, {"a.js": "class A {\n  f() {\n    return this.f();\n  }\n}\n"})
    status, answer = _cli("rename", root / "a.js", "f", "delete")
    assert status == 0, answer
    assert "this.delete()" in (root / "a.js").read_text()


def test_one_file_that_fails_keeps_all_of_them(root):
    files = {"a.js": "export function f() {}\n", "b.py": "def f():\n    pass\n"}
    _write(root, files)
    status, answer = _cli("rename-all", root, "f", "$x")
    assert status == 1 and "b.py" in answer, answer
    assert _unchanged(root, files)


@pytest.mark.parametrize("tool,dry_run", [("fast_rename", False), ("fast_rename", True), ("fast_rename_all", False)])
def test_the_mcp_tools_refuse_too(root, tool, dry_run):
    _write(root, {"a.py": PY})
    answer = _mcp(tool, root / "a.py" if tool == "fast_rename" else root, "f", "class", dry_run=dry_run)
    assert answer.startswith("Error:"), answer
    assert _unchanged(root, {"a.py": PY})


TAKEN = {  # file: (text, new name, line of the symbol that has it)
    "a.py": (PY, "g2", 5),
    "v.py": ("g = 1\n\n\ndef f():\n    return g\n", "g", 1),
    "i.py": ("from x import g\n\n\ndef f():\n    return g()\n", "g", 1),
    "c.py": ("class A:\n    def f(self):\n        pass\n\n    def g(self):\n        pass\n", "g", 5),
    "p.py": ("def k(g, f):\n    return f\n", "g", 1),
    "a.js": ("const g = 1;\nfunction f() {\n  return g;\n}\n", "g", 1),
    "a.go": ("package p\n\nfunc f() {}\n\nfunc g() {}\n", "g", 5),
    "a.rs": ("struct S;\nimpl S {\n    fn f(&self) {}\n    fn g(&self) {}\n}\n", "g", 4),
    "a.ts": ("interface I {\n  f: number;\n  g: string;\n}\n", "g", 3),
    "o.java": ("class A {\n  void f(int a) {}\n  void g(int b) {}\n}\n", "g", 3),
    # a parameter that would hide the renamed function where it is used
    "h.py": ("def f(a):\n    return a\n\n\ndef h(g):\n    return f(g)\n", "g", 5),
    "k.ts": ("class g {}\nfunction f() {}\n", "g", 1),
    "s.go": ("package p\n\ntype S struct {\n\tg int\n}\n\nfunc (s S) f() {}\n", "g", 4),
}


@pytest.mark.parametrize("file", TAKEN)
def test_a_name_that_is_taken_in_the_scope_is_refused_with_its_line(root, file):
    text, new, line = TAKEN[file]
    _write(root, {file: text})
    status, answer = _cli("rename", root / file, "f", new)
    assert status == 1 and f"line {line} of " in answer and f"'{new}'" in answer, answer
    assert _unchanged(root, {file: text})


def test_rename_all_looks_at_every_file_that_gets_the_name(root):
    files = {"a.py": "def f():\n    pass\n", "b.py": "from a import f\n\n\ndef g():\n    return f()\n"}
    _write(root, files)
    status, answer = _cli("rename-all", root, "f", "g")
    assert status == 1 and "line 4 of " in answer and "b.py" in answer, answer
    assert _unchanged(root, files)


@pytest.mark.parametrize("text", [
    "class A:\n    def f(self):\n        pass\n\n\ndef g():\n    pass\n",
    "def f():\n    pass\n\n\ndef k():\n    g = 1\n    return g\n",
    "def f(o):\n    return o.g\n",
])
def test_the_name_in_another_scope_is_no_hindrance(root, text):
    _write(root, {"a.py": text})
    status, answer = _cli("rename", root / "a.py", "f", "g")
    assert status == 0, answer
    assert "def g(" in (root / "a.py").read_text()


@pytest.mark.parametrize("file,text", [
    ("b.js", "const a = { f() {} };\nconst b = { g() {} };\n"),
    ("s.go", "package p\n\ntype S struct{}\ntype T struct{}\n\nfunc (s S) f() {}\n\nfunc (t T) g() {}\n"),
    ("a.rs", "fn f() {}\nmod m {\n    fn g() {}\n}\n"),
])
def test_another_block_is_another_scope(root, file, text):
    _write(root, {file: text})
    status, answer = _cli("rename", root / file, "f", "g")
    assert status == 0, answer


@pytest.mark.parametrize("file,text", [
    ("A.java", "class f {\n  f() {}\n  static f make() { return new f(); }\n}\n"),
    ("a.cpp", "class A {\n  void f();\n};\nvoid A::f() {}\n"),
    ("a.c", "int f(int);\nint f(int a) { return a; }\n"),
])
def test_one_thing_in_several_places_has_no_note(root, file, text):
    _write(root, {file: text})
    status, answer = _cli("rename", root / file, "f", "h")
    assert status == 0 and "Note:" not in answer, answer


def test_a_file_without_a_grammar_takes_a_plain_name_only(root):
    _write(root, {"t.tex": "f and f\n"})
    status, answer = _cli("rename", root / "t.tex", "f", "a-b")
    assert status == 1 and "no grammar" in answer, answer
    assert _unchanged(root, {"t.tex": "f and f\n"})


@pytest.mark.parametrize("file,text", [
    ("A.java", "class A {\n  void f(int a) {}\n  void g(String b) {}\n}\n"),
    ("a.cpp", "int f(int a) { return a; }\nint g(char b) { return b; }\n"),
    ("a.kt", "fun f(a: Int) {}\nfun g(b: String) {}\n"),
])
@pytest.mark.parametrize("dry_run", [[], ["--dry-run"]])
def test_an_overload_is_written_with_a_note(root, file, text, dry_run):
    _write(root, {file: text})
    status, answer = _cli("rename", root / file, "f", "g", *dry_run)
    assert status == 0 and "overload" in answer, answer
    assert (root / file).read_text() == (text if dry_run else text.replace(" f(", " g("))


@pytest.mark.parametrize("file,text", [
    ("a.py", "def f():\n    pass\n\n\ndef k(f=2):\n    return f\n"),
    ("a.ts", "interface I {\n  f: number;\n}\nfunction f() {}\n"),
    ("a.ts", "class C {\n  f() {}\n}\nfunction f() {}\n"),
])
@pytest.mark.parametrize("way", ["cli", "mcp"])
def test_the_answer_names_the_limit_when_the_name_is_something_else_too(root, file, text, way):
    _write(root, {file: text})
    answer = _cli("rename", root / file, "f", "h")[1] if way == "cli" else _mcp("fast_rename", root / file, "f", "h")
    assert LIMIT in answer, answer


def test_rename_all_names_the_limit_for_a_method_in_another_file(root):
    _write(root, {"a.py": "def f():\n    pass\n", "b.py": "class C:\n    def f(self):\n        pass\n"})
    assert LIMIT in _cli("rename-all", root, "f", "h", "--only", "function")[1]
    assert LIMIT in _mcp("fast_rename_all", root, "h", "f", dry_run=True)


def test_a_plain_rename_has_no_note(root):
    _write(root, {"a.py": "def f():\n    pass\n", "b.py": "from a import f\n\nf()\n"})
    status, answer = _cli("rename-all", root, "f", "h")
    assert status == 0 and LIMIT not in answer and "Note:" not in answer, answer


@pytest.mark.parametrize("file", ["a.py", "a.js", "a.sh", "a.c"])
def test_a_file_that_is_one_name_is_renamed(root, file):
    _write(root, {file: "f"})
    status, answer = _cli("rename", root / file, "f", "h")
    assert status == 0, answer
    assert (root / file).read_text() == "h"


@pytest.mark.parametrize("file,text,old,new", [
    ("a.ts", "const string = 1;\nfunction f(x: string): string { return x + string; }\n", "string", "str"),
    ("a.sh", "f() { echo; }\ncase \"$1\" in\n    go|f) f ;;\nesac\n", "f", "run_it"),
])
def test_a_rename_that_the_grammar_reads_in_its_own_way_is_written(root, file, text, old, new):
    _write(root, {file: text})
    status, answer = _cli("rename", root / file, old, new)
    assert status == 0, answer
    assert new in (root / file).read_text()


def test_a_macro_of_cpp_does_not_stop_a_rename(root):
    # after an unknown macro the grammar reads the renamed name as another kind of identifier
    _write(root, {"a.hpp": "X_API at::T& f_(\n    at::T& a,\n    int g);\n\nX_API at::T g(const at::T& a);\n"})
    status, answer = _cli("rename", root / "a.hpp", "T", "zz_new_name")
    assert status == 0, answer
    assert "at::T" not in (root / "a.hpp").read_text()


@pytest.mark.parametrize("file,text,old,new", [
    ("a.py", "class A:\n    def __init__(self):\n        self.b = 1\n\n    def a(self):\n        return self.b\n", "a", "b"),
    ("a.js", "class A {\n  constructor() { this.b = 1 }\n  a() { return this.b }\n}\n", "a", "b"),
    ("a.cpp", "void a() {}\nclass W {\n    void warn() { a(); }\n    void b() {}\n};\n", "a", "b"),
    ("a.rb", "def a\nend\nclass C\n  def b(x)\n  end\n  def g\n    a\n  end\nend\n", "a", "b"),
])
def test_a_member_that_would_take_the_place_is_taken(root, file, text, old, new):
    _write(root, {file: text})
    status, answer = _cli("rename", root / file, old, new)
    assert status == 1 and "is declared at line" in answer, answer
    assert _unchanged(root, {file: text})


@pytest.mark.parametrize("file,text", [
    ("a.py", "a = 1\nif (b := g()):\n    print(a, b)\n"),
    ("A.java", "class A { void f() { int a = 1; x.map(b -> a + b); } }\n"),
    ("B.java", "class B { void f(Object x) { int a = 1; if (x instanceof Integer b) { g(a + b); } } }\n"),
    ("a.cs", "class A { void F() { int a = 1; G(out var b); Use(a + b); } }\n"),
    ("a.scala", "object O {\n  def f = {\n    val a = 1\n    x.map(b => a + b)\n  }\n}\n"),
    ("a.ex", "defmodule M do\n  def f(x) do\n    a = 1\n    case x do\n      {:ok, b} -> a + b\n    end\n  end\nend\n"),
    ("b.ex", "defmodule M do\n  def f(x) do\n    a = 1\n    Enum.map(x, fn b -> a + b end)\n  end\nend\n"),
])
def test_a_name_declared_inside_an_expression_is_taken(root, file, text):
    _write(root, {file: text})
    status, answer = _cli("rename", root / file, "a", "b")
    assert status == 1 and "\x27b\x27 is declared at line" in answer, answer
    assert _unchanged(root, {file: text})


@pytest.mark.parametrize("command", ["rename", "rename-all"])
def test_the_help_names_the_limit(command):
    assert LIMIT in " ".join(_cli(command, "--help")[1].split())


@pytest.mark.parametrize("tool", ["fast_rename", "fast_rename_all"])
def test_the_mcp_tools_name_the_limit(tool):
    tools_ast = pytest.importorskip("fastedit.mcp.tools_ast")
    registered = {t.name: t.description for t in asyncio.run(tools_ast.mcp.list_tools())}
    assert LIMIT in registered[tool]
    assert LIMIT in " ".join(getattr(tools_ast, tool).__doc__.split())


# A name declared as one of several, by a sigil or by a command is declared too (issue #251).
IN_A_GROUP = {
    "a.py": "a = 1\nb, c = 2, 3\n",
    "f.py": "def f(*b):\n    a = 1\n    return a\n",
    "a.js": "const a = 1;\nconst {b} = x;\n",
    "k.js": "const a = 1;\nconst [c, {k: b}] = x;\n",
    "o.js": "const o = { a: 1, b: 2 };\n",
    "a.go": "package p\n\nfunc f() {\n\ta := 1\n\tx, b := g()\n}\n",
    "a.rs": "fn f() {\n    let a = 1;\n    let (c, b) = g();\n}\n",
    "E.java": "enum E { a, b }\n",
    "a.ts": "enum E { a, b }\n",
    "a.rb": "a = 1\nc, b = 2, 3\n",
    "a.php": "<?php\n$a = 1;\n[$c, $b] = g();\n",
    "a.sh": "a=1\nread -r c b\necho $a\n",
    "l.sh": "local b\na=1\n",
    "a.lua": "local a = 1\nlocal b = 2\n",
    "a.swift": "let a = 1\nlet (c, b) = g()\n",
    "a.cpp": "void f() {\n    int a = 1;\n    auto [c, b] = g();\n}\n",
    "a.cs": "class A { void F(int[] x) { int a = 1; foreach (var b in x) { Use(a); } } }\n",
    "a.ex": "defmodule M do\n  def f(b) do\n    a = 1\n    a + b\n  end\nend\n",
    "s.js": "const a = [];\nfunction f() {\n  const b = 1;\n  g(...a, b);\n}\n",
    "c.py": "a = 1\n\n\ndef f():\n    b = 2\n    # the end.\n    a\n    return b\n",
}


@pytest.mark.parametrize("file", IN_A_GROUP)
def test_a_name_declared_in_a_group_is_taken(root, file):
    _write(root, {file: IN_A_GROUP[file]})
    status, answer = _cli("rename", root / file, "a", "b")
    assert status == 1 and "'b' is declared at line" in answer, answer
    assert _unchanged(root, {file: IN_A_GROUP[file]})


@pytest.mark.parametrize("file,text", [
    ("a.js", "if (x) {\n  const a = 1;\n} else {\n  const b = 2;\n}\n"),
    ("l.js", "for (let b = 0;;) {}\nfor (let a = 0;;) {}\n"),
    ("a.go", "package p\n\nfunc f() {\n\t{\n\t\ta := 1\n\t\t_ = a\n\t}\n\t{\n\t\tb := 2\n\t\t_ = b\n\t}\n}\n"),
])
def test_a_name_in_another_block_or_place_is_no_hindrance(root, file, text):
    _write(root, {file: text})
    status, answer = _cli("rename", root / file, "a", "b")
    assert status == 0, answer
    assert (root / file).read_text() != text


def test_a_var_of_javascript_belongs_to_the_function(root):
    text = "function f() {\n  for (var a of x) {}\n  for (var b of x) {}\n}\n"
    _write(root, {"a.js": text})
    assert _cli("rename", root / "a.js", "a", "b")[0] == 1
    assert _unchanged(root, {"a.js": text})


@pytest.mark.parametrize("file,text,new", [
    ("a.rb", "class A\n  def f\n  end\nend\nA.new.f\n", "then"),
    ("a.php", "<?php\nclass A { public function f() {} }\n(new A())->f();\n", "list"),
    ("a.kt", "fun f() = 1\nval x = f()\n", "`should work`"),
])
def test_a_name_that_only_this_place_allows_is_written(root, file, text, new):
    _write(root, {file: text})
    status, answer = _cli("rename", root / file, "f", new)
    assert status == 0, answer
    assert new in (root / file).read_text()


@pytest.mark.parametrize("file,text", [
    ("a.py", "f = 1\nopen('x', f=f)\n"),
    ("b.py", "def f():\n    pass\n\n\ndef k(x):\n    return x.f()\n"),
])
def test_the_answer_names_the_limit_for_an_argument_or_a_member_of_something_else(root, file, text):
    _write(root, {file: text})
    assert LIMIT in _cli("rename", root / file, "f", "h")[1]


@pytest.mark.parametrize("file,text", [
    ("a.rs", "struct f;\nfn k() -> f { f }\n"),
    ("a.py", "def f():\n    pass\n# see below.\nf()\n"),
    ("b.py", "class C:\n    def f(self):\n        return self.f()\n"),
])
def test_an_arrow_or_a_period_in_a_comment_names_no_member(root, file, text):
    _write(root, {file: text})
    status, answer = _cli("rename", root / file, "f", "h")
    assert status == 0 and "Note:" not in answer, answer


def test_a_name_that_is_a_keyword_in_other_places_can_be_renamed(tmp_path):
    path = tmp_path / "Package.swift"
    path.write_text("let package = f()\nprint(package)\n")
    assert do_rename_ast(str(path), "package", "parcel")[0] == "let parcel = f()\nprint(parcel)\n"


@pytest.mark.parametrize(("name", "text"), [
    ("a.py", "g = 1\n\n\ndef k():\n    f = 2\n    return f\n"),  # the local one stands nearer
    ("a.js", "const g = 1;\nfunction k() {\n  const f = 2;\n  return f;\n}\n"),
    ("a.go", "package m\n\nvar g = 1\n\nfunc k() int {\n\tf := 2\n\treturn f\n}\n"),
    ("a.go", "package m\n\nfunc k() T {\n\tf := 2\n\treturn T{g: f}\n}\n"),  # a field, not a variable
    ("a.jsx", "const f = 2;\nexport const V = <A g={f.g} />;\n"),
    ("a.php", "<?php\nfunction f() {}\n$g = f();\necho $g, A::$g;\n"),  # a variable, not a function
    ("a.sh", "f=2\necho g $f\n"),  # text
    ("a.rb", "f = 2\nk(g: f)\nx.g\n"),
    ("a.py", "g = 1\n\n\ndef k(f):\n    return f\n\n\nk(f=g)\n"),  # the name of an argument
    ("a.py", "g = 1\n\n\nclass K:\n    x = g\n    f = 2\n    y = f\n"),  # a class body runs in order
    ("a.py", "x = [f for f in range(2)]\nprint(g)\n"),  # the name of a comprehension is its own
    ("a.py", "x = [g for g in range(2)]\nf = 1\nprint(f)\n"),
    ("a.py", "k = lambda f: f\nprint(g)\n"),
    ("a.py", "k = lambda: (f := 1) + f\nprint(g)\n"),  # `:=` in a lambda stays in it
    ("a.py", "def a():\n    f = 0\n    def c():\n        nonlocal f\n        f = 2\n    c()\n    return f\n\n\ndef b():\n    return g\n"),
    ("a.js", "{\n  let g = 1;\n}\n{\n  let f = 2;\n  f = 3;\n}\n"),
    ("a.py", "g = 1\n\n\nclass K:\n    f = g\n    y = f\n"),
    ("a.py", "g = 1\n\n\nclass K:\n    if g:\n        x = g\n        for i in range(2):\n            f = 2\n    y = f\n"),  # above the loop
    ("a.py", "def f():\n    return 'g'\n\n\nf()\n"),  # a text
    ("a.cs", "class K {\n  void f() { f(); Show(\"g\"); }\n}\n"),
    ("a.js", "const f = `g`;\nk(f, /g/);\n"),
    ("a.py", "def f():\n    pass\n\n\nclass K:\n    def g(self):\n        f()\n    h = g\n\n    @g.setter\n    def z(self):\n        pass\n"),
    ("a.cpp", "struct g {};\nstruct K : g {\n  int f() { return f(); }\n};\n"),  # the head of a class is not inside of it
    ("a.cpp", "void f() {\n  typename T::template g<int> x;\n  f();\n}\n"),
    ("a.c", "void k(void) {\n  struct f a;\n  struct f b;\n  g();\n}\n"),  # a use of the type `f`
    ("a.rs", "fn f() {\n    g!(f());\n}\n"),  # a macro
    ("a.swift", "class f {\n  enum g { case a }\n}\nextension f {\n  func k() -> g { g.a }\n}\n"),  # a member of the same class
])
def test_a_name_that_no_use_can_mix_up_may_be_taken(tmp_path, name, text):
    path = tmp_path / name
    path.write_text(text)
    assert do_rename_ast(str(path), "f", "g")[1] >= 2


@pytest.mark.parametrize(("name", "text"), [
    ("a.py", "g = 1\n\n\ndef k():\n    f = 2\n    return g + f\n"),
    ("a.js", "const g = 1;\nfunction k() {\n  const f = 2;\n  return g + f;\n}\n"),
    ("a.py", "g = 1\n\n\ndef k():\n    f = 2\n    return g\n"),  # nothing uses the old name
    ("a.py", "def k(items):\n    f = 2\n    return g(items) + f\n"),  # not declared here, as a builtin
    ("a.js", "const f = 1;\nconst {k = g} = x;\n"),
    ("a.py", "f = 1\nx.g, d[g] = 2, 3\n"),
    ("a.go", "package m\n\nfunc k() M {\n\tf := 2\n\treturn map[int]int{g: f}\n}\n"),
    ("a.sh", "f=2\necho $g $f\n"),  # a variable of the environment
    ("a.php", "<?php\nfunction k($f) {\n  global $h;\n  return $f . $g;\n}\n"),
    ("a.rb", "f = 2\ng\n"),
    ("a.py", "class K:\n    def f(self):\n        pass\n\n    def k(self, x: g):\n        pass\n"),  # found in the class
    ("a.py", "def k():\n    global f\n    f = 2\n\n\nk()\nprint(g)\n"),  # set for the whole module
    ("a.py", "def a():\n    f = 0\n    def b():\n        def c():\n            nonlocal f\n            f = 2\n        c()\n        return g\n    return b()\n"),
    ("a.py", "class K:\n    global f\n    f = 2\n\n\nprint(g)\n"),
    ("a.py", "x = [(f := i) for i in range(2)]\nprint(g)\n"),  # `:=` binds outside of the comprehension
    ("a.php", "<?php\nfunction k() {\n  global $f;\n  $f = 2;\n}\nk();\necho $g;\n"),
    ("a.js", "try { f = 1; } catch (e) {}\nconsole.log(g);\n"),  # without a declaration it is set for the whole script
    ("a.js", "function k() {\n  if (x) { f = 1; }\n}\nconsole.log(f, g);\n"),
    ("a.py", "g = 1\n\n\nclass K:\n    f = 2\n    x = g\n"),
    ("a.py", "g = 1\n\n\nclass K:\n    for i in range(2):\n        x = g\n        f = 2\n"),  # read again in the second round
    ("a.py", "g = 1\n\n\nclass K:\n    if True:\n        for i in range(2):\n            x = g\n            f = 2\n"),
    ("a.py", "g = 1\n\n\nclass K:\n    while c():\n        if d():\n            x = g\n        f = 2\n"),
    ("a.py", "g = 1\n\n\nclass K:\n    if g:\n        f = 2\n        x = g\n"),
    ("a.cpp", "struct K {\n  void f();\n};\nvoid K::f() { g(); }\n"),
    ("a.cpp", "struct K {\n  int& f();\n  int* h();\n};\nint& K::f() { return g(); }\n"),
    ("a.cpp", "struct K {\n  void f();\n  int** h();\n};\nint** K::h() { return g(); }\n"),
])
def test_a_use_of_the_new_name_keeps_its_meaning(tmp_path, name, text):
    path = tmp_path / name
    path.write_text(text)
    with pytest.raises(RenameAnalysisError, match="would mean the renamed"):
        do_rename_ast(str(path), "f", "g")


@pytest.mark.parametrize(("name", "text"), [
    ("a.cpp", "class f {\n  f(int a) {}\n};\nclass g {\n  g() {}\n};\n"),
    ("a.java", "class f { f(int a) {} }\nclass g { g() {} }\n"),
    ("a.cs", "class f { f(int a) {} }\nclass g { g() {} }\n"),
    ("a.kt", "class f(val x: Int)\nclass g(val y: String)\n"),
    ("a.swift", "struct f {}\nfunc g() {}\n"),
])
def test_only_functions_are_overloads(tmp_path, name, text):
    path = tmp_path / name
    path.write_text(text)
    with pytest.raises(RenameAnalysisError, match="is declared at line"):
        do_rename_ast(str(path), "f", "g")


@pytest.mark.parametrize(("name", "text", "renamed"), [  # how many names change, or 0 when the rename is refused
    ("a.cpp", "struct g {\n  static int f();\n};\n", 0),
    ("a.cs", "class g {\n  int f() { return 1; }\n}\n", 0),
    ("a.java", "class g {\n  class f {}\n}\n", 0),
    ("a.java", "class g {\n  class m {\n    class f {}\n  }\n}\n", 0),  # Java asks every class around it
    ("a.java", "class f {\n  class m {\n    class g {}\n  }\n}\n", 0),
    ("a.java", "class g {\n  record f(int a) {}\n}\n", 0),
    ("a.cpp", "template<class T> struct g;\ntemplate<> struct g<int> {\n  struct f {};\n};\n", 0),
    ("a.cpp", "struct f {\n  int g();\n};\n", 0),  # the class gets the name of its member
    ("a.cs", "class f {\n  int g() { return 1; }\n}\n", 0),
    ("a.py", "class f:\n    def g(self):\n        pass\n", 1),
    ("a.java", "class g {\n  int f() { return 1; }\n}\n", 1),
    ("a.cpp", "struct g {\n  struct m {\n    int f();\n  };\n};\n", 1),
    ("a.cpp", "namespace g {\nstruct f {};\n}\n", 1),
    ("a.cs", "enum g { f, h }\n", 1),
    ("a.cpp", "namespace g {\nvoid f();\n}\nvoid g::f() {}\n", 2),
    ("a.py", "class g:\n    def f(self):\n        pass\n", 1),
])
def test_a_member_with_the_name_of_its_class(tmp_path, name, text, renamed):
    path = tmp_path / name
    path.write_text(text)
    if renamed:
        assert do_rename_ast(str(path), "f", "g")[1] == renamed
        return
    with pytest.raises(RenameAnalysisError, match="the class that holds"):
        do_rename_ast(str(path), "f", "g")


@pytest.mark.parametrize(("name", "text"), [
    ("a.js", "try { g = 1; } catch (e) {}\nconsole.log(f);\nf();\n"),  # the other name is set for the whole script
    ("a.js", "function k() {\n  { g = 1; }\n}\nlet f = 2;\nconsole.log(f);\n"),
])
def test_a_name_set_without_a_declaration_is_taken(tmp_path, name, text):
    path = tmp_path / name
    path.write_text(text)
    with pytest.raises(RenameAnalysisError, match="is declared at line"):
        do_rename_ast(str(path), "f", "g")


@pytest.mark.parametrize("between", ["g = 1", "g = [f for f in range(2)]"])
def test_nonlocal_sets_the_name_of_the_function_that_has_it(tmp_path, between):
    text = (
        f"def a():\n    f = 0\n    def b():\n        {between}\n        def c():\n            nonlocal f\n            f = 2\n"
        "            return f\n        return c(), g\n    return b()\n"
    )
    path = tmp_path / "a.py"
    path.write_text(text)
    with pytest.raises(RenameAnalysisError, match="'g' is declared at line 4"):
        do_rename_ast(str(path), "f", "g")


@pytest.mark.parametrize(("name", "text", "line"), [
    ("a.js", "const o = {f: 101, k: 1};\nconsole.log(o.g);\n", 2),
    ("a.py", "class K:\n    def f(self):\n        return 1\n\n    def k(self):\n        return self.g()\n", 6),
    ("a.py", "class K:\n    def __init__(self):\n        self.f = 1\n\n    def k(self):\n        return self.g\n", 6),
    ("a.java", "class K {\n  int f() { return 1; }\n  int k() { return this.g; }\n}\n", 3),
    ("a.cpp", "struct K {\n  int f() { return 1; }\n  int k() { return this->g; }\n};\n", 3),
    ("b.js", "class K {\n  f() { return 1; }\n  k() { return this.g; }\n}\n", 3),
    ("a.php", "<?php\nclass K {\n  function f() { return 1; }\n  function k() { return $this->g; }\n}\n", 4),
    ("a.rs", "struct K;\nimpl K {\n  fn f() -> i32 { 1 }\n  fn k() -> i32 { Self::g() }\n}\n", 4),
])
def test_a_member_that_gets_a_name_read_as_a_member_is_named(tmp_path, name, text, line):
    path = tmp_path / name
    path.write_text(text)
    notes: list[str] = []
    do_rename_ast(str(path), "f", "g", notes=notes)
    assert any(f"'g' is read as a member at line {line}" in note for note in notes), notes


@pytest.mark.parametrize(("name", "text"), [
    ("a.js", "const f = 1;\nconsole.log(o.g, f);\n"),
    ("a.py", "class K:\n    def f(self):\n        return 1\n\n\nprint(x.g())\n"),  # the member of another object
    ("a.py", "import a.g.b\n\n\nclass K:\n    def f(self):\n        return 1\n"),  # a path of an import
    ("a.java", "import a.g.B;\n\nclass K {\n  int f() { return 1; }\n}\n"),
    ("a.cpp", "namespace n {\nint f() { return 1; }\n}\nint k(T* t) { return t->g; }\n"),  # no member is renamed
    ("a.rb", "module M\n  def self.f; 1; end\nend\nputs x.g\n"),
    ("a.js", "class K {\n  f() { return 1; }\n}\nconsole.log(x.g());\n"),  # a method is no key of an object
    ("a.cpp", "struct K { int f(); };\nint k(T* t) { return t->g; }\n"),
    ("a.go", "package m\n\ntype T struct{}\n\nfunc (T) f() int { return 1 }\n\nfunc k(x X) int { return x.g }\n"),
    ("a.rb", "class K\n  def f; 1; end\nend\nclass L\n  def self.g; 2; end\nend\n"),  # that one declares
    ("a.py", "import self.g\n\n\nclass K:\n    def f(self):\n        return 1\n"),  # only the import tells
])
def test_no_such_note_where_the_read_is_of_something_else(tmp_path, name, text):
    path = tmp_path / name
    path.write_text(text)
    notes: list[str] = []
    do_rename_ast(str(path), "f", "g", notes=notes)
    assert not any("is read as a member" in note for note in notes), notes


@pytest.mark.parametrize("inner", ["def f():\n        pass", "class f:\n        pass", "import f"])
def test_nonlocal_finds_a_name_that_a_definition_or_an_import_binds(tmp_path, inner):
    text = f"def a():\n    {inner}\n    def b():\n        nonlocal f\n        f = 2\n        g = 3\n    b()\n    return f\n"
    path = tmp_path / "a.py"
    path.write_text(text)
    with pytest.raises(RenameAnalysisError, match="'g' is declared at line"):
        do_rename_ast(str(path), "f", "g")


@pytest.mark.parametrize("text", [
    "g = 1\nk = lambda x=(f := 2): x\nprint(g)\n",
    "g = 1\n\n\ndef k(x=(f := 2)):\n    return x\n\n\nprint(g)\n",
    "g = 1\n\n\ndef k(x: int = (f := 2)):\n    return x\n\n\nprint(g)\n",
])
def test_a_name_set_in_a_default_belongs_to_the_scope_around_the_function(tmp_path, text):
    path = tmp_path / "a.py"
    path.write_text(text)
    with pytest.raises(RenameAnalysisError, match="'g' is declared at line 1 .* in the same scope"):
        do_rename_ast(str(path), "f", "g")


def test_nonlocal_leaves_a_name_of_the_file_alone(tmp_path):
    # The assignment behind `nonlocal` sets the `f` of `a`, which `def f` binds there, not a name of the file.
    text = "def a():\n    def f():\n        pass\n    def b():\n        nonlocal f\n        f = 2\n    b()\n    return f\n\n\nprint(a(), len('ab'))\n"
    path = tmp_path / "a.py"
    path.write_text(text)
    assert do_rename_ast(str(path), "f", "len")[1] == 4
