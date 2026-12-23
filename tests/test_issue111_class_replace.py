"""Issue 111: chunked_merge, which the MCP tools, batch-edit and multi-edit use, writes a complete class.

A class snippet with methods is the whole class. It is written as sent, or
refused when a method, a nested type or another line of the class is missing.
"""

from __future__ import annotations

import subprocess

import pytest

from fastedit.inference.chunked_merge import _says_something, chunked_merge

PY = """class C:
    # about x
    x = 1

    @prop
    def a(self):
        return 1

    class In:
        y = 1

        def m(self):
            return 2
"""
JAVA = """class C {
  int x = 1;
  int a() {
    return 1;
  }
  int b() {
    return 2;
  }
}
"""


def _no_model(*_args, **_kwargs):
    raise AssertionError("the model must not be called")


def _replace(original: str, snippet: str, language: str = "python", target: str = "C"):
    suffix = {"python": "py", "java": "java", "rust": "rs", "typescript": "ts", "cpp": "cpp", "php": "php", "c_sharp": "cs"}[language]
    return chunked_merge(original, snippet, f"a.{suffix}", _no_model, language=language, replace=target)


@pytest.mark.parametrize(("old", "new"), [
    ("return 1", "return 9"),
    ("return 2", "return 9"),
    ("x = 1\n", "x = 5\n"),
    ("class C:", "class C(Base):"),
    ("    @prop\n", "    z = 0\n\n    def n(self):\n        return 0\n\n    @prop\n"),
    ("    class In:\n", "    class On:\n        def o(self):\n            return 0\n\n    class In:\n"),
], ids=["method", "nested method", "field", "header", "new method and field", "new nested class"])
def test_a_complete_class_is_written_as_sent(old, new):
    snippet = PY.replace(old, new, 1)
    assert snippet != PY
    assert _replace(PY, snippet).merged_code == snippet


@pytest.mark.parametrize("target", ["C", "Outer.C"])
def test_a_complete_nested_class_is_written_at_its_level(target):
    original = "class Outer:\n    y = 1\n\n    class C:\n        def a(self):\n            return 1\n\n    z = 2\n"
    result = _replace(original, "class C:\n    def a(self):\n        return 9\n", target=target)
    assert result.merged_code == original.replace("return 1", "return 9")


def test_an_exported_class_is_written_as_sent():
    original = "@D()\nexport class C<T> {\n  x = 1;\n  a() {\n    return 1;\n  }\n}\n"
    snippet = original.replace("return 1", "return 9")
    assert _replace(original, snippet, "typescript").merged_code == snippet


@pytest.mark.parametrize("original", ["struct C;\n", "struct C {\n}\n", "struct C<T> {\n}\n"])
def test_an_impl_does_not_replace_the_struct(original):
    """The symbol map calls both a class."""
    snippet = "impl C {\n    fn a(&self) -> i32 {\n        1\n    }\n}\n"
    with pytest.raises(ValueError, match="with 'struct' in the file and with 'impl' in the snippet"):
        _replace(original, snippet, "rust")


def test_a_complete_impl_is_written_as_sent():
    original = "impl C {\n    fn a(&self) -> i32 {\n        1\n    }\n}\n"
    snippet = original.replace("        1\n", "        9\n")
    assert _replace(original, snippet, "rust").merged_code == snippet


def test_reordered_members_are_written_once():
    """The text match kept the old `a` beside the new one."""
    original = "class C:\n    def a(self):\n        return 1\n    fb = 1\n"
    snippet = "class C:\n    fc = 1\n    fb = 1\n    def a(self):\n        return 9\n"
    assert _replace(original, snippet).merged_code == snippet


@pytest.mark.parametrize(("old", "new", "message"), [
    ("    @prop\n    def a(self):\n        return 1\n\n", "", "leaves out C.a, so"),
    ("def a(", "def z(", "leaves out C.a, so"),
    ("def m(", "def k(", "leaves out C.In.m, so"),
    ("class In:", "class On:", "leaves out C.In, so"),
    ("    # about x\n", "", "leaves out 1 line of 'C' outside its methods, starting with '# about x', and adds 0"),
    ("    # about x\n    x = 1\n", "    y = 1\n", "leaves out 2 lines of 'C' outside its methods, starting with '# about x', and adds 1"),
    ("    x = 1\n\n", "\n    class On:\n        def o(self):\n            return 0\n\n", "starting with 'x = 1', and adds 0"),
    ("class C:", "class D:", "To name it 'D', first use fast_rename"),
    ("        y = 1\n\n", "", "leaves out 1 line of 'C.In' outside its methods, starting with 'y = 1'"),
], ids=["method", "renamed method", "renamed nested method", "renamed nested class", "comment", "two lines for one", "field for a nested class", "renamed class", "nested field"])
def test_a_class_that_loses_something_is_refused(old, new, message):
    snippet = PY.replace(old, new, 1)
    assert snippet != PY
    with pytest.raises(ValueError) as info:
        _replace(PY, snippet)
    assert message in str(info.value)


def test_a_field_that_moves_to_a_nested_class_is_refused():
    snippet = PY.replace("    x = 1\n", "", 1).replace("        y = 1\n", "        y = 1\n        x = 1\n")
    with pytest.raises(ValueError, match="leaves out 1 line of 'C' outside its methods"):
        _replace(PY, snippet)


@pytest.mark.parametrize("line", [
    "int x = 1; int b() { return 2; }",
    "int b() { return 2; } int x = 1;",
    "int b() { return 2; } int x = 1; int c() { return 3; }",
    "int b() {\n    return 2; } int x = 1;",
    "int x = 1; class In { int y; }",
    "int b(String é) { return 2; } int x = 1;",
    "int w = 1; int b() { return 2; } int x = 1;",
    "class In { int y;\n    int m() { return 1; }\n  } int x = 1;",
], ids=["before", "after", "between two", "after the closing line", "before a nested class", "after a wide character", "beside another field", "after a nested class"])
def test_a_field_on_the_line_of_a_member_counts(line):
    original = "class C {\n  int a() { return 1; }\n  " + line + "\n}\n"
    with pytest.raises(ValueError, match="leaves out 1 line of 'C' outside its methods, starting with 'int x = 1;'"):
        _replace(original, original.replace("int x = 1;", ""), "java")
    changed = original.replace("int x = 1;", "int x = 5;").replace("return 1", "return 9")
    result = _replace(original, changed, "java")
    assert result.merged_code == changed
    assert "outside its methods: 'int x = 1;'; inside them: " in result.note


@pytest.mark.parametrize(("old", "new"), [
    ('@register("C")', '@register("alias")'), ('@register("C")', "@other"), ('@register("C")\n', ""),
], ids=["another name", "another decorator", "none"])
def test_a_decorator_that_names_the_class_can_change(old, new):
    """The word before the name is read from the definition, not from the first mention."""
    original = '@register("C")\nclass C:\n    y = 0\n\n    def a(self):\n        return 1\n'
    snippet = original.replace(old, new).replace("return 1", "return 9")
    result = _replace(original, snippet)
    assert result.merged_code == snippet
    assert """outside its methods: '@register("C")'; inside them: 1.""" in result.note


@pytest.mark.parametrize("tail", [" class D { int y; }", " // end of C"])
def test_text_after_the_class_on_its_last_line_counts(tail):
    """The class is replaced by whole lines, so the text beside it would go."""
    for original in (JAVA[:-1] + tail + "\n", "class C { int a() { return 1; } }" + tail + "\n"):
        with pytest.raises(ValueError, match="leaves out 1 line of 'C' outside its methods"):
            _replace(original, original.replace(tail, ""), "java")
        changed = original.replace("return 1", "return 9")
        if "class D" in tail:
            # Two classes on a line need a line edit: one snippet holds one class.
            with pytest.raises(ValueError, match="additional symbol"):
                _replace(original, changed, "java")
        else:
            assert _replace(original, changed, "java").merged_code == changed


def test_a_lost_export_is_named():
    original = "export class C {\n  x = 1;\n  a() {\n    return 1;\n  }\n}\n"
    note = _replace(original, original.replace("export ", ""), "typescript").note
    assert "outside its methods: 'export class C {'; inside them: 0." in note


def test_a_decorator_that_moves_to_another_type_is_named():
    original = (
        "class C:\n    @cached\n    class In:\n        pass\n\n    class On:\n        pass\n\n"
        "    def a(self):\n        return 1\n"
    )
    snippet = original.replace("    @cached\n", "").replace("    class On", "    @cached\n    class On")
    result = _replace(original, snippet)
    assert result.merged_code == snippet
    assert "outside its methods: '@cached'; inside them: 0." in result.note


@pytest.mark.parametrize("row", ['",",', '"",', "(),", "[],", "# ------", "-1,", "##########"])
def test_a_row_without_letters_counts(row):
    original = f"class C:\n    X = [\n        {row}\n        'a',\n    ]\n\n    def a(self):\n        return 1\n"
    with pytest.raises(ValueError, match="leaves out 1 line of 'C' outside its methods"):
        _replace(original, original.replace(f"        {row}\n", ""))


@pytest.mark.parametrize("row", ["//////////", "/**********/", "// ???"])
def test_a_drawn_line_of_a_comment_counts(row):
    original = JAVA.replace("  int x = 1;\n", f"  {row}\n  int x = 1;\n")
    with pytest.raises(ValueError, match="leaves out 1 line of 'C' outside its methods"):
        _replace(original, JAVA, "java")


@pytest.mark.parametrize(("line", "content"), [
    ("}", False), ("});", False), (") {", False), ("{", False), ("],", False), ("end", False), ('"""', False), ("", False),
    ("/**", False), ("*", False), ("*/", False), ("//", False), ("#", False), ("--", False), ("# --", True), ("()", True), ("{},", True), ("x", True), ('"("', True), ("+", True),
])
def test_which_lines_say_something(line, content):
    assert _says_something(line) is content


def test_a_line_that_moves_to_another_method_is_counted():
    original = "class C:\n    @property\n    def a(self):\n        return 1\n\n    def b(self):\n        return 2\n"
    snippet = original.replace("    @property\n", "").replace("    def b", "    @property\n    def b")
    result = _replace(original, snippet)
    assert result.merged_code == snippet
    assert "outside its methods: none; inside them: 1." in result.note


def test_a_shorter_doc_comment_above_a_method_can_be_written():
    original = JAVA.replace("  int a()", "  /**\n   * One.\n   */\n  int a()")
    snippet = JAVA.replace("  int a()", "  /** The one. */\n  int a()")
    assert _replace(original, snippet, "java").merged_code == snippet


def test_a_blank_line_in_the_head_is_not_named():
    original = "@dec\n\n" + PY
    assert _replace(original, "@dec\n" + PY).note == ""


def test_text_after_the_class_can_be_moved_as_the_message_says():
    original = "class C {\n  int a() { return 1; }\n} class D { }\n"
    snippet = "class C {\n  int a() { return 9; }\n}\n"
    with pytest.raises(ValueError, match="restate them. Another definition after the class on its last line must first move to a line of its own"):
        _replace(original, snippet, "java")
    merged = _replace(original.replace("} class D", "}\nclass D"), snippet, "java").merged_code
    assert merged == snippet + "class D { }\n"


@pytest.mark.parametrize(("language", "end"), [("java", "}"), ("c_sharp", "}"), ("cpp", "};")])
def test_a_constructor_beside_a_marker_is_merged_as_before(language, end):
    original = f"class C {{\n  int x;\n  C() {{ x = 1; }}\n{end}\n"
    snippet = f"class C {{\n  // ... existing code ...\n  C() {{ x = 9; }}\n{end}\n"
    assert _replace(original, snippet, language).merged_code == original.replace("1", "9")


def test_a_class_with_only_a_constructor_is_written_as_sent():
    original = "class C {\n  int x;\n  C() { x = 1; }\n}\n"
    assert _replace(original, original.replace("1", "9"), "java").merged_code == original.replace("1", "9")


def test_a_line_of_strings_without_letters_counts():
    original = 'class C:\n    X = {\n        "+": "-",\n        "<": ">",\n    }\n\n    def a(self):\n        return 1\n'
    with pytest.raises(ValueError, match="leaves out 1 line of 'C' outside its methods, starting with .*<.*>"):
        _replace(original, original.replace('        "<": ">",\n', ""))


@pytest.mark.parametrize(("old", "new"), [
    ("struct alignas(16) C", "struct alignas(32) C"), ("class [[nodiscard]] C", "class C"),
])
def test_a_changed_attribute_is_not_another_kind_of_type(old, new):
    original = old + " {\n  int a() { return 1; }\n};\n"
    snippet = original.replace(old, new)
    result = _replace(original, snippet, "cpp")
    assert result.merged_code == snippet
    assert f"outside its methods: '{old} {{'; inside them: 0." in result.note


@pytest.mark.parametrize("lost", ["", "  private $x = 1;\n"])
def test_a_php_class_that_cannot_be_compared_is_refused(lost):
    """Without its `<?php`, taken off as a repeated line, the snippet does not parse."""
    original = "<?php\nclass C {\n  private $x = 1;\n  function a() { return 1; }\n}\n"
    with pytest.raises(ValueError, match=r"defines member\(s\) \['a'\] of 'C'"):
        _replace(original, original.replace("return 1", "return 9").replace(lost, ""), "php")


def test_a_class_in_a_file_with_bare_cr_line_ends():
    """The parser sees one line there, so the old body stayed beside the new one."""
    snippet = JAVA.replace("return 1", "return 9")
    assert _replace(JAVA.replace("\n", "\r"), snippet, "java").merged_code == snippet.replace("\n", "\r")


def test_a_method_that_moves_to_a_new_nested_class_is_refused():
    """The text match wrote this before the members were compared."""
    original = (
        "class C:\n    def a(self):\n        return 1\n"
        "    class In:\n        g = 1\n        def m(self):\n            return 5\n"
    )
    snippet = (
        "class C:\n    def a(self):\n        return 1\n    class In:\n        g = 1\n"
        "    class On:\n        g = 1\n        def m(self):\n            return 5\n"
    )
    with pytest.raises(ValueError, match="leaves out C.In.m, so"):
        _replace(original, snippet)


def test_an_incomplete_snippet_is_refused_before_the_model():
    with pytest.raises(ValueError, match=r"defines member\(s\) \['a', 'b'\] of 'C'.*send the complete class"):
        _replace(JAVA, JAVA.replace("return 1", "return 9")[:-2], "java")


@pytest.mark.parametrize("failure", [
    subprocess.TimeoutExpired("tldr", 5), FileNotFoundError("tldr"),
], ids=["timeout", "missing"])
@pytest.mark.parametrize(("suffix", "language", "method", "close"), [
    ("scala", "scala", "  def {}(): Int = {{\n    1\n  }}\n", "}\n"),
    ("kt", "kotlin", "  fun {}(): Int {{\n    return 1\n  }}\n", "}\n"),
    ("cs", "c_sharp", "  int {}() {{\n    return 1;\n  }}\n", "}\n"),
    ("ts", "typescript", "  {}() {{\n    return 1\n  }}\n", "}\n"),
])
def test_the_guard_does_not_need_tldr(monkeypatch, failure, suffix, language, method, close):
    """On a busy machine `tldr` timed out, and the class went to the model."""
    def fail(*_args, **_kwargs):
        raise failure

    monkeypatch.setattr("fastedit.inference.snippet_analysis.subprocess.run", fail)
    original = "class C {\n" + method.format("a") + method.format("b") + close
    lost = "class C {\n" + method.format("a") + close
    with pytest.raises(ValueError, match="leaves out C.b, so"):
        chunked_merge(original, lost, f"a.{suffix}", _no_model, language=language, replace="C")
    changed = original.replace("1", "9")
    result = chunked_merge(original, changed, f"a.{suffix}", _no_model, language=language, replace="C")
    assert result.merged_code == changed


@pytest.mark.parametrize("name", ["a", "m"])
def test_a_function_after_the_class_with_the_name_of_a_method_is_refused(name):
    """It is a second definition, not a member."""
    with pytest.raises(ValueError, match="additional symbol"):
        _replace(PY, PY + f"\n\ndef {name}():\n    return 1\n")


@pytest.mark.parametrize(("old", "new", "message"), [
    ("x = 1", "y = 1", "outside its methods: 'int x = 1;'; inside them: 0."),
    ("class C {", "class C extends B {", "outside its methods: 'class C {'; inside them: 0."),
    ("return 1", "return 9", "outside its methods: none; inside them: 1."),
], ids=["field", "definition line", "method"])
def test_the_note_names_each_changed_line_outside_the_methods(old, new, message):
    note = _replace(JAVA, JAVA.replace(old, new), "java").note
    assert message in note
    assert "send the complete class with it" in note


def test_the_note_names_a_lost_field_behind_other_changes():
    """A field swapped for another line, below a changed method."""
    original = JAVA[:-2] + "  int y = 1;\n}\n"
    snippet = original.replace("return 1", "return 9").replace("int y = 1", "int z = 1")
    assert "outside its methods: 'int y = 1;'; inside them: 1." in _replace(original, snippet, "java").note


def test_a_single_changed_line_is_named_without_methods_too():
    """In a function it is not: there it is an ordinary change. In a class it can be a lost field."""
    note = _replace("class C:\n    x = 1\n", "class C:\n    y = 1\n").note
    assert "1 original line is not in the snippet and was changed or removed: 'x = 1'" in note


def test_a_bracket_of_a_field_is_not_counted_for_a_method():
    original = "class C:\n    x = [\n        1,\n    ]\n\n    def a(self):\n        return 1\n"
    snippet = original.replace("    x = [\n        1,\n    ]\n", "    x = (1,)\n    y = 2\n")
    assert "outside its methods: 'x = [', '1,'; inside them: 0." in _replace(original, snippet).note


def test_a_renamed_method_is_refused_with_a_way_that_spares_other_classes():
    """fast_rename changes the name in the whole file, `D.a` included."""
    original = PY + "\n\nclass D:\n    def a(self):\n        return 3\n"
    snippet = PY.replace("def a(", "def z(")
    with pytest.raises(ValueError, match="--lines FROM:TO --snippet.*in other classes too"):
        _replace(original, snippet)
    # What the advice does: only the definition of C.a changes.
    renamed = original.replace("def a(", "def z(", 1)
    merged = _replace(renamed, snippet.replace("return 1", "return 9")).merged_code
    assert merged == renamed.replace("return 1", "return 9")


def test_a_class_that_only_grows_has_no_note():
    assert _replace(JAVA, JAVA[:-2] + "  int c() {\n    return 3;\n  }\n}\n", "java").note == ""


def test_a_dropped_decorator_is_part_of_the_method():
    snippet = PY.replace("    @prop\n", "")
    result = _replace(PY, snippet)
    assert result.merged_code == snippet
    assert "outside its methods: none; inside them: 1." in result.note
