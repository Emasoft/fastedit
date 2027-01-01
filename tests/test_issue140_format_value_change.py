"""Issue 140: the library writes a changed value of a format symbol, as the command line does."""

from __future__ import annotations

import asyncio
import json
import subprocess
import sys
from collections import defaultdict
from types import SimpleNamespace

import pytest
from time_limit import ENOUGH_TIME

from fastedit.inference.chunked_merge import chunked_merge
from fastedit.inference.symbols import BatchEdit, batch_chunked_merge

YAML = "server:\n  host: 1\n  port: 2\n\nother:\n  y: 2\n"
NESTED = "root:\n  server:\n    host: 1\n    port: 2\n  b: 3\n"
MARKDOWN = "## A\n\nold text: 1\n\n### sub\n\nkept: 1\n\n## B\n\nbee\n"
CASES = {
    "one value": ("a.yaml", "yaml", "server", YAML, "server:\n  host: 9\n  port: 2\n", ("host: 1", "host: 9")),
    "the other value": ("a.yaml", "yaml", "server", YAML, "server:\n  host: 1\n  port: 9\n", ("port: 2", "port: 9")),
    "short key": ("a.yaml", "yaml", "a", "a:\n  host: 1\n  port: 2\n", "a:\n  host: 9\n  port: 2\n", ("host: 1", "host: 9")),
    "nested key": ("a.yaml", "yaml", "server", NESTED, "  server:\n    host: 9\n    port: 2\n", ("host: 1", "host: 9")),
    "qualified name": ("a.yaml", "yaml", "root.server", NESTED, "  server:\n    host: 9\n    port: 2\n", ("host: 1", "host: 9")),
    "markdown with a subsection": (
        "a.md", "markdown", "A", MARKDOWN, "## A\n\nold text: 2\n\n### sub\n\nkept: 1\n", ("old text: 1", "old text: 2"),
    ),
}


def _no_model(*_args, **_kwargs):
    raise AssertionError("the model must not be called")


class _ModelCalled(Exception):
    pass


def _model(*_args, **_kwargs):
    raise _ModelCalled


@pytest.mark.parametrize("case", CASES)
def test_the_library(case):
    name, language, symbol, source, snippet, (old, new) = CASES[case]
    result = chunked_merge(source, snippet, name, _no_model, language=language, replace=symbol)
    assert result.merged_code == source.replace(old, new)


@pytest.mark.parametrize("case", CASES)
def test_the_batch_route(case):
    name, language, symbol, source, snippet, (old, new) = CASES[case]
    result = batch_chunked_merge(source, [BatchEdit(snippet=snippet, replace=symbol)], name, _no_model, language=language)
    assert result.merged_code == source.replace(old, new)


@pytest.mark.parametrize("case", CASES)
def test_the_command_line(tmp_path, monkeypatch, case):
    monkeypatch.setenv("FASTEDIT_BACKUP_DIR", str(tmp_path / "backups"))
    name, _language, symbol, source, snippet, (old, new) = CASES[case]
    for args in (
        ["edit", "FILE", "--replace", symbol, "--snippet", snippet],
        ["batch-edit", "FILE", "--edits", json.dumps([{"replace": symbol, "snippet": snippet}])],
    ):
        path = tmp_path / name
        path.write_text(source)
        done = subprocess.run(
            [sys.executable, "-m", "fastedit", *(str(path) if arg == "FILE" else arg for arg in args)],
            capture_output=True, text=True, timeout=ENOUGH_TIME, check=False,
        )
        assert done.returncode == 0, done.stderr
        assert path.read_text() == source.replace(old, new), args[0]


def test_the_mcp_tool(tmp_path, monkeypatch):
    pytest.importorskip("mcp")
    from fastedit.mcp import tools_edit
    from fastedit.mcp.backup import BackupStore

    monkeypatch.setenv("FASTEDIT_BACKUP_DIR", str(tmp_path / "backups"))
    state = {
        "backend_kind": "llm", "backend": SimpleNamespace(merge_auto=_no_model), "snapshots": {},
        "backups": BackupStore(), "file_locks": defaultdict(asyncio.Lock),
    }
    context = SimpleNamespace(request_context=SimpleNamespace(lifespan_context=state))
    monkeypatch.setattr(tools_edit, "mcp", SimpleNamespace(get_context=lambda: context))
    path = tmp_path / "a.yaml"
    path.write_text(YAML)
    asyncio.run(tools_edit.fast_edit(file_path=str(path), edit_snippet="server:\n  host: 9\n  port: 2\n", replace="server"))
    assert path.read_text() == YAML.replace("host: 1", "host: 9")


TLS = "server:\n  host: 1\n  port: 2\n  tls:\n    a: 1\n    b: 2\n"


@pytest.mark.parametrize(("source", "snippet"), [
    (YAML, "server:\n  host: 9\n"),
    (YAML, "  host: 9\n  port: 2\n"),
    (YAML, "server:\n  host: 9\nnew:\n  z: 3\n"),
    (YAML, "server:\n  port: 2\nnew:\n  a: 1\n  b: 2\n"),
    (TLS, TLS.replace("  port: 2\n", "").replace("host: 1", "host: 9")),
    (TLS, TLS.replace("  port: 2\n", "")),
    (TLS, TLS.replace("  port: 2\n", "") + "    c: 3\n    d: 4\n"),
    ("server:\n  # why\n  host: 1\n  port: 2\n", "server:\n  host: 9\n  port: 2\n"),
], ids=["a key left out", "no first line", "a key left out, a new one below", "a key left out, a larger one below", "a key left out, the last line stays", "only left out", "left out, others added", "a comment left out"])
def test_what_leaves_something_out_is_still_not_swapped(source, snippet):
    """The swap would delete it. The model has to decide, as before."""
    with pytest.raises(_ModelCalled):
        chunked_merge(source, snippet, "a.yaml", _model, language="yaml", replace="server")


@pytest.mark.parametrize(("name", "target", "source", "snippet"), [
    ("a.yaml", "server", YAML, "server:\n  host: 9\nnew:\n  a: 1\n  b: 2\n"),
    ("a.toml", "a", "[a]\nx = 1\ny = 2\n", "[a]\nx = 9\n\n[n]\nr = 1\ns = 2\n"),
], ids=["yaml", "toml"])
def test_the_command_line_does_not_count_the_lines_of_a_new_symbol(tmp_path, monkeypatch, name, target, source, snippet):
    """Without a model the edit fails; it wrote the snippet and dropped the line that is left out."""
    for variable in ("FASTEDIT_BACKUP_DIR", "FASTEDIT_HUB_DIR", "FASTEDIT_MODEL_PATH"):
        monkeypatch.setenv(variable, str(tmp_path / variable.lower()))
    path = tmp_path / name
    path.write_text(source)
    done = subprocess.run(
        [sys.executable, "-m", "fastedit", "edit", str(path), "--replace", target, "--snippet", snippet],
        capture_output=True, text=True, timeout=ENOUGH_TIME, check=False,
    )
    assert (done.returncode, path.read_text()) == (1, source), done.stderr


def test_a_new_symbol_below_the_whole_target_is_written():
    snippet = "server:\n  host: 9\n  port: 2\nnew:\n  z: 3\n"
    merged = chunked_merge(YAML, snippet, "a.yaml", _no_model, language="yaml", replace="server").merged_code
    assert merged == snippet + YAML[YAML.index("\nother"):]


def test_a_markdown_paragraph_left_out_is_still_not_swapped():
    with pytest.raises(_ModelCalled):
        chunked_merge(MARKDOWN, MARKDOWN.split("## B")[0].replace("old text: 1\n\n", ""), "a.md", _model, language="markdown", replace="A")
