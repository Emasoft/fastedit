"""Issue 228: `--after` finds a symbol in a file without a grammar, as delete, move and replace do."""
import asyncio
import json
import shutil
import tempfile
from collections import defaultdict
from pathlib import Path
from types import SimpleNamespace

import pytest

from fastedit import cli
from fastedit.inference.chunked_merge import chunked_merge

OCAML = "let y x =\n  x + 2\n\nlet z x =\n  x + 1\n\nlet w = 3\n"
NEW = "let q x =\n  x + 10\n"
pytestmark = pytest.mark.skipif(shutil.which("tldr") is None, reason="tldr gives the symbols")


@pytest.fixture
def run(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("FASTEDIT_MODEL_PATH", str(tmp_path / "no-model"))

    def command(name, text, *arguments):
        path = tmp_path / name
        path.write_text(text)
        monkeypatch.setattr("sys.argv", ["fastedit", arguments[0], str(path), *arguments[1:]])
        code = 0
        try:
            cli.main()
        except SystemExit as stopped:
            code = stopped.code
        return code, path.read_text(), capsys.readouterr().err

    return command


def test_the_new_lines_go_below_the_symbol(run):
    assert run("a.ml", OCAML, "edit", "--after", "z", "--snippet", NEW)[:2] == (0, OCAML.replace("let w", NEW + "\nlet w"))


@pytest.mark.parametrize(("name", "text"), [("a.ini", "[alpha]\na = 1\n\n[z]\nb = 2\n"), ("a.r", "z <- function(x) {\n  x\n}\n")])
def test_an_unknown_end_is_said_as_delete_says_it(run, name, text):
    code, now, said = run(name, text, "edit", "--after", "z", "--snippet", "c = 3")
    assert (code, now) == (1, text)
    assert "cannot tell where" in said
    assert said.splitlines()[0] == run(name, text, "delete", "z", "--force")[2].splitlines()[0]


def test_a_name_that_no_symbol_has(run):
    code, now, said = run("a.ml", OCAML, "edit", "--after", "nosuch", "--snippet", NEW)
    assert (code, now) == (1, OCAML)
    assert "Symbol 'nosuch' not found" in said
    assert "'z'" in said


def test_a_failure_of_tldr_is_not_a_missing_symbol(run, monkeypatch, tmp_path):
    program = tmp_path / "bin" / "tldr"
    program.parent.mkdir()
    program.write_text("#!/bin/sh\necho 'tldr: broken' >&2\nexit 1\n")
    program.chmod(0o755)
    monkeypatch.setenv("PATH", str(program.parent))
    code, now, said = run("a.ml", OCAML, "edit", "--after", "z", "--snippet", NEW)
    assert (code, now) == (1, OCAML)
    assert "it gave no answer (tldr: broken)" in said
    assert "not found" not in said


def test_the_second_edit_of_a_batch_counts_the_lines_of_the_first(run):
    edits = [{"after": "y", "snippet": NEW}, {"after": "z", "snippet": "let p = 1"}, {"after": "q", "snippet": "let r = 2"}]
    code, now, said = run("a.ml", OCAML, "batch-edit", "--edits", json.dumps(edits))
    assert (code, now) == (0, f"let y x =\n  x + 2\n\n{NEW}\nlet r = 2\n\nlet z x =\n  x + 1\n\nlet p = 1\n\nlet w = 3\n"), said


def test_the_text_counts_and_not_the_file(tmp_path):
    path = tmp_path / "a.ml"
    path.write_text("let other = 1\n")
    merged = chunked_merge(OCAML, NEW, str(path), None, language=None, after="z").merged_code
    assert merged == OCAML.replace("let w", NEW + "\nlet w")


@pytest.mark.parametrize("fails", ["TemporaryDirectory", "write_bytes"])
def test_the_file_is_not_read_when_the_copy_cannot_be_written(tmp_path, monkeypatch, fails):
    """The lines of the file can differ from those of the text, and the edit would go to the wrong place."""
    path = tmp_path / "a.ml"
    path.write_text("let other = 1\n\n" + OCAML)

    def full(*_args, **_options):
        raise OSError(28, "No space left on device")

    monkeypatch.setattr(tempfile if fails == "TemporaryDirectory" else Path, fails, full)
    with pytest.raises(ValueError, match="could not be written .*No space left"):
        chunked_merge(OCAML, NEW, str(path), None, language=None, after="z")


def test_the_tool_of_the_server(tmp_path, monkeypatch):
    pytest.importorskip("mcp")
    from fastedit.mcp import tools_edit
    from fastedit.mcp.backup import BackupStore

    state = {"file_locks": defaultdict(asyncio.Lock), "backups": BackupStore(), "snapshots": {}, "backend_kind": "llm", "backend": None}
    context = SimpleNamespace(request_context=SimpleNamespace(lifespan_context=state))
    monkeypatch.setattr(tools_edit, "mcp", SimpleNamespace(get_context=lambda: context))
    path = tmp_path / "a.ml"
    path.write_text(OCAML)
    said = asyncio.run(tools_edit.fast_edit(file_path=str(path), edit_snippet=NEW, after="z"))
    assert path.read_text() == OCAML.replace("let w", NEW + "\nlet w"), said
