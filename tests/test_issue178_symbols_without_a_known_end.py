"""Issue 178: a symbol whose end is not known is not taken for one line.

`tldr` gives the line of the name as the last line in files that it reads as
text. edit, delete and move wrote a broken file from that, with exit code 0.
"""

from __future__ import annotations

import shutil
import subprocess
import sys

import pytest
from time_limit import ENOUGH_TIME

needs_tldr = pytest.mark.skipif(shutil.which("tldr") is None, reason="needs tldr")
GRAPHQL = "type A {\n  x: Int\n}\n\ntype B {\n  y: Int\n}\n"
MAKE = "all: b\n\techo a\n\nb:\n\techo b\n"
INI = "[a]\nx = 1\ny = 2\n\n[b]\nz = 3\nw = 4\n  5\n"
PROPERTIES = "A=1\nB=2 \\\n  3\nC=4\n"


@pytest.fixture
def run(tmp_path, monkeypatch):
    for name in ("FASTEDIT_BACKUP_DIR", "FASTEDIT_HUB_DIR", "FASTEDIT_MODEL_PATH"):
        monkeypatch.setenv(name, str(tmp_path / name.lower()))

    def fastedit(name: str, text: str, command: str, *arguments: str):
        path = tmp_path / name
        path.write_text(text)
        done = subprocess.run(
            [sys.executable, "-m", "fastedit", command, str(path), *arguments],
            capture_output=True, text=True, timeout=ENOUGH_TIME, check=False,
        )
        return done, path.read_text()
    return fastedit


@needs_tldr
@pytest.mark.parametrize("command", ["edit", "delete", "move"])
@pytest.mark.parametrize(("name", "text", "symbol", "other", "line"), [
    ("a.ini", INI, "a", "b", 1),
    ("a.ini", INI, "w", "z", 7), ("a.properties", PROPERTIES, "B", "C", 2),
    ("a.properties", 'A="1\n2"\nC=4\n', "A", "C", 1), ("a.properties", "A='it\n2'\nC=4\n", "A", "C", 1),
    ("a.ini", "[s]\nA = 1\n\n  2\nC = 4\n", "A", "C", 2), ("a.ini", "[s]\nA = 1\n; c\n  2\nC = 4\n", "A", "C", 2),
    ("a.ini", '[s]\nA = """1\n2"""\nC = 4\n', "A", "C", 2),
], ids=["ini section", "ini value on two lines", "backslash", "double quote", "single quote", "a blank line in the value", "a comment in the value", "three quotes"])
def test_a_symbol_without_a_known_end_is_refused(run, command, name, text, symbol, other, line):
    arguments = {"edit": ["--replace", symbol, "--snippet", f"{symbol} new\n"], "delete": [symbol], "move": [symbol, "--after", other]}
    done, after = run(name, text, command, *arguments[command])
    assert (done.returncode, after) == (1, text)
    assert f"'{symbol}' ends in this type of file; it starts at line {line}" in done.stderr
    assert "--lines FROM:TO" in done.stderr


@needs_tldr
@pytest.mark.parametrize(("name", "text", "symbol", "snippet", "expected"), [
    ("a.ini", INI, "x", "x = 9", INI.replace("x = 1", "x = 9")), ("a.properties", PROPERTIES, "A", "A=9", PROPERTIES.replace("A=1", "A=9")),
    ("a.ini", "[s]\nt = Don't panic\ny = 2\n", "t", "t = Do", "[s]\nt = Do\ny = 2\n"),
    ("a.properties", "A=\"it's\" # x\nB=2\n", "A", "A=1", "A=1\nB=2\n"),
    ("a.ini", "[s]\nA = 1\n; c\n\nC = 4\n", "A", "A = 2", "[s]\nA = 2\n; c\n\nC = 4\n"),
], ids=["ini", "properties", "apostrophe", "closed quote", "a comment below"])
def test_a_key_on_one_line_is_still_replaced_and_deleted(run, name, text, symbol, snippet, expected):
    done, after = run(name, text, "edit", "--replace", symbol, "--snippet", snippet)
    assert (done.returncode, after) == (0, expected), done.stderr
    done, after = run(name, text, "delete", symbol)
    assert (done.returncode, after) == (0, expected.replace(snippet + "\n", "")), done.stderr


def test_an_mdx_section_is_a_markdown_section(run):
    text = 'import X from "x"\n\n## A\n\nold\n\n<X a="1" />\n\n## B\n\nbee\n'
    done, after = run("a.mdx", text, "edit", "--replace", "A", "--snippet", '## A\n\nnew\n\n<X a="1" />\n')
    assert (done.returncode, after) == (0, text.replace("old", "new")), done.stderr
    done, after = run("a.mdx", text, "delete", "A")
    assert (done.returncode, after) == (0, 'import X from "x"\n\n## B\n\nbee\n'), done.stderr


@pytest.mark.parametrize(("command", "arguments", "expected"), [
    ("edit", ["--replace", "A", "--snippet", "type A {\n  z: Int\n}\n"], GRAPHQL.replace("x: Int", "z: Int")),
    ("delete", ["A"], "type B {\n  y: Int\n}\n"), ("move", ["A", "--after", "B"], "type B {\n  y: Int\n}\n\ntype A {\n  x: Int\n}\n"),
])
def test_a_graphql_type_has_a_known_end_with_its_grammar(run, command, arguments, expected):
    """It was refused like the types of file above until issue 198."""
    pytest.importorskip("tree_sitter_graphql")
    done, after = run("a.graphql", GRAPHQL, command, *arguments)
    assert (done.returncode, after) == (0, expected), done.stderr


@pytest.mark.parametrize(("command", "arguments", "expected"), [
    ("edit", ["--replace", "all", "--snippet", "all: b\n\techo c\n"], MAKE.replace("echo a", "echo c")),
    ("delete", ["all"], "b:\n\techo b\n"), ("move", ["all", "--after", "b"], "b:\n\techo b\n\nall: b\n\techo a\n"),
])
def test_a_make_rule_has_a_known_end_with_its_grammar(run, command, arguments, expected):
    """It was refused like the types of file above until issue 198."""
    pytest.importorskip("tree_sitter_make")
    done, after = run("Makefile", MAKE, command, *arguments)
    assert (done.returncode, after) == (0, expected), done.stderr
