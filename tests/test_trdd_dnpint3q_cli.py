"""TRDD-DNPINT3Q changes D and E through the real CLI.

D: a replace snippet holding several top-level statements is refused with a
message that counts them and points at --after. E: multi-edit refuses two
entries naming one file (same spelling or a symlink) before writing anything.
"""

import json
import os
import subprocess
import sys

from time_limit import ENOUGH_TIME

OLD = "def old_name():\n    return 1\n"


def _run(tmp_path, *args):
    env = dict(os.environ)
    env["FASTEDIT_BACKUP_DIR"] = str(tmp_path / "backups")
    return subprocess.run(
        [sys.executable, "-m", "fastedit", *args],
        cwd=tmp_path,
        env=env,
        capture_output=True,
        check=False,
        text=True,
        timeout=ENOUGH_TIME,
    )


def _multi_edit(tmp_path, entries):
    return _run(tmp_path, "multi-edit", "--file-edits", json.dumps(entries))


def test_issue_46_two_definitions_refused_with_count_and_after(tmp_path):
    """A rename plus a second def under one --replace is refused naming the count and --after."""
    f = tmp_path / "f.py"
    f.write_text(OLD)
    snippet = "def new_name():\n    return 1\n\ndef extra_one():\n    return 2\n"
    r = _run(tmp_path, "edit", "f.py", "--replace", "old_name", "--snippet", snippet)
    assert r.returncode == 1, r.stderr
    assert f.read_text() == OLD
    assert "2 top-level statements" in r.stderr
    assert "--after new_name" in r.stderr
    assert "no definition line" not in r.stderr


def test_snippet_without_definition_keeps_old_message(tmp_path):
    """A body-only snippet still gets the 'no definition line of its own' refusal."""
    f = tmp_path / "f.py"
    f.write_text(OLD)
    r = _run(tmp_path, "edit", "f.py", "--replace", "old_name", "--snippet", "    return 2\n")
    assert r.returncode == 1, r.stderr
    assert f.read_text() == OLD
    assert "has no definition line of its own" in r.stderr


def test_single_definition_rename_still_applies(tmp_path):
    """A snippet that is exactly one renamed def replaces the target."""
    f = tmp_path / "f.py"
    f.write_text(OLD)
    r = _run(tmp_path, "edit", "f.py", "--replace", "old_name", "--snippet", "def new_name():\n    return 1\n")
    assert r.returncode == 0, r.stderr
    assert f.read_text() == "def new_name():\n    return 1\n"


def test_class_replace_changing_one_method_still_applies(tmp_path):
    """Restating a whole class with one method's return value changed applies."""
    f = tmp_path / "f.py"
    f.write_text("class C:\n    def a(self):\n        return 1\n\n    def b(self):\n        return 2\n")
    snippet = "class C:\n    def a(self):\n        return 1\n\n    def b(self):\n        return 3\n"
    r = _run(tmp_path, "edit", "f.py", "--replace", "C", "--snippet", snippet)
    assert r.returncode == 0, r.stderr
    assert "return 3" in f.read_text()
    assert "return 2" not in f.read_text()


def test_class_snippet_for_function_target_names_the_statement_kind(tmp_path):
    """A one-class snippet for a function target says its one statement is a class_definition."""
    f = tmp_path / "f.py"
    f.write_text(OLD)
    snippet = "class Replacement:\n    value = 1\n"
    r = _run(tmp_path, "edit", "f.py", "--replace", "old_name", "--snippet", snippet)
    assert r.returncode == 1, r.stderr
    assert f.read_text() == OLD
    assert (
        "its one top-level statement is a class_definition, not a function definition"
        in r.stderr
    )
    assert "has no definition line" not in r.stderr


def test_function_snippet_for_class_target_names_the_statement_kind(tmp_path):
    """A one-function snippet for a class target says its one statement is a function_definition."""
    original = "class C:\n    value = 1\n"
    f = tmp_path / "f.py"
    f.write_text(original)
    snippet = "def replacement():\n    return 1\n"
    r = _run(tmp_path, "edit", "f.py", "--replace", "C", "--snippet", snippet)
    assert r.returncode == 1, r.stderr
    assert f.read_text() == original
    assert (
        "its one top-level statement is a function_definition, not a class definition"
        in r.stderr
    )


def test_multi_edit_file_and_symlink_refused_before_writing(tmp_path):
    """Two entries, one a symlink to the other's file, exit 1 and write nothing."""
    f = tmp_path / "f.py"
    f.write_text("def f():\n    return 1\n")
    (tmp_path / "l.py").symlink_to(f)
    before = f.read_text()
    entries = [
        {"file_path": "f.py", "edits": [{"snippet": "def g():\n    return 2\n", "after": "f"}]},
        {"file_path": "l.py", "edits": [{"snippet": "def h():\n    return 3\n", "after": "f"}]},
    ]
    r = _multi_edit(tmp_path, entries)
    assert r.returncode == 1, r.stderr
    assert f.read_text() == before
    assert (tmp_path / "l.py").is_symlink()
    assert "same file" in r.stderr


def test_multi_edit_same_spelling_twice_refused_before_writing(tmp_path):
    """Two entries with the same file_path exit 1 and write nothing."""
    f = tmp_path / "f.py"
    f.write_text("def f():\n    return 1\n")
    before = f.read_text()
    entries = [
        {"file_path": "f.py", "edits": [{"snippet": "def g():\n    return 2\n", "after": "f"}]},
        {"file_path": "f.py", "edits": [{"snippet": "def h():\n    return 3\n", "after": "f"}]},
    ]
    r = _multi_edit(tmp_path, entries)
    assert r.returncode == 1, r.stderr
    assert f.read_text() == before
    assert "same file" in r.stderr


def test_multi_edit_two_different_files_still_applies(tmp_path):
    """Two entries naming two different files apply both."""
    a = tmp_path / "a.py"
    b = tmp_path / "b.py"
    a.write_text("def f():\n    return 1\n")
    b.write_text("def f():\n    return 1\n")
    entries = [
        {"file_path": "a.py", "edits": [{"snippet": "def g():\n    return 2\n", "after": "f"}]},
        {"file_path": "b.py", "edits": [{"snippet": "def h():\n    return 3\n", "after": "f"}]},
    ]
    r = _multi_edit(tmp_path, entries)
    assert r.returncode == 0, r.stderr
    assert "def g()" in a.read_text()
    assert "def h()" in b.read_text()
