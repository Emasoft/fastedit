"""Issue 128: the blank line below a TOML table is not a part of the table."""

from __future__ import annotations

import json
import subprocess
import sys

import pytest
from time_limit import ENOUGH_TIME

from fastedit.inference.ast_utils import get_ast_map_from_source
from fastedit.inference.chunked_merge import chunked_merge

A, B, C = "[a]\nx = 1\n", "[b]\ny = 2\n", "[c]\nz = 3\n"
SOURCE = f"{A}\n{B}\n{C}"
NEW = "[n]\nq = 5\n"
CASES = {
    "replace": (["edit", "FILE", "--replace", "a", "--snippet", "[a]\nx = 9"], SOURCE.replace("x = 1", "x = 9")),
    "replace in a batch": (["batch-edit", "FILE", "--edits", json.dumps([{"replace": "b", "snippet": "[b]\ny = 9\n"}])], SOURCE.replace("y = 2", "y = 9")),
    "after": (["edit", "FILE", "--after", "a", "--snippet", NEW], f"{A}\n{NEW}\n{B}\n{C}"),
}


def _no_model(*_args, **_kwargs):
    raise AssertionError("the model must not be called")


@pytest.mark.parametrize("case", CASES)
def test_the_blank_line_below_stays(tmp_path, monkeypatch, case):
    monkeypatch.setenv("FASTEDIT_BACKUP_DIR", str(tmp_path / "backups"))
    path = tmp_path / "a.toml"
    path.write_text(SOURCE)
    args, expected = CASES[case]
    done = subprocess.run(
        [sys.executable, "-m", "fastedit", *(str(path) if arg == "FILE" else arg for arg in args)],
        capture_output=True, text=True, timeout=ENOUGH_TIME, check=False,
    )
    assert done.returncode == 0, done.stderr
    assert path.read_text() == expected


@pytest.mark.parametrize("snippet", ["[a]\nx = 9", "[a]\nx = 9\n", "[a]\nx = 9\n\n"])
def test_the_library_keeps_it_too(snippet):
    merged = chunked_merge(SOURCE, snippet, "a.toml", _no_model, language="toml", replace="a").merged_code
    assert merged == SOURCE.replace("x = 1", "x = 9")


def test_a_snippet_that_repeats_the_comment_of_the_next_table_writes_it_once():
    """That comment is still in the range of the table above it (issue 135). A shorter range must not double it."""
    source = f"{A}\n# about b\n{B}"
    merged = chunked_merge(source, "[a]\nx = 9\n\n# about b\n", "a.toml", _no_model, language="toml", replace="a").merged_code
    assert merged == source.replace("x = 1", "x = 9")


@pytest.mark.parametrize(("source", "end"), [
    ("[a]\nx = 1\n\n\n[b]\n", 2), ("[[a]]\nx = 1\n\n[b]\n", 2), ("[a]\n\n[b]\n", 1), ("[a]\nx = 1\n\n", 2), ("[a]\nx = 1\n\ny = 2\n[b]\n", 4),
], ids=["two blank lines", "array of tables", "empty table", "last table", "blank line between entries"])
def test_where_a_table_ends(source, end):
    table = get_ast_map_from_source(source, "a.toml")[0]
    assert (table.name, table.line_start, table.line_end) == ("a", 1, end)
