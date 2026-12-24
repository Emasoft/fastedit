"""Issue 158: move-to-file notices a failed search for imports, and more than 10,000 uses are found."""

from __future__ import annotations

import asyncio
import os
import shutil
import subprocess
import sys
from collections import defaultdict
from types import SimpleNamespace

import pytest

SOURCE = "def a():\n    return 1\n\n\ndef b():\n    return 2\n"
pytestmark = pytest.mark.skipif(shutil.which("tldr") is None or sys.platform == "win32", reason="needs tldr and a shell script")


@pytest.fixture
def project(tmp_path, monkeypatch):
    monkeypatch.setenv("FASTEDIT_BACKUP_DIR", str(tmp_path / "backups"))
    root = tmp_path / "project"
    root.mkdir()
    subprocess.run(["git", "init", "-q", str(root)], check=True, timeout=60)
    (root / "s.py").write_text(SOURCE)
    (root / "t.py").write_text("x = 1\n")
    return root


def _fastedit(*arguments):
    done = subprocess.run([sys.executable, "-m", "fastedit", *map(str, arguments)], capture_output=True, text=True, timeout=300, check=False)
    return done.returncode, done.stdout + done.stderr


def _move(project, way, *options):
    if way == "command line":
        return _fastedit("move-to-file", "a", project / "s.py", project / "t.py", *options)
    tools_ast = pytest.importorskip("fastedit.mcp.tools_ast")
    context = SimpleNamespace(request_context=SimpleNamespace(lifespan_context={"file_locks": defaultdict(asyncio.Lock)}))
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(tools_ast, "mcp", SimpleNamespace(get_context=lambda: context))
        answer = asyncio.run(tools_ast.fast_move_to_file("a", str(project / "s.py"), str(project / "t.py"), dry_run=bool(options)))
    return int(answer.startswith("Error")), answer


def _break_the_search(tmp_path, monkeypatch, answer):
    """`tldr references` gives *answer*; every other command of tldr still works."""
    fake = tmp_path / "bin" / "tldr"
    fake.parent.mkdir()
    fake.write_text(f'#!/bin/sh\nif [ "$1" = references ]; then {answer}; exit 0; fi\nexec "{shutil.which("tldr")}" "$@"\n')
    fake.chmod(0o755)
    monkeypatch.setenv("PATH", str(fake.parent), prepend=":")


@pytest.mark.parametrize("way", ["command line", "MCP tool"])
@pytest.mark.parametrize("answer", ["echo 'index broken' >&2; exit 3", "echo nonsense", ":"], ids=["error", "no JSON", "nothing"])
@pytest.mark.parametrize("dry_run", [False, True])
def test_a_failed_search_stops_the_move(project, tmp_path, monkeypatch, way, answer, dry_run):
    (project / "u.py").write_text("from s import a\n\nprint(a())\n")
    _break_the_search(tmp_path, monkeypatch, answer)
    before = {path.name: path.read_bytes() for path in project.glob("*.py")}
    code, text = _move(project, way, *(["--dry-run"] if dry_run else []))
    assert code == 1
    assert "tldr references" in text
    assert {path.name: path.read_bytes() for path in project.glob("*.py")} == before


def test_a_search_that_takes_too_long_stops_the_move(project, tmp_path, monkeypatch):
    from fastedit.inference import move_to_file as module

    _break_the_search(tmp_path, monkeypatch, "sleep 30")
    monkeypatch.setattr(module, "_SEARCH_TIMEOUT_S", 1)
    with pytest.raises(ValueError, match="it did not finish in 1 s"):
        module.move_to_file("a", str(project / "s.py"), str(project / "t.py"), None, project)
    assert (project / "s.py").read_text() == SOURCE


@pytest.mark.parametrize("left", ["", "\ndef b\n  2\nend\n"], ids=["nothing left", "something left"])
def test_imports_that_name_the_file_need_the_search_only_when_something_is_left(project, tmp_path, monkeypatch, left):
    """fastedit finds these imports itself, but only tldr knows which files use the moved function (issue 159)."""
    (project / "s.rb").write_text("def a\n  1\nend\n" + left)
    (project / "t.rb").write_text("def x\n  1\nend\n")
    (project / "u.rb").write_text("require_relative 's'\n\nputs a\n")
    _break_the_search(tmp_path, monkeypatch, "exit 3")
    code, text = _fastedit("move-to-file", "a", project / "s.rb", project / "t.rb")
    assert code == bool(left), text
    assert (project / "u.rb").read_text() == f"require_relative '{'s' if left else 't'}'\n\nputs a\n"


@pytest.mark.skipif(not hasattr(os, "geteuid") or os.geteuid() == 0, reason="needs a folder that is really locked")
@pytest.mark.parametrize("way", ["command line", "MCP tool"])
def test_a_folder_that_cannot_be_read_gives_a_warning(project, way):
    """There is no option to go on, so a locked folder must not stop every move."""
    (project / "u.py").write_text("from s import a\n\nprint(a())\n")
    (project / "locked").mkdir()
    (project / "locked" / "v.py").write_text("y = 1\n")
    subprocess.run(["git", "-C", str(project), "add", "locked/v.py"], check=True, timeout=60)
    (project / "locked").chmod(0)
    try:
        code, text = _move(project, way)
    finally:
        (project / "locked").chmod(0o755)
    assert code == 0, text
    assert "Warning: imports of 'a' were not looked for in 1 path(s) that cannot be read" in text
    assert (project / "u.py").read_text() == "from t import a\n\nprint(a())\n"


@pytest.fixture
def busy_project(project):
    """18,003 uses in three files: with the old limit of 10,000 the last file was left out."""
    for number in range(3):
        (project / f"u{number}.py").write_text("from s import a\n" + "a()\n" * 6000)
    return project


def test_every_import_is_rewritten_with_more_than_10000_uses(busy_project):
    code, text = _move(busy_project, "command line")
    assert code == 0, text
    assert [(busy_project / f"u{number}.py").read_text().splitlines()[0] for number in range(3)] == ["from t import a"] * 3


def test_every_use_is_renamed_with_more_than_10000_uses(busy_project):
    code, text = _fastedit("rename-all", busy_project, "a", "renamed")
    assert code == 0, text
    assert [(busy_project / f"u{number}.py").read_text() for number in range(3)] == ["from s import renamed\n" + "renamed()\n" * 6000] * 3
