"""Issue 161: move-to-file says which names the source or the target lacks after the move."""

from __future__ import annotations

import asyncio
import subprocess
import sys
from collections import defaultdict
from types import SimpleNamespace

import pytest
from time_limit import ENOUGH_TIME

from fastedit.inference import move_to_file as module

B = "def b():\n    return 2\n"


@pytest.fixture
def move(tmp_path, monkeypatch):
    monkeypatch.setenv("FASTEDIT_BACKUP_DIR", str(tmp_path / "backups"))
    root = tmp_path / "project"
    root.mkdir()
    subprocess.run(["git", "init", "-q", str(root)], check=True, timeout=ENOUGH_TIME)

    def run(source, target="x = 1\n", symbol="a", dry_run=False, after=None):
        (root / "s.py").write_text(source)
        (root / "t.py").write_text(target)
        plan = module.move_to_file(symbol, str(root / "s.py"), str(root / "t.py"), after, root, dry_run)
        return [w.replace(str(root.resolve()) + "/", "").replace(str(root) + "/", "") for w in plan.warnings if "is left empty by this move" not in w]

    run.root = root
    return run


def lacking(warnings, name):
    """The names that the warning about *name* lists."""
    for warning in warnings:
        if warning.startswith(f"{name} lacks "):
            return warning.removeprefix(f"{name} lacks ").split(", which ")[0].split(", ")
    return []


@pytest.mark.parametrize("dry_run", [False, True])
@pytest.mark.parametrize(("source", "source_lacks", "target_lacks"), [
    (f"def a():\n    return 1\n\n\n{B}\n\ndef c():\n    return a()\n", ["a"], []),
    (f"def a():\n    return b()\n\n\n{B}", [], ["b"]),
    ("import os\n\n\ndef a():\n    return os.sep\n", [], ["os"]),
    ("import os.path as p\nfrom m import n\nK = 1\n\n\nclass C:\n    pass\n\n\ndef a(x: C = K):\n    return p, n, [y for y in x]\n", [], ["C", "K", "n", "p"]),
    ("count = 0\n\n\ndef a():\n    global count\n    count += 1\n", [], ["count"]),
    ("[(total := i) for i in range(3)]\n\n\ndef a():\n    return total\n", [], ["total"]),
    ("def d(f):\n    return f\n\n\n@d\ndef a():\n    return 1\n", [], ["d"]),
    ("from m import list\n\n\ndef a():\n    return list()\n", [], ["list"]),
], ids=["source uses it", "uses a function", "uses an import", "kinds", "global", "set in a comprehension", "decorator", "shadowed builtin"])
def test_the_missing_names_are_listed_per_file(move, dry_run, source, source_lacks, target_lacks):
    warnings = move(source, dry_run=dry_run)
    assert lacking(warnings, "s.py") == source_lacks
    assert lacking(warnings, "t.py") == target_lacks
    assert len(warnings) == bool(source_lacks) + bool(target_lacks)


@pytest.mark.parametrize(("source", "target"), [
    ("def a(n):\n    return a(n - 1) if n else len([])\n", "x = 1\n"),
    ("import os\nK = 1\n\n\ndef a(os, K=2):\n    return os, K\n", "x = 1\n"),
    ("import os\n\n\ndef a():\n    os = 1\n    return [os for os in range(os)], lambda os: os\n", "x = 1\n"),
    ("import os\nfrom m import n\n\n\ndef a():\n    import os\n    return os\n", "x = 1\n"),
    (f"import os\n\n\ndef a():\n    return os.sep, b\n\n\n{B}", "import os\nfrom s import b\n"),
    ("def a():\n    return 1\n\n\ndef b():\n    a = 2\n    return a, __name__\n", "x = 1\n"),
    ("def a():\n    return never_defined\n", "x = 1\n"),
    ("def a():\n    return 1\n", "from s import a\n\n\nprint(a())\n"),
], ids=["recursion", "parameters", "locals", "own import", "target has them", "local of the same name", "undefined before", "target imported it"])
def test_nothing_missing_means_no_warning(move, source, target):
    assert move(source, target) == []


def test_a_star_import_makes_it_unknown(move):
    (warning,) = move("from os.path import *\n\n\ndef a():\n    return join, len\n")
    assert warning.startswith("it is not known whether t.py lacks join:")
    assert "`from os.path import *` in s.py" in warning


def test_a_star_import_that_the_target_has_too_says_nothing(move):
    assert move("from os.path import *\n\n\ndef a():\n    return join\n", "from os.path import *\n") == []


def test_a_star_import_in_the_target_is_named(move):
    (warning,) = move("import os\n\n\ndef a():\n    return os\n", "from m import *\n")
    assert lacking([warning], "t.py") == ["os"]
    assert "`from m import *` provides them, which is not known" in warning


def test_a_moved_method_is_checked(move):
    warnings = move("import os\n\n\nclass C:\n# a note\n    def a(self):\n        return os\n\n    def z(self):\n        return 1\n", "class D:\n    def q(self):\n        return 2\n", symbol="C.a", after="D.q")
    assert lacking(warnings, "t.py") == ["os"]


@pytest.mark.parametrize(("source", "target", "where"), [
    ("import os\n\n\ndef a():\n    return os\n\n\ndef b(:\n    pass\n", "x = 1\n", "s.py"),
    ("import os\n\n\ndef a():\n    return os\n", "def b(:\n    pass\n", "t.py"),
], ids=["source", "target"])
def test_a_file_that_does_not_parse_is_named(move, source, target, where):
    """Without a word it would look as if nothing was missing."""
    (warning,) = move(source, target)
    assert warning == f"it was not checked which names the two files lack after the move: this version of Python cannot parse {where}."


def test_another_language_is_not_checked(tmp_path, move):
    root = move.root
    (root / "s.js").write_text("const k = 1;\n\nfunction a() {\n  return k;\n}\n")
    (root / "t.js").write_text("")
    plan = module.move_to_file("a", str(root / "s.js"), str(root / "t.js"), None, root, True)
    assert not any("lacks" in warning for warning in plan.warnings)


def test_the_command_line_prints_the_warning_on_stderr(move):
    root = move.root
    (root / "s.py").write_text("import os\n\n\ndef a():\n    return os\n")
    (root / "t.py").write_text("")
    done = subprocess.run(
        [sys.executable, "-m", "fastedit", "move-to-file", "a", "s.py", "t.py", "--dry-run"],
        cwd=root, capture_output=True, text=True, timeout=ENOUGH_TIME, check=False,
    )
    assert done.returncode == 0, done.stderr
    assert "lacks os" in done.stderr
    assert "lacks os" not in done.stdout


def test_the_mcp_answer_holds_the_warning(move, monkeypatch):
    pytest.importorskip("mcp")
    from fastedit.mcp import tools_ast

    root = move.root
    (root / "s.py").write_text("import os\n\n\ndef a():\n    return os\n")
    (root / "t.py").write_text("")
    context = SimpleNamespace(request_context=SimpleNamespace(lifespan_context={"file_locks": defaultdict(asyncio.Lock)}))
    monkeypatch.setattr(tools_ast, "mcp", SimpleNamespace(get_context=lambda: context))
    answer = asyncio.run(tools_ast.fast_move_to_file(symbol="a", from_file=str(root / "s.py"), to_file=str(root / "t.py"), dry_run=True))
    assert "Warning: " in answer and "lacks os" in answer


def test_the_code_of_the_caller_gives_no_warnings_of_its_own(move, recwarn):
    assert move("def a():\n    return '\\d'\n\n\ndef b():\n    return 1\n") == []
    assert not recwarn.list


def test_moved_code_that_does_not_parse_is_named():
    from pathlib import Path

    from fastedit.inference.missing_names import missing_name_warnings

    (warning,) = missing_name_warnings("python", Path("s.py"), Path("t.py"), before="", moved="def a(:\n", source="", target="")
    assert warning.endswith("cannot parse the moved code.")
