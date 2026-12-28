"""Issue 136: a moved symbol lands between its new neighbours, with their blank lines, or the move is refused."""

from __future__ import annotations

import itertools
import subprocess
import sys

import pytest
from time_limit import ENOUGH_TIME

from fastedit.inference.symbols import move_symbol

FORMATS = {
    "py": ("python", "def {}():\n    return 1\n", "\n\n"), "js": ("javascript", "function {}() {{\n  return 1;\n}}\n", "\n"),
    "toml": ("toml", "[{}]\nx = 1\n", "\n"), "md": ("markdown", "# {}\n\ntext\n", "\n"), "css": ("css", "{} {{\n  x: 1;\n}}\n", "\n"),
}
NAMES = ("aaa", "bbb", "ccc")
CLASS = (
    "class K:\n    def go(self):\n        return 1\n\n    def on(self):\n        return 2\n\n    def up(self):\n        return 3\n\n\n"
    "class L:\n    def do(self):\n        return 4\n\n    def be(self):\n        return 5\n"
)


def _move(tmp_path, source, symbol, after, ext="py"):
    path = tmp_path / f"a.{ext}"
    path.write_bytes(source.encode())
    return move_symbol(str(path), symbol, after, FORMATS[ext][0])


@pytest.mark.parametrize("final_line_end", [True, False])
@pytest.mark.parametrize("packed", [False, True])
@pytest.mark.parametrize("ext", FORMATS)
def test_the_file_is_as_if_written_in_the_new_order(tmp_path, ext, packed, final_line_end):
    _, form, gap = FORMATS[ext]
    if packed and ext == "md":
        pytest.skip("a Markdown section always has a blank line in it")

    def text(names):
        joined = ("" if packed else gap).join(form.format(name) for name in names)
        return joined if final_line_end else joined.rstrip("\n")

    for symbol, after in itertools.permutations(NAMES, 2):
        order = [name for name in NAMES if name != symbol]
        order.insert(order.index(after) + 1, symbol)
        result = _move(tmp_path, text(NAMES), symbol, after, ext)
        assert result.merged_code == text(order)
        assert symbol in result.merged_code.splitlines()[result.new_lines[0] - 1]


@pytest.mark.parametrize(("symbol", "after", "expected"), [
    ("K.up", "K.go", CLASS.replace("    def on(self):\n        return 2\n\n    def up(self):\n        return 3\n", "    def up(self):\n        return 3\n\n    def on(self):\n        return 2\n")),
    ("K.go", "L.be", CLASS.replace("    def go(self):\n        return 1\n\n", "") + "\n    def go(self):\n        return 1\n"),
    ("K", "L", CLASS[CLASS.index("class L"):] + "\n\n" + CLASS[:CLASS.index("\n\nclass L")]),
], ids=["last method of its class", "into another class", "class"])
def test_members_and_classes_keep_the_gaps_of_their_place(tmp_path, symbol, after, expected):
    assert _move(tmp_path, CLASS, symbol, after).merged_code == expected


def test_the_gap_comes_from_the_new_neighbours_also_below_the_last_one(tmp_path):
    """The review of pull request 148: `K` has one blank line between its methods, `L` has two."""
    source = CLASS.replace("        return 4\n\n", "        return 4\n\n\n")
    assert _move(tmp_path, source, "K.go", "L.be").merged_code.endswith("        return 5\n\n\n    def go(self):\n        return 1\n")


@pytest.mark.parametrize("before", [
    "def a():\n    return 1\n\n\n# about c\n", "def a():\n    return 1\nregister(a)\n\n\n", "def a():\n    return 1\n# end of a\n\n\n# about c\n",
    "import os\n\n\n", "def a():\n    return 1\nregister(a)\n",
], ids=["comment above the target", "call below the one before", "both", "only an import", "no blank line at all"])
def test_lines_between_the_neighbours_do_not_glue_the_two_together(tmp_path, before):
    b, c = "def b():\n    return 2\n", "def c():\n    return 3\n"
    assert _move(tmp_path, f"{b}\n\n{before}{c}", "b", "c").merged_code == f"{before}{c}\n\n{b}"


def test_blank_lines_inside_the_moved_symbol_are_no_gap(tmp_path):
    a, b, c = "def a():\n    return 1\n", "def b():\n    x = 1\n\n\n\n    return x\n", "def c():\n    return 3\n"
    assert _move(tmp_path, f"{a}\n{b}\n{c}", "b", "c").merged_code == f"{a}\n{c}\n{b}"


def test_blank_lines_inside_a_statement_are_no_gap(tmp_path):
    a, b, text, c = "def a():\n    return 1\n", "def b():\n    return 2\n", 'TEXT = """x\n\n\n\n\ny"""\n', "def c():\n    return 3\n"
    assert _move(tmp_path, f"{b}\n\n{a}\n\n{text}\n\n{c}", "b", "c").merged_code == f"{a}\n\n{text}\n\n{c}\n\n{b}"


@pytest.mark.parametrize("rest", ["print(os.getcwd())\n\n\ndef b():\n    return 2\n", "def b():\n    return 2\n\n\ndef c():\n    return 3\n"])
def test_the_import_block_is_not_moved_below_the_code(tmp_path, rest):
    with pytest.raises(ValueError, match="would not stand beside"):
        _move(tmp_path, f"import os\n\n{rest}", "imports", "b")


def test_blocks_with_the_same_names_inside_can_be_moved(tmp_path):
    """The review of pull request 148: the second `it("same")` is called `it:same#2`, whichever it is."""
    one, two = (f'describe("{name}", () => {{\n  it("same", () => {{\n    {name}();\n  }});\n}});\n' for name in ("one", "two"))
    path = tmp_path / "a.test.js"
    path.write_text(f"{one}\n{two}")
    assert move_symbol(str(path), "describe:one", "describe:two", "javascript").merged_code == f"{two}\n{one}"


@pytest.mark.parametrize(("source", "symbol", "after", "reason"), [
    (CLASS, "K.on", "K", "their indentation differs"), (CLASS + "\n\ndef last():\n    return 6\n", "K.go", "last", "their indentation differs"),
    (CLASS, "K", "K.go", "is a part of it"), ("if X:\n    def f():\n        return 1\n\n\ndef g():\n    return 2\n", "f", "g", "their indentation differs"),
    ("class K:\n    def go(self):\n        return 1\n\n    if X:\n        y = 1\n\n        def on(self):\n            return 2\n", "K.on", "K.go", "their indentation differs"),
    ("if X:\n    y = 1\n\n    def f():\n        return 1\n\n\nclass K:\n    def go(self):\n        return 2\n", "f", "K.go", "would not stand beside"),
    ("if X:\n    def f():\n        return 1\n\n    register(f)\n\n\ndef g():\n    return 2\n", "g", "f", "their indentation differs"),
    ("class K:\n    if X:\n        def on(self):\n            return 1\n\n        y = 1\n\n    def go(self):\n        return 2\n", "K.go", "K.on", "their indentation differs"),
], ids=["method after its class", "method after a function", "class after its method", "function in an if block", "method in an if block of its class", "function in an if block after a method", "function above a statement", "method above a statement"])
def test_a_move_that_changes_the_meaning_is_refused_and_writes_nothing(tmp_path, monkeypatch, source, symbol, after, reason):
    monkeypatch.setenv("FASTEDIT_BACKUP_DIR", str(tmp_path / "backups"))
    path = tmp_path / "a.py"
    path.write_text(source)
    done = subprocess.run(
        [sys.executable, "-m", "fastedit", "move", str(path), symbol, "--after", after], capture_output=True, text=True, timeout=ENOUGH_TIME, check=False,
    )
    assert done.returncode == 1
    assert reason in done.stderr
    assert path.read_text() == source


def test_a_section_does_not_take_the_next_one(tmp_path):
    """`# A` after `## One` would become the parent of `## Two`."""
    with pytest.raises(ValueError, match="would not stand beside"):
        _move(tmp_path, "# T\n\n## One\n\n1\n\n## Two\n\n2\n\n# A\n\n3\n", "A", "One", "md")


def test_a_section_is_not_moved_into_itself(tmp_path):
    with pytest.raises(ValueError, match="is a part of it"):
        _move(tmp_path, "# T\n\n## One\n\n1\n\n## Two\n\n2\n", "T", "One", "md")


def test_the_advice_of_the_refusal_works(tmp_path, monkeypatch):
    """In this order: with two functions `last` in the file, `delete` cannot tell which one is meant."""
    monkeypatch.setenv("FASTEDIT_BACKUP_DIR", str(tmp_path / "backups"))
    path = tmp_path / "a.py"
    path.write_text("class K:\n    def go(self):\n        return 1\n\n\ndef last(self):\n    return 3\n")
    for args in (["delete", str(path), "last"], ["edit", str(path), "--after", "K.go", "--snippet", "def last(self):\n    return 3"]):
        done = subprocess.run([sys.executable, "-m", "fastedit", *args], capture_output=True, text=True, timeout=ENOUGH_TIME, check=False)
        assert done.returncode == 0, done.stderr
    # The blank lines that delete leaves at the end of the file are issue 144.
    assert path.read_text().rstrip("\n") == "class K:\n    def go(self):\n        return 1\n\n    def last(self):\n        return 3"
