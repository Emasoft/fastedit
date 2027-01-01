"""Issue 121: a text match must not double a member of a class or move one out of its class."""

from __future__ import annotations

import subprocess
import sys

import pytest
from time_limit import ENOUGH_TIME

from fastedit.inference.ast_utils import get_ast_map_from_source
from fastedit.inference.chunked_merge import (
    _misplaced_member,
    _refuse_lost_methods,
    chunked_merge,
)


def _no_model(*_args, **_kwargs):
    raise AssertionError("the model must not be called")


def _library(tmp_path, original, snippet, language, suffix):
    return chunked_merge(original, snippet, f"a.{suffix}", _no_model, language=language, replace="C").merged_code


def _command(tmp_path, original, snippet, language, suffix):
    path = tmp_path / f"a.{suffix}"
    path.write_text(original, encoding="utf-8")
    done = subprocess.run(
        [sys.executable, "-m", "fastedit", "edit", str(path), "--replace", "C", "--snippet", "-"],
        input=snippet, capture_output=True, text=True, timeout=ENOUGH_TIME, check=False,
    )
    written = path.read_text(encoding="utf-8")
    if done.returncode:
        assert written == original
        raise ValueError(done.stderr)
    return written


BOTH = pytest.mark.parametrize("edit", [_library, _command])


@pytest.fixture(autouse=True)
def _private_backups(tmp_path, monkeypatch):
    monkeypatch.setenv("FASTEDIT_BACKUP_DIR", str(tmp_path / "backups"))


@BOTH
def test_members_in_another_order_are_written_once(tmp_path, edit):
    original = "class C:\n    def a(self):\n        return 1\n    fb = 1\n"
    snippet = "class C:\n    fc = 1\n    fb = 1\n    def a(self):\n        return 9\n"
    assert edit(tmp_path, original, snippet, "python", "py") == snippet


def test_a_doubled_member_beside_a_left_out_one_is_refused(tmp_path):
    """Neither the match, with `a` twice, nor the swap, without `b`, is what was meant."""
    original = "class C:\n    def a(self):\n        return 1\n    def b(self):\n        return 2\n    fb = 1\n"
    snippet = "class C:\n    fc = 1\n    fb = 1\n    def a(self):\n        return 9\n"
    with pytest.raises(ValueError, match="leaves out C.b, so"):
        _command(tmp_path, original, snippet, "python", "py")


def test_a_new_method_does_not_stand_for_a_left_out_one(tmp_path):
    """The match kept `b` and wrote `a` twice. The swap alone would take `z` for a renamed `b`."""
    original = "class C:\n    def a(self):\n        return 1\n    def b(self):\n        return 2\n    fb = 1\n"
    snippet = (
        "class C:\n    fc = 1\n    fb = 1\n    def a(self):\n        return 9\n"
        "    def z(self):\n        return 3\n"
    )
    with pytest.raises(ValueError, match="leaves out C.b, so"):
        _command(tmp_path, original, snippet, "python", "py")


@BOTH
def test_a_method_does_not_move_to_a_new_nested_class(tmp_path, edit):
    """`m` of `In` was bound to that of `On`, so `In` lost it without a word."""
    original = (
        "class C:\n    class In:\n        g = 1\n        def m(self):\n            return 5\n"
        "    def b(self):\n        return 2\n    fb = 1\n"
    )
    snippet = (
        "class C:\n    class In:\n        g = 1\n    class On:\n        g = 1\n"
        "        def m(self):\n            return 5\n    fa = 1\n"
    )
    with pytest.raises(ValueError, match="leaves out C.In.m, C.b, so|leaves out C.b, C.In.m, so"):
        edit(tmp_path, original, snippet, "python", "py")


@BOTH
def test_a_method_does_not_leave_its_nested_class(tmp_path, edit):
    """The new field went into `In` and ended it, before `m`: invalid Python with exit code 0."""
    original = "class C:\n    class In:\n        g = 1\n        def m(self):\n            return 5\n"
    snippet = "class C:\n    fc = 1\n    class In:\n        g = 1\n    fa = 1\n"
    with pytest.raises(ValueError, match="leaves out C.In.m, so"):
        edit(tmp_path, original, snippet, "python", "py")


@pytest.mark.parametrize(("language", "old", "new"), [
    ("python", "    @property\n    def x(self):\n        return 1\n", "    @x.setter\n    def x(self, v):\n        self.v = v\n"),
    ("java", "  int a() {\n    return 1;\n  }\n", "  int a(int q) {\n    return q;\n  }\n"),
    ("java", "  @Column\n  int a;\n", "  @Column\n  int b;\n"),
    ("cpp", "public:\n  int a;\n", "public:\n  int b;\n"),
], ids=["setter", "overload", "annotation", "label"])
def test_a_member_under_an_existing_name_is_no_double(language, old, new):
    head, end = ("class C:\n", "") if language == "python" else ("class C {\n", "}\n")
    original, snippet = head + old + end, head + new + end
    assert _misplaced_member(original, head + old + new + end, snippet, language) is None
    assert "twice" in _misplaced_member(original, head + old + old + end, snippet, language)


@pytest.mark.parametrize(("language", "head", "old", "new", "end"), [
    ("python", "class C:\n", "    def a(self):\n        return 1\n", "    def a(self, q):\n        return 9\n", ""),
    ("ruby", "class C\n", "  def a\n    1\n  end\n", "  def a(q)\n    9\n  end\n", "end\n"),
    ("javascript", "class C {\n", "  a() {\n    return 1\n  }\n", "  a(q) {\n    return 9\n  }\n", "}\n"),
], ids=["python", "ruby", "javascript"])
def test_a_method_with_new_parameters_is_a_double(language, head, old, new, end):
    """These languages take the last definition, which can be the old one."""
    fault = _misplaced_member(head + old + end, head + new + old + end, head + new + end, language)
    assert "a' would be there twice" in fault


def test_a_java_method_with_new_parameters_is_an_overload():
    head, old = "class C {\n", "  int a() {\n    return 1;\n  }\n"
    new = "  int a(int q) {\n    return 9;\n  }\n"
    assert _misplaced_member(head + old + "}\n", head + new + old + "}\n", head + new + "}\n", "java") is None


@pytest.mark.parametrize("decorator", ["@Override ", "@Get('/a(b') ", "@A(1) @B "])
def test_a_decorator_on_the_definition_line(decorator):
    """The body must not become a part of what is compared."""
    head, old = "class C {\n", f"  {decorator}a() {{\n    return 1\n  }}\n"
    new = old.replace("return 1", "return 9")
    for language, kind in (("typescript", ""), ("java", "int ")):
        texts = (head + old + "}\n", head + new + old + "}\n", head + new + "}\n")
        texts = [text.replace(" a()", f" {kind}a()").replace("'", '"') for text in texts]
        assert "would be there twice" in _misplaced_member(*texts, language)


def test_the_same_line_in_two_nested_classes_is_no_double():
    head, one, two = "class C:\n", "    class In:\n        g = 1\n", "    class On:\n        g = 1\n"
    assert _misplaced_member(head + one, head + one + two, head + two, "python") is None


@BOTH
def test_a_new_field_still_joins_the_others(tmp_path, edit):
    original = "class C {\n  a() {\n    return 1\n  }\n  b() {\n    return 2\n  }\n}\n"
    assert edit(tmp_path, original, "class C {\n  x = 1\n}\n", "typescript", "ts") == original[:-2] + "  x = 1\n}\n"


@pytest.mark.parametrize(("language", "field"), [
    ("typescript", "@Input() a = 1;"), ("typescript", "@Input() a = signal(0)"),
    ("typescript", "@Input({ alias: ')' }) @Two a = f(g(0))"), ("java", "@Column int a;"), ("c_sharp", "[Key] int a;"), ("javascript", "#a = 1;"), ("typescript", "[a] = list[0]"),
])
def test_a_field_with_a_decorator_or_a_private_one_counts(language, field):
    head, a, b, end = "class C {\n", f"  {field}\n", "  int b;\n" if language in ("java", "c_sharp") else "  b = 1;\n", "}\n"
    fault = _misplaced_member(head + a + b + end, head + a + b + a + end, head + b + a + end, language)
    assert "would be there twice" in fault


@BOTH
def test_a_field_with_a_new_value_is_written_once(tmp_path, edit):
    """Both calls would run, the old one first."""
    original = "class C:\n    x = load_old()\n    fb = 1\n"
    snippet = "class C:\n    fc = 1\n    fb = 1\n    x = load_new()\n"
    assert edit(tmp_path, original, snippet, "python", "py") == snippet


@pytest.mark.parametrize(("language", "old", "new"), [
    ("python", "x: int = 1", "x: str = 'a'"), ("java", "private int x = 1;", "private int x = 2;"),
    ("typescript", "readonly x?: number = 1", "readonly x?: string = f(0)"), ("javascript", "#x = 1", "#x = 2"),
    ("kotlin", "val x: Int = 1", "val x: Int = 2"), ("ruby", "X = 1", "X = 2"), ("typescript", "@Input() x = 1", "@Input() x = 2"),
    ("java", "List<String> x = a();", "List<String> x = b();"), ("java", "int[] x = a();", "int[] x = b();"),
    ("java", "int x = 1;", "long x = 2;"), ("java", "@Column(name = \"y\") int x;", "@Column(name = \"z\") int x;"),
    ("cpp", "std::string x = \"a\";", "std::string x = \"b\";"), ("c_sharp", "[Key] public List<int> x = a();", "public List<int> x = b();"),
    ("c_sharp", "int X { get; set; } = 1;", "int X { get; } = 2;"), ("swift", "var x: Int = 1", "let x: Int = 2"), ("scala", "val x: Int = 1", "val x: Long = 2"),
])
def test_a_field_is_compared_by_its_name(language, old, new):
    head, end = {"python": ("class C:\n", ""), "ruby": ("class C\n", "end\n")}.get(language, ("class C {\n", "}\n"))
    old, new = f"  {old}\n", f"  {new}\n"
    assert "would be there twice" in _misplaced_member(head + old + end, head + new + old + end, head + new + end, language)


@pytest.mark.parametrize(("language", "one", "two"), [
    ("cpp", "std::string x;", "std::string y;"), ("java", "@Column(name = \"n\") List<Map<A, B>> x;", "@Column(name = \"n\") List<Map<A, B>> y;"),
    ("typescript", "static x: string = 'a'", "static y: string = 'a'"), ("typescript", "[x] = 1;", "[y] = 1;"), ("c_sharp", "[K(N = 1)] int x;", "[K(N = 1)] int y;"),
    ("python", "x: dict[str, int] = {}", "y: dict[str, int] = {}"), ("python", "register(x)", "track(x)"), ("python", "a[0] = 1", "b[0] = 1"), ("ruby", "attr :x", "attr :y"), ("ruby", "attr(:x)", "attr(:y)"),
    ("java", "int x, a;", "int y, a;"), ("rust", "x: Vec<u8>,", "y: Vec<u8>,"),
])
def test_two_fields_of_one_kind_are_no_double(language, one, two):
    head, end = {"python": ("class C:\n", ""), "ruby": ("class C\n", "end\n"), "rust": ("struct C {\n", "}\n"), "cpp": ("class C {\n", "};\n")}.get(language, ("class C {\n", "}\n"))
    one, two = f"  {one}\n", f"  {two}\n"
    assert _misplaced_member(head + one + end, head + one + two + end, head + two + end, language) is None
    assert "would be there twice" in _misplaced_member(head + one + end, head + one + two + one + end, head + two + one + end, language)


@pytest.mark.parametrize("comma", [",", ""])
def test_a_line_of_a_call_is_no_field(comma):
    head = "class C:\n"
    one, two = (f"    {name} = f(\n        retries={n}{comma}\n    )\n" for name, n in (("a", 3), ("b", 5)))
    assert _misplaced_member(head + one, head + one + two, head + two, "python") is None


@pytest.mark.parametrize(("language", "line"), [
    ("typescript", "@Input()"), ("typescript", "@Get(path('/a'))"), ("typescript", "@a.b @c(1)"), ("typescript", "// about a"),
    ("typescript", "/** about a */"), ("java", "@Column"), ("c_sharp", "[Key]"), ("c_sharp", "[Key(a[0])]"), ("cpp", "public:"),
    ("python", "# about a"), ("rust", "#[serde(default)]"),
])
def test_a_line_that_can_stand_before_each_member_does_not_count(language, line):
    head, end = {"python": ("class C:\n", ""), "cpp": ("class C {\n", "};\n"), "rust": ("struct C {\n", "}\n")}.get(language, ("class C {\n", "}\n"))
    field = {"python": "{} = 1", "typescript": "{} = 1", "rust": "{}: i32,"}.get(language, "int {};")
    a, b = (f"  {line}\n  {field.format(name)}\n" for name in "ab")
    assert _misplaced_member(head + a + end, head + a + b + end, head + b + end, language) is None
    assert "would be there twice" in _misplaced_member(head + a + end, head + a + a + end, head + a + end, language)


def test_the_refusal_of_a_snippet_with_a_method_names_the_member(tmp_path):
    """Beside a changed method a keep-marker would keep the old lines of that method."""
    original = "class C:\n    def a(self):\n        return 1\n    def b(self):\n        return 2\n    fb = 1\n"
    snippet = "class C:\n    fc = 1\n    fb = 1\n    def a(self):\n        return 9\n"
    with pytest.raises(ValueError, match="with 'C.a' as the target") as info:
        _command(tmp_path, original, snippet, "python", "py")
    assert "keep-marker" not in str(info.value)
    path = tmp_path / "b.py"
    path.write_text(original, encoding="utf-8")
    done = subprocess.run(
        [sys.executable, "-m", "fastedit", "edit", str(path), "--replace", "C.a", "--snippet", "-"],
        input="def a(self):\n    return 9\n", capture_output=True, text=True, timeout=ENOUGH_TIME, check=False,
    )
    assert done.returncode == 0, done.stderr
    assert path.read_text(encoding="utf-8") == original.replace("return 1", "return 9")


@pytest.mark.parametrize(("snippet", "advice"), [
    ("class C:\n    def z(self):\n        return 3\n    fc = 1\n    fb = 1\n    def a(self):\n        return 9\n", "with 'C.a' as the target"),
    ("class C:\n    fc = 1\n    class On:\n        def m(self):\n            return 5\n    fb = 1\n    fa = 1\n", "change one member at a time."),
], ids=["a new method first", "only a method of a new nested class"])
def test_the_refusal_names_only_a_member_of_the_file(snippet, advice):
    original = "class C:\n    fa = 1\n    def a(self):\n        return 1\n    def b(self):\n        return 2\n    fb = 1\n"
    nodes = get_ast_map_from_source(original, "a.py", "python")
    with pytest.raises(ValueError, match="cannot be merged into 'C', because of a reason") as info:
        _refuse_lost_methods(
            nodes[0], nodes, snippet, "a.py", "python", original=original, discarded="of a reason",
        )
    assert advice in str(info.value)


@BOTH
def test_the_keep_marker_works_in_a_nested_class(tmp_path, edit):
    original = "class C:\n    class In:\n        g = 1\n        def m(self):\n            return 5\n"
    with pytest.raises(ValueError, match="put a keep-marker in its place"):
        edit(tmp_path, original, "class C:\n    fc = 1\n    class In:\n        g = 1\n    fa = 1\n", "python", "py")
    marked = "class C:\n    fc = 1\n    class In:\n        g = 1\n        # ... existing code ...\n    fa = 1\n"
    expected = original.replace("class C:\n", "class C:\n    fc = 1\n") + "    fa = 1\n"
    assert edit(tmp_path, original, marked, "python", "py") == expected


@BOTH
def test_the_refusal_gives_the_reason_and_a_way_that_works(tmp_path, edit):
    original = "class C:\n    fa = 1\n    def b(self):\n        return 2\n    fb = 1\n"
    snippet = "class C:\n    fc = 1\n    fb = 1\n    fa = 1\n"
    with pytest.raises(ValueError, match="because 'fa' would be there twice.*leaves out C.b.*put a keep-marker") as info:
        edit(tmp_path, original, snippet, "python", "py")
    assert "preserve_siblings" not in str(info.value)
    marked = "class C:\n    fc = 1\n    # ... existing code ...\n    fb = 1\n"
    merged = edit(tmp_path, original, marked, "python", "py")
    assert "def b(self):" in merged
    assert merged.count("fa = 1") == 1


@BOTH
def test_a_discarded_merge_with_a_nested_class_does_not_go_to_the_model(tmp_path, edit):
    original = "class C:\n    fa = 1\n    fb = 1\n"
    snippet = "class C:\n    fc = 1\n    fb = 1\n    class In:\n        g = 1\n    fa = 1\n"
    assert edit(tmp_path, original, snippet, "python", "py") == snippet
