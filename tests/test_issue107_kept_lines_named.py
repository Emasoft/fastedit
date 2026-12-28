"""Issue 107: the message names the original lines a text match kept.

A Python function has no closing line, so a snippet that ends on a new line can
be the whole function or add to it. The lines are kept, and the caller is told.
"""
import json
import subprocess
import sys

import pytest
from time_limit import ENOUGH_TIME

from fastedit.inference.chunked_merge import chunked_merge

OLD = "def go(h):\n    a = load(h)\n    log(h)\n    send(a)\n    return a\n"
NEW = "def go(h):\n    a = load(h)\n    log(h)\n    check(a)\n    notify(a)\n    done(a)\n"
MIXED = NEW + "    send(a)\n    return a\n"
KEPT = "2 original lines of 'go' that the snippet does not list were kept, starting with 'send(a)'"


def _no_model(*_args, **_kwargs):
    raise AssertionError("the model must not be asked")


def _replace(original, snippet, name="a.py", language="python"):
    return chunked_merge(original, snippet, name, _no_model, language=language, replace="go")


def _run(*args, stdin=""):
    return subprocess.run(
        [sys.executable, "-m", "fastedit", *args],
        input=stdin, capture_output=True, text=True, timeout=ENOUGH_TIME, check=False,
    )


@pytest.fixture(autouse=True)
def _private_backups(tmp_path, monkeypatch):
    monkeypatch.setenv("FASTEDIT_BACKUP_DIR", str(tmp_path / "backups"))


def test_the_library_names_the_kept_lines():
    result = _replace(OLD, NEW)
    assert result.merged_code == MIXED
    assert KEPT in result.note


def test_each_command_names_the_kept_lines(tmp_path):
    path = tmp_path / "a.py"
    edits = [{"replace": "go", "snippet": NEW}]
    for args, payload in (
        (("edit", str(path), "--replace", "go", "--snippet", "-"), NEW),
        (("batch-edit", str(path), "--edits", "-"), json.dumps(edits)),
        (("multi-edit", "--file-edits", "-"), json.dumps([{"file_path": str(path), "edits": edits}])),
    ):
        path.write_text(OLD, encoding="utf-8")
        done = _run(*args, stdin=payload)
        assert done.returncode == 0, done.stderr
        assert path.read_text(encoding="utf-8") == MIXED
        assert done.stdout.count(KEPT) == 1


@pytest.mark.parametrize(("level", "tab"), [(0, "    "), (4, "    "), (4, "\t")], ids=["function", "method", "tabs"])
def test_the_way_out_named_by_the_message_works(tmp_path, level, tab):
    path = tmp_path / "a.py"
    above = "class K:\n" if level else ""

    def placed(text):
        lines = text.replace("    ", tab).splitlines(True)
        return above + "".join((tab if level else "") + line for line in lines)

    new = NEW.replace("    ", tab)

    path.write_text(placed(OLD), encoding="utf-8")
    done = _run("edit", str(path), "--replace", "K.go" if level else "go", "--snippet", "-", stdin=new)
    indent = ["--indent", str(level)] if level else []
    assert " ".join(["--lines FROM:TO", *indent, "--snippet '...'"]) in done.stdout
    assert _run("undo", str(path)).returncode == 0
    first = 1 + bool(level)
    lines = f"{first}:{first + OLD.count(chr(10)) - 1}"
    done = _run("edit", str(path), "--lines", lines, *indent, "--snippet", "-", stdin=new)
    assert done.returncode == 0, done.stderr
    assert path.read_text(encoding="utf-8") == placed(NEW)


def test_a_changed_definition_line_keeps_nothing():
    """The match would drop the old definition line, so the function is swapped whole."""
    snippet = NEW.replace("def go(h):", "def go(h, x):")
    result = _replace(OLD, snippet)
    assert result.merged_code == snippet
    assert "were kept" not in result.note
    assert "'go' was replaced whole" in result.note


def test_one_kept_line():
    note = _replace(OLD, "def go(h):\n    a = load(h)\n    log(h)\n    send(a)\n    done(a)\n    x(a)\n").note
    assert "1 original line of 'go' that the snippet does not list was kept, starting with 'return a'" in note


def test_the_first_kept_line_is_right_when_a_line_is_repeated():
    result = _replace(
        "def go(h):\n    log(h)\n    send(h)\n    log(h)\n    return h\n",
        "def go(h):\n    log(h)\n    check(h)\n    done(h)\n",
    )
    assert result.merged_code.endswith("    done(h)\n    send(h)\n    log(h)\n    return h\n")
    assert "3 original lines of 'go' that the snippet does not list were kept, starting with 'send(h)'" in result.note


def test_a_missing_closing_line_is_not_named():
    original = "function go(h) {\n  load(h)\n  log(h)\n  send(h)\n}\n"
    result = _replace(original, "function go(h) {\n  load(h)\n  log(h)\n  one(h)\n", "a.js", "javascript")
    assert result.merged_code == original.replace("  send(h)\n", "  one(h)\n  send(h)\n")
    assert "1 original line of 'go'" in result.note


@pytest.mark.parametrize("snippet", [
    "def go(h):\n    guard(h)\n    # ... existing code ...\n",
    OLD.replace("log(h)", "one(h)"),
    OLD + "    x(a)\n",
], ids=["marker", "whole function", "only new lines at the end"])
def test_no_line_is_named_when_none_was_kept_unasked(snippet):
    assert "kept" not in _replace(OLD, snippet).note


def test_a_constant_that_holds_a_function_is_covered():
    original = "const go = (h) => {\n  load(h)\n  log(h)\n  send(h)\n}\n"
    result = _replace(original, "const go = (h) => {\n  load(h)\n  log(h)\n  one(h)\n", "a.js", "javascript")
    assert result.merged_code == original.replace("  send(h)\n", "  one(h)\n  send(h)\n")
    assert "1 original line of 'go' that the snippet does not list was kept, starting with 'send(h)'" in result.note  # arrow


def test_a_new_member_of_a_class_has_no_note():
    """A class lists members: the others are meant to stay."""
    original = "class go {\n  a() {\n    return 1\n  }\n}\n"
    assert _replace(original, "class go {\n  x = 1\n}\n", "a.ts", "typescript").note == ""
