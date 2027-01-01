"""Issues 52 and 53, and the issue 47 remainder: no 0-token path silently drops
an original line a marker-free snippet did not restate."""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

import pytest
from time_limit import ENOUGH_TIME

from fastedit.data_gen.ast_analyzer import detect_language
from fastedit.inference.chunked_merge import (
    _multi_unit_replace_snippet,
    _snippet_splice_covers_deleted_lines,
    chunked_merge,
    get_ast_map_from_source,
)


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
        assert "Traceback" not in proc.stderr, proc.stderr
        out = proc.stdout + proc.stderr
        assert "File unchanged" in out or "Model not found locally" in out, out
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



def test_issue52_one_shared_line_body_snippet_is_merged_not_swapped():
    """A body-only snippet restating ONE original line (`return b`) is anchored to it: the
    text-match inserts `c = fresh()` before it and keeps `a` and `b` (no whole-body swap, no
    model call). Probed: the direct swap is never reached for this shape."""
    result = chunked_merge(
        "def run(data):\n    a = load(data)\n    b = a * 2\n    return b\n",
        "    c = fresh()\n    return b\n",
        "r.py", _no_model, language="python", replace="run",
    )
    assert result.merged_code == (
        "def run(data):\n    a = load(data)\n    b = a * 2\n    c = fresh()\n    return b\n"
    )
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
        assert "Traceback" not in proc.stderr, proc.stderr
        out = proc.stdout + proc.stderr
        assert "File unchanged" in out or "Model not found locally" in out, out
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


# ------------------------------------------- shape gate: units and indentation

def _gate(source, snippet, language, name, ext):
    """_multi_unit_replace_snippet for the definition *name* of *source*."""
    nodes = get_ast_map_from_source(source, "f" + ext, language)
    target = next(n for n in nodes if n.name == name)
    lines = source.splitlines(keepends=True)
    func = "".join(lines[target.line_start - 1:target.line_end])
    return _multi_unit_replace_snippet(
        snippet, target, func, lines[target.line_start - 1], language, "f" + ext,
    )


_RUST = "#[derive(Debug)]\nstruct P {\n    x: i32,\n}\n\nfn other() {}\n"


def test_rust_attribute_plus_struct_is_one_unit():
    """A Rust #[derive] attribute is attached to its struct: one unit, the gate does not apply."""
    snippet = "#[derive(Debug, Clone)]\nstruct P {\n    x: i32,\n}\n"
    assert _gate(_RUST, snippet, "rust", "P", ".rs") is None


def test_rust_attribute_plus_two_structs_is_two_units():
    """Control for the test above: a second struct makes two units, so the gate does fire."""
    snippet = "#[derive(Debug)]\nstruct P {\n    x: i32,\n}\n\nstruct Q {\n    y: i32,\n}\n"
    assert _gate(_RUST, snippet, "rust", "P", ".rs") == 2


def test_snippet_with_parse_errors_has_no_unit_count():
    """A snippet that does not parse has no reliable unit count: the gate returns None."""
    original = "def run(data):\n    a = 1\n    return a\n"
    snippet = "def run(data:\n    a = (1\n    return a\n"
    assert _gate(original, snippet, "python", "run", ".py") is None


_TAB_CLASS = "class C:\n\tdef m(self):\n\t\treturn 1\n\n\tdef n(self):\n\t\treturn 2\n"


def test_tab_indented_two_definition_snippet_is_gated():
    """A snippet starting at the tab-indented method head level and holding two defs is gated."""
    snippet = "\tdef m(self):\n\t\treturn 3\n\n\tdef extra(self):\n\t\treturn 4\n"
    assert _gate(_TAB_CLASS, snippet, "python", "m", ".py") == 2


def test_tab_indented_body_snippet_one_tab_deeper_is_not_gated():
    """A body snippet one tab deeper than the head line, nested def included, is an in-body edit."""
    body = "\t\tx = 5\n\t\treturn 3\n"
    nested = "\t\tdef inner():\n\t\t\treturn 1\n\n\t\treturn inner()\n"
    assert _gate(_TAB_CLASS, body, "python", "m", ".py") is None
    assert _gate(_TAB_CLASS, nested, "python", "m", ".py") is None


def test_gate_refuses_a_new_line_that_restates_an_earlier_original():
    """Reordering refuses: `x = 1` re-appears after the anchor `mid = 2`, so it is a new line in
    a later gap and the original `x = 1` (gap before `mid = 2`) stays uncovered."""
    assert not _snippet_splice_covers_deleted_lines(
        "def f():\n    x = 1\n    mid = 2\n    end = 3\n",
        "def f():\n    mid = 2\n    x = 1\n    tail = 4\n",
    )



def test_typescript_overloads_plus_implementation_are_one_replacement():
    """Overload signatures plus the implementation, all named f, are ONE symbol: not gated."""
    original = (
        "function f(a: string): string;\nfunction f(a: any): any {\n  return a;\n}\n\n"
        "function other(): number {\n  return 9;\n}\n"
    )
    snippet = (
        "function f(a: string): string;\nfunction f(a: number): number;\n"
        "function f(a: any): any {\n  return a;\n}\n"
    )
    assert _gate(original, snippet, "typescript", "f", ".ts") is None


def test_python_overload_stubs_plus_implementation_are_one_replacement():
    """@overload stubs plus the implementation, all named f, are ONE symbol: not gated."""
    original = "@overload\ndef f(a: int) -> int: ...\ndef f(a):\n    return a\n"
    snippet = (
        "@overload\ndef f(a: int) -> int: ...\n@overload\ndef f(a: str) -> str: ...\n"
        "def f(a):\n    return a\n"
    )
    assert _gate(original, snippet, "python", "f", ".py") is None


def test_definition_plus_differently_named_definition_is_still_gated():
    """Control for the overload tests: two definitions with DIFFERENT names stay gated."""
    original = "def f(a):\n    return a\n"
    snippet = "def f(a):\n    return a\n\n\ndef g():\n    return 1\n"
    assert _gate(original, snippet, "python", "f", ".py") == 2


def test_elixir_attribute_plus_def_is_still_gated():
    """An Elixir `@doc` plus `def` is two units (the attribute is no definition): gated."""
    original = 'defmodule M do\n  @doc "old"\n  def hello do\n    :world\n  end\nend\n'
    snippet = '  @doc "new"\n  def hello do\n    :moon\n  end\n'
    assert _gate(original, snippet, "elixir", "hello", ".ex") == 2


def test_open_trailing_gap_keeps_the_count_rule():
    """A heading plus one reworded bullet of three leaves two deletions in the open trailing gap: refused."""
    original = "## A\n\n- one\n- two\n- three\n"
    assert not _snippet_splice_covers_deleted_lines(original, "## A\n\n- one, reworded\n")
    # As many new lines as trailing deletions still passes (a full rewrite).
    assert _snippet_splice_covers_deleted_lines(original, "## A\n\n- uno\n- due\n- tre\n")


def test_trait_rejection_names_the_text_trait_check():
    """A text-trait-only rejection names that check and its counts, not the line rules."""
    from types import SimpleNamespace

    from fastedit.write_gates import _rejection_cause_and_advice

    trait = SimpleNamespace(rejection_categories=("trait",), chunks_rejected=2, chunks_used=2)
    cause, advice = _rejection_cause_and_advice(trait)
    assert cause.startswith("every merge attempt failed the text-trait check: a count of lines")
    assert "dropped, invented" not in cause
    # A keep marker leaked into the merge on a plain-text file: not offered there.
    assert "keep marker" not in advice
    both = SimpleNamespace(
        rejection_categories=("faithfulness", "trait"), chunks_rejected=3, chunks_used=3,
    )
    cause, advice = _rejection_cause_and_advice(both)
    assert "content-faithfulness or text-trait check" in cause
    assert "(3 chunk(s) rejected)" in cause
    assert "keep marker" not in advice
    faith = SimpleNamespace(rejection_categories=("faithfulness",), chunks_rejected=1, chunks_used=1)
    assert "put a keep marker" in _rejection_cause_and_advice(faith)[1]
