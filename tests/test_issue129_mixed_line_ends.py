"""Issue 129: an edit in a file that mixes line ends changes no line end but those of its own lines."""

from __future__ import annotations

import json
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
from fastedit.split_join import needs_lf_copy, restore_line_ends

STRAY = "# a\rb\r\ndef f():\r\n    return 0\r\n\r\n\r\ndef go(h):\r\n    a(h)\r\n    return h\r\n"
MIXED = "import q\r\r\rdef go(h):\r    a(h)\n    b(h)\r\n    return h\rdef last():\r    return 1\n"
CASES = {
    "one stray CR in a CRLF file": (
        STRAY, {"replace": "go"}, "def go(h):\n    b(h)\n    return 9\n", STRAY.replace("a(h)", "b(h)").replace("return h", "return 9"),
    ),
    "keep-marker": (
        MIXED, {"replace": "go"}, "def go(h):\n    # ... existing code ...\n    n()\n    return h\n",
        MIXED.replace("b(h)\r\n", "b(h)\r\n    n()\r\n"),
    ),
    "each changed line": (
        MIXED, {"replace": "go"}, "def go(h):\n    x(h)\n    y(h)\n    return h\n", MIXED.replace("a(h)", "x(h)").replace("b(h)", "y(h)"),
    ),
    "a blank line below a new one": (
        "class K:\r    def go(self):\r        return 1\n\n    def on(self):\r        return 2\r", {"after": "go"}, "def n(self):\n    return 5\n",
        "class K:\r    def go(self):\r        return 1\n\n    def n(self):\n        return 5\n\n    def on(self):\r        return 2\r",
    ),
}


def _no_model(*_args, **_kwargs):
    raise AssertionError("the model must not be called")


def _single(path, target, snippet):
    source = path.read_bytes().decode()
    return chunked_merge(source, snippet, str(path), _no_model, language="python", **target).merged_code


def _batch(path, target, snippet):
    source = path.read_bytes().decode()
    return batch_chunked_merge(source, [BatchEdit(snippet=snippet, **target)], str(path), _no_model, language="python").merged_code


def _command(*args, snippet=""):
    done = subprocess.run(
        [sys.executable, "-m", "fastedit", *args], input=snippet.encode(), capture_output=True, timeout=ENOUGH_TIME, check=False,
    )
    assert done.returncode == 0, done.stderr


def _edit(path, target, snippet):
    (flag, symbol), = target.items()
    _command("edit", str(path), f"--{flag}", symbol, "--snippet", "-", snippet=snippet)
    return path.read_bytes().decode()


def _batch_edit(path, target, snippet):
    _command("batch-edit", str(path), "--edits", json.dumps([{**target, "snippet": snippet}]))
    return path.read_bytes().decode()


@pytest.mark.parametrize("edit", [_single, _batch, _edit, _batch_edit])
@pytest.mark.parametrize("case", CASES)
def test_only_the_lines_of_the_edit_change(tmp_path, monkeypatch, case, edit):
    monkeypatch.setenv("FASTEDIT_BACKUP_DIR", str(tmp_path / "backups"))
    source, target, snippet, expected = CASES[case]
    path = tmp_path / "a.py"
    path.write_bytes(source.encode())
    assert edit(path, target, snippet) == expected


@pytest.mark.parametrize(("text", "needed"), [
    ("", False), ("a", False), ("a\n", False), ("a\r\nb\r\n", False), ("a\r", True), ("a\rb\n", True), ("a\r\nb\n", True), ("a\r\nb\r", True),
])
def test_only_bare_cr_and_mixed_files_need_the_copy(text, needed):
    assert needs_lf_copy(text) is needed


@pytest.mark.parametrize(("edited", "original", "expected"), [
    ("a\nb\n", "a\rb\r\n", "a\rb\r\n"), ("a\nx\nb\n", "a\rb\r\n", "a\rx\rb\r\n"), ("x\na\n", "a\r\nb\r", "x\r\na\r\n"),
    ("a\nn\n\nb\n", "a\r\n\nb\r", "a\r\nn\r\n\nb\r"), ("a\nb\nn", "a\rb", "a\rb\rn"), ("", "a\rb\n", ""),
], ids=["unchanged", "added", "added on top", "above a blank line", "no final line end", "emptied"])
def test_each_line_gets_its_end(edited, original, expected):
    assert restore_line_ends(edited, original) == expected


def test_lines_that_repeat_often_keep_their_ends():
    """The review of pull request 138: a line on top and a changed last line, with 200 repeated lines between them."""
    lines = ["    a()"] * 100 + ["    b()"] * 100
    body = "".join(line + ("\n" if i % 2 else "\r\n") for i, line in enumerate(lines))
    edited = "def f():\n    log()\n" + "\n".join(lines) + "\n    return 2\n"
    assert restore_line_ends(edited, f"def f():\r\n{body}    return 1\r\n") == f"def f():\r\n    log()\r\n{body}    return 2\r\n"


def test_the_model_gets_lf_lines_and_the_file_keeps_its_ends():
    chunks = []

    def model(chunk, _snippet, _language):
        chunks.append(chunk)
        return MergeResult(chunk.replace("    return h", "    n()\n    return h"), True, 1, 1.0, 1.0)

    head, body = "def f():\r\n    return 0\r\n\r\n\r\n", "def last(h):\r    log(h)\n    return h\r\n"
    result = chunked_merge(head + body, "# ...\nn()\nreturn h\n", "a.py", model, language="python", replace="last")
    assert chunks == ["def last(h):\n    log(h)\n    return h\n"]
    assert result.merged_code == head + "def last(h):\r    log(h)\n    n()\n    return h\r\n"


def test_a_blank_line_is_not_lost_between_cr_and_lf():
    """Without `b`, the CR of `a` and the LF of the blank line would make one CRLF."""
    assert restore_line_ends("a\n\nc\n", "a\rb\n\nc\n") == "a\r\rc\n"
