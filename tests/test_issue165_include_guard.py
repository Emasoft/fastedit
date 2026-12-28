"""Issue 165: move-to-file and the include guard of a C or C++ header."""

from __future__ import annotations

import shutil
import subprocess

import pytest
from time_limit import ENOUGH_TIME

from fastedit.inference.move_to_file import move_to_file

pytestmark = pytest.mark.skipif(shutil.which("tldr") is None, reason="needs tldr")
A, X = "static int a(void) {\n  return 1;\n}\n", "static int x(void) {\n  return 3;\n}\n"
USER = {"h": "u.c", "hpp": "u.cpp", "hh": "u.cc"}
BELOW = f"#ifndef T_H\n#define T_H\n{X}#endif\n\n#ifdef EXTRA\n{X.replace('x(', 'z(')}#endif\n"


@pytest.fixture
def move(tmp_path, monkeypatch):
    monkeypatch.setenv("FASTEDIT_BACKUP_DIR", str(tmp_path / "backups"))
    root = tmp_path / "project"
    root.mkdir()
    subprocess.run(["git", "init", "-q", str(root)], check=True, timeout=ENOUGH_TIME)

    def run(target, ext="h", after=None):
        files = {f"s.{ext}": A, f"t.{ext}": target, f"v.{ext}": f'#include "t.{ext}"\n',
                 USER[ext]: f'#include "s.{ext}"\n#include "t.{ext}"\n#include "v.{ext}"\n\nint main(void) {{\n  return a();\n}}\n'}
        for name, text in files.items():
            (root / name).write_bytes(text.encode())
        move_to_file("a", str(root / f"s.{ext}"), str(root / f"t.{ext}"), after, root)
        return (root / f"t.{ext}").read_bytes().decode()

    return run


def _value(root, ext="h"):
    compiler = "cc" if ext == "h" else "c++"
    if shutil.which(compiler) is None:
        pytest.skip(f"{compiler} is not installed; the text was compared")
    subprocess.run([compiler, "-w", USER[ext], "-o", "u"], cwd=root, check=True, timeout=ENOUGH_TIME)
    return subprocess.run([root / "u"], cwd=root, timeout=ENOUGH_TIME, check=False).returncode


@pytest.mark.parametrize(("top", "end"), [
    ("#ifndef T_H\n#define T_H\n\n", "#endif\n"), ("#if !defined(T_H)\n#define T_H\n", "\n#endif  /* T_H */\n\n// the end\n"),
    ("/* x */\n#pragma once\n#ifndef T_H\n# define T_H\n#if 1\n#endif\n", "#endif"),
    ("#ifndef T_H\n#define T_H\n", "#endif /* the end\nof T_H */\n"),
], ids=["classic", "not defined, comments", "pragma too, no last line end", "a comment that goes on below"])
@pytest.mark.parametrize(("ext", "line_end"), [("h", "\n"), ("h", "\r\n"), ("hpp", "\n"), ("hh", "\n")])
def test_the_function_stands_above_the_end_of_the_guard(move, tmp_path, top, end, ext, line_end):
    text = move((top + X + end).replace("\n", line_end), ext)
    assert text == (top + X + "\n" + A + "\n" + end.lstrip("\n") + ("" if end.endswith("\n") else "\n")).replace("\n", line_end)
    assert _value(tmp_path / "project", ext) == 1


@pytest.mark.parametrize("target", [X, "#pragma once\n" + X, "#ifdef T_H\n#define U_H\n" + X + "#endif\n", BELOW, "#ifndef MAX\n#define MAX 3\n#endif\n", "#ifndef DEBUG\n#define DEBUG 1\n" + X + "#endif\n", "#ifndef T_H\n#define T_H 2\n" + X + "#endif\n",
                                    "#if !defined(T_H) && defined(FEATURE)\n#define T_H\n" + X + "#endif\n",
                                    "#ifndef T_H\n#define T_H\n" + X + "/* the end\n*/ #endif\n"],
                         ids=["no guard", "pragma", "another condition", "code below the guard", "default macro", "default macro beside code", "another value", "two conditions", "a comment ends beside the endif"])
def test_without_a_guard_around_the_file_it_stands_at_the_end(move, target):
    assert move(target) == target + "\n" + A


def test_a_named_place_wins(move, tmp_path):
    target = "#ifndef T_H\n#define T_H\n" + X + "\n" + X.replace("x(", "y(") + "#endif\n"
    text = move(target, after="x")
    assert text.index(" x(") < text.index(" a(") < text.index(" y(")
    assert _value(tmp_path / "project") == 1


def test_a_guarded_target_can_be_included_a_second_time(tmp_path, monkeypatch):
    """Such a file was listed for manual review while the function stood below the guard."""
    monkeypatch.setenv("FASTEDIT_BACKUP_DIR", str(tmp_path / "backups"))
    root = tmp_path / "project"
    root.mkdir()
    subprocess.run(["git", "init", "-q", str(root)], check=True, timeout=ENOUGH_TIME)
    main = "\nint main(void) {\n  return w();\n}\n"
    files = {"s.h": A, "t.h": f"#ifndef T_H\n#define T_H\n{X}#endif\n", "w.h": "static int w(void) {\n  return a();\n}\n",
             "u.c": '#include "s.h"\n#include "w.h"\n#include "t.h"\n' + main}
    for name, text in files.items():
        (root / name).write_text(text)
    plan = move_to_file("a", str(root / "s.h"), str(root / "t.h"), None, root)
    assert (root / "u.c").read_text() == '#include "t.h"\n#include "w.h"\n#include "t.h"\n' + main
    assert not [entry for entry in plan.import_rewrites if entry["manual_review"]]
    assert _value(root) == 1


@pytest.mark.parametrize("value", [3, 1])
def test_a_default_macro_in_the_source_is_something_left(tmp_path, monkeypatch, value):
    monkeypatch.setenv("FASTEDIT_BACKUP_DIR", str(tmp_path / "backups"))
    subprocess.run(["git", "init", "-q", str(tmp_path)], check=True, timeout=ENOUGH_TIME)
    user = '#include "s.h"\n\nint main(void) {\n  return MAX;\n}\n'
    for name, text in {"s.h": f"#ifndef MAX\n#define MAX {value}\n#endif\n" + A, "t.h": "#pragma once\n" + X, "u.c": user}.items():
        (tmp_path / name).write_text(text)
    move_to_file("a", str(tmp_path / "s.h"), str(tmp_path / "t.h"), None, tmp_path)
    assert (tmp_path / "u.c").read_text() == user
    assert _value(tmp_path) == value


@pytest.mark.parametrize("macro", ["T_H", "_T_H_", "PROJECT_T_H", "T_H_INCLUDED", "T_H_GUARD", "t_h"])
def test_a_guard_with_a_value_has_the_name_of_the_file(move, tmp_path, macro):
    """Issue 174: `#define T_H 1` in t.h. The function stood below the #endif and was defined twice."""
    top, end = f"#ifndef {macro}\n#define {macro} 1\n", "#endif\n"
    assert move(top + X + end) == top + X + "\n" + A + "\n" + end
    assert _value(tmp_path / "project") == 1


@pytest.mark.parametrize("macro", ["DEBUG", "WITH", "T", "AT_H", "T_HX", "HAVE_T_H", "NO_T_H", "T_H_LEVEL", "T_H_ENABLED"])
def test_another_macro_with_a_value_can_be_a_default(tmp_path, monkeypatch, macro):
    """A program that sets it would lose the function, so it stands outside and the answer says so."""
    monkeypatch.setenv("FASTEDIT_BACKUP_DIR", str(tmp_path / "backups"))
    subprocess.run(["git", "init", "-q", str(tmp_path)], check=True, timeout=ENOUGH_TIME)
    target = f"#ifndef {macro}\n#define {macro} 1\n{X}#endif\n"
    (tmp_path / "s.h").write_text(A)
    (tmp_path / "t.h").write_text(target)
    plan = move_to_file("a", str(tmp_path / "s.h"), str(tmp_path / "t.h"), None, tmp_path)
    assert (tmp_path / "t.h").read_text() == target + "\n" + A
    assert [f"below the #endif of `#ifndef {macro}`" in warning for warning in plan.warnings].count(True) == 1


@pytest.mark.parametrize("target", [X, "#ifndef MAX\n#define MAX 3\n#endif\n" + X, f"#ifndef T_H\n#define T_H\n{X}#endif\n"], ids=["none", "a default above", "a guard"])
def test_no_word_about_a_block_that_is_not_around_the_file(tmp_path, monkeypatch, target):
    monkeypatch.setenv("FASTEDIT_BACKUP_DIR", str(tmp_path / "backups"))
    subprocess.run(["git", "init", "-q", str(tmp_path)], check=True, timeout=ENOUGH_TIME)
    (tmp_path / "s.h").write_text(A)
    (tmp_path / "t.h").write_text(target)
    plan = move_to_file("a", str(tmp_path / "s.h"), str(tmp_path / "t.h"), None, tmp_path, True)
    assert not [warning for warning in plan.warnings if "#endif" in warning]


@pytest.mark.parametrize(("macro", "left"), [("S_H", False), ("MAX", True)])
def test_a_guard_with_a_value_alone_is_nothing_left_in_the_source(tmp_path, monkeypatch, macro, left):
    """The include of an emptied header is replaced. A default for a macro is something, so its include stays."""
    monkeypatch.setenv("FASTEDIT_BACKUP_DIR", str(tmp_path / "backups"))
    subprocess.run(["git", "init", "-q", str(tmp_path)], check=True, timeout=ENOUGH_TIME)
    main = "\nint main(void) {\n  return a();\n}\n"
    for name, text in {"s.h": f"#ifndef {macro}\n#define {macro} 1\n{A}#endif\n", "t.h": "#pragma once\n" + X, "u.c": '#include "s.h"\n' + main}.items():
        (tmp_path / name).write_text(text)
    move_to_file("a", str(tmp_path / "s.h"), str(tmp_path / "t.h"), None, tmp_path)
    text = (tmp_path / "u.c").read_text()
    assert '#include "t.h"\n' in text
    assert ('#include "s.h"\n' in text) == left
    assert _value(tmp_path) == 1
