"""Issue 105: a snippet that writes a function up to its last line replaces all of it."""
import json
import subprocess
import sys

import pytest
from time_limit import ENOUGH_TIME

from fastedit.inference.chunked_merge import _holds_function, chunked_merge

FUNCTIONS = {
    "python": ("a.py", "go", "def go(h):\n", ""),
    "javascript": ("a.mjs", "go", "function go(h) {\n", "}\n"),
    "arrow": ("a.mjs", "go", "const go = (h) => {\n", "}\n"),
    "test block": ("a.test.ts", "it:works", "it('works', () => {\n", "})\n"),
    "go": ("a.go", "work", "func work(h int) int {\n", "}\n"),
    "rust": ("a.rs", "go", "fn go(h: u8) -> u8 {\n", "}\n"),
}
LANGUAGE = {
    ".py": "python", ".mjs": "javascript", ".ts": "typescript", ".go": "go", ".rs": "rust",
}


def _no_model(*_args, **_kwargs):
    raise AssertionError("the model must not be asked")


def _body(*lines):
    return "".join(f"    {line}\n" for line in lines)


def _in_file(path, symbol_text):
    """The symbol as it stands in a file; Go needs a package line above it."""
    return ("package p\n\n" if path.suffix == ".go" else "") + symbol_text


def _with_library(path, snippet, symbol):
    result = chunked_merge(
        original_code=path.read_text(encoding="utf-8"), snippet=snippet,
        file_path=str(path), merge_fn=_no_model,
        language=LANGUAGE[path.suffix], replace=symbol,
    )
    path.write_text(result.merged_code, encoding="utf-8")


def _with_cli(path, snippet, symbol):
    done = subprocess.run(
        [sys.executable, "-m", "fastedit", "edit", str(path), "--replace", symbol,
         "--snippet", "-"],
        input=snippet, capture_output=True, text=True, timeout=ENOUGH_TIME, check=False,
    )
    if done.returncode:
        raise ValueError(done.stderr)


SURFACES = pytest.mark.parametrize("edit", [_with_library, _with_cli])


@pytest.fixture(autouse=True)
def _private_backups(tmp_path, monkeypatch):
    monkeypatch.setenv("FASTEDIT_BACKUP_DIR", str(tmp_path / "backups"))


@SURFACES
@pytest.mark.parametrize("name", FUNCTIONS)
def test_two_lines_in_place_of_the_first_body_line(tmp_path, name, edit):
    file_name, symbol, head, tail = FUNCTIONS[name]
    path = tmp_path / file_name
    original = head + _body("drop(h);", "log(h);", "end(h);") + tail
    path.write_text(_in_file(path, original), encoding="utf-8")
    snippet = head + _body("one(h);", "two(h);", "log(h);", "end(h);") + tail
    edit(path, snippet, symbol)
    assert path.read_text(encoding="utf-8") == _in_file(path, snippet)


@pytest.mark.parametrize("name", ["python", "javascript"])
@pytest.mark.parametrize("new", [["one(h)"], ["one(h)", "two(h)", "three(h)"]])
def test_one_or_three_lines_in_place_of_the_first_body_line(tmp_path, name, new):
    file_name, symbol, head, tail = FUNCTIONS[name]
    path = tmp_path / file_name
    path.write_text(head + _body("drop(h)", "log(h)", "end(h)") + tail, encoding="utf-8")
    snippet = head + _body(*new, "log(h)", "end(h)") + tail
    _with_library(path, snippet, symbol)
    assert path.read_text(encoding="utf-8") == snippet


def test_a_changed_signature_does_not_hide_a_replaced_line(tmp_path):
    path = tmp_path / "a.mjs"
    path.write_text(
        "function go(h) {\n" + _body("load(h)", "drop(h)", "log(h)") + "}\n", encoding="utf-8",
    )
    snippet = "function go(h, x) {\n" + _body("load(h)", "one(h)", "two(h)", "log(h)") + "}\n"
    _with_library(path, snippet, "go")
    assert path.read_text(encoding="utf-8") == snippet


@SURFACES
@pytest.mark.parametrize("name", ["python", "javascript"])
def test_more_lines_left_out_than_added_is_refused(tmp_path, name, edit):
    file_name, symbol, head, tail = FUNCTIONS[name]
    path = tmp_path / file_name
    original = head + _body("load(h)", "drop(h)", "log(h)", "end(h)") + tail
    path.write_text(original, encoding="utf-8")
    with pytest.raises(ValueError, match=r"leaves out 3 lines.*'load\(h\)'"):
        edit(path, head + _body("one(h)", "end(h)") + tail, symbol)
    assert path.read_text(encoding="utf-8") == original


def test_a_shorter_function_is_still_written_when_the_mix_would_not_parse(tmp_path):
    path = tmp_path / "a.mjs"
    path.write_text(
        "function go(h) {\n  const a = 1\n  const b = 2\n  if (h) {\n    log(h)\n  }\n  return h\n}\n",
        encoding="utf-8",
    )
    snippet = "function go(h) {\n  if (!h) {\n    log(h)\n  }\n  return h\n}\n"
    _with_cli(path, snippet, "go")
    assert path.read_text(encoding="utf-8") == snippet


def test_both_ways_out_named_by_the_refusal_work(tmp_path):
    head, tail = "function go(h) {\n", "}\n"
    path = tmp_path / "a.mjs"
    original = head + _body("load(h)", "drop(h)", "end(h)") + tail
    path.write_text(original, encoding="utf-8")
    _with_library(path, head + _body("one(h)", "// ... existing code ...", "end(h)") + tail, "go")
    assert path.read_text(encoding="utf-8") == (
        head + _body("one(h)", "load(h)", "drop(h)", "end(h)") + tail
    )
    path.write_text(original, encoding="utf-8")
    _with_library(path, head + _body("end(h)") + tail, "go")
    _with_library(path, head + _body("one(h)", "end(h)") + tail, "go")
    assert path.read_text(encoding="utf-8") == head + _body("one(h)", "end(h)") + tail


@pytest.mark.parametrize(("file_name", "symbol", "original", "snippet"), [
    # A class, an object or a struct lists members: a new one joins the others.
    ("a.ts", "C", "class C {\n  a() {\n    return 1\n  }\n}\n", "class C {\n  x = 1\n}\n"),
    ("a.mjs", "X", "const X = {\n  a: 1,\n  b: 2,\n  c: 3,\n}\n", "const X = {\n  z: 0,\n  c: 3,\n}\n"),
    ("a.rs", "S", "struct S {\n    a: u8,\n    b: u8,\n    c: u8,\n}\n",
     "struct S {\n    z: u8,\n    c: u8,\n}\n"),
    # Without its own signature the snippet is a partial edit.
    ("a.mjs", "go", "function go(h) {\n  a(h)\n  b(h)\n  end(h)\n}\n", "  one(h)\n  b(h)\n"),
])
def test_other_snippets_keep_the_lines_they_leave_out(
    tmp_path, file_name, symbol, original, snippet,
):
    path = tmp_path / file_name
    path.write_text(original, encoding="utf-8")
    _with_library(path, snippet, symbol)
    written = path.read_text(encoding="utf-8").splitlines()
    assert [line for line in written if line in original.splitlines()] == original.splitlines()


REMOVED = "3 original lines are not in the snippet, so they were changed or removed, starting with 'load(h)'"
OLD = "def go(h):\n" + _body("load(h)", "drop(h)", "log(h)", "end(h)")
AS_MANY_NEW = "def go(h):\n" + _body("one(h)", "two(h)", "three(h)", "end(h)")


def _run(*args, stdin):
    return subprocess.run(
        [sys.executable, "-m", "fastedit", *args],
        input=stdin, capture_output=True, text=True, timeout=ENOUGH_TIME, check=False,
    )


def test_as_many_new_lines_replace_the_others_and_undo_brings_them_back(tmp_path):
    path = tmp_path / "a.py"
    path.write_text(OLD, encoding="utf-8")
    done = _run("edit", str(path), "--replace", "go", "--snippet", "-", stdin=AS_MANY_NEW)
    assert done.returncode == 0, done.stderr
    assert REMOVED in done.stdout
    assert path.read_text(encoding="utf-8") == AS_MANY_NEW
    assert _run("undo", str(path), stdin="").returncode == 0
    marked = AS_MANY_NEW.replace("    end(h)", "    # ... existing code ...\n    end(h)")
    assert _run("edit", str(path), "--replace", "go", "--snippet", "-", stdin=marked).returncode == 0
    assert path.read_text(encoding="utf-8") == "def go(h):\n" + _body(
        "one(h)", "two(h)", "three(h)", "load(h)", "drop(h)", "log(h)", "end(h)",
    )


def test_batch_and_multi_edit_report_the_removed_lines_of_each_edit(tmp_path):
    path = tmp_path / "a.py"
    second = OLD.replace("go", "run")
    edits = [
        {"replace": "go", "snippet": AS_MANY_NEW},
        {"replace": "run", "snippet": AS_MANY_NEW.replace("go", "run")},
    ]
    for args, payload in (
        (("batch-edit", str(path), "--edits", "-"), edits),
        (("multi-edit", "--file-edits", "-"), [{"file_path": str(path), "edits": edits}]),
    ):
        path.write_text(OLD + "\n\n" + second, encoding="utf-8")
        done = _run(*args, stdin=json.dumps(payload))
        assert done.returncode == 0, done.stderr
        assert done.stdout.count(REMOVED) == 2
        assert "'go' was replaced" in done.stdout
        assert "'run' was replaced" in done.stdout
        assert "for a batch, that undoes all its edits to the file" in done.stdout
        assert _run("undo", str(path), stdin="").returncode == 0
        assert path.read_text(encoding="utf-8") == OLD + "\n\n" + second


@pytest.mark.parametrize("snippet", [
    "def go(h, x):\n" + _body("one(h)", "drop(h)", "log(h)", "end(h)"),
    "def go(h):\n    if h:\n" + "".join(f"        {n}(h)\n" for n in ("load", "drop", "log", "end")),
])
def test_no_note_for_one_replaced_line_or_a_new_indentation(tmp_path, snippet):
    path = tmp_path / "a.py"
    path.write_text(OLD, encoding="utf-8")
    done = _run("edit", str(path), "--replace", "go", "--snippet", "-", stdin=snippet)
    assert done.returncode == 0, done.stderr
    assert path.read_text(encoding="utf-8") == snippet
    assert "changed or removed" not in done.stdout


def test_the_note_survives_a_replaced_doc_comment(tmp_path):
    path = tmp_path / "a.mjs"
    body = _body("load(h)", "drop(h)", "log(h)", "end(h)")
    path.write_text("/** Old. */\nfunction go(h) {\n" + body + "}\n", encoding="utf-8")
    snippet = "/** New. */\nfunction go(h) {\n" + _body("one(h)", "two(h)", "three(h)", "end(h)") + "}\n"
    done = _run("edit", str(path), "--replace", "go", "--snippet", "-", stdin=snippet)
    assert done.returncode == 0, done.stderr
    assert path.read_text(encoding="utf-8") == snippet
    assert REMOVED in done.stdout


@pytest.mark.parametrize("indent", ["0", "2"])
def test_an_explicit_indent_does_not_block_the_replacement(tmp_path, indent):
    path = tmp_path / "a.mjs"
    pad = " " * int(indent)
    old = "function go(h) {\n  drop(h)\n  log(h)\n}\n"
    new = "function go(h) {\n  one(h)\n  two(h)\n  log(h)\n}\n"
    path.write_text(old, encoding="utf-8")
    done = _run("edit", str(path), "--replace", "go", "--indent", indent, "--snippet", "-", stdin=new)
    assert done.returncode == 0, done.stderr
    assert path.read_text(encoding="utf-8") == "".join(pad + line for line in new.splitlines(True))


@pytest.mark.parametrize(("head", "tail"), [
    ("const go = memo((h) => {\n", "}, null\n)\n"),
    ("const go = memo((h) => {\n", "} as F\n)\n"),
    ("const go = memo(\n  (h) => {\n", "  }\n)\n"),
])
def test_a_wrapped_function_is_replaced_whole(tmp_path, head, tail):
    path = tmp_path / "a.ts"
    path.write_text(head + _body("drop(h)", "log(h)", "end(h)") + tail, encoding="utf-8")
    snippet = head + _body("one(h)", "two(h)", "log(h)", "end(h)") + tail
    _with_library(path, snippet, "go")
    assert path.read_text(encoding="utf-8") == snippet


@pytest.mark.parametrize("original", [
    "const X = {\n  a: () => {\n    b()\n  },\n}\n",
    "const X = {\n  a() {\n    b()\n  },\n}\n",
    "const X = [\n  () => {\n    b()\n  },\n]\n",
    "const X = class {\n  a() {\n    b()\n  }\n}\n",
    "const X = make({\n  a: () => {\n    b()\n  },\n})\n",
])
def test_a_member_list_with_one_function_is_not_a_function(original):
    assert not _holds_function("constant", original, "javascript")
