"""Issues 150 and 163: renaming in files that are not UTF-8 or have old Mac line ends, and failed searches."""

from __future__ import annotations

import asyncio
import os
import shutil
import subprocess
import sys
from collections import defaultdict
from types import SimpleNamespace

import pytest
from time_limit import ENOUGH_TIME

from fastedit import batch_refactor
from fastedit.inference.move_to_file import move_to_file
from fastedit.inference.rename import do_cross_file_rename

SOURCE = "# über a, not a use\ndef a():\n    return 'é a'\n\n\nprint('ü', a())\n"
RENAMED = SOURCE.replace("def a(", "def neu(").replace(" a())", " neu())")
WAYS = ["command line", "MCP tool"]
pytestmark = pytest.mark.skipif(shutil.which("tldr") is None, reason="needs tldr")


@pytest.fixture
def root(tmp_path, monkeypatch):
    monkeypatch.setenv("FASTEDIT_BACKUP_DIR", str(tmp_path / "backups"))
    folder = tmp_path / "project"
    folder.mkdir()
    subprocess.run(["git", "init", "-q", str(folder)], check=True, timeout=ENOUGH_TIME)
    return folder


def _rename(way, path, new, *, everywhere=False, dry_run=False):
    if way == "command line":
        command = [sys.executable, "-m", "fastedit", "rename-all" if everywhere else "rename", str(path), "a", new, *(["--dry-run"] if dry_run else [])]
        done = subprocess.run(command, capture_output=True, text=True, timeout=ENOUGH_TIME, check=False)
        return done.stdout + done.stderr
    tools_ast = pytest.importorskip("fastedit.mcp.tools_ast")
    from fastedit.mcp.backup import BackupStore

    state = {"file_locks": defaultdict(asyncio.Lock), "backups": BackupStore()}
    context = SimpleNamespace(request_context=SimpleNamespace(lifespan_context=state))
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(tools_ast, "mcp", SimpleNamespace(get_context=lambda: context))
        return asyncio.run((tools_ast.fast_rename_all if everywhere else tools_ast.fast_rename)(str(path), "a", new, dry_run=dry_run))


@pytest.mark.parametrize("way", WAYS)
@pytest.mark.parametrize("everywhere", [False, True])
@pytest.mark.parametrize("encoding", ["latin-1", "utf-8", "utf-8-sig"])
@pytest.mark.parametrize("line_end", ["\n", "\r\n", "\r"])
def test_the_file_keeps_its_encoding(root, way, everywhere, encoding, line_end):
    path = root / "s.py"
    path.write_bytes(SOURCE.replace("\n", line_end).encode(encoding))
    answer = _rename(way, root if everywhere else path, "neu", everywhere=everywhere)
    assert path.read_bytes() == RENAMED.replace("\n", line_end).encode(encoding), answer
    assert "2 replacement(s)" in answer


@pytest.mark.parametrize("way", WAYS)
@pytest.mark.parametrize("everywhere", [False, True])
@pytest.mark.parametrize("name", ["łódź", "né"])
def test_a_name_that_is_not_ascii_is_refused_in_an_unknown_encoding(root, way, everywhere, name):
    """Latin-1 is only a guess: in another encoding the byte for é is another character."""
    (root / "other.py").write_text("from s import a\n\na()\n")
    path = root / "s.py"
    path.write_bytes(SOURCE.encode("latin-1"))
    answer = _rename(way, root if everywhere else path, name, everywhere=everywhere)
    assert f"'{name}' has characters that are not ASCII" in answer
    assert path.read_bytes() == SOURCE.encode("latin-1")
    assert (root / "other.py").read_text() == "from s import a\n\na()\n"


@pytest.mark.parametrize("way", WAYS)
@pytest.mark.parametrize("everywhere", [False, True])
def test_a_failed_search_is_not_taken_for_no_uses(root, tmp_path, monkeypatch, way, everywhere):
    (root / "s.py").write_text(SOURCE)
    fake = tmp_path / "bin" / "tldr"
    fake.parent.mkdir()
    fake.write_text("#!/bin/sh\necho 'index broken' >&2\nexit 3\n")
    fake.chmod(0o755)
    monkeypatch.setenv("PATH", str(fake.parent), prepend=os.pathsep)
    answer = _rename(way, root if everywhere else root / "s.py", "neu", everywhere=everywhere)
    assert "Error: tldr references failed: index broken" in answer
    assert (root / "s.py").read_text() == SOURCE


@pytest.mark.skipif(not hasattr(os, "geteuid") or os.geteuid() == 0, reason="needs a file that is really locked")
@pytest.mark.parametrize("way", WAYS)
def test_a_file_that_cannot_be_read_is_named(root, way):
    (root / "s.py").write_text(SOURCE)
    (root / "locked.py").write_text("a()\n")
    (root / "locked.py").chmod(0)
    try:
        answer = _rename(way, root, "neu", everywhere=True)
    finally:
        (root / "locked.py").chmod(0o644)
    assert "Warning: 'a' was not looked for in 1 path(s) that cannot be read" in answer
    assert (root / "s.py").read_text() == RENAMED


@pytest.mark.parametrize("first", ["", "# user\n"])
@pytest.mark.parametrize("encoding", ["utf-8", "utf-8-sig", "latin-1"])
def test_uses_in_a_file_with_old_mac_line_ends_are_found(root, first, encoding):
    """Issue 163: tldr takes such a file for one line, so a comment at its start hides everything."""
    user = f"{first}from s import a\n\nprint('é', a())\n".replace("\n", "\r").encode(encoding)
    (root / "s.py").write_text("def a():\n    return 1\n")
    (root / "t.py").write_text("x = 1\n")
    (root / "u.py").write_bytes(user)

    def fastedit(*arguments):
        done = subprocess.run([sys.executable, "-m", "fastedit", *map(str, arguments)], capture_output=True, text=True, timeout=ENOUGH_TIME, check=False)
        return done.stdout + done.stderr

    assert "'a' has 2 reference(s) in 1 other file(s)" in fastedit("delete", root / "s.py", "a")
    assert "in 2 file(s), 3 replacement(s)" in fastedit("rename-all", root, "a", "neu")
    assert (root / "u.py").read_bytes() == user.replace(b"import a", b"import neu").replace(b"a()", b"neu()")
    assert "Moved: neu" in fastedit("move-to-file", "neu", root / "s.py", root / "t.py")
    assert (root / "u.py").read_bytes() == user.replace(b"from s import a", b"from t import neu").replace(b"a()", b"neu()")


@pytest.mark.parametrize("text", ["# über\ndef a():\n    return 1\n", "# x\rdef a():\r    return 1\r"], ids=["latin-1", "bare CR"])
def test_the_kind_of_a_definition_is_known(root, text):
    (root / "s.py").write_bytes(text.encode("latin-1"))
    (root / "u.py").write_text("from s import a\n\na()\n")
    plans = {kind: do_cross_file_rename(root, "a", "neu", kind_filter=kind) for kind in ("function", "class")}
    assert {kind: sorted(path.name for path in plan) for kind, plan in plans.items()} == {"function": ["s.py", "u.py"], "class": []}


@pytest.mark.parametrize("way", WAYS)
def test_a_utf_16_file_with_the_name_is_named(root, way):
    (root / "s.py").write_text(SOURCE)
    (root / "w.py").write_bytes("from s import a\n".encode("utf-16"))
    (root / "other.py").write_bytes("ab = 1\n".encode("utf-16"))
    answer = _rename(way, root, "neu", everywhere=True)
    assert "Warning: 'a' was not looked for in 1 path(s) that cannot be read, such as " in answer
    assert "w.py" in answer


def test_delete_refuses_when_a_utf_16_file_has_the_name(root):
    (root / "s.py").write_text("def a():\n    return 1\n\n\ndef b():\n    return 2\n")
    (root / "w.py").write_bytes("from s import a\n".encode("utf-16"))
    command = [sys.executable, "-m", "fastedit", "delete", str(root / "s.py"), "a"]
    refused = subprocess.run(command, capture_output=True, text=True, timeout=ENOUGH_TIME, check=False)
    assert refused.returncode != 0
    assert "it is UTF-16 text" in refused.stderr
    assert "def a" in (root / "s.py").read_text()
    subprocess.run([*command, "--force"], capture_output=True, timeout=ENOUGH_TIME, check=True)
    assert "def a" not in (root / "s.py").read_text()


def test_a_batch_rename_keeps_the_encoding(root):
    user = "// über\nfunction f() {\n  return a();\n}\n"
    (root / "s.py").write_text("def a():\n    return 1\n")
    (root / "u.js").write_bytes(user.encode("latin-1"))
    entries = {entry.path: entry.new_bytes for entry in batch_refactor.plan_symbol_rename(root, "s.py", "a", "neu")}
    assert entries["u.js"] == user.replace("a()", "neu()").encode("latin-1")


@pytest.mark.parametrize(("ext", "function", "load"), [
    ("rb", "def {}\n  1\nend\n", "require_relative '{}'\n"), ("lua", "function {}()\n  return 1\nend\n", 'require "{}"\n'),
    ("c", "int {}(void) {{\n  return 1;\n}}\n", '#include "{}.c"\n'),
])
def test_move_to_file_finds_an_import_behind_a_bom(root, ext, function, load):
    (root / f"s.{ext}").write_text(function.format("a"))
    (root / f"t.{ext}").write_text(function.format("x"))
    (root / f"u.{ext}").write_bytes(load.format("s").encode("utf-8-sig"))
    move_to_file("a", str(root / f"s.{ext}"), str(root / f"t.{ext}"), None, root)
    assert (root / f"u.{ext}").read_bytes() == load.format("t").encode("utf-8-sig")
