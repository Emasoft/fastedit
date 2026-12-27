"""Issue 214: a method moved to another file does not end up outside of any class."""
import pytest

from fastedit.inference.move_to_file import move_to_file

METHODS = {
    "py": ("class C:\n    def a(self):\n        return 1\n\n    def z(self):\n        return 1\n", "x = 1\n"),
    "java": ("class C {\n    int a() { return 1; }\n\n    int z() { return 1; }\n}\n", "class D {\n}\n"),
    "kt": ("class C {\n    fun a() = 1\n\n    fun z() = 1\n}\n", "val x = 1\n"),
    "rb": ("class C\n  def a\n    1\n  end\n\n  def z\n    1\n  end\nend\n", "x = 1\n"),
    "ex": ("defmodule C do\n  def a(x) do\n    x\n  end\n\n  def z(x) do\n    x\n  end\nend\n", "defmodule D do\nend\n"),
    "js": ("class C {\n  a() { return 1; }\n\n  z() { return 1; }\n}\n", "let x = 1;\n"),
}


@pytest.fixture
def move(tmp_path, monkeypatch):
    monkeypatch.setenv("FASTEDIT_BACKUP_DIR", str(tmp_path / "backups"))
    root = tmp_path / "project"
    root.mkdir()

    def run(extension, source, target, symbol, after=None):
        (root / f"s.{extension}").write_text(source)
        (root / f"t.{extension}").write_text(target)
        try:
            move_to_file(symbol, str(root / f"s.{extension}"), str(root / f"t.{extension}"), after, root)
        finally:
            run.now = tuple((root / f"{name}.{extension}").read_text() for name in "st")
        return run.now

    return run


@pytest.mark.parametrize("extension", METHODS)
def test_a_method_does_not_leave_its_class_for_nothing(move, extension):
    source, target = METHODS[extension]
    with pytest.raises(ValueError, match="No file was changed"):
        move(extension, source, target, "C.a")
    assert move.now == (source, target)


def test_a_method_goes_into_another_class(move):
    source, target = METHODS["py"][0], "class D:\n    def q(self):\n        return 2\n"
    left, text = move("py", source, target, "C.a", "D.q")
    assert text.startswith(target + "\n    def a(self):\n        return 1\n")
    assert "def a" not in left


def test_a_function_and_a_class_and_a_nested_class_still_go_to_the_end(move):
    assert move("py", "def a():\n    return 1\n\n\ny = 1\n", "x = 1\n", "a")[1].startswith("x = 1\n")
    nested = "class C {\n    class Inner {\n    }\n\n    int z() { return 1; }\n}\n"
    assert "class Inner {" in move("java", nested, "class D {\n}\n", "C.Inner")[1]
    assert "class C" in move("py", METHODS["py"][0] + "\n\ny = 1\n", "x = 1\n", "C")[1]


def test_a_nested_python_class_keeps_its_indentation_and_is_refused(move):
    source, target = "class C:\n    class Inner:\n        y = 1\n\n    def z(self):\n        return 1\n", "x = 1\n"
    with pytest.raises(ValueError, match="No file was changed"):
        move("py", source, target, "C.Inner")
    assert move.now == (source, target)


def test_the_message_helps_when_the_class_is_empty(move):
    with pytest.raises(ValueError, match="When it has none, write the first line of the class and the method below it"):
        move("java", *METHODS["java"], "C.a")


def test_a_function_beside_a_method_of_its_name_still_goes_to_the_end(move):
    source = METHODS["py"][0] + "\n\ndef a():\n    return 2\n"
    left, text = move("py", source, "x = 1\n", "a@top")
    assert text.rstrip() == "x = 1\n\ndef a():\n    return 2"
    assert left.rstrip() == METHODS["py"][0].rstrip()
    with pytest.raises(ValueError, match="outside of any class"):
        move("py", source, "x = 1\n", "C.a")
