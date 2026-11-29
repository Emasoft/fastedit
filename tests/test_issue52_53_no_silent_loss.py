"""Issues 52 and 53, and the issue 47 remainder: no 0-token path silently drops
an original line a marker-free snippet did not restate."""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

import pytest

from fastedit.data_gen.ast_analyzer import detect_language
from fastedit.inference.chunked_merge import (
    _snippet_splice_covers_deleted_lines,
    chunked_merge,
)


def _run_edit(tmp_path: Path, file: Path, snippet: str, *args: str):
    """Run `python -m fastedit edit` on `file` with the snippet on stdin."""
    env = dict(os.environ)
    env["FASTEDIT_BACKUP_DIR"] = str(tmp_path / "backups")
    return subprocess.run(
        [sys.executable, "-m", "fastedit", "edit", str(file), *args,
         "--snippet", "-"],
        input=snippet, capture_output=True, text=True, env=env,
        cwd=tmp_path, timeout=120, check=False,
    )


def _no_model(*_args, **_kwargs):
    """Merge fn standing in for the model: reaching it raises."""
    raise AssertionError("reached the model path")


# ---------------------------------------------------------------- issue 52

_RUN = (
    "def run(data):\n    timeout = 30\n    retries = 3\n    delay = 2\n"
    "    return timeout + retries + delay\n\n\ndef other():\n    return 1\n"
)
_RUN_BODY_SNIPPET = (
    "    timeout = 60\n    delay = 2\n    return timeout + retries + delay\n"
)


def test_issue52_cli_body_only_snippet_never_loses_retries(tmp_path):
    """The issue 52 reproducer is refused unchanged, or the model keeps `retries = 3`."""
    f = tmp_path / "r.py"
    f.write_text(_RUN)
    proc = _run_edit(tmp_path, f, _RUN_BODY_SNIPPET, "--replace", "run")
    assert "0 tokens" not in proc.stdout, proc.stdout + proc.stderr
    if proc.returncode == 1:
        assert f.read_text() == _RUN
    else:
        assert proc.returncode == 0, proc.stdout + proc.stderr
        assert f.read_text() == _RUN.replace("timeout = 30", "timeout = 60")


def test_issue52_chunked_merge_does_not_swap_the_partial_body():
    """Through chunked_merge (the MCP path) the reproducer goes to the model, never the full-body swap."""
    with pytest.raises(AssertionError, match="reached the model path"):
        chunked_merge(
            _RUN, _RUN_BODY_SNIPPET, "r.py", _no_model,
            language="python", replace="run",
        )


def test_issue52_new_body_restating_nothing_keeps_the_signature_swap():
    """A body-only snippet restating no original line is still a new body (TRDD-8M0MXRJO)."""
    result = chunked_merge(
        "def run(data):\n    a = 1\n    return a\n", "    b = 2\n    return b\n",
        "r.py", _no_model, language="python", replace="run",
    )
    assert result.merged_code == "def run(data):\n    b = 2\n    return b\n"
    assert result.model_tokens == 0


# ---------------------------------------------------------------- issue 53

_DOC = "## A\n\nFirst paragraph.\n\nSecond paragraph.\n"
_DOC_SNIPPET = "## A\n\nSecond paragraph.\n\nNew paragraph.\n"


def test_issue53_cli_markdown_keeps_first_paragraph_or_refuses(tmp_path):
    """The issue 53 reproducer keeps "First paragraph." or is refused with the file unchanged."""
    f = tmp_path / "doc.md"
    f.write_text(_DOC)
    proc = _run_edit(tmp_path, f, _DOC_SNIPPET, "--replace", "A")
    if proc.returncode == 1:
        assert f.read_text() == _DOC
    else:
        assert proc.returncode == 0, proc.stdout + proc.stderr
        assert f.read_text() == _DOC + "\nNew paragraph.\n"


@pytest.mark.parametrize(
    ("name", "original", "snippet", "replace"),
    [
        ("doc.md", _DOC, _DOC_SNIPPET, "A"),
        ("c.toml", "[a]\nx = 1\ny = 2\n", "[a]\ny = 2\nz = 3\n", "a"),
        ("c.yaml", "a:\n  x: 1\n  y: 2\n", "a:\n  y: 2\n  z: 3\n", "a"),
    ],
)
def test_issue53_format_swap_does_not_drop_the_first_entry(name, original, snippet, replace):
    """Heading or table + last entry + a new entry never swaps out the first entry deterministically."""
    with pytest.raises(AssertionError, match="reached the model path"):
        chunked_merge(
            original, snippet, name, _no_model,
            language=detect_language(name), replace=replace,
        )


def test_issue53_gate_accepts_two_paragraphs_merged_into_one():
    """Two deleted paragraphs covered by one new paragraph in the same gap still pass the gate."""
    assert _snippet_splice_covers_deleted_lines(
        "## A\n\nOne.\n\nTwo.\n\nEnd.\n", "## A\n\nOne and two.\n\nEnd.\n",
    )


def test_issue53_gate_refuses_a_new_line_in_another_gap():
    """A new line after the restated last paragraph does not cover the deleted first one."""
    assert not _snippet_splice_covers_deleted_lines(_DOC, _DOC_SNIPPET)


# ---------------------------------------------------------- issue 47 gate

def test_body_snippet_with_nested_def_is_text_matched(tmp_path):
    """An indented body snippet holding a nested def plus statements is merged, not refused."""
    original = (
        'def run(data):\n    prepare(data)\n    process(data)\n    log("done")\n\n\n'
        "def other():\n    return 1\n"
    )
    f = tmp_path / "n.py"
    f.write_text(original)
    snippet = (
        '    process(data)\n    log("done")\n\n'
        "    def helper():\n        return 2\n\n    cleanup()\n"
    )
    proc = _run_edit(tmp_path, f, snippet, "--replace", "run")
    assert proc.returncode == 0, proc.stdout + proc.stderr
    assert f.read_text() == (
        'def run(data):\n    prepare(data)\n    process(data)\n    log("done")\n\n'
        "    def helper():\n        return 2\n\n    cleanup()\n\n\n"
        "def other():\n    return 1\n"
    )


def test_issue47_reproducer_still_refused_with_the_count(tmp_path):
    """The issue 47 reproducer (changed docstring + extra def) is still refused with the count."""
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
    assert f.read_text() == original


def test_extra_import_statement_names_after_imports(tmp_path):
    """A definition plus an import is refused with advice naming --after-imports."""
    original = "def f():\n    return 1\n"
    f = tmp_path / "m.py"
    f.write_text(original)
    proc = _run_edit(
        tmp_path, f, "def f():\n    return 2\n\n\nimport os\n", "--replace", "f",
    )
    assert proc.returncode == 1, proc.stdout + proc.stderr
    assert "holds 2 top-level statements" in proc.stderr
    assert "--after f (imports go in with --after-imports)" in proc.stderr
    assert f.read_text() == original


_TS = (
    "function oldName(): number {\n  // old\n  return 2;\n}\n\n"
    "function other(): number {\n  return 9;\n}\n"
)
_TS_SNIPPET = "function oldName(): number {\n  return 3;\n}\nconst X = 4;\n"


def test_ts_function_plus_const_is_not_text_merged_on_the_cli(tmp_path):
    """A TS function plus a trailing const skips the text-match: the file gets exactly the snippet."""
    f = tmp_path / "m.ts"
    f.write_text(_TS)
    proc = _run_edit(tmp_path, f, _TS_SNIPPET, "--replace", "oldName")
    assert proc.returncode == 0, proc.stdout + proc.stderr
    assert f.read_text() == (
        _TS_SNIPPET + "\nfunction other(): number {\n  return 9;\n}\n"
    )


def test_ts_function_plus_const_is_not_merged_by_chunked_merge():
    """The same TS shape through chunked_merge goes to the model, never a deterministic merge."""
    with pytest.raises(AssertionError, match="reached the model path"):
        chunked_merge(
            _TS, _TS_SNIPPET, "m.ts", _no_model,
            language="typescript", replace="oldName",
        )


def test_python_function_plus_constant_is_not_merged_by_chunked_merge():
    """The issue 47 trailing-constant shape through chunked_merge reaches the model, not a swap."""
    with pytest.raises(AssertionError, match="reached the model path"):
        chunked_merge(
            "def f():\n    a = 1\n    b = 2\n    return a + b\n",
            "def f():\n    a = 1\n    return a + b\nX = 4\n",
            "m.py", _no_model, language="python", replace="f",
        )
