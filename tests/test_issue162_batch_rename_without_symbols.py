"""Issue 162: a batch rename and files that have no symbols of their own."""

from __future__ import annotations

import shutil
import subprocess

import pytest
from time_limit import ENOUGH_TIME

from fastedit import batch_refactor

pytestmark = pytest.mark.skipif(shutil.which("tldr") is None, reason="needs tldr")


@pytest.fixture
def root(tmp_path):
    subprocess.run(["git", "init", "-q", str(tmp_path)], check=True, timeout=ENOUGH_TIME)
    return tmp_path


@pytest.mark.parametrize(("name", "text"), [
    ("u.pyi", "from s import a\n\nx = a()\n"), ("u.js", "a();\n"), ("u.lua", "a()\n"), ("u.js", "// über\na();\n"),
], ids=["pyi", "js", "lua", "js in latin-1"])
def test_a_batch_rename_takes_files_without_symbols(root, name, text):
    (root / "s.py").write_text("def a():\n    return 1\n")
    (root / name).write_bytes(text.encode("latin-1"))
    entries = {entry.path: entry.new_bytes for entry in batch_refactor.plan_symbol_rename(root, "s.py", "a", "neu")}
    assert sorted(entries) == sorted(["s.py", name])
    assert entries[name] == text.replace("import a", "import neu").replace("a()", "neu()").encode("latin-1")


def test_a_batch_rename_still_refuses_a_file_that_loses_its_symbols(root, monkeypatch):
    (root / "s.py").write_text("def a():\n    return 1\n")
    real = batch_refactor.get_ast_map_from_source
    monkeypatch.setattr(batch_refactor, "get_ast_map_from_source", lambda text, path: [] if "neu" in text else real(text, path))
    with pytest.raises(batch_refactor.BatchRenameError, match="did not parse"):
        batch_refactor.plan_symbol_rename(root, "s.py", "a", "neu")
