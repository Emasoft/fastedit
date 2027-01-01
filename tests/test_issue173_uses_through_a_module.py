"""Issues 169 and 173: move-to-file names the files that use the symbol without an import to change."""

from __future__ import annotations

import asyncio
import shutil
import subprocess
import sys
from collections import defaultdict
from pathlib import Path
from types import SimpleNamespace

import pytest
from time_limit import ENOUGH_TIME

from fastedit.inference.move_to_file import move_to_file

pytestmark = pytest.mark.skipif(shutil.which("tldr") is None, reason="needs tldr")
PY = {"s.py": "def a():\n    return 1\n\n\ndef b():\n    return 2\n", "t.py": "x = 1\n"}
TS = {"s.ts": "export function a() {\n  return 1;\n}\n\nexport function b() {\n  return 2;\n}\n", "t.ts": "export const x = 1;\n"}
JS = {"s.js": "function a() {\n  return 1;\n}\nexports.a = a;\n", "t.js": "const x = 1;\n"}
RS = {"src/s.rs": "pub fn a() -> i32 {\n    1\n}\n\npub fn b() -> i32 {\n    2\n}\n", "src/t.rs": "pub fn x() -> i32 {\n    3\n}\n"}
RB = {"s.rb": "def a\n  1\nend\n\ndef b\n  2\nend\n", "t.rb": "def x\n  3\nend\n"}


@pytest.fixture
def root(tmp_path, monkeypatch):
    monkeypatch.setenv("FASTEDIT_BACKUP_DIR", str(tmp_path / "backups"))
    folder = tmp_path / "project"
    folder.mkdir()
    subprocess.run(["git", "init", "-q", str(folder)], check=True, timeout=ENOUGH_TIME)
    return folder


def _move(root, files):
    for name, text in files.items():
        (root / name).parent.mkdir(parents=True, exist_ok=True)
        (root / name).write_text(text)
    source, target = [str(root / name) for name in files][:2]
    plan = move_to_file("a", source, target, None, root)
    return plan, [(Path(e["file"]).name, e["line"]) for e in plan.import_rewrites if e["manual_review"]]


@pytest.mark.parametrize(("files", "user", "text", "line"), [
    (PY, "u.py", "import s\n\nprint(s.a())\n", 3),
    (PY, "u.py", "import s as q\n\nprint(q.a())\n", 3),
    (PY, "u.py", "from s import *\n\nprint(a())\n", 3),
    (PY, "u.py", "import s\nfrom o import k\n\nprint(k.a(), s.a())\n", 4),
    (PY, "u.py", "import s\nfrom t import x\n\n\ndef f():\n    return s.a() + x\n", 6),
    (TS, "u.ts", "import * as s from './s';\n\nconsole.log(s.a());\n", 3),
    (RS, "src/main.rs", "mod s;\nmod t;\nuse crate::s;\n\nfn main() {\n    println!(\"{}\", s::a());\n}\n", 6),
    (RS, "src/main.rs", "mod s;\nmod t;\n\nfn main() {\n    println!(\"{}\", crate::s::a());\n}\n", 5),
    ({"p/__init__.py": PY["s.py"], "p/t.py": "x = 1\n"}, "u.py", "import p\n\nprint(p.a())\n", 3),
    (JS, "u.js", "const q = require('./s');\n\nq.a();\n", 3), (JS, "u.js", "const { a } = require('./s');\n\na();\n", 1),
    (TS, "u.ts", "const q = await import('./s');\n\nq.a();\n", 3),
    (PY, "u.py", "from importlib import import_module\n\nprint(import_module('s').a())\n", 3),
], ids=["module", "alias", "star", "after another object", "in a function", "ts namespace", "rust use", "rust path", "package",
        "commonjs", "commonjs names", "ts import call", "python import call"])
def test_a_use_through_the_module_is_listed(root, files, user, text, line):
    plan, review = _move(root, {**files, user: text})
    assert review == [(Path(user).name, line)]
    assert (root / user).read_text() == text
    assert "no import to change" not in plan.message


@pytest.mark.parametrize(("text", "listed"), [("import s\n\nx = s.a()\n", [("t.py", 3)]), ("from s import *\n\n\ndef f():\n    return a()\n", [])], ids=["module", "star"])
def test_the_target_itself_can_use_the_module(root, text, listed):
    """With the star import it finds its own definition after the move."""
    _plan, review = _move(root, {**PY, "t.py": text})
    assert review == listed


def test_a_file_with_both_forms_is_changed_and_listed(root):
    plan, review = _move(root, {**PY, "u.py": "import s\nfrom s import a\n\nprint(a(), s.a())\n"})
    assert (root / "u.py").read_text() == "import s\nfrom t import a\n\nprint(a(), s.a())\n"
    assert review == [("u.py", 4)]
    assert "imports rewritten: 1 entr(y/ies)" in plan.message


@pytest.mark.parametrize("text", [
    "import s\n\nprint(s.b())\n", "def a():\n    return 5\n\n\nprint(a())\n",
    "import s\n\n\ndef a():\n    return 5\n\n\nprint(a(), s.b())\n", "import s\n\n\ndef f(k):\n    return k.a() + s.b()\n",
], ids=["another function", "own function", "own function beside the module", "method of an object"])
def test_other_uses_are_not_listed(root, text):
    plan, review = _move(root, {**PY, "u.py": text})
    assert review == []
    assert "none (no import to change was found)" in plan.message


def test_a_use_of_another_module_loaded_with_a_call_is_not_listed(root):
    other = {"o.js": JS["s.js"].replace("1", "9"), "u.js": "const q = require('./o');\n\nq.a();\n"}
    assert _move(root, {**JS, **other})[1] == []


def test_a_kotlin_file_that_imports_a_java_class_still_counts(root):
    java = "package p;\n\npublic class A {\n    int n;\n}\n"
    files = {"p/A.java": java, "q/T.java": "package q;\n\nclass T {\n}\n", "u.kt": "import p.A\n\nval k = A()\n"}
    for name, text in files.items():
        (root / name).parent.mkdir(parents=True, exist_ok=True)
        (root / name).write_text(text)
    plan = move_to_file("A", str(root / "p/A.java"), str(root / "q/T.java"), None, root, dry_run=True)
    assert "u.kt" in [Path(entry["file"]).name for entry in plan.import_rewrites]


@pytest.mark.parametrize("way", ["command line", "MCP tool"])
def test_the_answer_names_files_that_need_no_change_and_files_to_review(root, way):
    """Issue 169: "no consumers found" was said although u.rb uses the function."""
    user = "require_relative 's'\nrequire_relative 't'\n\nputs a\n"
    module = "import s\n\nprint(s.a())\n"
    for name, text in {**RB, "u.rb": user, **PY, "u.py": module}.items():
        (root / name).write_text(text)
    answers = {}
    for ext in ("rb", "py"):
        source, target = str(root / f"s.{ext}"), str(root / f"t.{ext}")
        if way == "command line":
            command = [sys.executable, "-m", "fastedit", "move-to-file", "a", source, target]
            answers[ext] = subprocess.run(command, capture_output=True, text=True, timeout=ENOUGH_TIME, check=True, cwd=root).stdout
            continue
        tools_ast = pytest.importorskip("fastedit.mcp.tools_ast")
        context = SimpleNamespace(request_context=SimpleNamespace(lifespan_context={"file_locks": defaultdict(asyncio.Lock)}))
        with pytest.MonkeyPatch.context() as patch:
            patch.setattr(tools_ast, "mcp", SimpleNamespace(get_context=lambda context=context: context))
            answers[ext] = asyncio.run(tools_ast.fast_move_to_file("a", source, target))
    assert "no change needed, the target is imported already: 1 file(s)" in answers["rb"]
    assert "u.rb" in answers["rb"]
    assert "through a module named s" in answers["py"]
    assert ("u.py" in answers["rb"], "u.rb" in answers["py"]) == (False, False)  # another language
    assert (root / "u.rb").read_text() == user
    assert (root / "u.py").read_text() == module
