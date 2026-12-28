"""Issues 137 and 171: the snippet of a replace that holds a second symbol.

One the file has already was written twice, with exit code 0; it is refused with
its name. A new one is written, also when it has a documentation comment.
"""

from __future__ import annotations

import json
import subprocess
import sys

import pytest
from time_limit import ENOUGH_TIME

from fastedit.inference.chunked_merge import chunked_merge
from fastedit.inference.symbols import BatchEdit, batch_chunked_merge

TOML = "[a]\nx = 1\n\n# about b\n[b]\ny = 2\n"
YAML = "a:\n  x: 1\nb:\n  y: 2\n"
MARKDOWN = "## A\n\nold\n\n## B\n\nbee\n"
CSS = "a {\n  x: 1;\n}\nb {\n  y: 2;\n}\n"
HTML = '<div id="a">\n  x\n</div>\n<div id="b">\n  y\n</div>\n'
SQL = "CREATE TABLE a (x int);\nCREATE TABLE b (x int);\n"
METHODS = "class K {\n  a() {\n    return 1;\n  }\n  b() {\n    return 2;\n  }\n}\n"
GO = "package p\n\nfunc a() {\n\tx()\n}\n\nfunc b() {\n\ty()\n}\n"
DOCUMENTED = (
    "/** First. */\nexport function a(): number {\n  return 1;\n}\n\n"
    "/** Second. */\nexport function b(): number {\n  return 2;\n}\n"
)
ELIXIR = 'defmodule M do\n  @doc "one"\n  def a, do: 1\nend\n'

# name of the file, target, kind and name of the second symbol, the file, the snippet
REFUSED = {
    "toml": ("a.toml", "a", "table 'b'", TOML, "[a]\nx = 9\n\n# about b\n[b]\ny = 2\n"),
    "toml, changed": ("a.toml", "a", "table 'b'", TOML, "[a]\nx = 9\n\n[b]\ny = 3\n"),
    "toml, CRLF": ("a.toml", "a", "table 'b'", TOML.replace("\n", "\r\n"), "[a]\nx = 9\n\n[b]\ny = 2\n"),
    "toml, a nested table": ("a.toml", "a", "table 'a.b'", "[a]\nx = 1\n\n[a.b]\ny = 2\n", "[a]\nx = 9\n\n[a.b]\ny = 2\n"),
    "toml, an element of another array": (
        "a.toml", "a", "table 'c'", "[a]\nx = 1\n\n[[c]]\ny = 1\n\n[[c]]\ny = 2\n", "[a]\nx = 9\n\n[[c]]\ny = 1\n",
    ),
    "toml, after a keep-marker": (
        "a.toml", "a", "table 'b'", TOML, "[a]\nz = 3\n# ... existing code ...\n[b]\ny = 2\n",
    ),
    "toml, without the first line": ("a.toml", "a", "table 'b'", TOML, "x = 9\n\n[b]\ny = 2\n"),
    "yaml": ("a.yaml", "a", "key 'b'", YAML, "a:\n  x: 9\nb:\n  y: 2\n"),
    "yaml, nested keys": (
        "a.yaml", "a", "key 'b'", "r:\n  a:\n    x: 1\n  b:\n    y: 2\n", "a:\n  x: 9\nb:\n  y: 2\n",
    ),
    "json": ("a.json", "a", "key 'b'", '{\n  "a": 1,\n  "b": 2\n}\n', '"a": 9,\n"b": 2,\n'),
    "markdown": ("a.md", "A", "section 'B'", MARKDOWN, "## A\n\nnew\n\n## B\n\nbee\n"),
    "css": ("a.css", "a", "rule 'b'", CSS, CSS.replace("x: 1", "x: 9")),
    "html": ("a.html", "a", "element 'b'", HTML, HTML.replace("  x", "  z")),
    "sql": ("a.sql", "a", "table 'b'", SQL, SQL.replace("a (x", "a (y")),
    "a method": ("a.ts", "K.a", "method 'b'", METHODS, "a() {\n  return 9;\n}\nb() {\n  return 3;\n}\n"),
    "a function": ("a.go", "a", "function 'b'", GO, "func a() {\n\tz()\n}\n\nfunc b() {\n\tz()\n}\n"),
    "a documented function": (
        "a.ts", "a", "function 'b'", DOCUMENTED, DOCUMENTED.replace("return 1", "return 9"),
    ),
}
NEW = {
    "toml": ("a.toml", "a", "[a]\nx = 1\n\n[b]\ny = 2\n", "[a]\nx = 9\n\n[c]\nz = 3\n", "[a]\nx = 9\n\n[c]\nz = 3\n\n[b]\ny = 2\n"),
    "toml, a nested table": (
        "a.toml", "a", "[a]\nx = 1\n\n[b]\ny = 2\n", "[a]\nx = 9\n\n[a.b]\nz = 3\n",
        "[a]\nx = 9\n\n[a.b]\nz = 3\n\n[b]\ny = 2\n",
    ),
    "toml, one more element": (
        "a.toml", "a", "[[a]]\nx = 1\n", "[[a]]\nx = 1\n\n[[a]]\nx = 2\n", "[[a]]\nx = 1\n\n[[a]]\nx = 2\n",
    ),
    "yaml": ("a.yaml", "a", YAML, "a:\n  x: 9\nc:\n  z: 3\n", "a:\n  x: 9\nc:\n  z: 3\nb:\n  y: 2\n"),
    "yaml, a nested key with the name of the next one": (
        "a.yaml", "a", YAML, "a:\n  x: 9\n  b: 3\n", "a:\n  x: 9\n  b: 3\nb:\n  y: 2\n",
    ),
    "markdown, a subsection": (
        "a.md", "A", MARKDOWN, "## A\n\nnew\n\n### B\n\ns\n", "## A\n\nnew\n\n### B\n\ns\n\n## B\n\nbee\n",
    ),
    "an overload": (
        "K.java", "K.f", "class K {\n  int f(int a) { return 1; }\n  int g() { return 2; }\n}\n",
        "int f(int a) { return 9; }\nint f(String a) { return 2; }\n",
        "class K {\n  int f(int a) { return 9; }\n  int f(String a) { return 2; }\n  int g() { return 2; }\n}\n",
    ),
    "a documented function": (
        "a.ts", "b", DOCUMENTED,
        "/** Second. */\nexport function b(): number {\n  return 3;\n}\n\n/** Third. */\nexport function c(): number {\n  return 4;\n}\n",
        DOCUMENTED.replace("return 2", "return 3") + "\n/** Third. */\nexport function c(): number {\n  return 4;\n}\n",
    ),
    "a documented method": (
        "a.ts", "K.a", "class K {\n  /** One. */\n  a() {\n    return 1;\n  }\n}\n",
        "/** One, new. */\na() {\n  return 9;\n}\n\n/** Two. */\nb() {\n  return 2;\n}\n",
        "class K {\n  /** One, new. */\n  a() {\n    return 9;\n  }\n\n  /** Two. */\n  b() {\n    return 2;\n  }\n}\n",
    ),
    "a documented elixir function": (
        "a.ex", "a", ELIXIR, '@doc "one"\ndef a, do: 9\n\n@doc "two"\ndef b, do: 2\n',
        'defmodule M do\n  @doc "one"\n  def a, do: 9\n\n  @doc "two"\n  def b, do: 2\nend\n',
    ),
}
LANGUAGES = {
    "toml": "toml", "yaml": "yaml", "json": "json", "md": "markdown", "css": "css", "html": "html", "sql": "sql",
    "ts": "typescript", "go": "go", "java": "java", "ex": "elixir",
}


@pytest.fixture
def run(tmp_path):
    """Run one replace on the command line; without a model, so a call of it is an error."""
    def edit(command: str, name: str, target: str, source: str, snippet: str):
        path = tmp_path / name
        path.write_bytes(source.encode())
        args = {
            "edit": ["edit", str(path), "--replace", target, "--snippet-is-literal", "--snippet", snippet],
            "batch-edit": ["batch-edit", str(path), "--edits", json.dumps([{"replace": target, "snippet": snippet}])],
        }[command]
        done = subprocess.run(
            [sys.executable, "-m", "fastedit", *args], capture_output=True, text=True, timeout=ENOUGH_TIME, check=False,
        )
        return done, path.read_bytes().decode()
    return edit


@pytest.fixture(autouse=True)
def _own_folders(tmp_path, monkeypatch):
    for name in ("FASTEDIT_BACKUP_DIR", "FASTEDIT_HUB_DIR", "FASTEDIT_MODEL_PATH"):
        monkeypatch.setenv(name, str(tmp_path / name.lower()))


def _no_model(*_args, **_kwargs):
    raise AssertionError("the model must not be called")


@pytest.mark.parametrize("case", REFUSED)
def test_a_symbol_the_file_has_is_refused_on_the_command_line(run, case):
    name, target, second, source, snippet = REFUSED[case]
    done, text = run("edit", name, target, source, snippet)
    assert (done.returncode, text) == (1, source), done.stderr
    assert f"also holds the {second}, which the file has at line" in done.stderr


@pytest.mark.parametrize("case", [case for case in REFUSED if "function" not in case])
def test_a_symbol_the_file_has_is_refused_in_the_library_and_a_batch(case):
    """For functions these had a refusal of their own, for any second one."""
    name, target, second, source, snippet = REFUSED[case]
    language = LANGUAGES[name.split(".")[1]]
    with pytest.raises(ValueError, match=f"also holds the {second}"):
        chunked_merge(source, snippet, name, _no_model, language=language, replace=target)
    with pytest.raises(ValueError, match=f"also holds the {second}"):
        batch_chunked_merge(source, [BatchEdit(snippet=snippet, replace=target)], name, _no_model, language=language)


def test_a_batch_on_the_command_line_leaves_the_file(run):
    name, target, second, source, snippet = REFUSED["toml"]
    done, text = run("batch-edit", name, target, source, snippet)
    assert (done.returncode != 0, text) == (True, source)
    assert f"also holds the {second}" in done.stderr


@pytest.mark.parametrize(("name", "target", "source", "snippet"), [
    ("a.toml", "a", "[a]\nx = 1\n", "[a]\nx = 9\n\n[a]\nz = 3\n"), ("a.yaml", "a", "a:\n  x: 1\n", "a:\n  x: 9\na:\n  z: 3\n"),
    ("a.md", "A", MARKDOWN, "## A\n\nnew\n\n## A\n\nmore\n"),
], ids=["toml", "yaml", "markdown"])
def test_the_target_twice_in_the_snippet_is_refused(run, name, target, source, snippet):
    done, text = run("edit", name, target, source, snippet)
    assert (done.returncode, text) == (1, source)
    assert f"'{target}' twice" in done.stderr
    with pytest.raises(ValueError, match=f"'{target}' twice"):
        chunked_merge(source, snippet, name, _no_model, language=LANGUAGES[name.split(".")[1]], replace=target)


def test_a_class_edit_that_keeps_its_members_refuses_too():
    source = "class K {\n  a() {}\n}\nclass L {\n  b() {}\n}\n"
    with pytest.raises(ValueError, match="also holds the class 'L'"):
        chunked_merge(
            source, source.replace("a() {}", "a() { x(); }"), "a.ts", _no_model,
            language="typescript", replace="K", preserve_siblings=True,
        )


@pytest.mark.parametrize("case", NEW)
def test_a_new_symbol_is_written(run, case):
    name, target, source, snippet, expected = NEW[case]
    done, text = run("edit", name, target, source, snippet)
    assert (done.returncode, text) == (0, expected), done.stderr


@pytest.mark.parametrize("snippet", [
    "/** Extra. */\n/** Second. */\nexport function b(): number {\n  return 3;\n}\n",
    "/** Second. */\nexport function b(): number {\n  return 3;\n}\n\n/** Nothing follows. */\n",
], ids=["two in a row", "at the end"])
def test_a_documentation_comment_without_its_own_declaration_is_still_refused(run, snippet):
    done, text = run("edit", "a.ts", "b", DOCUMENTED, snippet)
    assert (done.returncode, text) == (1, DOCUMENTED)
    assert "documentation prefix ownership is ambiguous" in done.stderr


@pytest.mark.parametrize(("name", "target", "source", "snippet"), [
    ("a.yaml", "a", "a:\n  x: 1\n  y: 2\n  w: 3\nx: 0\n", "  x: 1\n  z: 9\n  y: 2\n"),
    ("a.md", "A", "## A\n\nfirst\n\nlast\n\n## more\n\nbee\n", "\nfirst\n\nlast\n\n### more\n\nq\n\n"),
    ("a.yaml", "a", "a:\n  x: 1\n  y: 2\n  w: 3\nb:\n  q: 0\n", "x: 1\nb: 9\ny: 2\n"),
    ("a.yaml", "a", "a:\n- name: one\n  run: q\n- name: two\n  run: r\nname: z\n", "- name: one\n  run: q\n- name: new\n  run: s\n- name: two\n  run: r\n"),
], ids=["yaml keys", "a markdown subsection", "yaml keys at the left edge", "a yaml list"])
def test_lines_of_the_body_are_no_second_symbol(run, name, target, source, snippet):
    """The snippet leaves out the first line of the target; its keys and headings lie inside it."""
    done, text = run("edit", name, target, source, snippet)
    assert done.returncode == 0, done.stderr
    assert text.startswith(source.split("\n")[0] + "\n")
    assert all(line.strip() in text for line in snippet.split("\n"))
