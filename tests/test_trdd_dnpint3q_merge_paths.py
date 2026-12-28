"""TRDD-DNPINT3Q changes A, B, C: whole-replacement faithfulness (issue 47),
--after blank-line seams (issue 45), and the replace= guard's head definition."""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

import pytest
from time_limit import ENOUGH_TIME

from fastedit.inference.chunked_merge import chunked_merge


def _run_edit(tmp_path: Path, file: Path, snippet: str, *args: str):
    """Run `python -m fastedit edit` on `file` with the snippet on stdin."""
    env = dict(os.environ)
    env["FASTEDIT_BACKUP_DIR"] = str(tmp_path / "backups")
    return subprocess.run(
        [sys.executable, "-m", "fastedit", "edit", str(file), *args,
         "--snippet", "-"],
        input=snippet, capture_output=True, text=True, env=env,
        cwd=tmp_path, timeout=ENOUGH_TIME, check=False,
    )


# ---------------------------------------------------------------- A (issue 47)

def test_a_whole_replacement_with_extra_definition_not_written(tmp_path):
    """The 47 reproducer (changed docstring + extra def) is refused with the statement count."""
    original = 'def old_name():\n    """Old."""\n    return 1\n'
    f = tmp_path / "m.py"
    f.write_text(original)
    snippet = (
        'def old_name():\n    """New."""\n    return 1\n\n\n'
        'def extra_one():\n    return 2\n'
    )
    proc = _run_edit(tmp_path, f, snippet, "--replace", "old_name")
    assert proc.returncode == 1, proc.stdout + proc.stderr
    assert "holds 2 top-level statements" in proc.stderr
    assert "--after old_name" in proc.stderr
    assert f.read_text() == original


def test_a_restated_function_with_trailing_line_omitting_a_line_not_merged(tmp_path):
    """A whole restatement plus a trailing `X = 4` that omits one body line is refused with the count."""
    original = "def f():\n    a = 1\n    b = 2\n    return a + b\n"
    f = tmp_path / "m.py"
    f.write_text(original)
    snippet = "def f():\n    a = 1\n    return a + b\nX = 4\n"
    proc = _run_edit(tmp_path, f, snippet, "--replace", "f")
    assert proc.returncode == 1, proc.stdout + proc.stderr
    assert "holds 2 top-level statements" in proc.stderr
    assert f.read_text() == original


# ---------------------------------------------------------------- B (issue 45)

_AFTER_ORIGINAL = "def a():\n    return 1\n\n\ndef b():\n    return 2\n"


def _after(tmp_path: Path, snippet: str, original: str = _AFTER_ORIGINAL) -> str:
    f = tmp_path / "m.py"
    f.write_text(original)
    proc = _run_edit(tmp_path, f, snippet, "--after", "a")
    assert proc.returncode == 0, proc.stdout + proc.stderr
    return f.read_text()


def test_b_two_leading_blank_lines_give_exactly_two(tmp_path):
    """A snippet starting with two blank lines leaves exactly two before it."""
    out = _after(tmp_path, "\n\ndef new():\n    return 3\n")
    assert "    return 1\n\n\ndef new():" in out
    assert "    return 1\n\n\n\ndef new():" not in out


def test_b_no_edge_blank_lines_mirrors_the_files_own_gap(tmp_path):
    """Issue 57: a snippet without edge blanks gets the file's own two blank lines on both sides."""
    out = _after(tmp_path, "def new():\n    return 3\n")
    assert out == (
        "def a():\n    return 1\n\n\ndef new():\n    return 3\n\n\ndef b():\n    return 2\n"
    )


def test_b_no_edge_blank_lines_in_a_one_blank_file_gives_one(tmp_path):
    """A file that separates definitions with one blank line keeps one on both sides."""
    original = "def a():\n    return 1\n\ndef b():\n    return 2\n"
    out = _after(tmp_path, "def new():\n    return 3\n", original)
    assert out == "def a():\n    return 1\n\ndef new():\n    return 3\n\ndef b():\n    return 2\n"


def test_b_no_edge_blank_lines_at_end_of_file_gives_one(tmp_path):
    """After the last definition there is no gap to mirror: one blank line, as before."""
    original = "def a():\n    return 1\n"
    out = _after(tmp_path, "def new():\n    return 3\n", original)
    assert out == "def a():\n    return 1\n\ndef new():\n    return 3\n"


def test_b_trailing_blank_lines_do_not_stack_with_the_files_own(tmp_path):
    """Two trailing blank lines in the snippet plus the file's two give two, not four."""
    out = _after(tmp_path, "def new():\n    return 3\n\n\n")
    assert "    return 3\n\n\ndef b():" in out
    assert "    return 3\n\n\n\ndef b():" not in out


# ------------------------------------------------------------------ C (guard)

def _no_model(*_args, **_kwargs):
    raise AssertionError("the model must not be called")


def test_c_single_renamed_definition_is_not_an_additional_symbol():
    """A single renamed definition passes the guard (no 'additional symbol' refusal)."""
    original = 'def old_name():\n    """Old."""\n    return 1\n'
    snippet = 'def new_name():\n    """Old."""\n    return 2\n'
    try:
        chunked_merge(
            original, snippet, "m.py", _no_model, language="python",
            replace="old_name",
        )
    except ValueError as exc:
        assert "additional symbol" not in str(exc)
    except AssertionError:
        pass  # reached the model: the guard did not refuse


def test_c_renamed_class_with_methods_beside_a_marker_names_the_member_tools():
    """Refused with a message naming `fastedit delete`; under its own name it is written (issue 127)."""
    original = "class T:\n    def a(self):\n        return 1\n"
    snippet = (
        "class U:\n    # ... existing code ...\n    def a(self):\n        return 2\n\n"
        "    def b(self):\n        return 3\n"
    )
    with pytest.raises(ValueError) as info:
        chunked_merge(
            original, snippet, "m.py", _no_model, language="python",
            replace="T",
        )
    assert "fastedit delete" in str(info.value)
    assert "replace='T.a'" in str(info.value)
    written = chunked_merge(original, snippet.replace("U", "T"), "m.py", _no_model, language="python", replace="T")
    assert written.merged_code == original.replace("1", "2") + "\n    def b(self):\n        return 3\n"


def test_c_extra_top_level_definition_keeps_the_batch_message():
    """A second top-level definition is still refused as an additional symbol."""
    original = "def old_name():\n    return 1\n"
    snippet = "def old_name():\n    return 2\n\n\ndef extra_one():\n    return 3\n"
    with pytest.raises(ValueError, match="additional symbol"):
        chunked_merge(
            original, snippet, "m.py", _no_model, language="python",
            replace="old_name",
        )


def test_a_body_append_after_the_last_line_keeps_the_unrestated_first_line(tmp_path):
    """Appending a statement inside the body after its last line loses no original line."""
    original = (
        'def run(data):\n    prepare(data)\n    process(data)\n    log("done")\n\n\n'
        "def other():\n    return 1\n"
    )
    f = tmp_path / "m.py"
    f.write_text(original)
    snippet = '    process(data)\n    log("done")\n    cleanup()'
    proc = _run_edit(tmp_path, f, snippet, "--replace", "run")
    assert proc.returncode == 0, proc.stdout + proc.stderr
    assert "whole-replacement" not in proc.stderr
    assert f.read_text() == (
        'def run(data):\n    prepare(data)\n    process(data)\n    log("done")\n'
        "    cleanup()\n\n\ndef other():\n    return 1\n"
    )


def test_c_definition_placed_before_the_target_is_an_extra_not_a_rename():
    """`def helper` followed by `def old_name` for replace='old_name' is refused as an extra."""
    original = "def old_name():\n    return 1\n"
    snippet = "def helper():\n    return 0\n\n\ndef old_name():\n    return 2\n"
    with pytest.raises(ValueError, match="additional symbol"):
        chunked_merge(
            original, snippet, "m.py", _no_model, language="python",
            replace="old_name",
        )


def test_b_unterminated_whitespace_tail_does_not_indent_the_next_line(tmp_path):
    """A final whitespace-only snippet line without a terminator leaves no stray spaces."""
    out = _after(tmp_path, "def mid():\n    return 3\n  ")
    assert "    return 3\n\n\ndef b():" in out
    assert "  def b():" not in out
    assert not any(ln.strip() == "" and ln for ln in out.split("\n"))


def test_a_typescript_multi_definition_snippet_is_written_exactly(tmp_path):
    """A TypeScript snippet with oldName plus extraOne replaces oldName with exactly the snippet."""
    original = (
        "function oldName(): number {\n  // old\n  return 2;\n}\n\n"
        "function other(): number {\n  return 9;\n}\n"
    )
    f = tmp_path / "m.ts"
    f.write_text(original)
    snippet = (
        "function oldName(): number {\n  return 3;\n}\n\n"
        "function extraOne(): number {\n  return 4;\n}\n"
    )
    proc = _run_edit(tmp_path, f, snippet, "--replace", "oldName")
    assert proc.returncode == 0, proc.stdout + proc.stderr
    assert f.read_text() == (
        "function oldName(): number {\n  return 3;\n}\n\n"
        "function extraOne(): number {\n  return 4;\n}\n\n"
        "function other(): number {\n  return 9;\n}\n"
    )
    assert "// old" not in f.read_text()


def test_a_markdown_section_append_keeps_every_original_line(tmp_path):
    """Restating a section's heading and paragraphs plus one new paragraph adds only that paragraph."""
    original = (
        "# Doc\n\n## Usage\n\nFirst paragraph.\n\nSecond paragraph.\n\n"
        "## Other\n\nText.\n"
    )
    f = tmp_path / "m.md"
    f.write_text(original)
    snippet = (
        "## Usage\n\nFirst paragraph.\n\nSecond paragraph.\n\nThird paragraph.\n"
    )
    proc = _run_edit(tmp_path, f, snippet, "--replace", "Usage")
    assert proc.returncode == 0, proc.stdout + proc.stderr
    assert f.read_text() == (
        "# Doc\n\n## Usage\n\nFirst paragraph.\n\nSecond paragraph.\n\n"
        "Third paragraph.\n\n## Other\n\nText.\n"
    )


def test_c_overload_trio_for_target_is_not_refused_by_the_guard():
    """Three @overload-decorated definitions of `f` do not trigger the additional-symbol refusal."""
    original = "def f(x):\n    return x\n"
    snippet = (
        "@overload\ndef f(x: int) -> int: ...\n\n"
        "@overload\ndef f(x: str) -> str: ...\n\n"
        "def f(x):\n    return x\n"
    )
    try:
        chunked_merge(
            original, snippet, "m.py", _no_model, language="python",
            replace="f",
        )
    except ValueError as exc:
        assert "additional symbol" not in str(exc)
    except AssertionError:
        pass  # reached the model: the guard did not refuse
