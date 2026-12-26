"""Issue 120: what the class replace says about lost members, its advice, nested types and its time."""

from __future__ import annotations

import json
import subprocess
import sys

import pytest

from fastedit.inference import chunked_merge
from fastedit.inference.ast_utils import get_ast_map_from_source

PY = "class C:\n    def a(self):\n        return 1\n\n    def b(self):\n        return 2\n"
STRUCT = "struct C {\n    x: i32,\n}\n"
IMPL = "impl C {\n    fn get(&self) -> i32 {\n        0\n    }\n}\n"


def _replace(tmp_path, monkeypatch, name, source, snippet, command="edit"):
    monkeypatch.setenv("FASTEDIT_BACKUP_DIR", str(tmp_path / "backups"))
    path = tmp_path / name
    path.write_text(source)
    arguments = (
        ["--replace", "C", "--snippet", snippet] if command == "edit"
        else ["--edits", json.dumps([{"replace": "C", "snippet": snippet}])]
    )
    done = subprocess.run(
        [sys.executable, "-m", "fastedit", command, name, *arguments], cwd=tmp_path, capture_output=True, text=True, check=False,
    )
    return done, path.read_text()


@pytest.mark.parametrize("new", [
    "    def other(self, x):\n        print(x)\n",  # another method altogether
    "    def c(self):\n        return 2\n",  # a rename
])
def test_a_written_class_names_the_method_that_is_gone(tmp_path, monkeypatch, new):
    snippet = PY.split("    def b")[0].replace("return 1", "return 9") + new
    done, written = _replace(tmp_path, monkeypatch, "a.py", PY, snippet)
    assert done.returncode == 0, done.stderr
    assert written == snippet
    assert "'C' no longer has C.b." in done.stdout


def test_no_member_is_named_when_all_stay(tmp_path, monkeypatch):
    snippet = PY.replace("return 1", "return 9")
    done, written = _replace(tmp_path, monkeypatch, "a.py", PY, snippet)
    assert done.returncode == 0, done.stderr
    assert written == snippet
    assert "no longer has" not in done.stdout


@pytest.mark.parametrize("command", ["edit", "batch-edit"])
@pytest.mark.parametrize(("name", "source", "snippet", "line"), [
    # A second overload, which the symbol map does not list apart.
    ("a.java", "class C {\n  void a() { } void a(int x) { }\n  void b() { }\n}\n", "class C {\n  void b() { }\n}\n", 2),
    # The closing brace of the class around.
    ("a.java", "class C {\n  class D { void d() { } } }\n", "class C {\n  int y;\n}\n", 2),
    # A class that has the name of the outer one closes before the method.
    ("a.rb", "class C\n  class In; class C; end; end; def k\n    1\n  end\nend\n",
     "class C\n  class In\n    class C\n    end\n  end\n  def k\n    1\n  end\nend\n", 2),
], ids=["overload", "closing-brace", "ruby"])
def test_no_whole_lines_are_advised_when_a_line_holds_more(tmp_path, monkeypatch, command, name, source, snippet, line):
    if command == "batch-edit" and "class D" in source:
        pytest.skip("batch-edit sends a class snippet without methods to the merge model")
    done, written = _replace(tmp_path, monkeypatch, name, source, snippet, command)
    assert done.returncode == 1
    assert f"line {line} holds more than" in done.stderr
    assert "fastedit delete" not in done.stderr
    assert "--delete" not in done.stderr
    assert written == source


@pytest.mark.parametrize("after", ["", " // the second", " /* the second */", ";"])
def test_a_comment_after_a_member_does_not_change_the_advice(tmp_path, monkeypatch, after):
    source = "class C {\n  void a() { }\n  void b() { }" + after + "\n}\n"
    done, _written = _replace(tmp_path, monkeypatch, "a.java", source, "class C {\n  void a() { }\n}\n")
    assert done.returncode == 1
    assert "`fastedit delete <file> C.b`" in done.stderr


@pytest.mark.parametrize(("name", "source", "nested"), [
    ("a.cs", "class C {\n  enum E { A }\n  record R(int X);\n}\n", {"E", "R"}),
    ("a.java", "class C {\n  record R(int x) { }\n}\n", {"R"}),
    ("a.c", "struct C {\n  union U { int a; } u;\n  union V v;\n};\n", {"U"}),
    ("a.c", "struct C {\n  struct {\n    struct B { int b; } x;\n    union { union D { int d; } u; } v;\n  } y;\n  int z;\n};\n", {"B", "D"}),
    ("a.cpp", "class C {\n  enum E { A };\n  enum class F { B };\n  union U { int a; };\n  enum G g;\n};\n", {"E", "F", "U"}),
])
def test_nested_types_are_listed(name, source, nested):
    assert {n.name for n in get_ast_map_from_source(source, name) if n.parent == "C" and n.kind == "class"} == nested


@pytest.mark.parametrize(("name", "nested"), [
    ("a.cs", "enum E { A }"), ("a.cpp", "union E { int a; };"), ("a.cpp", "struct { struct E { int b; } x; } y;"),
])
def test_a_class_that_drops_such_a_type_is_refused(tmp_path, monkeypatch, name, nested):
    source = f"class C {{\n  {nested}\n  int a() {{ return 1; }}\n}};\n"
    done, written = _replace(tmp_path, monkeypatch, name, source, "class C {\n  int a() { return 9; }\n};\n")
    assert done.returncode == 1
    assert "leaves out C.E," in done.stderr
    assert written == source


def test_each_pair_of_groups_is_compared_once(monkeypatch):
    """A class on every level renamed to a name in use: 524306 comparisons for 18 levels before."""
    def classes(at, second):
        pad = "    " * (at + 1)
        if at == 18:
            return f"{pad}def m(self):\n{pad}    pass\n"
        return f"{pad}class A:\n{classes(at + 1, second)}{pad}class {second}:\n{pad}    def n(self):\n{pad}        pass\n"

    old, new = ("class C:\n" + classes(0, second) for second in "BA")
    old_nodes, new_nodes = (get_ast_map_from_source(code, "a.py", "python") for code in (old, new))
    compared = []
    real = chunked_merge._lost_members
    monkeypatch.setattr(chunked_merge, "_lost_members", lambda *a, **k: compared.append(1) or real(*a, **k))
    chunked_merge._lost_members(
        chunked_merge._members_by_class(old_nodes), [old_nodes[0]],
        chunked_merge._members_by_class(new_nodes), [new_nodes[0]],
    )
    assert len(compared) < 200


GENERIC = "pub struct C<T> {\n    x: T,\n}\n"


@pytest.mark.parametrize("command", ["edit", "batch-edit"])
@pytest.mark.parametrize(("name", "source", "snippet"), [
    ("a.rs", STRUCT, IMPL),
    ("a.rs", GENERIC, "impl<T> C<T> {\n    fn get(&self) {}\n}\n"),
    ("a.rs", STRUCT, "impl C {}\n"),
    ("a.rs", STRUCT, "// more\n#[cfg(test)]\nimpl C {\n    const X: i32 = 1;\n}\n"),
    ("a.rs", STRUCT, "unsafe impl Send for C {}\n"),
    ("a.rs", "enum C {\n    A,\n}\n", IMPL),
    ("a.swift", "struct C {\n    var x = 1\n}\n", "extension C {\n    func a() {}\n}\n"),
], ids=["methods", "generic", "empty", "constant", "trait", "enum", "swift"])
def test_the_definition_of_a_type_is_not_replaced_by_what_adds_to_it(tmp_path, monkeypatch, command, name, source, snippet):
    done, written = _replace(tmp_path, monkeypatch, name, source, snippet, command)
    assert done.returncode == 1
    assert "adds to that type but does not define it" in done.stderr
    assert written == source


GENERIC_IMPL = "impl<T> C<T> {\n    fn get(&self) -> i32 {\n        0\n    }\n}\n"


def test_an_impl_that_becomes_generic_keeps_its_methods(tmp_path, monkeypatch):
    done, written = _replace(tmp_path, monkeypatch, "a.rs", IMPL, GENERIC_IMPL)
    assert done.returncode == 0, done.stderr
    assert written == GENERIC_IMPL
    source = IMPL[:-2] + "\n    fn set(&self) {}\n}\n"
    done, written = _replace(tmp_path, monkeypatch, "a.rs", source, GENERIC_IMPL)
    assert done.returncode == 1
    assert "leaves out C.set" in done.stderr
    assert written == source


@pytest.mark.parametrize(("name", "source", "snippet"), [
    ("a.swift", "struct C {\n    func a() {}\n}\n", "class C {\n    func a() {}\n}\n"),
    ("a.java", "class C {\n  void a() { }\n}\n", "interface C {\n  void a();\n}\n"),
])
def test_edit_still_changes_the_kind_of_a_type(tmp_path, monkeypatch, name, source, snippet):
    done, written = _replace(tmp_path, monkeypatch, name, source, snippet)
    assert done.returncode == 0, done.stderr
    assert written == snippet


@pytest.mark.parametrize(("name", "word"), [("a.cpp", "class"), ("a.c", "struct")])
def test_a_class_with_a_variable_behind_it_has_a_name(tmp_path, monkeypatch, name, word):
    source = f"{word} C {{\n  int a;\n}} first, second;\n"
    done, written = _replace(tmp_path, monkeypatch, name, source, source.replace("int a", "long a"))
    assert done.returncode == 0, done.stderr
    assert written == source.replace("int a", "long a")
    # Leaving the variables out is written, as for a field, with a note that names them.
    done, written = _replace(tmp_path, monkeypatch, name, source, f"{word} C {{\n  long a;\n}};\n")
    assert "'first, second;' stood behind 'C' on line 3 and is gone too." in done.stdout
    path = tmp_path / name
    path.write_text(source + "int z;\n")
    done = subprocess.run(
        [sys.executable, "-m", "fastedit", "delete", name, "C"], cwd=tmp_path, capture_output=True, text=True, check=False,
    )
    assert path.read_text() == "int z;\n"
    assert "'first, second;' stood behind 'C' on line 3 and is gone too." in done.stdout


GO = "package a\n\ntype C struct {\n\tn int\n}\n\nfunc (c *C) C() string {\n\treturn \"a\"\n}\n"


@pytest.mark.parametrize("command", ["edit", "batch-edit"])
@pytest.mark.parametrize(("target", "snippet"), [
    ("C@top", "func (c *C) C() string {\n\treturn \"b\"\n}\n"),
    ("C.C", "type C struct {\n\tn int64\n}\n"),
])
def test_a_wrong_pick_of_two_with_one_name_is_refused(tmp_path, monkeypatch, command, target, snippet):
    monkeypatch.setenv("FASTEDIT_BACKUP_DIR", str(tmp_path / "backups"))
    path = tmp_path / "a.go"
    for symbol, right in ((target, False), ({"C@top": "C.C", "C.C": "C@top"}[target], True)):
        path.write_text(GO)
        arguments = (
            ["--replace", symbol, "--snippet", snippet] if command == "edit"
            else ["--edits", json.dumps([{"replace": symbol, "snippet": snippet}])]
        )
        done = subprocess.run(
            [sys.executable, "-m", "fastedit", command, "a.go", *arguments],
            cwd=tmp_path, capture_output=True, text=True, check=False,
        )
        if right:
            assert done.returncode == 0, done.stderr
            assert path.read_text() == GO.replace("n int", "n int64" if "type" in snippet else "n int").replace(
                'return "a"', 'return "a"' if "type" in snippet else 'return "b"',
            )
        else:
            assert done.returncode == 1
            assert "name that one" in done.stderr
            assert path.read_text() == GO


@pytest.mark.parametrize(("source", "snippet"), [
    (IMPL, IMPL.replace("0", "1")),
    (STRUCT, STRUCT.replace("x: i32", "y: u64")),
], ids=["impl", "struct"])
def test_the_same_word_is_still_replaced(tmp_path, monkeypatch, source, snippet):
    done, written = _replace(tmp_path, monkeypatch, "a.rs", source, snippet)
    assert done.returncode == 0, done.stderr
    assert written == snippet
