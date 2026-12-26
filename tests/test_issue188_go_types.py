"""Issue 188: a Go type is a symbol, alone and inside a ``type ( ... )`` group."""

from __future__ import annotations

import pytest

from fastedit.cli import _try_deterministic_replace
from fastedit.inference.ast_utils import get_ast_map_from_source
from fastedit.inference.chunked_merge import chunked_merge
from fastedit.inference.move_to_file import move_to_file
from fastedit.inference.snippet_analysis import _regex_extract_names
from fastedit.inference.symbols import delete_symbol, move_symbol
from fastedit.split_join import split_lines_keepends

STRUCT = "// S holds it.\ntype S struct {\n\tA int\n\tB int // b\n\tBase\n}\n"
METHOD = "func (s S) Go() int {\n\treturn 1\n}\n"
INTERFACE = "\t// I does.\n\tI interface {\n\t\tF()\n\t\tG() int\n\t}\n"
GROUP = f"type (\n{INTERFACE}\n\tN = int\n)\n"
GENERIC = "type G[T any] struct{}\n"
CODE = f"package p\n\n{STRUCT}\n{METHOD}\n{GROUP}\n{GENERIC}"
MARKER = "// ... existing code ..."


def _no_model(*_args, **_kwargs):
    raise AssertionError("the model must not be called")


def _both(source, snippet, target, tmp_path, name="a.go", language="go"):
    path = tmp_path / name
    path.write_text(source)
    first = chunked_merge(source, snippet, name, _no_model, language=language, replace=target).merged_code
    second = _try_deterministic_replace(path, source, split_lines_keepends(source), snippet, target, language, None)
    assert second.merged_code == first
    return first


def test_the_symbols():
    found = [(n.name, n.kind, n.line_start, n.line_end) for n in get_ast_map_from_source(CODE, "a.go", "go")]
    assert found == [("S", "class", 4, 8), ("Go", "function", 10, 12), ("I", "class", 16, 19), ("N", "class", 21, 21), ("G", "class", 24, 24)]


@pytest.mark.parametrize(("symbol", "gone", "left"), [("S", STRUCT + "\n", ""), ("I", INTERFACE + "\n", ""), ("N", "\n\tN = int\n", ""), ("G", "\n" + GENERIC, "")])
def test_delete(tmp_path, symbol, gone, left):
    path = tmp_path / "a.go"
    path.write_text(CODE)
    assert CODE.count(gone) == 1
    assert delete_symbol(str(path), symbol, "go").merged_code == CODE.replace(gone, left)


def test_move_and_insert(tmp_path):
    path = tmp_path / "a.go"
    path.write_text(CODE)
    assert move_symbol(str(path), "S", "Go", "go").merged_code == f"package p\n\n{METHOD}\n{STRUCT}\n{GROUP}\n{GENERIC}"
    new = "type T struct{}\n"
    assert chunked_merge(CODE, new, "a.go", _no_model, language="go", after="S").merged_code == CODE.replace(STRUCT, f"{STRUCT}\n{new}")


@pytest.mark.parametrize(("target", "snippet", "old", "new"), [
    ("S", "type S struct {\n\tA string\n\tB int // b\n\tBase\n}\n", "A int", "A string"),
    ("S", f"type S struct {{\n\tA string\n\t{MARKER}\n}}\n", "A int", "A string"),
    ("S", f"type S struct {{\n\t{MARKER}\n\tC bool\n}}\n", "\tBase\n", "\tBase\n\tC bool\n"),
    ("I", f"\tI interface {{\n\t\t{MARKER}\n\t\tG() string\n\t}}\n", "G() int", "G() string"),
    ("G", "type G[T any] struct{ x T }\n", "struct{}", "struct{ x T }"),
    ("I", "\tI interface {\n\t\tF(int)\n\t\tG() int\n\t}\n", "F()", "F(int)"),
], ids=["whole", "marker", "new field", "in a group", "generic", "whole, in a group"])
def test_replace(tmp_path, target, snippet, old, new):
    assert CODE.count(old) == 1
    assert _both(CODE, snippet, target, tmp_path) == CODE.replace(old, new)


def test_move_inside_a_group(tmp_path):
    path = tmp_path / "a.go"
    path.write_text(CODE)
    assert move_symbol(str(path), "I", "N", "go").merged_code == CODE.replace(GROUP, f"type (\n\tN = int\n\n{INTERFACE})\n")


@pytest.mark.parametrize(("name", "there"), [("N", "package p\n"), ("I", "package p\n"), ("N@top", "package p\n\nfunc (t T) N() {}\n")])
def test_one_type_of_a_group_does_not_move_to_another_file(tmp_path, monkeypatch, name, there):
    """Without the `type ( ... )` around it the text is no Go (review of pull request 195)."""
    monkeypatch.setenv("FASTEDIT_BACKUP_DIR", str(tmp_path / "backups"))
    source, target = tmp_path / "a.go", tmp_path / "b.go"
    source.write_text(CODE)
    target.write_text(there)
    with pytest.raises(ValueError, match="a part of a larger declaration"):
        move_to_file(name, str(source), str(target), None, tmp_path)
    assert (source.read_text(), target.read_text()) == (CODE, there)
    move_to_file("S", str(source), str(target), None, tmp_path)
    assert STRUCT in target.read_text()


@pytest.mark.parametrize("text", ["type of value", "type is int", "the type S struct"])
def test_a_text_is_no_definition(text):
    assert _regex_extract_names(text) == []


def test_only_a_struct_in_the_file(tmp_path):
    source = "package p\n\ntype S struct {\n\tA int\n\tB int\n}\n"
    assert _both(source, f"type S struct {{\n\tA string\n\t{MARKER}\n}}\n", "S", tmp_path) == source.replace("A int", "A string")


def test_a_method_without_a_body_in_a_rust_trait(tmp_path):
    source = "trait T {\n    fn f(&self);\n    fn g(&self) -> u8;\n}\n"
    snippet = f"trait T {{\n    {MARKER}\n    fn g(&self) -> u16;\n}}\n"
    assert _both(source, snippet, "T", tmp_path, "a.rs", "rust") == source.replace("u8", "u16")
