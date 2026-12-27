"""Issue 217: a move that would leave a block of the source without a statement is refused, as `delete` and `move` do."""
import pytest

from fastedit.inference.move_to_file import move_to_file

TARGET = "class D:\n    def q(self):\n        return 2\n"
ONLY = "class C:\n    def a(self):\n        return 1\n"


@pytest.fixture
def move(tmp_path):
    root = tmp_path / "project"
    root.mkdir()

    def run(source, target=TARGET, symbol="C.a", after="D.q", extension="py", **options):
        files = [root / f"{name}.{extension}" for name in "st"]
        for file, text in zip(files, (source, target), strict=True):
            file.write_text(text)
        try:
            move_to_file(symbol, str(files[0]), str(files[1]), after, root, **options)
        finally:
            run.now = tuple(file.read_text() for file in files)
        return run.now

    return run


@pytest.mark.parametrize("options", [{}, {"dry_run": True}])
@pytest.mark.parametrize("source", [
    ONLY + "\n\ny = 1\n", ONLY, "class C:\n    # Why.\n\n    def a(self):\n        return 1\n\n\ny = 1\n",
], ids=["code below", "end of the file", "a comment stays"])
def test_the_only_method_of_a_class_stays(move, source, options):
    with pytest.raises(ValueError, match="s.py would not be valid code without 'C.a'. No file was changed") as refused:
        move(source, **options)
    assert "`pass` in Python, or move the whole class" in str(refused.value)
    assert move.now == (source, TARGET)


@pytest.mark.parametrize("beside", ["    pass\n\n", '    """What it is."""\n\n', "    x = 1\n\n"])
def test_the_only_method_leaves_a_class_with_another_statement(move, beside):
    source, target = move("class C:\n" + beside + "    def a(self):\n        return 1\n\n\ny = 1\n")
    assert "def a" not in source
    assert "def a" in target


def test_a_whole_class_leaves(move):
    source, target = move(ONLY + "\n\ny = 1\n", symbol="C", after=None)
    assert source.strip() == "y = 1"
    assert "class C:" in target


def test_an_empty_class_is_no_fault_where_a_brace_closes_it(move):
    source, target = move(
        "class C {\n    int a() { return 1; }\n}\n", "class D {\n    int q() { return 2; }\n}\n", extension="java",
    )
    assert "int a()" not in source
    assert "int a()" in target


def test_a_source_that_did_not_parse_before_is_no_reason(move):
    """What was broken already is not the fault of the move."""
    source, _target = move("x = (\n\n\n" + ONLY + "\n\ny = 1\n")
    assert "def a" not in source
