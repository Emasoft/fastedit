"""Issue 180: a C or C++ function that returns a named type was listed under the name of that type."""

from __future__ import annotations

import shutil
import subprocess
import sys

import pytest
from time_limit import ENOUGH_TIME

from fastedit.data_gen.ast_analyzer import analyze_file
from fastedit.inference.ast_utils import get_ast_map_from_source
from fastedit.inference.chunked_merge import chunked_merge
from fastedit.inference.symbols import delete_symbol, move_symbol

MAKE = "Foo make(void) {\n    Foo f;\n    fill(&f);\n    return f;\n}\n"
OTHER = "Foo *other(int a) {\n    return find(a);\n}\n"
CODE = f"#include \"foo.h\"\n\n{MAKE}\n{OTHER}\nint last(void) {{\n    return 1;\n}}\n"


@pytest.mark.parametrize(("ending", "language", "line", "name"), [
    ("c", "c", "Foo make(void) { return x; }", "make"), ("c", "c", "static Foo **ptr(int a) { return 0; }", "ptr"),
    ("c", "c", "int (*pick(int k))(int) { return 0; }", "pick"), ("c", "c", "int (par)(void) { return 1; }", "par"),
    ("c", "c", "struct Foo s(void) { return x; }", "s"), ("cpp", "cpp", "Foo& ref(Foo& f) { return f; }", "ref"),
    ("cpp", "cpp", "Foo Foo::go() const { return *this; }", "go"), ("cpp", "cpp", "Foo a::b::deep() { return x; }", "deep"),
    ("cpp", "cpp", "template <typename T> T first(T x) { return x; }", "first"), ("cpp", "cpp", "K::~K() {}", "~K"),
    ("cpp", "cpp", "K operator+(K a, K b) { return a; }", "operator+"), ("cpp", "cpp", "K::operator bool() const { return true; }", "operator bool"),
    ("cpp", "cpp", "template <> int spec<int>(int x) { return x; }", "spec"), ("cpp", "cpp", "auto lam() -> Foo { return x; }", "lam"),
])
def test_the_name_is_the_one_of_the_function(ending, language, line, name):
    assert [n.name for n in get_ast_map_from_source(line + "\n", f"f.{ending}", language)] == [name]
    assert [f.name for f in analyze_file(line + "\n", language).functions] == [name]


def test_members_of_a_cpp_class():
    text = "class K {\n  Foo mem() { return x; }\n  K() {}\n  ~K() {}\n  Foo* p() { return 0; }\n};\n"
    assert [(n.name, n.parent) for n in get_ast_map_from_source(text, "f.cpp", "cpp")] == [
        ("K", None), ("mem", "K"), ("K", "K"), ("~K", "K"), ("p", "K"),
    ]


def _no_model(*_args, **_kwargs):
    raise AssertionError("the model must not be called")


@pytest.mark.parametrize(("snippet", "expected"), [
    (MAKE.replace("fill", "init"), CODE.replace("fill", "init")),
    ("Foo make(void) {\n    Foo f;\n    check();\n    fill(&f);\n    // ... existing code ...\n}\n", CODE.replace("    fill", "    check();\n    fill")),
], ids=["whole function", "keep-marker"])
def test_replace(snippet, expected):
    assert chunked_merge(CODE, snippet, "f.c", _no_model, language="c", replace="make").merged_code == expected


def test_a_neighbour_in_the_snippet_is_named():
    with pytest.raises(ValueError, match="'other'"):
        chunked_merge(CODE, MAKE.replace("fill", "init") + "\n" + OTHER, "f.c", _no_model, language="c", replace="make")


def test_delete_move_and_insert(tmp_path):
    path = tmp_path / "f.c"
    path.write_text(CODE)
    assert delete_symbol(str(path), "other", "c").merged_code == CODE.replace(OTHER + "\n", "")
    assert move_symbol(str(path), "make", "other", "c").merged_code == CODE.replace(f"{MAKE}\n{OTHER}", f"{OTHER}\n{MAKE}")
    new = "Foo third(void) {\n    return x;\n}\n"
    assert chunked_merge(CODE, new, "f.c", _no_model, language="c", after="make").merged_code == CODE.replace(MAKE, f"{MAKE}\n{new}")
    with pytest.raises(ValueError, match="Symbol 'Foo' not found"):
        delete_symbol(str(path), "Foo", "c")


@pytest.mark.skipif(shutil.which("tldr") is None, reason="needs tldr")
def test_the_command_line(tmp_path, monkeypatch):
    for name in ("FASTEDIT_BACKUP_DIR", "FASTEDIT_HUB_DIR", "FASTEDIT_MODEL_PATH"):
        monkeypatch.setenv(name, str(tmp_path / name.lower()))
    subprocess.run(["git", "init", "-q", str(tmp_path)], check=True, timeout=ENOUGH_TIME)
    path, target = tmp_path / "f.c", tmp_path / "t.c"
    path.write_text(CODE)
    target.write_text("int x(void) {\n    return 2;\n}\n")

    def fastedit(*arguments):
        return subprocess.run([sys.executable, "-m", "fastedit", *map(str, arguments)], capture_output=True, text=True, timeout=ENOUGH_TIME, check=False)

    done = fastedit("edit", path, "--replace", "make", "--snippet", MAKE.replace("fill", "init"))
    assert (done.returncode, path.read_text()) == (0, CODE.replace("fill", "init")), done.stderr
    done = fastedit("move-to-file", "other", path, target)
    assert done.returncode == 0, done.stderr
    assert OTHER in target.read_text()
    assert "other" not in path.read_text()
