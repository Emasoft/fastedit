"""Issue 115: replacing a class does not delete a nested class, or a method inside one."""
import subprocess
import sys
import time

import pytest
from time_limit import ENOUGH_TIME

from fastedit.inference.chunked_merge import chunked_merge

A = "    def a(self):\n        return 1\n"
M = "        def m(self):\n            return 2\n"
K = "        def k(self):\n            return 3\n"


GETTER = "    @property\n    def x(self):\n        return 1\n"
SETTER = "\n    @x.setter\n    def x(self, value):\n        self.y = value\n"


def _alone(folder, name, text):
    """A file in a project of its own: `delete` looks for callers around it."""
    (folder / "project" / ".git").mkdir(parents=True)
    path = folder / "project" / name
    path.write_text(text, encoding="utf-8")
    return path


def _inner(*members, name="In"):
    return f"\n    class {name}:\n" + "\n".join(members)


def _py(*members):
    return "class C:\n" + "".join(members)


@pytest.fixture
def edit(tmp_path, monkeypatch):
    monkeypatch.setenv("FASTEDIT_BACKUP_DIR", str(tmp_path / "backups"))

    def run(original, snippet, name="a.py"):
        path = tmp_path / name
        path.write_text(original, encoding="utf-8")
        done = subprocess.run(
            [sys.executable, "-m", "fastedit", "edit", str(path), "--replace", "C", "--snippet", "-"],
            input=snippet, capture_output=True, text=True, timeout=ENOUGH_TIME, check=False,
        )
        return done, path.read_text(encoding="utf-8")

    return run


@pytest.mark.parametrize(("name", "original", "snippet", "lost"), [
    ("a.py", _py(A, _inner(M)), _py(A.replace("1", "9")), "C.In"),
    ("A.java", "class C {\n  int a() { return 1; }\n  enum E { X }\n}\n", "class C {\n  int a() { return 9; }\n}\n", "C.E"),
    ("A.cs", "class C {\n  int a() { return 1; }\n  struct S { public int z; }\n}\n", "class C {\n  int a() { return 9; }\n}\n", "C.S"),
    ("a.rb", "class C\n  def a\n    1\n  end\n\n  class In\n    def m\n      2\n    end\n  end\nend\n", "class C\n  def a\n    9\n  end\nend\n", "C.In"),
    ("a.swift", "class C {\n  func a() -> Int { return 1 }\n  enum E { case x }\n}\n", "class C {\n  func a() -> Int { return 9 }\n}\n", "C.E"),
    ("a.kt", "class C {\n  fun a(): Int { return 1 }\n  class In {\n    fun m(): Int { return 2 }\n  }\n}\n", "class C {\n  fun a(): Int { return 9 }\n}\n", "C.In"),
], ids=lambda value: value if isinstance(value, str) and value.startswith(("a.", "A.")) else "")
def test_a_nested_type_the_snippet_leaves_out_is_not_deleted(edit, name, original, snippet, lost):
    done, written = edit(original, snippet, name)
    assert done.returncode == 1
    assert f"leaves out {lost}, so replacing the class would delete that" in done.stderr
    assert f"fastedit delete <file> {lost}" in done.stderr
    assert written == original


@pytest.mark.parametrize(("original", "snippet", "lost"), [
    (_py(A, _inner(M, K)), _py(A.replace("1", "9"), _inner(M)), "C.In.k"),
    (_py(_inner(M)), _py("    x = 1\n"), "C.In"),
    # A new method is no replacement for a nested class.
    (_py(A, _inner(M)), _py(A, A.replace("a(", "b(")), "C.In"),
    # A nested class with the name of the class around it.
    (_py(A, _inner(M, K, name="C")), _py(A.replace("1", "9"), _inner(M, name="C")), "C.C.k"),
    # Two nested classes with one name, as in the branches of an `if`.
    (_py(A, _inner(M), _inner(K)), _py(A.replace("1", "9"), _inner(M)), "C.In (1 of 2)"),
    (_py(GETTER, SETTER), _py(GETTER.replace("1", "9")), "C.x (1 of 2)"),
], ids=["method inside", "no direct method", "method for a class", "same name", "second class", "setter"])
def test_what_else_is_not_deleted(edit, original, snippet, lost):
    done, written = edit(original, snippet)
    assert done.returncode == 1
    assert f"leaves out {lost}, so" in done.stderr
    assert written == original


@pytest.mark.parametrize("snippet", [
    _py(A.replace("1", "9"), _inner(M, K)),
    _py(A, _inner(M, K, name="Out")),
    _py(_inner(K, M), "\n", A),
    _py(A, _inner(M, K), _inner(M, name="More")),
    _py(A, _inner(M, K.replace("k(", "z("))),
], ids=["changed", "nested class renamed", "reordered", "nested class added", "inner method renamed"])
def test_a_complete_class_is_still_written(edit, snippet):
    done, written = edit(_py(A, _inner(M, K)), snippet)
    assert done.returncode == 0, done.stderr
    assert written == snippet


def _branches(test, first, second):
    def inner(*members):
        return "        class In:\n" + "\n".join("    " + line for m in members for line in m.splitlines()) + "\n"

    return "class C:\n" + A + f"\n    if {test}:\n" + inner(*first) + "    else:\n" + inner(*second)


def test_nested_classes_with_one_name_can_change_places(edit):
    original = _branches("flag", [M, K], [M.replace("m(", "o(")])
    swapped = _branches("not flag", [M.replace("m(", "o(")], [M, K])
    done, written = edit(original, swapped)
    assert done.returncode == 0, done.stderr
    assert written == swapped
    done, written = edit(original, _branches("not flag", [M.replace("m(", "o(")], [M]))
    assert done.returncode == 1
    assert "leaves out C.In.k, so" in done.stderr
    assert written == original


def test_a_renamed_nested_class_does_not_hide_a_lost_method(edit):
    o = M.replace("m(", "o(")
    for original, snippet in [
        (_py(A, _inner(M, K), _inner(o)), _py(A, _inner(M), _inner(o, name="Out"))),
        (_py(A, _inner(M, K)), _py(A, _inner(M, name="Out"))),
    ]:
        done, written = edit(original, snippet)
        assert done.returncode == 1
        assert "leaves out C.In.k, so" in done.stderr
        assert written == original
    for original, complete in [
        (_py(A, _inner(M, K), _inner(o)), _py(A, _inner(M, K), _inner(o, name="Out"))),
        # Renamed to a name that is there already.
        (_py(A, _inner(M, K), _inner(o, name="Out")), _py(A, _inner(M, K, name="Out"), _inner(o, name="Out"))),
    ]:
        done, written = edit(original, complete)
        assert done.returncode == 0, done.stderr
        assert written == complete


@pytest.mark.parametrize(("original", "snippet", "lost"), [
    (_py(_inner(M, K), _inner(M, K, name="On")), _py(_inner(M, K, name="X"), _inner(M, name="Y")), "C.In.k (1 of 2)"),
    (_py(_inner(M, K), _inner(K, name="Out")), _py(_inner(M, name="Out"), _inner(K, name="Out")), "C.In.k (1 of 2)"),
    (_py(_inner(M), _inner(M, K, name="On")), _py(_inner(M, K.replace("k(", "z("), name="X"), _inner(M, name="On")), "C.On.k"),
], ids=["two renames", "to a name in use", "new one in the renamed class"])
def test_one_method_does_not_stand_for_two(edit, original, snippet, lost):
    done, written = edit(original, snippet)
    assert done.returncode == 1
    assert f"leaves out {lost}, so" in done.stderr
    assert ("--lines FROM:TO" in done.stderr) == ("of 2" in lost)
    assert written == original


def test_a_class_that_stays_cannot_hand_its_method_to_another(edit):
    """The new `m` can be another method of that name, as with `__init__`."""
    original = _py(_inner(M, K), _inner(K, name="Out"))
    done, written = edit(original, _py(_inner(K), _inner(K, name="X"), _inner(M, name="New")))
    assert done.returncode == 1
    assert "leaves out C.In.m, so" in done.stderr
    assert written == original


def test_the_lost_member_is_named_not_its_namesake(edit):
    """`C.In.Sub.q` exists too, but it is a field and it stays."""
    def outer(first, second, q):
        return (
            f"class C {{\n  class {first} {{\n    class Sub {{\n      int q;\n      void a() {{}}\n    }}\n  }}\n"
            f"  class {second} {{\n    class Sub {{\n{q}      void b() {{}}\n    }}\n  }}\n}}\n"
        )

    original = outer("In", "On", "      void q() {}\n")
    done, written = edit(original, outer("X", "Y", ""), "A.java")
    assert done.returncode == 1
    assert "leaves out C.On.Sub.q, so" in done.stderr
    assert "`fastedit delete <file> C.On.Sub.q`" in done.stderr
    assert written == original


def test_delete_is_not_recommended_when_it_finds_another_symbol(edit):
    nested = "  defmodule In do\n    def m do\n      2\n    end\n  end\n\n"
    a = "  def a do\n    1\n  end\nend\n"
    done, _written = edit(
        "defmodule C.In do\n  def keep do\n    1\n  end\nend\n\ndefmodule C do\n" + nested + a,
        "defmodule C do\n" + a.replace("1", "9"), "a.ex",
    )
    assert done.returncode == 1
    assert "leaves out C.In, so" in done.stderr
    assert "fastedit delete" not in done.stderr


def test_no_command_is_given_that_would_take_a_neighbour(edit):
    original = "class C {\n  void a() {} void b() {}\n}\n"
    done, written = edit(original, "class C {\n  int x;\n  void a() {}\n}\n", "A.java")
    assert done.returncode == 1
    assert "leaves out C.b, so" in done.stderr
    assert "it shares a line with another symbol" in done.stderr
    assert "fastedit delete" not in done.stderr
    assert "--lines" not in done.stderr
    assert written == original


@pytest.mark.parametrize(("name", "original", "snippet"), [
    ("a.rb", "class C\n  class In; class C; end; end; def k\n    1\n  end\nend\n", "class C\n  class In\n    class C\n    end\n  end\nend\n"),
    ("a.cpp", "class C {\n  class In { class C {}; }; int k() {\n    return 1;\n  }\n};\n", "class C {\n  class In { class C {}; };\n  int v;\n};\n"),
])
def test_a_member_on_the_line_of_a_closed_namesake_is_refused_without_a_crash(edit, name, original, snippet):
    done, written = edit(original, snippet, name)
    assert done.returncode == 1
    assert "Traceback" not in done.stderr
    assert ".k, so replacing" in done.stderr
    assert written == original


def test_the_right_class_is_named_when_two_share_a_line(edit):
    original = "class C {\n  class A { void m() {} } class B { void k() {} }\n}\n"
    done, written = edit(original, "class C {\n  class X { void m() {} } class Y { }\n}\n", "A.java")
    assert done.returncode == 1
    assert "leaves out C.B.k, so" in done.stderr
    assert written == original


def test_a_loss_is_listed_once(edit):
    original = _py(_inner(K, name="Out"), _inner(M))
    done, _written = edit(original, _py(_inner("        y = 1\n", name="Out"), _inner("        y = 2\n", name="Out")))
    assert done.returncode == 1
    assert "leaves out C.Out.k, C.In.m, so" in done.stderr
    # Two losses with one name are not one loss.
    done, _written = edit(
        _py(_inner(K), _inner(K, name="On")), _py(_inner("        y = 1\n"), _inner("        y = 2\n")),
    )
    assert done.returncode == 1
    assert "leaves out C.In.k (2 of 2), so" in done.stderr


def test_a_chain_of_renames_works_in_two_edits(edit):
    o = M.replace("m(", "o(")
    first, last = _py(_inner(M, K), _inner(o, name="On")), _py(_inner(M, K, name="On"), _inner(o, name="Out"))
    done, written = edit(first, last)
    assert done.returncode == 1
    assert "needs an edit of its own" in done.stderr
    assert written == first
    between = _py(_inner(M, K), _inner(o, name="Out"))
    for before, after in [(first, between), (between, last)]:
        done, written = edit(before, after)
        assert done.returncode == 0, done.stderr
        assert written == after


def test_a_long_list_of_losses_is_cut():
    from fastedit.inference.ast_utils import get_ast_map_from_source
    from fastedit.inference.chunked_merge import _refuse_lost_methods

    source = _py(*(f"    def m{i}(self):\n        pass\n" for i in range(30)))
    nodes = get_ast_map_from_source(source, "a.py", "python")
    with pytest.raises(ValueError, match=r"C\.m9, C\.m10 and 19 more, so"):
        _refuse_lost_methods(nodes[0], nodes, _py("    def m0(self):\n        pass\n"), "a.py", "python")


@pytest.mark.parametrize(("name", "original", "snippet"), [
    ("a.c", "struct C {\n  int v;\n  struct C *next;\n};\n", "struct C {\n  int v;\n};\n"),
    ("a.cpp", "class C {\n  struct stat st;\n  int a() { return 1; }\n};\n", "class C {\n  int a() { return 9; }\n};\n"),
])
def test_a_field_that_mentions_a_type_is_not_a_nested_type(edit, name, original, snippet):
    done, written = edit(original, snippet, name)
    assert done.returncode == 0, done.stderr
    assert written == snippet


def test_a_forward_declaration_is_still_a_symbol(tmp_path):
    path = _alone(tmp_path, "a.hpp", "class Foo;\n\nint go() {\n  return 1;\n}\n")
    subprocess.run([sys.executable, "-m", "fastedit", "delete", str(path), "Foo"], check=True, timeout=ENOUGH_TIME)
    assert "Foo" not in path.read_text(encoding="utf-8")


@pytest.mark.parametrize(("name", "original", "snippet", "lost"), [
    ("a.c", "struct C {\n  struct Edge { struct C *to; } out;\n  int v;\n};\n", "struct C {\n  int v;\n};\n", "C.Edge"),
    ("a.rb", "class C\n  def a\n    1\n  end\n  class In; class C; end; end\nend\n", "class C\n  def a\n    9\n  end\nend\n", "C.In"),
])
def test_a_namesake_on_the_same_line_does_not_hide_a_nested_type(edit, name, original, snippet, lost):
    done, written = edit(original, snippet, name)
    assert done.returncode == 1
    assert f"leaves out {lost}, so" in done.stderr
    assert written == original


def test_lines_are_named_when_delete_cannot_find_the_member(edit):
    """The nested class has the name of the class around it, and both a `k`."""
    done, _written = edit(_py("    def k(self):\n        return 0\n", _inner(K, name="C")), _py(_inner(K, name="C"), "    y = 1\n"))
    assert done.returncode == 1
    assert "--lines FROM:TO --delete` (C.k: 2:3)" in done.stderr


def test_many_nested_classes_are_compared_in_one_pass(tmp_path):
    """Not once per class: 1600 took 32 seconds that way."""
    from fastedit.inference.ast_utils import get_ast_map_from_source
    from fastedit.inference.chunked_merge import _refuse_lost_methods

    source, renamed = (
        _py(*(f"    class {name}{i}:\n        def m(self):\n            pass\n" for i in range(3000)))
        for name in "AB"
    )
    nodes = get_ast_map_from_source(source, "a.py", "python")
    for snippet in (source, renamed):
        started = time.process_time()
        _refuse_lost_methods(nodes[0], nodes, snippet, str(tmp_path / "a.py"), "python")
        assert time.process_time() - started < 15


def test_losses_in_two_nested_classes_are_both_named(edit):
    original = _py(A, _inner(M), _inner(M, K, name="On"))
    done, written = edit(original, _py(A.replace("1", "9"), _inner(M, name="On")))
    assert done.returncode == 1
    assert "leaves out C.In, C.On.k, so" in done.stderr
    assert written == original


def test_the_ways_named_by_the_refusal_work(tmp_path, edit):
    original = _py(A, _inner(M))
    done, written = edit(original, _py("    # ... existing code ...\n", "    x = 1\n"))
    assert done.returncode == 0, done.stderr
    assert written == original + "    x = 1\n"
    path = _alone(tmp_path, "a.py", original)
    subprocess.run([sys.executable, "-m", "fastedit", "delete", str(path), "C.In"], check=True, timeout=ENOUGH_TIME)
    assert "class In" not in path.read_text(encoding="utf-8")


def test_a_lost_overload_is_named_with_a_way_that_removes_it(tmp_path, edit):
    a, b, c = "  int a() { return 1; }\n", "  int a(int x) { return x; }\n", "  int b() { return 2; }\n"
    original = "class C {\n" + a + b + c + "}\n"
    done, written = edit(original, "class C {\n" + a + c.replace("2", "9") + "}\n", "A.java")
    assert done.returncode == 1
    assert "leaves out C.a (1 of 2), so" in done.stderr
    assert "`fastedit edit <file> --lines FROM:TO --delete` (C.a: 2:2 or 3:3)" in done.stderr
    assert written == original
    # Another signature in its place is a change, not a loss.
    changed = "class C {\n" + a + b.replace("int x", "long x") + c.replace("2", "9") + "}\n"
    done, written = edit(original, changed, "A.java")
    assert done.returncode == 0, done.stderr
    assert written == changed
    subprocess.run(
        [sys.executable, "-m", "fastedit", "edit", str(tmp_path / "A.java"), "--lines", "3:3", "--delete"],
        check=True, timeout=ENOUGH_TIME,
    )
    assert (tmp_path / "A.java").read_text(encoding="utf-8") == "class C {\n" + a + c.replace("2", "9") + "}\n"


def test_the_library_refuses_too(tmp_path):
    def no_model(*_args, **_kwargs):
        raise AssertionError("the model must not be asked")

    with pytest.raises(ValueError, match=r"leaves out C\.In, so"):
        chunked_merge(
            _py(_inner(M)), _py("    x = 1\n"), str(tmp_path / "a.py"), no_model,
            language="python", replace="C",
        )
