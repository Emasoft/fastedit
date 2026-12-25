"""Issues 127 and 185: a keep-marker beside a changed or new member of a class, table, key or rule.

The changed member takes the place of the old one, a new one stands beside its neighbour in the snippet, and what the
marker stands for stays. `chunked_merge` (MCP, `batch-edit`, `multi-edit`) and `edit --replace` give the same result.
"""

from __future__ import annotations

import random
import re

import pytest

from fastedit.cli import _try_deterministic_replace
from fastedit.inference.chunked_merge import (
    BatchEdit,
    batch_chunked_merge,
    chunked_merge,
)
from fastedit.split_join import split_lines_keepends

FILES = {
    "python": ("a.py", "# ... existing code ..."), "typescript": ("a.ts", "// ... existing code ..."), "java": ("K.java", "// ... existing code ..."),
    "rust": ("a.rs", "// ... existing code ..."), "yaml": ("a.yaml", "# ... existing code ..."), "toml": ("a.toml", "# ... existing code ..."),
    "kotlin": ("a.kt", "// ... existing code ..."), "swift": ("a.swift", "// ... existing code ..."), "scala": ("a.scala", "// ... existing code ..."),
    "ruby": ("a.rb", "# ... existing code ..."), "php": ("a.php", "// ... existing code ..."), "cpp": ("a.cpp", "// ... existing code ..."),
    "css": ("a.css", "/* ... existing code ... */"), "json": ("a.json", "// ... existing code ..."),
}


def _no_model(*_args, **_kwargs):
    raise AssertionError("the model must not be called")


def _library(language, target, source, snippet):
    return chunked_merge(source, snippet, FILES[language][0], _no_model, language=language, replace=target).merged_code


def _command_line(language, target, source, snippet, tmp_path):
    path = tmp_path / FILES[language][0]
    path.write_text(source, encoding="utf-8")
    result = _try_deterministic_replace(path, source, split_lines_keepends(source), snippet, target, language, None)
    assert result is not None, "it would go to the model"
    return result.merged_code


PY = "class C:\n    def a(self):\n        return 1\n    def b(self):\n        return 2\n    fb = 1\n"
RICH = (
    'class C:\n    """Doc."""\n\n    x: int = 1\n    y = field(default=2)\n\n    def __init__(self):\n        self.a = 1\n        self.b = 2\n\n'
    "    # about go\n    @dec\n    def go(self, n):\n        if n:\n            return 1\n        return 2\n\n"
    "    @property\n    def size(self):\n        return self._s\n\n    @size.setter\n    def size(self, v):\n        self._s = v\n\n"
    "    class In:\n        z = 1\n\n        def f(self):\n            return 1\n"
)
TS = "class C {\n  a() {\n    return 1;\n  }\n  b() {\n    return 2;\n  }\n  fb = 1;\n}\n"
JAVA = "class K {\n  int n = 1;\n\n  K() {\n    n = 2;\n  }\n\n  int f(int a) {\n    return a;\n  }\n\n  int f(String a) {\n    return 1;\n  }\n}\n"
LOOP = "class C:\n    def s(self, v):\n        for x in v:\n            t = x\n            return t\n    def b(self):\n        return 2\n"
PHP = "<?php\nclass K {\n  private $n = 1;\n  function a() {\n    return 1;\n  }\n  function b() {\n    return 2;\n  }\n}\n"
TWINS = "class C:\n    class In(A):\n        def a(self):\n            return 1\n\n    class In(B):\n        def c(self):\n            return 3\n"
RUST = "struct S {\n    a: u8,\n    b: u16\n}\n"
YAML = "a:\n  x: 1\n  y: 2\n  z:\n    k: 1\n    m: 2\nb:\n  x: 4\n"
TOML = "[a]\nx = 1\ny = [\n  1,\n  2,\n]\nz = 3\n\n[b]\nx = 4\n"
CSS = "a {\n  x: 1;\n  y: 2;\n}\n"
JSON = '{\n  "a": {\n    "x": 1,\n    "y": {\n      "k": 1,\n      "m": 2\n    },\n    "z": 3\n  },\n  "b": 4\n}\n'

# name: language, target, source, snippet (… is the marker of the language), (old text, new text) in the source
WRITTEN = {
    "issue 127, snippet 1": ("python", "C", PY, "class C:\n    def a(self):\n        return 9\n    …\n    fb = 1\n    fc = 1\n", [("return 1", "return 9"), ("    fb = 1\n", "    fb = 1\n    fc = 1\n")]),
    "issue 127, snippet 2": ("python", "C", PY, "class C:\n    fc = 1\n    fb = 1\n    def a(self):\n        return 9\n    …\n", [("return 1", "return 9"), ("    fb = 1\n", "    fc = 1\n    fb = 1\n")]),
    "marker above": ("python", "C", PY, "class C:\n    …\n    def b(self):\n        return 9\n", [("return 2", "return 9")]),
    "marker inside the method": ("python", "C", PY, "class C:\n    def a(self):\n        x()\n        …\n    …\n", [("        return 1\n", "        x()\n        return 1\n")]),
    "only the body": ("python", "C", PY, "    def a(self):\n        return 9\n    …\n", [("return 1", "return 9")]),
    "field": ("python", "C", PY, "class C:\n    fb = 9\n    …\n", [("fb = 1", "fb = 9")]),
    "field of another type": ("python", "C", RICH, "class C:\n    x: str = 'a'\n    …\n", [("x: int = 1", "x: str = 'a'")]),
    "new field below a changed one": ("python", "C", RICH, "class C:\n    x: int = 5\n    w = 3\n    …\n", [("    x: int = 1\n", "    x: int = 5\n    w = 3\n")]),
    "decorator and comment": ("python", "C", RICH, "class C:\n    …\n    # about go\n    @dec\n    def go(self, n):\n        return 7\n    …\n", [("        if n:\n            return 1\n        return 2\n", "        return 7\n")]),
    "other signature": ("python", "C", RICH, "class C:\n    …\n    @dec\n    async def go(self, n, m):\n        return 7\n    …\n", [("    def go(self, n):\n        if n:\n            return 1\n        return 2\n", "    async def go(self, n, m):\n        return 7\n")]),
    "setter, not the getter": ("python", "C", RICH, "class C:\n    …\n    @size.setter\n    def size(self, v):\n        self._s = v + 1\n    …\n", [("self._s = v\n", "self._s = v + 1\n")]),
    "member of a nested class": ("python", "C", RICH, "class C:\n    …\n    class In:\n        …\n        def f(self):\n            return 8\n", [("        def f(self):\n            return 1", "        def f(self):\n            return 8")]),
    "new method at the end": ("python", "C", RICH, "class C:\n    …\n\n    def new(self):\n        return 0\n", [("        def f(self):\n            return 1\n", "        def f(self):\n            return 1\n\n    def new(self):\n        return 0\n")]),
    "new method without a blank line": ("java", "K", JAVA, "class K {\n  …\n  int g() {\n    return 9;\n  }\n}\n", [("    return 1;\n  }\n", "    return 1;\n  }\n\n  int g() {\n    return 9;\n  }\n")]),
    "only the depth of a line": ("python", "C", LOOP, "class C:\n    def s(self, v):\n        for x in v:\n            t = x\n        return t\n    …\n", [("            return t", "        return t")]),
    "a nested css rule keeps its own": ("css", "a", "a {\n  x: 1;\n  &:hover {\n    y: 2;\n  }\n}\n", "a {\n  y: 9;\n  …\n}\n", [("  x: 1;\n", "  y: 9;\n  x: 1;\n")]),
    "php": ("php", "K", PHP, "class K {\n  private $n = 5;\n  …\n  function b() {\n    return 9;\n  }\n}\n", [("$n = 1", "$n = 5"), ("return 2", "return 9")]),
    "c++ declarations": ("cpp", "K", "class K {\n  void f();\n  int g(int a);\n};\n", "class K {\n  void f();\n  void f(int b);\n  …\n  long g(int a);\n};\n", [("  void f();\n", "  void f();\n  void f(int b);\n"), ("int g", "long g")]),
    "marker too deep, below a closing brace": ("typescript", "C", TS, "class C {\n  a() {\n    return 9;\n  }\n      …\n}\n", [("return 1", "return 9")]),
    "new field below the docstring": ("python", "C", RICH, "class C:\n    w = 3\n    …\n", [("    x: int = 1\n", "    w = 3\n    x: int = 1\n")]),
    "typescript": ("typescript", "C", TS, "class C {\n  a() {\n    return 9;\n  }\n  …\n}\n", [("return 1", "return 9")]),
    "overload": ("java", "K", JAVA, "class K {\n  …\n  int f(String a) {\n    return 9;\n  }\n}\n", [("return 1", "return 9")]),
    "new overload": ("java", "K", JAVA, "class K {\n  …\n\n  int f(long a) {\n    return 9;\n  }\n}\n", [("    return 1;\n  }\n", "    return 1;\n  }\n\n  int f(long a) {\n    return 9;\n  }\n")]),
    "constructor": ("java", "K", JAVA, "class K {\n  …\n  K() {\n    n = 4;\n  }\n  …\n}\n", [("n = 2", "n = 4")]),
    "rust field, comma": ("rust", "S", RUST, "struct S {\n    a: u32\n    …\n}\n", [("a: u8", "a: u32")]),
    "new last rust field": ("rust", "S", RUST, "struct S {\n    …\n    c: u8,\n}\n", [("b: u16\n", "b: u16,\n    c: u8\n")]),
    "a python tuple keeps its comma": ("python", "C", "class C:\n    a = 1,\n    b = 2\n", "class C:\n    …\n    b = 3,\n", [("b = 2", "b = 3,")]),
    "a python tuple loses its comma": ("python", "C", "class C:\n    a = 1,\n    b = 2\n", "class C:\n    a = 1\n    …\n", [("a = 1,", "a = 1")]),
    "whole nested class": ("python", "C", RICH, "class C:\n    …\n    class In:\n        z = 1\n\n        def f(self):\n            return 9\n", [("        def f(self):\n            return 1\n", "        def f(self):\n            return 9\n")]),
    "whole nested java class": ("java", "K", "class K {\n  int n;\n  static class In {\n    int a() { return 1; }\n  }\n}\n", "class K {\n  …\n  static class In {\n    int a() { return 9; }\n  }\n}\n", [("return 1", "return 9")]),
    "whole nested kotlin class": ("kotlin", "K", "class K {\n  val n = 1\n  class In {\n    fun a(): Int { return 1 }\n    fun b() {}\n  }\n}\n", "class K {\n  …\n  class In {\n    fun a(): Int { return 9 }\n    fun b() {}\n  }\n}\n", [("return 1", "return 9")]),
    "yaml, first key": ("yaml", "a", YAML, "a:\n  x: 9\n  …\n", [("x: 1", "x: 9")]),
    "yaml, a key that is not the first": ("yaml", "a", YAML, "a:\n  y: 9\n  …\n", [("y: 2", "y: 9")]),
    "yaml, marker above": ("yaml", "a", YAML, "a:\n  …\n  y: 9\n", [("y: 2", "y: 9")]),
    "yaml, nested marker": ("yaml", "a", YAML, "a:\n  …\n  z:\n    k: 9\n    …\n", [("k: 1", "k: 9")]),
    "nested class as the target": ("python", "C.In", RICH, "class In:\n    z = 5\n    …\n    def f(self):\n        return 9\n\n    def g(self):\n        return 0\n", [("z = 1", "z = 5"), ("        def f(self):\n            return 1\n", "        def f(self):\n            return 9\n\n        def g(self):\n            return 0\n")]),
    "nested yaml key as the target": ("yaml", "a.z", YAML, "z:\n  …\n  m: 9\n  n: 0\n", [("    m: 2\n", "    m: 9\n    n: 0\n")]),
    "nested json key as the target": ("json", "a.y", JSON, '"y": {\n  "k": 9,\n  …\n}\n', [('"k": 1', '"k": 9')]),
    "members in another order": ("python", "C", PY, "class C:\n    fb = 5\n    def a(self):\n        return 9\n    …\n", [("return 1", "return 9"), ("fb = 1", "fb = 5")]),
    "a class with nothing but pass": ("python", "C", "class C:\n    pass\n", "class C:\n    …\n    def a(self):\n        return 9\n", [("    pass\n", "    pass\n    def a(self):\n        return 9\n")]),
    "an empty class": ("java", "K", "class K {\n}\n", "class K {\n  int n = 9;\n  …\n}\n", [("{\n", "{\n  int n = 9;\n")]),
    "nothing changes": ("ruby", "K", "class K\n  def a\n    1\n  end\nend\n", "class K\n  def a\n    1\n  end\n  …\nend\n", []),
    "toml": ("toml", "a", TOML, "[a]\nx = 9\n…\n", [("x = 1", "x = 9")]),
    "toml, value on several lines": ("toml", "a", TOML, "[a]\n…\ny = [3]\nw = 0\n…\nz = 3\n", [("y = [\n  1,\n  2,\n]\n", "y = [3]\nw = 0\n")]),
    "css": ("css", "a", CSS, "a {\n  …\n  y: 9;\n}\n", [("y: 2", "y: 9")]),
    "json": ("json", "a", JSON, '"a": {\n  …\n  "z": 9,\n}\n', [('"z": 3', '"z": 9')]),
    "json, nested and new": ("json", "a", JSON, '"a": {\n  …\n  "y": {\n    "k": 9,\n    …\n  },\n  …\n  "w": 0\n}\n', [('"k": 1', '"k": 9'), ('"z": 3\n', '"z": 3,\n    "w": 0\n')]),
}


@pytest.mark.parametrize("name", WRITTEN)
def test_a_member_beside_a_marker_goes_to_its_place(name, tmp_path):
    language, target, source, snippet, changes = WRITTEN[name]
    expected = source
    for old, new in changes:
        head, found, tail = expected.partition(old) if name != "overload" else expected.rpartition(old)
        assert found, old
        expected = head + new + tail
    snippet = snippet.replace("…", FILES[language][1])
    assert _library(language, target, source, snippet) == expected
    assert _command_line(language, target, source, snippet, tmp_path) == expected


def test_an_explicit_indent_works_when_it_is_that_of_the_symbol(tmp_path):
    path = tmp_path / "a.py"
    path.write_text(PY, encoding="utf-8")
    snippet = "class C:\n    def a(self):\n        return 9\n    # ... existing code ...\n"
    case = (path, PY, split_lines_keepends(PY), snippet, "C", "python", None)
    assert _try_deterministic_replace(*case, indent_override=0).merged_code == PY.replace("return 1", "return 9")
    with pytest.raises(ValueError, match="--indent applies to --replace only when"):
        _try_deterministic_replace(*case, indent_override=4)


REFUSED = {
    "two members on one line": ("java", "K", "class K {\n  int a = 1; int b = 2;\n}\n", "class K {\n  int a = 9;\n  …\n}\n", "'a' shares a line with other code"),
    "all on one line": ("json", "a", "{\n  \"a\": {\"x\": 1, \"y\": 2}\n}\n", "\"a\": {\n  \"x\": 9,\n  …\n}\n", "'x' shares a line with other code"),
    "left out without a marker": ("python", "C", PY, "class C:\n    def a(self):\n        return 9\n    fb = 3\n    …\n", "leaves out 'b' between 'a' and 'fb'"),
    "new between two markers": ("python", "C", PY, "class C:\n    …\n    def new(self):\n        return 0\n    …\n", "'new' is new and stands between two keep-markers"),
    "nested class that loses a method": ("python", "C", RICH, "class C:\n    …\n    class In:\n        z = 2\n", "leaves out In.f"),
    "nested class with a renamed method": ("python", "C", RICH, "class C:\n    …\n    class In:\n        z = 1\n\n        def g(self):\n            return 1\n", "leaves out In.f"),
    "nested class with one property": ("kotlin", "K", "class K {\n  val n = 1\n  class In {\n    val m = 1\n  }\n}\n", "class K {\n  …\n  class In {\n    val m = 9\n  }\n}\n", "it needs the merge model"),
    "one of two nested classes with a name": ("python", "C", TWINS, "class C:\n    class In(A):\n        def b(self):\n            return 1\n    …\n", "the class 'In' is there more than once"),
    "yaml key that loses an entry": ("yaml", "a", YAML, "a:\n  …\n  z:\n    k: 9\n", "'a.z' cannot be changed beside a keep-marker"),
    "marker inside an array": ("toml", "a", TOML, "[a]\n…\ny = [\n  5,\n  …\n]\n…\n", "'y' has a keep-marker of its own"),
    "same key twice in the file": ("yaml", "a", "a:\n  x: 1\n  x: 2\n  y: 3\n", "a:\n  x: 9\n  …\n", "'x' is there more than once"),
    "result that does not parse": ("toml", "a", TOML, "[a]\nx = = 9\n…\n", "would not parse"),
}


@pytest.mark.parametrize("name", REFUSED)
def test_what_has_no_clear_place_is_refused(name, tmp_path):
    language, target, source, snippet, message = REFUSED[name]
    snippet = snippet.replace("…", FILES[language][1])
    for edit in (_library, lambda *case: _command_line(*case, tmp_path)):
        with pytest.raises(ValueError, match=message.replace("(", r"\(")):
            edit(language, target, source, snippet)


# A block inside the class with contents of its own, and a new field with the name of something in that block.
OWN_BLOCKS = {
    "java static block": ("java", "class K {\n  static {\n    int n = 1;\n  }\n  void f() {}\n}\n", "class K {\n  int n = 9;\n  …\n}\n"),
    "java anonymous class": ("java", "class K {\n  Object o = new Object() {\n    int n = 1;\n  };\n}\n", "class K {\n  int n = 9;\n  …\n}\n"),
    "typescript static block": ("typescript", "class K {\n  static {\n    n = 1;\n  }\n}\n", "class K {\n  n = 9;\n  …\n}\n"),
    "typescript arrow function": ("typescript", "class K {\n  run = () => {\n    n = 1;\n  };\n}\n", "class K {\n  n = 9;\n  …\n}\n"),
    "python if": ("python", "class K:\n    if X:\n        n = 1\n    def f(self):\n        n = 1\n", "class K:\n    n = 9\n    …\n"),
    "python, long head": ("python", "class K(\n    B,\n):\n    if X:\n        n = 1\n    m = 2\n", "class K(\n    B,\n):\n    n = 9\n    …\n"),
    "kotlin companion object": ("kotlin", "class K {\n  companion object {\n    val n = 1\n  }\n}\n", "class K {\n  val n = 9\n  …\n}\n"),
    "swift subscript": ("swift", "class K {\n  subscript(i: Int) -> Int {\n    let n = 1\n    return n\n  }\n}\n", "class K {\n  let n = 9\n  …\n}\n"),
    "c++ method": ("cpp", "class K {\n  template <class T>\n  void f(T t) {\n    int n = 1;\n  }\n};\n", "class K {\n  int n = 9;\n  …\n};\n"),
}


@pytest.mark.parametrize("name", OWN_BLOCKS)
def test_a_block_inside_the_class_keeps_its_contents(name, tmp_path):
    language, source, snippet = OWN_BLOCKS[name]
    head, new = re.fullmatch(r"([\s\S]*?[:{]\n)(.*\n)[\s\S]*", snippet).groups()
    snippet = snippet.replace("…", FILES[language][1])
    for merged in (_library(language, "K", source, snippet), _command_line(language, "K", source, snippet, tmp_path)):
        assert merged == source.replace(head, head + new, 1)


@pytest.mark.parametrize(("name", "language", "marker", "source", "head", "new"), [
    ("O.f", "java", "//", "class O {\n  void f(int x) {\n    {\n      y = 2;\n    }\n    g();\n  }\n}\n", "  void f(int x) {\n", "    y = 5;\n"),
    ("f", "python", "#", "def f(x):\n    if x:\n        y = 2\n    return x\n", "def f(x):\n", "    y = 5\n"),
    ("f", "scala", "//", "object O {\n  def f(x: Boolean): Unit = {\n    if (x) {\n      y = 2\n    }\n    g()\n  }\n}\n", "  def f(x: Boolean): Unit = {\n", "    y = 5\n"),
    ("f", "rust", "//", "fn f(x: bool) {\n    if x {\n        y = 2;\n    }\n}\n", "fn f(x: bool) {\n", "    y = 5;\n"),
])
def test_an_assignment_inside_a_branch_is_not_the_same_one(name, language, marker, source, head, new):
    assert _library(language, name, source, f"{head}{new}    {marker} ... existing code ...\n") == source.replace(head, head + new)


def test_batch_edit_writes_the_same():
    """The MCP tools: `test_issue127_mcp_tools_change_a_method_beside_a_marker`."""
    snippet = "class C:\n    def a(self):\n        return 9\n    # ... existing code ...\n"
    merged = batch_chunked_merge(PY, [BatchEdit(snippet=snippet, replace="C")], "a.py", _no_model, language="python")
    assert merged.merged_code == PY.replace("return 1", "return 9")


# --- an assignment in a function: replaced only when it would have no effect otherwise ---

@pytest.mark.parametrize(("body", "new", "expected"), [
    ("y = 2|z = 3|return y + z", "y = 5", "y = 5|z = 3|return y + z"),
    ("self.x = 2|return self.x", "self.x = 5", "self.x = 5|return self.x"),
    ("y = 2|return y", "y = g()", "y = g()|y = 2|return y"),
    ("y = 2|return y", "y = 5|print(y)", "y = 5|print(y)|y = 2|return y"),
    ("z = y|y = 2|return z", "y = 5", "y = 5|z = y|y = 2|return z"),
    ("y = 2|z = y|y = 3|return z", "y = 5", "y = 5|y = 2|z = y|y = 3|return z"),
    ("y = y + 1|return y", "y = 5", "y = 5|y = y + 1|return y"),
], ids=["constant", "attribute", "a call can do something", "read in the snippet", "read in the function", "set twice", "the old one reads it"])
def test_an_assignment_without_effect_replaces_the_one_below(body, new, expected, tmp_path):
    def function(lines):
        return "def f(self, y):\n" + "".join(f"    {line}\n" for line in lines.split("|"))

    snippet = function(new) + "    # ... existing code ...\n"
    assert _library("python", "f", function(body), snippet) == function(expected)
    assert _command_line("python", "f", function(body), snippet, tmp_path) == function(expected)


# --- a changed member can be shorter than the old one, and end with another line ---

BODIES = {
    "python": ("def {0}(self):", "", "        ", "", ["if x:\n            go({0})", "# note {0}", "log({0})", "log(1)"]),
    "typescript": ("{0}() {{", "  }\n", "    ", ";", ["if (x) {{\n      go({0});\n    }}", "log({0});", "log(1);"]),
    "ruby": ("def {0}", "  end\n", "    ", "", ["go({0}) do |i|\n      i\n    end", "log({0})", "log(1)"]),
}


@pytest.mark.parametrize("language", BODIES)
def test_a_shorter_member_is_replaced_whole_or_refused(language, tmp_path):
    rng = random.Random(f"short {language}")
    signature, close, indent, end, lines = BODIES[language]
    level = indent[: len(indent) // 2]
    head, tail = {"python": ("class C:\n", ""), "typescript": ("class C {\n", "}\n"), "ruby": ("class C\n", "end\n")}[language]

    def method(name, numbers, last):
        body = "".join(f"{indent}{rng.choice(lines).format(n)}\n" for n in numbers) if isinstance(numbers, list) else numbers
        return f"{level}{signature.format(name)}\n{body}{indent}return {last}{end}\n{close}", body

    written = 0
    for _ in range(40):
        parts = [method(f"m{i}", list(range(rng.randint(1, 4))), i) for i in range(rng.randint(1, 3))]
        at = rng.randrange(len(parts))
        kept = [ln for ln in parts[at][1].splitlines(keepends=True) if ln.startswith((f"{indent}log", f"{indent}#")) and rng.random() < 0.5]
        new = method(f"m{at}", "".join(kept) + (f"{indent}log(77){end}\n" if rng.random() < 0.4 else ""), rng.choice([at, 99]))[0]
        marker = level + FILES[language][1] + "\n"
        source = head + "".join(part for part, _body in parts) + tail
        snippet = head + (marker if at else "") + new + marker + tail
        wanted = head + "".join(new if i == at else part for i, (part, _body) in enumerate(parts)) + tail
        for edit in (_library, lambda *case: _command_line(*case, tmp_path)):
            try:
                merged = edit(language, "C", source, snippet)
            except ValueError:
                continue
            assert merged == wanted, snippet
            written += 1
    assert written > 50


# --- random edits whose result is known, because they are made of members ---

def _member(language, number, value, rng):
    return rng.choice({
        "python": [[f"    def m{number}(self):", f"        a = {value}", "        return a"], [f"    f{number} = {value}"], ["    @dec", f"    def m{number}(self, x):", f"        return {value}"]],
        "typescript": [[f"  m{number}() {{", f"    const a = {value};", "    return a;", "  }"], [f"  f{number} = {value};"]],
        "yaml": [[f"  k{number}: {value}"], [f"  k{number}:", f"    a: {value}", "    b: 1"], [f"  k{number}:", f"    - {value}", "    - 1"]],
        "toml": [[f"k{number} = {value}"], [f"k{number} = [", f"  {value},", "  1,", "]"]],
        "css": [[f"  p{number}: {value}px;"]],
        "json": [[f'    "k{number}": {value}'], [f'    "k{number}": {{', f'      "a": {value}', "    }"]],
    }[language])


SHAPES = {
    "python": ("C", ["class C:"], [], "", ["", "", "def z():", "    return 1"]), "typescript": ("C", ["class C {"], ["}"], "", ["", "function z() {}"]),
    "yaml": ("top", ["top:"], [], "", ["zed: 1"]), "toml": ("top", ["[top]"], [], "", ["", "[zed]", "q = 1"]), "css": ("top", ["top {"], ["}"], "", ["zed {", "  q: 1;", "}"]),
    "json": ("top", ['  "top": {'], ["  }"], "{", ["}"]),
}


@pytest.mark.parametrize("language", SHAPES)
def test_random_edits_with_a_known_result(language):
    rng = random.Random(f"127 {language}")
    target, head, end, before, after = SHAPES[language]
    marker = {"python": "    ", "json": "    ", "toml": ""}.get(language, "  ") + FILES[language][1]

    def joined(members):
        return [line + ("," if language == "json" and last and number < len(members) else "") for number, member in enumerate(members, 1) for line, last in zip(member, [False] * (len(member) - 1) + [True], strict=True)]

    def text(members):
        return "\n".join([before] * bool(before) + head + joined(members) + end + after) + "\n"

    for _ in range(25):
        old, wanted, snippet = [], [], []
        what = [rng.choice(("same", "changed", "left out", "left out")) for _ in range(rng.randint(2, 5))]
        what[rng.randrange(len(what))] = "changed"
        for number, action in enumerate(what):
            state = rng.getstate()
            member = _member(language, number, 1, rng)
            rng.setstate(state)
            now = _member(language, number, 9, rng) if action == "changed" else member
            old.append(member)
            wanted.append(now)
            if action == "left out":
                snippet += [] if snippet and snippet[-1] is marker else [marker]
                continue
            snippet.append(now)
            if rng.random() < 0.3:
                snippet.append(_member(language, 7 + number, 3, rng))
                wanted.append(snippet[-1])
        if marker not in snippet:
            snippet.append(marker)
        lines = [line for part in snippet for line in ([part] if part is marker else [*part[:-1], part[-1] + "," * (language == "json")])]
        given = "\n".join(head + lines + end) + "\n"
        assert _library(language, target, text(old), given) == text(wanted), given
