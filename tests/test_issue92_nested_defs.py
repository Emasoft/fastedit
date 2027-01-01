"""Issue 92: functions declared inside the replaced function are not extra symbols."""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

from time_limit import ENOUGH_TIME

from fastedit.inference.snippet_analysis import _drop_nested_defs, _top_level_extras


def test_js_nested_function_is_not_an_extra():
    snippet = "function outer() {\n  function inner() {\n    return 1\n  }\n  return inner()\n}\n"
    assert _top_level_extras(snippet, "javascript", "outer") == []


def test_python_nested_function_is_not_an_extra():
    snippet = "def outer():\n    def inner():\n        return 1\n    return inner()\n"
    assert _top_level_extras(snippet, "python", "outer") == []


def test_function_nested_two_levels_deep_is_not_an_extra():
    snippet = (
        "def outer():\n    def mid():\n        def deep():\n            return 1\n"
        "        return deep()\n    return mid()\n"
    )
    assert _top_level_extras(snippet, "python", "outer") == []


def test_sibling_top_level_function_is_still_an_extra():
    snippet = "def outer():\n    def inner():\n        return 1\n    return inner()\n\n\ndef other():\n    return 2\n"
    assert _top_level_extras(snippet, "python", "outer") == ["other"]


def test_function_nested_in_an_extra_function_is_not_listed_twice():
    snippet = "def outer():\n    return 1\n\n\ndef other():\n    def helper():\n        return 2\n    return helper()\n"
    assert _top_level_extras(snippet, "python", "outer") == ["other"]


def test_class_members_stay_extras():
    snippet = "class C:\n    def a(self):\n        return 1\n\n    def b(self):\n        return 2\n"
    assert _top_level_extras(snippet, "python", "C") == ["a", "b"]


def test_equal_spans_are_both_kept():
    defs = [
        {"name": "a", "kind": "function", "line_start": 1, "line_end": 1},
        {"name": "b", "kind": "function", "line_start": 1, "line_end": 1},
    ]
    assert [d["name"] for d in _drop_nested_defs(defs)] == ["a", "b"]


def test_defs_without_line_numbers_are_kept():
    defs = [{"name": "a", "kind": "function"}, {"name": "b", "kind": "function"}]
    assert _drop_nested_defs(defs) == defs


def test_cli_replace_with_nested_function_is_written(tmp_path: Path):
    """The issue reproducer: a snippet that holds a nested function is applied, not refused."""
    f = tmp_path / "a.js"
    f.write_text("function outer() {\n  function inner() {\n    return 1\n  }\n  return inner()\n}\n")
    snippet = "function outer() {\n  function inner() {\n    return 2\n  }\n  return inner()\n}\n"
    env = dict(os.environ)
    env["FASTEDIT_BACKUP_DIR"] = str(tmp_path / "backups")
    proc = subprocess.run(
        [sys.executable, "-m", "fastedit", "edit", str(f), "--replace", "outer", "--snippet", "-"],
        input=snippet, capture_output=True, text=True, env=env, cwd=tmp_path, timeout=ENOUGH_TIME, check=False,
    )
    assert proc.returncode == 0, proc.stdout + proc.stderr
    assert "additional symbol" not in proc.stderr
    assert f.read_text() == snippet


def test_sibling_sharing_the_closing_line_is_still_an_extra():
    """Review finding on PR 94: `} function other() {}` is a sibling, not a nested function."""
    snippet = "function outer() {\n  return 1;\n} function other() { return 2; }\n"
    assert _top_level_extras(snippet, "javascript", "outer") == ["other"]


def test_nested_function_on_the_containers_first_line_is_still_refused():
    """Known cost of the strict rule: tldr gives no columns, so `outer() { inner() {} ...`
    cannot be told from a sibling on the same line and stays an extra (the old refusal)."""
    snippet = "function outer() { function inner() { return 1 }\n  return inner()\n}\n"
    assert _top_level_extras(snippet, "javascript", "outer") == ["inner"]
