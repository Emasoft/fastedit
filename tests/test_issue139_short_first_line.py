"""Issue 139: the first line of the target is itself, however short it is."""

from __future__ import annotations

import subprocess
import sys

import pytest
from time_limit import ENOUGH_TIME

from fastedit.inference.chunked_merge import chunked_merge
from fastedit.inference.symbols import BatchEdit, batch_chunked_merge

YAML = "{key}:\n  host: 1\n  port: 2\n"
CASES = {
    "yaml one letter": ("a.yaml", "yaml", "a", YAML.format(key="a"), "  user: 4\n"),
    "yaml two letters": ("a.yaml", "yaml", "ab", YAML.format(key="ab"), "  user: 4\n"),
    "toml": ("a.toml", "toml", "a", "[a]\nx = 1\n", "y = 2\n"),
    "markdown": ("a.md", "markdown", "A", "# A\n\nfirst\n", "\nsecond\n"),
}


def _no_model(*_args, **_kwargs):
    raise AssertionError("the model must not be called")


@pytest.mark.parametrize("case", CASES)
def test_a_line_added_under_a_short_first_line(case):
    name, language, symbol, source, added = CASES[case]
    merged = chunked_merge(source, source + added, name, _no_model, language=language, replace=symbol).merged_code
    assert merged == source + added


@pytest.mark.parametrize("case", CASES)
def test_the_batch_route(case):
    name, language, symbol, source, added = CASES[case]
    result = batch_chunked_merge(source, [BatchEdit(snippet=source + added, replace=symbol)], name, _no_model, language=language)
    assert result.merged_code == source + added


def test_the_command_line(tmp_path, monkeypatch):
    monkeypatch.setenv("FASTEDIT_BACKUP_DIR", str(tmp_path / "backups"))
    path = tmp_path / "a.yaml"
    source = YAML.format(key="a")
    path.write_text(source)
    done = subprocess.run(
        [sys.executable, "-m", "fastedit", "edit", str(path), "--replace", "a", "--snippet", source + "  user: 4\n"],
        capture_output=True, text=True, timeout=ENOUGH_TIME, check=False,
    )
    assert done.returncode == 0, done.stderr
    assert "content-faithfulness" not in done.stderr
    assert path.read_text() == source + "  user: 4\n"


def test_a_short_line_in_the_middle_is_still_no_anchor():
    """Only the first line gets this: `b:` below it repeats too easily to say where an edit goes."""
    from fastedit.inference.text_match import _classify_edit_lines

    original = ["top:", "  b:", "    x: 1"]
    kinds = [kind for kind, *_ in _classify_edit_lines(original, ["top:", "  b:", "    y: 2"])]
    assert kinds == ["context", "new", "new"]

@pytest.mark.parametrize("first", ["a:", "[a]", "# A", "a {", "do"])
def test_the_first_line_is_an_anchor_however_short(first):
    from fastedit.inference.text_match import _classify_edit_lines

    kinds = [kind for kind, *_ in _classify_edit_lines([first, "  x = 1"], [first, "  y = 2"])]
    assert kinds == ["context", "new"]
