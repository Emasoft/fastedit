"""Issue 247: what stands beside a definition and is no other code, and what is."""
import pytest

from fastedit.inference.chunked_merge import chunked_merge
from fastedit.inference.symbols import delete_symbol

# Behind the unknown macro the grammar ends a declaration after `T`, which is the type of the operator.
MACRO = "struct A {\n  INLINE\n  T operator [] (int n) const {\n    return d[n];\n  }\n  int z;\n};\n"
IF = "class A\n  def f\n    1\n  end unless method_defined?(:f)\n\n  def g\n    2\n  end\nend\n"


def _no_model(*_, **__):
    raise AssertionError("the merge model was asked")


@pytest.mark.parametrize(("name", "source", "symbol", "expected"), [
    ("a.cpp", MACRO, "operator []", "struct A {\n  int z;\n};\n"),
    ("a.rb", IF, "A.f", "class A\n  def g\n    2\n  end\nend\n"),
    ("a.rb", "class A\n  private def f\n    1\n  end\n\n  def g\n  end\nend\n", "A.f", "class A\n  def g\n  end\nend\n"),
    ("a.cpp", 'extern "C" void f() {\n}\n\nint z;\n', "f", "int z;\n"),
])
def test_it_goes_with_the_definition(tmp_path, name, source, symbol, expected):
    path = tmp_path / name
    path.write_text(source)
    assert delete_symbol(str(path), symbol).merged_code == expected


@pytest.mark.parametrize(("name", "source", "symbol"), [
    ("a.cpp", "int z = ; void f() {}\n", "f"),
    ("a.c", "int z(int; void f(void) {}\n", "f"),
    ("a.js", "let z = (1; function f() {}\n", "f"),
    ("a.java", "class A { int z = ; void f() {} }\n", "A.f"),
])
def test_other_code_with_a_syntax_error_is_not_deleted(tmp_path, name, source, symbol):
    path = tmp_path / name
    path.write_text(source)
    with pytest.raises(ValueError, match="shares line"):
        delete_symbol(str(path), symbol)
    assert path.read_text() == source


def test_a_line_below_a_condition():
    new = "  def h\n    3\n  end\n"
    assert chunked_merge(IF, new, "a.rb", _no_model, language="ruby", after="A.f").merged_code == IF.replace("(:f)\n\n", f"(:f)\n\n{new}\n")


def test_replace_keeps_the_condition():
    new = "def f\n  3\nend\n"
    assert chunked_merge(IF, new, "a.rb", _no_model, language="ruby", replace="A.f").merged_code == IF.replace("    1\n", "    3\n")


@pytest.mark.parametrize(("name", "language", "source", "after", "reason"), [
    # The grammar of C takes the class head for a declaration of its own. `--after` wrote between it and its `{`.
    ("a.h", "c", "class X W : public A, public B\n{\n};\n", "X", "cannot be read"),
    ("a.h", "c", "class API W : public A\n{\n  int a;\n};\n", "API", "cannot be read"),
    ("a.cpp", "cpp", "CHECK(sizeof(struct a) <=\n      sizeof(struct b));\n", "a", "goes on below"),
])
def test_no_line_between_the_parts_of_a_statement(name, language, source, after, reason):
    with pytest.raises(ValueError, match=reason):
        chunked_merge(source, "int z;\n", name, _no_model, language=language, after=after)


def test_a_line_below_a_loop_on_one_line():
    source = "TEST_CASE(\"t\") {\n  for (int i = 0; i < 5; ++i) use(i);\n  end();\n}\n"
    result = chunked_merge(source, "int z;\n", "a.cpp", _no_model, language="cpp", after="i")
    assert "use(i);\n\n  int z;\n\n  end();" in result.merged_code


@pytest.mark.parametrize("new", [
    "class C {\n  int a() { return 9; }\n}\n",
    "class C {\n  int a() { return 9; }\n  // ... existing code ...\n}\n",
    "class E {\n  int a() { return 9; }\n}\n",
])
@pytest.mark.parametrize(("front", "behind"), [("", " class D {}"), ("class D {} ", ""), ("class B {} ", " class D {}")])
def test_members_that_the_snippet_leaves_out_are_kept(new, front, behind):
    source = f"{front}class C {{\n  int a() {{ return 1; }}\n  int b() {{ return 2; }}\n}}{behind}\nclass F {{}}\n"
    result = chunked_merge(source, new, "C.java", _no_model, language="java", replace="C", preserve_siblings=True).merged_code
    assert result.startswith(f"{front}{new[:9]}\n") and result.endswith(f"\n}}{behind}\nclass F {{}}\n")
    assert "return 9" in result and "return 1" not in result and "existing" not in result
    assert result.count("  int b() { return 2; }\n") == 1
