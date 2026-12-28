"""Issue 106: replacing a class neither deletes a method nor writes a line inside one."""
import subprocess
import sys

import pytest
from time_limit import ENOUGH_TIME

from fastedit.inference.chunked_merge import chunked_merge
from fastedit.inference.text_match import deterministic_edit

A = "  a() {\n    return 1\n  }\n"
B = "  b() {\n    return 2\n  }\n"
FIELD = "  x = 1\n"


def _ts(*members):
    return "class C {\n" + "".join(members) + "}\n"


def _no_model(*_args, **_kwargs):
    raise AssertionError("the model must not be asked")


@pytest.fixture
def edit(tmp_path, monkeypatch):
    monkeypatch.setenv("FASTEDIT_BACKUP_DIR", str(tmp_path / "backups"))
    path = tmp_path / "a.ts"

    def run(original, *args, stdin=""):
        path.write_text(original, encoding="utf-8")
        done = subprocess.run(
            [sys.executable, "-m", "fastedit", "edit", str(path), *args, "--snippet", "-"],
            input=stdin, capture_output=True, text=True, timeout=ENOUGH_TIME, check=False,
        )
        return done, path.read_text(encoding="utf-8")

    return run


@pytest.mark.parametrize("snippet", [_ts(FIELD, B), _ts("  c() {\n    return 3\n  }\n")])
def test_cli_refuses_to_delete_the_methods_a_class_snippet_leaves_out(edit, snippet):
    done, written = edit(_ts(A, B), "--replace", "C", stdin=snippet)
    assert done.returncode == 1
    assert "leaves out C.a" in done.stderr
    assert "fastedit delete <file> C.a" in done.stderr
    assert written == _ts(A, B)


def test_the_library_refuses_to_delete_methods_for_a_snippet_without_any(tmp_path):
    original = "class C:\n    def a(self):\n        return 1\n"
    with pytest.raises(ValueError, match=r"leaves out C\.a, so"):
        chunked_merge(
            original, "class C:\n    x = 1\n", str(tmp_path / "a.py"), _no_model,
            language="python", replace="C",
        )


def test_a_java_field_does_not_pass_for_a_renamed_method(tmp_path):
    path = tmp_path / "a.java"
    original = "class C {\n  int a() {\n    return 1;\n  }\n  int b() {\n    return 2;\n  }\n}\n"
    path.write_text(original, encoding="utf-8")
    done = subprocess.run(
        [sys.executable, "-m", "fastedit", "edit", str(path), "--replace", "C", "--snippet", "-"],
        input="class C {\n  int x = 1;\n  int b() {\n    return 2;\n  }\n}\n",
        capture_output=True, text=True, timeout=ENOUGH_TIME, check=False,
    )
    assert done.returncode == 1
    assert path.read_text(encoding="utf-8") == original


@pytest.mark.parametrize("snippet", [
    _ts(A.replace("1", "9"), B),
    _ts(A.replace("a()", "z()"), B),
    _ts(A, B, "  c() {\n    return 3\n  }\n"),
    _ts(FIELD, A, B),
], ids=["changed", "renamed", "added", "field added"])
def test_cli_writes_a_complete_class(edit, snippet):
    done, written = edit(_ts(A, B), "--replace", "C", stdin=snippet)
    assert done.returncode == 0, done.stderr
    assert written == snippet


def test_the_way_to_keep_methods_named_by_the_refusal_works(edit):
    done, written = edit(
        _ts(A, B), "--replace", "C", stdin=_ts(FIELD, "  // ... existing code ...\n"),
    )
    assert done.returncode == 0, done.stderr
    assert written == _ts(FIELD, A, B)


@pytest.mark.parametrize("marker", ["", "  // ... existing code ...\n"])
def test_a_new_field_goes_to_the_end_of_the_class(tmp_path, edit, marker):
    snippet = _ts(marker, FIELD)
    done, written = edit(_ts(A, B), "--replace", "C", stdin=snippet)
    assert done.returncode == 0, done.stderr
    assert written == _ts(A, B, FIELD)
    result = chunked_merge(
        _ts(A, B), snippet, str(tmp_path / "a.ts"), _no_model, language="typescript", replace="C",
    )
    assert result.merged_code == _ts(A, B, FIELD)


@pytest.mark.parametrize(("original", "snippet", "expected"), [
    # Indented target, with the snippet at its level and at column 0.
    ("  class C {\n    a() {\n    }\n  }\n", "  class C {\n    x = 1\n  }\n",
     "  class C {\n    a() {\n    }\n    x = 1\n  }\n"),
    ("  class C {\n    a() {\n    }\n  }\n", "class C {\n  x = 1\n}\n",
     "  class C {\n    a() {\n    }\n    x = 1\n  }\n"),
    ("class C\n  def a\n    1\n  end\nend\n", "class C\n  attr :x\nend\n",
     "class C\n  def a\n    1\n  end\n  attr :x\nend\n"),
    ("class C {\n\ta() {\n\t}\n}\n", "class C {\n\tx = 1\n}\n",
     "class C {\n\ta() {\n\t}\n\tx = 1\n}\n"),
])
def test_the_closing_line_is_matched_by_its_indentation(original, snippet, expected):
    assert deterministic_edit(original, snippet) == expected


def test_a_closer_of_an_inner_block_is_still_matched_there():
    original = "class C {\n  a() {\n    one()\n  }\n  b() {\n    two()\n  }\n}\n"
    snippet = "  a() {\n    one()\n    new()\n  }\n"
    assert deterministic_edit(original, snippet) == original.replace(
        "    one()\n", "    one()\n    new()\n",
    )


def test_a_single_dropped_field_is_named(tmp_path):
    path = tmp_path / "a.rs"
    path.write_text("struct S {\n    a: u8,\n    c: u8,\n}\n", encoding="utf-8")
    snippet = "struct S {\n    z: u8,\n    c: u8,\n}\n"
    done = subprocess.run(
        [sys.executable, "-m", "fastedit", "edit", str(path), "--replace", "S", "--snippet", "-"],
        input=snippet, capture_output=True, text=True, timeout=ENOUGH_TIME, check=False,
    )
    assert done.returncode == 0, done.stderr
    assert path.read_text(encoding="utf-8") == snippet
    assert "'a: u8,'" in done.stderr


def test_a_field_left_out_with_nothing_in_its_place_is_named(tmp_path):
    path = tmp_path / "a.rs"
    path.write_text("struct S {\n    a: u8,\n    b: u8,\n    c: u8,\n}\n", encoding="utf-8")
    snippet = "struct S {\n    b: u8,\n    c: u8,\n}\n"
    done = subprocess.run(
        [sys.executable, "-m", "fastedit", "edit", str(path), "--replace", "S", "--snippet", "-"],
        input=snippet, capture_output=True, text=True, timeout=ENOUGH_TIME, check=False,
    )
    assert done.returncode == 0, done.stderr
    assert path.read_text(encoding="utf-8") == snippet
    assert "1 original line is not in the snippet and was removed: 'a: u8,'" in done.stdout


def test_methods_of_another_class_with_the_same_name_do_not_count(tmp_path):
    def outer(name, method, value):
        return (
            f"class {name}:\n    class Inner:\n"
            f"        def {method}(self):\n            return {value}\n"
        )

    path = tmp_path / "a.py"
    path.write_text(outer("A", "a", 1) + "\n\n" + outer("B", "b", 2), encoding="utf-8")
    done = subprocess.run(
        [sys.executable, "-m", "fastedit", "edit", str(path), "--replace", "A.Inner", "--snippet", "-"],
        input="class Inner:\n    def a(self):\n        return 9\n",
        capture_output=True, text=True, timeout=ENOUGH_TIME, check=False,
    )
    assert done.returncode == 0, done.stderr
    assert path.read_text(encoding="utf-8") == outer("A", "a", 9) + "\n\n" + outer("B", "b", 2)
