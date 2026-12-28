"""Issue 124: an edit on a file with bare CR line ends equals the edit on the LF file.

The parser does not take a bare CR for a line end. It saw such a file as one
line, so `after` wrote to the top of the file or into the middle of a function.
"""

from __future__ import annotations

import subprocess
import sys

import pytest
from time_limit import ENOUGH_TIME

from fastedit.inference.chunked_merge import (
    BatchEdit,
    batch_chunked_merge,
    chunked_merge,
)
from fastedit.inference.merge import MergeResult

PY = (
    "import os\n\n\ndef f():\n    return 0\n\n\nclass K:\n    x = 1\n\n    def go(self):\n        a()\n"
    "        return 1\n\n    def on(self):\n        return 2\n\n\ndef last(h):\n    log(h)\n    return h\n"
)
JS = "import a from 'a';\n\nfunction f() {\n  return 0;\n}\n\nclass K {\n  x = 1;\n  go() {\n    return 1;\n  }\n}\n"
NEW_PY, NEW_JS = "def n():\n    return 5\n", "function n() {\n  return 5;\n}\n"
CASES = {
    "after a function": ("py", "python", PY, {"after": "f"}, NEW_PY),
    "after a class": ("py", "python", PY, {"after": "K"}, NEW_PY),
    "after a method": ("py", "python", PY, {"after": "go"}, "def n(self):\n    return 5\n"),
    "after the imports": ("py", "python", PY, {"after": "imports"}, "import re\n"),
    "replace a method": ("py", "python", PY, {"replace": "K.on"}, "def on(self):\n    return 9\n"),
    "keep-marker": ("py", "python", PY, {"replace": "go"}, "def go(self):\n    # ... existing code ...\n    n()\n    return 1\n"),
    "keep-marker, no blank line below": ("py", "python", PY.replace("return 1\n\n", "return 1\n"), {"replace": "go"}, "def go(self):\n    # ... existing code ...\n    n()\n    return 1\n"),
    "body only, signature over lines": (
        "py", "python", "def f():\n    return 0\n\n\ndef go(\n    h,\n    k,\n):\n    a(h)\n    return h\n\n\ndef last():\n    return 1\n",
        {"replace": "go"}, "    b(h)\n    return 9\n",
    ),
    "siblings": ("js", "javascript", JS, {"replace": "K", "preserve_siblings": True}, "class K {\n  go() {\n    return 9;\n  }\n}\n"),
    "after in JavaScript": ("js", "javascript", JS, {"after": "f"}, NEW_JS),
    "markdown": ("md", "markdown", "# One\n\ntext\n\n## Two\n\nmore\n", {"after": "One"}, "## New\n\nx\n"),
    "yaml": ("yaml", "yaml", "a: 1\nb:\n  c: 2\ne: 4\n", {"after": "b"}, "n: 5\n"),
    "json": ("json", "json", '{\n  "a": 1,\n  "b": 2\n}\n', {"replace": "b"}, '"b": 9'),
    "toml": ("toml", "toml", "[a]\nx = 1\n\n[b]\ny = 2\n", {"after": "a"}, "[n]\nz = 5\n"),
}


def _no_model(*_args, **_kwargs):
    raise AssertionError("the model must not be called")


def _cr(text: str) -> str:
    return text.replace("\n", "\r")


def _single(source, snippet, suffix, language, target):
    return chunked_merge(source, snippet, f"a.{suffix}", _no_model, language=language, **target).merged_code


def _batch(source, snippet, suffix, language, target):
    edits = [BatchEdit(snippet=snippet, **target)]
    return batch_chunked_merge(source, edits, f"a.{suffix}", _no_model, language=language).merged_code


@pytest.mark.parametrize("edit", [_single, _batch])
@pytest.mark.parametrize("case", CASES)
def test_an_edit_equals_the_one_on_the_lf_file(case, edit):
    suffix, language, source, target, snippet = CASES[case]
    expected = edit(source, snippet, suffix, language, target)
    assert expected != source
    assert edit(_cr(source), snippet, suffix, language, target) == _cr(expected)
    assert edit(_cr(source), _cr(snippet), suffix, language, target) == _cr(expected)
    assert edit(source, _cr(snippet), suffix, language, target) == expected


@pytest.mark.parametrize(("suffix", "language", "above", "source", "snippet"), [
    ("py", "python", "# a\rb\n", PY, NEW_PY), ("py", "python", "X = '''a\rb'''\n", PY, NEW_PY), ("js", "javascript", "// a\rb\n", JS, NEW_JS),
], ids=["comment", "string", "JavaScript"])
def test_one_stray_cr_does_not_move_the_edit(suffix, language, above, source, snippet):
    """One was enough: every line below it was off by one, so `n` landed inside `f`."""
    expected = _single(source, snippet, suffix, language, {"after": "f"})
    assert _single(above + source, snippet, suffix, language, {"after": "f"}) == above + expected


def test_the_command_line_inserts_after_a_symbol(tmp_path, monkeypatch):
    monkeypatch.setenv("FASTEDIT_BACKUP_DIR", str(tmp_path / "backups"))
    path = tmp_path / "a.py"
    path.write_bytes(_cr(PY).encode())
    done = subprocess.run(
        [sys.executable, "-m", "fastedit", "edit", str(path), "--after", "f", "--snippet", "-"],
        input=NEW_PY, capture_output=True, text=True, timeout=ENOUGH_TIME, check=False,
    )
    assert done.returncode == 0, done.stderr
    assert path.read_bytes().decode() == _cr(_single(PY, NEW_PY, "py", "python", {"after": "f"}))


@pytest.mark.parametrize("ends", [str, _cr], ids=["LF snippet", "CR snippet"])
@pytest.mark.parametrize(("target", "snippet"), [
    ("K.go", "def go(self):\n    # ... existing code ...\n    n()\n    return 1\n"), ("K.go", "def go(self):\n    a()\n    c()\n    return 9\n"),
    ("K", "class K:\n    x = 2\n    # ... existing code ...\n"),
], ids=["marker in a method", "whole method", "marker in a class"])
def test_the_command_line_replaces_as_in_the_lf_file(tmp_path, monkeypatch, target, snippet, ends):
    monkeypatch.setenv("FASTEDIT_BACKUP_DIR", str(tmp_path / "backups"))
    written = []
    for name, source in (("lf.py", PY), ("cr.py", _cr(PY))):
        path = tmp_path / name
        path.write_bytes(source.encode())
        done = subprocess.run(
            [sys.executable, "-m", "fastedit", "edit", str(path), "--replace", target, "--snippet", "-"],
            input=ends(snippet).encode(), capture_output=True, timeout=ENOUGH_TIME, check=False,
        )
        assert done.returncode == 0, done.stderr
        written.append(path.read_bytes().decode())
    assert written[0] != PY
    assert written[1] == _cr(written[0])


def test_the_model_gets_and_returns_lf_lines():
    chunks = []

    def model(chunk, _snippet, _language):
        chunks.append(chunk)
        return MergeResult(chunk.replace("    return h", "    n()\n    return h"), True, 1, 1.0, 1.0)

    snippet = "# ...\nn()\nreturn h\n"
    results = [
        chunked_merge(source, snippet, "a.py", model, language="python", replace="last").merged_code for source in (PY, _cr(PY))
    ]
    assert len(chunks) == 2
    assert chunks[0] == chunks[1]
    assert "    n()\n    return h\n" in results[0]
    assert results[1] == _cr(results[0])


@pytest.mark.parametrize(("body", "expected"), [
    ("# ... existing code ...\n    n()\n    return h\n", "a(h)\n    n()\n    return h\n"),
    ("n()\n    # ... existing code ...\n", "n()\n    a(h)\n    return h\n"),
    ("# ... existing code ...\n    n()\n", "a(h)\n    return h\n    n()\n"),
], ids=["between", "top", "bottom"])
def test_a_keep_marker_edit_in_a_file_with_cr_and_lf_glues_no_lines(body, expected):
    """Only the lines are checked here; the line ends of a mixed file are in test_issue129_mixed_line_ends.py."""
    source = _cr("def go(h):\n    a(h)\n    return h\n") + "def last():\n    return 1\n"
    merged = _single(source, "def go(h):\n    " + body, "py", "python", {"replace": "go"})
    assert merged.replace("\r", "\n") == "def go(h):\n    " + expected + "def last():\n    return 1\n"
