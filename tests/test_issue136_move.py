"""Issue 136: a moved symbol lands between its new neighbours, with their blank lines, or the move is refused."""

from __future__ import annotations

import itertools
import subprocess
import sys

import pytest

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


def test_members_with_uneven_indentation_can_be_moved(tmp_path):
    source = "class K {\n  go() {\n    return 1;\n  }\n    on() {\n      return 2;\n    }\n}\n"
    moved = _move(tmp_path, source, "K.go", "K.on", "js").merged_code
    assert moved == "class K {\n    on() {\n      return 2;\n    }\n  go() {\n    return 1;\n  }\n}\n"


@pytest.mark.parametrize(("source", "symbol", "after", "reason"), [
    (CLASS, "K.on", "K", "different levels of indentation"), (CLASS + "\n\ndef last():\n    return 6\n", "K.go", "last", "different levels of indentation"),
    (CLASS, "K", "K.go", "is a part of it"), ("if X:\n    def f():\n        return 1\n\n\ndef g():\n    return 2\n", "f", "g", "different levels of indentation"),
], ids=["method after its class", "method after a function", "class after its method", "function in an if block"])
def test_a_move_that_changes_the_meaning_is_refused_and_writes_nothing(tmp_path, monkeypatch, source, symbol, after, reason):
    monkeypatch.setenv("FASTEDIT_BACKUP_DIR", str(tmp_path / "backups"))
    path = tmp_path / "a.py"
    path.write_text(source)
    done = subprocess.run(
        [sys.executable, "-m", "fastedit", "move", str(path), symbol, "--after", after], capture_output=True, text=True, timeout=120, check=False,
    )
    assert done.returncode == 1
    assert reason in done.stderr
    assert path.read_text() == source


def test_a_section_is_not_moved_into_itself(tmp_path):
    with pytest.raises(ValueError, match="is a part of it"):
        _move(tmp_path, "# T\n\n## One\n\n1\n\n## Two\n\n2\n", "T", "One", "md")


def test_the_advice_of_the_refusal_works(tmp_path, monkeypatch):
    """In this order: with two functions `last` in the file, `delete` cannot tell which one is meant."""
    monkeypatch.setenv("FASTEDIT_BACKUP_DIR", str(tmp_path / "backups"))
    path = tmp_path / "a.py"
    path.write_text("class K:\n    def go(self):\n        return 1\n\n\ndef last(self):\n    return 3\n")
    for args in (["delete", str(path), "last"], ["edit", str(path), "--after", "K.go", "--snippet", "def last(self):\n    return 3"]):
        done = subprocess.run([sys.executable, "-m", "fastedit", *args], capture_output=True, text=True, timeout=120, check=False)
        assert done.returncode == 0, done.stderr
    assert path.read_text().rstrip("\n") == "class K:\n    def go(self):\n        return 1\n\n    def last(self):\n        return 3"
