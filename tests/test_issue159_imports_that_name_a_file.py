"""Issue 159: move-to-file and imports that name a file: Ruby, Lua, Go, C and C++."""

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
FORMS = {
    "rb": ("def {}\n  {}\nend\n", "require_relative '{}'\n", "\nputs {}\n", ["ruby", "u.rb"]),
    "lua": ("function {}()\n  return {}\nend\n", "require \"{}\"\n", "\nprint({}())\n", ["luajit" if shutil.which("lua") is None else "lua", "u.lua"]),
    "c": ("int {}(void) {{\n  return {};\n}}\n", "#include \"{}.c\"\n", "\nint main(void) {{\n  return {}();\n}}\n", ["cc", "-Werror=implicit-function-declaration", "u.c", "-o", "u"]),
    "cpp": ("int {}() {{\n  return {};\n}}\n", "#include \"{}.cpp\"\n", "\nint main() {{\n  return {}();\n}}\n", ["c++", "u.cpp", "-o", "u"]),
}


@pytest.fixture
def move(tmp_path, monkeypatch):
    monkeypatch.setenv("FASTEDIT_BACKUP_DIR", str(tmp_path / "backups"))
    root = tmp_path / "project"
    root.mkdir()
    subprocess.run(["git", "init", "-q", str(root)], check=True, timeout=ENOUGH_TIME)  # else the command line searches the folders above

    def run(files, source, target, symbol="a"):
        for name, text in files.items():
            (root / name).parent.mkdir(parents=True, exist_ok=True)
            (root / name).write_text(text)
        plan = move_to_file(symbol, str(root / source), str(root / target), None, root)
        review = [(Path(entry["file"]).name, entry["reason"]) for entry in plan.import_rewrites if entry["manual_review"]]
        return {name: (root / name).read_text() for name in files}, review

    return run


def _value(root, command):
    """What the program gives: printed by Ruby and Lua, the exit code of the compiled C and C++."""
    if shutil.which(command[0]) is None:
        pytest.skip(f"{command[0]} is not installed; the text was compared")
    done = subprocess.run(command, cwd=root, capture_output=True, text=True, timeout=ENOUGH_TIME, check=False)
    assert done.returncode == 0, done.stderr
    if "-o" in command:
        return subprocess.run([root / "u"], cwd=root, timeout=ENOUGH_TIME, check=False).returncode
    return int(done.stdout)


@pytest.mark.parametrize("ext", FORMS)
@pytest.mark.parametrize("used", ["a", "b"])
def test_a_source_that_keeps_another_function(move, tmp_path, ext, used):
    form, load, body, command = FORMS[ext]
    user = load.format("s") + body.format(used)
    files = {f"s.{ext}": form.format("a", 1) + "\n" + form.format("b", 2), f"t.{ext}": form.format("x", 3), f"u.{ext}": user}
    result, review = move(files, f"s.{ext}", f"t.{ext}")
    assert result[f"u.{ext}"] == (user if used == "b" else load.format("s") + load.format("t") + body.format("a"))
    assert not review
    assert _value(tmp_path / "project", command) == {"a": 1, "b": 2}[used]


@pytest.mark.parametrize("ext", FORMS)
def test_a_source_with_nothing_left_is_replaced(move, tmp_path, ext):
    form, load, body, command = FORMS[ext]
    files = {f"s.{ext}": form.format("a", 1), f"t.{ext}": form.format("x", 3), f"u.{ext}": load.format("s") + body.format("a")}
    result, _review = move(files, f"s.{ext}", f"t.{ext}")
    assert result[f"u.{ext}"] == load.format("t") + body.format("a")
    assert _value(tmp_path / "project", command) == 1


@pytest.mark.parametrize("ext", FORMS)
def test_an_import_left_in_the_source_is_something(move, tmp_path, ext):
    """The importing file gets `h` only through the source."""
    form, load, body, command = FORMS[ext]
    files = {
        f"h.{ext}": form.format("h", 5), f"s.{ext}": load.format("h") + "\n" + form.format("a", 1), f"t.{ext}": form.format("x", 3),
        f"u.{ext}": load.format("s") + body.format("h"),
    }
    result, _review = move(files, f"s.{ext}", f"t.{ext}")
    assert result[f"u.{ext}"] == files[f"u.{ext}"]
    assert _value(tmp_path / "project", command) == 5


@pytest.mark.parametrize("ext", FORMS)
def test_an_import_of_the_target_is_not_doubled_when_nothing_is_left(move, tmp_path, ext):
    form, load, body, command = FORMS[ext]
    files = {f"s.{ext}": form.format("a", 1), f"t.{ext}": form.format("x", 3), f"u.{ext}": load.format("t") + load.format("s") + body.format("a")}
    assert move(files, f"s.{ext}", f"t.{ext}")[0][f"u.{ext}"] == load.format("t") + body.format("a")
    assert _value(tmp_path / "project", command) == 1


A_H, B_H, X_H = ("static int a(void) {\n  return 1;\n}\n", "static int b(void) {\n  return 2;\n}\n", "static int x(void) {\n  return 3;\n}\n")
MAIN = "\nint main(void) {\n  return a();\n}\n"


@pytest.mark.parametrize("keeps", [True, False], ids=["something left", "nothing left"])
@pytest.mark.parametrize(("includes", "expected_left", "expected_empty"), [
    ('#include "s.h"\n#if FEATURE\n#include "t.h"\n#endif\n', '#include "s.h"\n#include "t.h"\n#if FEATURE\n#include "t.h"\n#endif\n',
     '#include "t.h"\n#if FEATURE\n#include "t.h"\n#endif\n'),
    ('#if FEATURE\n#include "t.h"\n#else\n#include "s.h"\n#endif\n', '#if FEATURE\n#include "t.h"\n#else\n#include "s.h"\n#include "t.h"\n#endif\n',
     '#if FEATURE\n#include "t.h"\n#else\n#include "t.h"\n#endif\n'),
    ('#include "t.h"\n#if !FEATURE\n#include "s.h"\n#endif\n', '#include "t.h"\n#if !FEATURE\n#include "s.h"\n#endif\n', '#include "t.h"\n#if !FEATURE\n#endif\n'),
], ids=["target under a condition", "other branch", "source under a condition"])
def test_an_include_under_a_condition_is_not_enough(move, tmp_path, keeps, includes, expected_left, expected_empty):
    """The review of pull request 164."""
    files = {"s.h": A_H + ("\n" + B_H if keeps else ""), "t.h": "#pragma once\n" + X_H, "u.c": includes + MAIN}
    assert move(files, "s.h", "t.h")[0]["u.c"] == (expected_left if keeps else expected_empty) + MAIN
    assert _value(tmp_path / "project", ["cc", "-Werror=implicit-function-declaration", "u.c", "-o", "u"]) == 1


def test_an_include_of_the_target_below_the_first_use_is_not_enough(move, tmp_path):
    files = {"s.h": A_H + "\n" + B_H, "t.h": "#pragma once\n" + X_H, "u.c": '#include "s.h"\n' + MAIN + '\n#include "t.h"\n'}
    assert move(files, "s.h", "t.h")[0]["u.c"] == '#include "s.h"\n#include "t.h"\n' + MAIN + '\n#include "t.h"\n'
    assert _value(tmp_path / "project", ["cc", "-Werror=implicit-function-declaration", "u.c", "-o", "u"]) == 1


CONDITION = {"rb": "if ENV['FEATURE']\n{}end\n", "lua": "if os.getenv('FEATURE') then\n{}end\n"}
COMMENT = {"rb": "=begin\n{}=end\n", "lua": "--[[\n{}]]\n"}


@pytest.mark.parametrize("ext", ["rb", "lua"])
@pytest.mark.parametrize("keeps", [True, False], ids=["something left", "nothing left"])
@pytest.mark.parametrize("place", ["below the first use", "below a file that uses it", "under a condition", "in a comment"])
def test_an_import_of_the_target_that_can_come_too_late_is_not_enough(move, tmp_path, ext, keeps, place):
    """The review of pull request 164. A second import does no harm here, a missing one breaks the program."""
    form, load, body, command = FORMS[ext]
    source, target, use = load.format("s"), load.format("t"), body.format("a").lstrip()
    above, below = {
        "below the first use": ("", use + target), "below a file that uses it": ("", load.format("w") + target),
        "under a condition": (CONDITION[ext].format(target), use), "in a comment": (COMMENT[ext].format(target), use),
    }[place]
    files = {f"s.{ext}": form.format("a", 1) + ("\n" + form.format("b", 2) if keeps else ""), f"t.{ext}": form.format("x", 3),
             f"w.{ext}": use, f"u.{ext}": above + source + below}
    result, review = move(files, f"s.{ext}", f"t.{ext}")
    if keeps and place == "below a file that uses it":  # only w uses it, and has no import of its own
        assert result[f"u.{ext}"] == files[f"u.{ext}"]
    else:
        assert result[f"u.{ext}"] == above + (source if keeps else "") + target + below
        assert _value(tmp_path / "project", command) == 1
    assert (f"w.{ext}" in [name for name, _reason in review]) == keeps


@pytest.mark.parametrize(("ext", "opening", "end"), [("rb", "if ENV['FEATURE']\n", "; end\n"), ("lua", "if os.getenv('FEATURE') then\n", " end\n")])
def test_an_import_that_closes_a_block_does_not_stand_between(move, tmp_path, ext, opening, end):
    form, load, body, command = FORMS[ext]
    above = opening + load.format("t") + load.format("w").rstrip("\n") + end
    files = {f"s.{ext}": form.format("a", 1), f"t.{ext}": form.format("x", 3), f"w.{ext}": form.format("w", 4),
             f"u.{ext}": above + load.format("s") + body.format("a")}
    assert move(files, f"s.{ext}", f"t.{ext}")[0][f"u.{ext}"] == above + load.format("t") + body.format("a")
    assert _value(tmp_path / "project", command) == 1


@pytest.mark.parametrize(("guard", "target", "includes", "expected"), [
    ("#pragma once\n{}", "#pragma once\n" + X_H, '#include "s.h"\n#include "w.h"\n#include "t.h"\n', '#include "t.h"\n#include "w.h"\n#include "t.h"\n'),
    ("#ifndef S_H\n#define S_H\n{}#endif\n", X_H, '/*\n#include "t.h"\n*/\n#include "s.h"\n#include "w.h"\n', '/*\n#include "t.h"\n*/\n#include "t.h"\n#include "w.h"\n'),
    ("#if !defined(S_H)\n#define S_H\n{}#endif // S_H\n", X_H, '#include "t.h"\n#include "s.h"\n#include "w.h"\n', '#include "t.h"\n#include "w.h"\n'),
], ids=["below a header that uses it", "in a comment", "above it, no guard"])
def test_a_header_of_which_only_the_guard_is_left(move, tmp_path, guard, target, includes, expected):
    files = {"s.h": guard.format(A_H), "t.h": target, "w.h": "static int w(void) {\n  return a();\n}\n",
             "u.c": includes + "\nint main(void) {\n  return w();\n}\n"}
    result, review = move(files, "s.h", "t.h")
    assert (result["u.c"], review) == (files["u.c"].replace(includes, expected), [])
    assert _value(tmp_path / "project", ["cc", "-Werror=implicit-function-declaration", "u.c", "-o", "u"]) == 1


@pytest.mark.parametrize("includes", [
    '#include "s.h"\n#include "w.h"\n#include "t.h"\n', '#include "s.h"\n#if FEATURE\n#include "t.h"\n#endif\n',
], ids=["too late", "not always"])
def test_a_target_without_a_guard_is_not_included_twice(move, includes):
    """With a second include it would be defined twice, and without one `a` can be missing."""
    files = {"s.h": A_H, "t.h": X_H, "w.h": "static int w(void) {\n  return a();\n}\n", "u.c": includes + MAIN}
    result, review = move(files, "s.h", "t.h")
    assert result["u.c"] == files["u.c"]
    assert [name for name, reason in review if "has no include guard" in reason] == ["u.c"]


@pytest.mark.parametrize("condition", ["if ENV['FEATURE']", "if ENV['FEATURE'] == 'on'", "if ENV['FEATURE'] # 'on'"])
def test_a_ruby_require_with_a_condition_is_not_enough(move, tmp_path, condition):
    first = f"require_relative 't' {condition}\n"
    files = {"s.rb": "def a\n  1\nend\n", "t.rb": "def x\n  3\nend\n", "u.rb": first + "require_relative 's'\n\nputs a\n"}
    assert move(files, "s.rb", "t.rb")[0]["u.rb"] == first + "require_relative 't'\n\nputs a\n"
    assert _value(tmp_path / "project", ["ruby", "u.rb"]) == 1


@pytest.mark.parametrize(("ext", "line"), [("rb", "require_relative 't' # it's needed\n"), ("lua", 'require("t"); -- needed\n')])
def test_a_comment_behind_an_import_is_no_condition(move, tmp_path, ext, line):
    form, load, body, command = FORMS[ext]
    files = {f"s.{ext}": form.format("a", 1), f"t.{ext}": form.format("x", 3), f"u.{ext}": line + load.format("s") + body.format("a")}
    assert move(files, f"s.{ext}", f"t.{ext}")[0][f"u.{ext}"] == line + body.format("a")
    assert _value(tmp_path / "project", command) == 1


@pytest.mark.parametrize("ext", ["c", "rb"])
def test_an_absolute_path_stays_absolute(move, tmp_path, ext):
    form, _load, body, command = FORMS[ext]
    folder = (tmp_path / "project").resolve()
    line = '#include "{}/{}.c"\n' if ext == "c" else "require '{}/{}.rb'\n"
    files = {f"s.{ext}": form.format("a", 1), f"t.{ext}": form.format("x", 3), f"u.{ext}": line.format(folder, "s") + body.format("a")}
    assert move(files, f"s.{ext}", f"t.{ext}")[0][f"u.{ext}"] == line.format(folder, "t") + body.format("a")
    assert _value(tmp_path / "project", command) == 1


def test_code_beside_a_lua_comment_is_something_left(move):
    user = 'require "s"\n\nprint(size)\n'
    files = {"s.lua": "--[[ size ]] size = 3\n\n" + FORMS["lua"][0].format("a", 1), "t.lua": FORMS["lua"][0].format("x", 3), "u.lua": user}
    assert move(files, "s.lua", "t.lua")[0]["u.lua"] == user


@pytest.mark.parametrize("way", ["command line", "MCP tool"])
def test_the_answer_lists_changed_files_apart_from_those_to_review(move, tmp_path, way):
    root = tmp_path / "project"
    files = {
        "s.rb": "def a\n  1\nend\n\ndef b\n  2\nend\n", "t.rb": "def x\n  3\nend\n", "m.rb": "require_relative 's'\n",
        "u.rb": "require_relative 's'\n\nputs a\n", "v.rb": "require_relative 'm'\n\nputs a\n",
    }
    for name, text in files.items():
        (root / name).write_text(text)
    if way == "command line":
        command = [sys.executable, "-m", "fastedit", "move-to-file", "a", str(root / "s.rb"), str(root / "t.rb")]
        answer = subprocess.run(command, capture_output=True, text=True, timeout=ENOUGH_TIME, check=True).stdout
    else:
        tools_ast = pytest.importorskip("fastedit.mcp.tools_ast")
        context = SimpleNamespace(request_context=SimpleNamespace(lifespan_context={"file_locks": defaultdict(asyncio.Lock)}))
        with pytest.MonkeyPatch.context() as patch:
            patch.setattr(tools_ast, "mcp", SimpleNamespace(get_context=lambda: context))
            answer = asyncio.run(tools_ast.fast_move_to_file("a", str(root / "s.rb"), str(root / "t.rb")))
    assert (root / "u.rb").read_text() == "require_relative 's'\nrequire_relative 't'\n\nputs a\n"
    assert [(root / name).read_text() for name in ("m.rb", "v.rb")] == [files["m.rb"], files["v.rb"]]
    assert "imports rewritten: 1 entr(y/ies) across 1 file(s)" in answer
    assert "not changed, for manual review: 1 entr(y/ies) across 1 file(s)" in answer
    assert "<no change — review needed: uses the moved symbol without an import that leads to s.rb>" in answer


def test_the_answer_says_why_a_line_is_removed(move, tmp_path):
    root = tmp_path / "project"
    for name, text in {"s.rb": "def a\n  1\nend\n", "t.rb": "def x\n  3\nend\n", "u.rb": "require_relative 't'\nrequire_relative 's'\n"}.items():
        (root / name).write_text(text)
    plan = move_to_file("a", str(root / "s.rb"), str(root / "t.rb"), None, root, dry_run=True)
    assert "+ <line removed: this file already imports the target>" in plan.message


def test_a_ruby_load_keeps_its_extension(move, tmp_path):
    files = {"s.rb": "def a\n  1\nend\n", "t.rb": "def x\n  3\nend\n", "u.rb": "load 's.rb'\n\nputs a\n"}
    assert move(files, "s.rb", "t.rb")[0]["u.rb"] == "load 't.rb'\n\nputs a\n"
    assert _value(tmp_path / "project", ["ruby", "u.rb"]) == 1


@pytest.mark.parametrize("ext", FORMS)
def test_a_second_import_of_the_target_is_not_added(move, ext):
    form, load, body, _command = FORMS[ext]
    user = load.format("t") + load.format("s") + body.format("a")
    files = {f"s.{ext}": form.format("a", 1) + "\n" + form.format("b", 2), f"t.{ext}": form.format("x", 3), f"u.{ext}": user}
    assert move(files, f"s.{ext}", f"t.{ext}")[0][f"u.{ext}"] == user


@pytest.mark.parametrize("left", ["#define SIZE 3", "/* size */ int SIZE = 3;", "/*\n * size\n */ int SIZE = 3;", "/* a */ int SIZE = 3; /* b */"])
def test_a_macro_or_a_variable_is_something_left(move, left):
    user = '#include "s.c"\n\nint x(void) {\n  return SIZE;\n}\n'
    files = {"s.c": left + "\n\nint a(void) {\n  return 1;\n}\n", "t.c": "int y(void) {\n  return 3;\n}\n", "u.c": user}
    assert move(files, "s.c", "t.c")[0]["u.c"] == user


@pytest.mark.parametrize(("ext", "user", "line"), [
    ("rb", "other/s", "require_relative '{}'\n"), ("c", "other/s.c", '#include "{}"\n'), ("lua", "other.s", 'require "{}"\n'),
])
def test_an_import_of_another_file_with_the_same_name_stays(move, ext, user, line):
    form = FORMS[ext][0]
    files = {f"s.{ext}": form.format("a", 1), f"t.{ext}": form.format("x", 3), f"other/s.{ext}": form.format("b", 2), f"u.{ext}": line.format(user)}
    result, _review = move(files, f"s.{ext}", f"t.{ext}")
    assert result[f"u.{ext}"] == files[f"u.{ext}"]


def test_a_header_keeps_the_declaration(move):
    user = '#include "s.h"\n\nint main(void) {\n  return a();\n}\n'
    files = {"s.h": "int a(void);\n", "s.c": '#include "s.h"\n\nint a(void) {\n  return 1;\n}\n', "t.c": "int x(void) {\n  return 3;\n}\n", "u.c": user}
    result, review = move(files, "s.c", "t.c")
    assert result["u.c"] == user
    assert not review


def test_a_use_through_a_third_file_is_named(move):
    files = {
        "s.rb": "def a\n  1\nend\n\ndef b\n  2\nend\n", "t.rb": "def x\n  3\nend\n", "m.rb": "require_relative 's'\n", "u.rb": "require_relative 'm'\n\nputs a\n",
    }
    result, review = move(files, "s.rb", "t.rb")
    assert (result["m.rb"], result["u.rb"]) == (files["m.rb"], files["u.rb"])
    assert review == [("u.rb", "uses the moved symbol without an import that leads to s.rb")]


def test_calls_that_name_the_module_are_named(move):
    user = 'local m = require "s"\n\nprint(m.a())\n'
    files = {"s.lua": FORMS["lua"][0].format("a", 1) + "\n" + FORMS["lua"][0].format("b", 2), "t.lua": FORMS["lua"][0].format("x", 3), "u.lua": user}
    result, review = move(files, "s.lua", "t.lua")
    assert result["u.lua"] == user
    assert review == [("u.lua", "the calls name the module")]


def test_a_go_import_names_a_folder(move):
    files = {
        "p/s.go": "package p\n\nfunc A() int {\n\treturn 1\n}\n", "p/o.go": "package p\n\nfunc B() int {\n\treturn 2\n}\n",
        "q/t.go": "package q\n\nfunc X() int {\n\treturn 3\n}\n",
        "u.go": 'package main\n\nimport "example/p"\n\nfunc main() {\n\tprintln(p.A())\n}\n', "v.go": 'package main\n\nimport "example/p"\n\nfunc v() {\n\tprintln(p.B())\n}\n',
        "w.go": 'package main\n\nimport "example/s"\n',
    }
    result, review = move(files, "p/s.go", "q/t.go", "A")
    assert [result[name] for name in ("u.go", "v.go", "w.go")] == [files[name] for name in ("u.go", "v.go", "w.go")]
    assert review == [("u.go", "the calls name the package")]


def test_a_go_move_inside_a_package_changes_no_import(move):
    files = {
        "p/s.go": "package p\n\nfunc A() int {\n\treturn 1\n}\n", "p/t.go": "package p\n\nfunc X() int {\n\treturn 3\n}\n",
        "u.go": 'package main\n\nimport "example/p"\n\nfunc main() {\n\tprintln(p.A())\n}\n',
    }
    result, review = move(files, "p/s.go", "p/t.go", "A")
    assert result["u.go"] == files["u.go"]
    assert not review


@pytest.mark.parametrize(("family", "line", "caller", "source", "leads", "new"), [
    ("ruby", "require_relative 's'", "lib/u.rb", "lib/s.rb", True, "../t"), ("ruby", "require_relative '../lib/s.rb'", "bin/u.rb", "lib/s.rb", True, "../t.rb"),
    ("ruby", "require_relative 's'", "u.rb", "lib/s.rb", False, None), ("ruby", "require 's'", "u.rb", "lib/s.rb", True, None),
    ("ruby", "require 'lib/s'", "u.rb", "lib/s.rb", True, "t"), ("lua", 'require "lib.s"', "u.lua", "lib/s.lua", True, "t"),
    ("lua", 'require "s"', "u.lua", "lib/s.lua", True, None), ("c", '#include "lib/s.h"', "u.c", "lib/s.h", True, "t.h"),
    ("c", '#include "s.h"', "u.c", "lib/s.h", True, None), ("c", '#include "s.h"', "u.c", "lib/s.c", False, None),
])
def test_the_path_of_an_import(tmp_path, family, line, caller, source, leads, new):
    from fastedit.inference.file_named_imports import leads_to, path_for

    target = tmp_path / f"t{Path(source).suffix}"
    assert leads_to(family, line, tmp_path / caller, tmp_path / source, tmp_path) is leads
    if leads:
        assert path_for(family, line, tmp_path / caller, tmp_path / source, target) == new
