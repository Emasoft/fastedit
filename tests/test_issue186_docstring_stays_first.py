"""Issue 186: new lines above a keep-marker go below the docstring or ``"use strict"``, which count only as the first statement."""

from __future__ import annotations

import pytest

from fastedit.inference.chunked_merge import chunked_merge

MARKER = "# ... existing code ..."
LONG = 'def f(x):\n    """Doc.\n\n    More.\n    """\n    y = 2\n    return y\n'
COMMENTED = 'def f(x):\n    # note\n\n    # another\n    """Doc."""\n    return x\n'
CLASS = 'class C:\n    """Doc."""\n\n    a = 1\n\n    def g(self):\n        return 1\n'
STRICT = 'function f(x) {\n  "use strict";\n  y = 2;\n  return y;\n}\n'


def _no_model(*_args, **_kwargs):
    raise AssertionError("the model must not be called")


def _edit(source, snippet, target="f", name="a.py", language="python"):
    return chunked_merge(source, snippet, name, _no_model, language=language, replace=target).merged_code


@pytest.mark.parametrize(("source", "snippet", "old", "new"), [
    (LONG, f"def f(x):\n    check(x)\n    {MARKER}\n", "    y = 2\n", "    check(x)\n    y = 2\n"),
    (LONG, f"def f(x):\n    check(x)\n    {MARKER}\n    return y\n", "    y = 2\n", "    check(x)\n    y = 2\n"),
    (LONG, f"def f(x):\n    check(x)\n    y = 2\n    {MARKER}\n", "    y = 2\n", "    check(x)\n    y = 2\n"),
    (LONG, f"    check(x)\n    {MARKER}\n", "    y = 2\n", "    check(x)\n    y = 2\n"),
    ("def f(x):\n    'Doc.'\n\n    return x\n", f"def f(x):\n    check(x)\n    {MARKER}\n", "    return", "    check(x)\n    return"),
    ('def f(x):\n    """Doc."""\n', f"def f(x):\n    check(x)\n    {MARKER}\n", '"""Doc."""\n', '"""Doc."""\n    check(x)\n'),
    (LONG, f'def f(x):\n    """New."""\n    {MARKER}\n', '"""Doc.\n\n    More.\n    """', '"""New."""'),
    (LONG, f'def f(x):\n    """New."""\n    check(x)\n    {MARKER}\n', '"""Doc.\n\n    More.\n    """', '"""New."""\n    check(x)'),
    (COMMENTED, f"def f(x):\n    check(x)\n    {MARKER}\n", "    return x\n", "    check(x)\n    return x\n"),
    (COMMENTED, f'def f(x):\n    """New."""\n    {MARKER}\n', "Doc.", "New."),
    ("def f(x):\n    # note\n    return x\n", f"def f(x):\n    check(x)\n    {MARKER}\n", "    # note\n", "    check(x)\n    # note\n"),
    ("def f(x):\n    f'{x}'\n    return x\n", f"def f(x):\n    check(x)\n    {MARKER}\n", "    f'{x}'", "    check(x)\n    f'{x}'"),
], ids=["top", "marker, then the last line", "beside a known line", "only the body", "one line, blank line below", "nothing but a docstring", "new docstring", "new docstring and a line", "comments above it", "new docstring below comments", "only a comment", "no docstring"])
def test_a_function(source, snippet, old, new):
    assert source.count(old) == 1
    assert _edit(source, snippet) == source.replace(old, new)


def test_a_class_and_its_method():
    assert _edit(CLASS, f"class C:\n    b = 2\n    {MARKER}\n", "C") == CLASS.replace("    a = 1\n", "    b = 2\n    a = 1\n")
    assert _edit(CLASS, f'class C:\n    """New."""\n    {MARKER}\n', "C") == CLASS.replace("Doc.", "New.")
    method = CLASS.replace("        return 1\n", '        """G."""\n        return 1\n')
    assert _edit(method, f"    def g(self):\n        check()\n        {MARKER}\n", "C.g") == method.replace("        return 1\n", "        check()\n        return 1\n")


@pytest.mark.parametrize("above", ["", "  // note\n", "  /* note\n   * more */\n"], ids=["nothing", "comment", "block comment"])
@pytest.mark.parametrize("end", ["}\n", ""])
def test_use_strict(end, above):
    source = STRICT.replace('  "use', f'{above}  "use')
    snippet = "function f(x) {\n  check(x);\n  // ... existing code ...\n" + end
    assert _edit(source, snippet, "f", "a.js", "javascript") == source.replace("  y = 2;\n", "  check(x);\n  y = 2;\n")


@pytest.mark.parametrize(("source", "name", "language", "marker"), [
    ("def f\n  'abc'\nend\n", "a.rb", "ruby", MARKER), ('func f() -> String {\n  "abc"\n}\n', "a.swift", "swift", "// ... existing code ..."),
])
def test_a_text_that_is_the_value_of_the_function_stays_last(source, name, language, marker):
    first, value, end = source.splitlines(keepends=True)
    assert _edit(source, f"{first}  check()\n  {marker}\n{end}", "f", name, language) == f"{first}  check()\n{value}{end}"
