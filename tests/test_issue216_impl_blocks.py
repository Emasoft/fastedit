"""Issue 216: two `impl` blocks for different types may have a method of one name. What is right was judged by rustc."""
import json

import pytest

from fastedit import cli
from fastedit.inference.rust_impls import lines_in_other_impls

TYPES = "struct C<T, U = u8>(T, U);\nstruct Foo;\nstruct Bar;\ntype Byte = u8;\ntype Any<T> = u8;\nuse std::string::String as Text;\ntrait Of<T> {}\ntrait Tr {}\ntrait Two {}\n\n"
SOURCE = TYPES + "impl C<u8> {\n    fn a(&self) {}\n}\n\nimpl C<u16> {\n    fn q(&self) {}\n\n    fn b(&self) {}\n}\n"


@pytest.fixture
def run(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("FASTEDIT_MODEL_PATH", str(tmp_path / "no-model"))

    def command(source, *arguments):
        path = tmp_path / "a.rs"
        path.write_text(source)
        monkeypatch.setattr("sys.argv", ["fastedit", arguments[0], str(path), *arguments[1:]])
        code = 0
        try:
            cli.main()
        except SystemExit as stopped:
            code = stopped.code
        return code, path.read_text(), capsys.readouterr().err

    return command


def test_a_name_of_another_type_is_free(run):
    code, now, said = run(SOURCE, "edit", "--replace", "b", "--snippet", "    fn a(&self) {}\n")
    assert (code, now) == (0, SOURCE.replace("fn b(", "fn a(")), said


def test_a_name_of_the_same_block_is_taken(run):
    code, now, said = run(SOURCE, "edit", "--replace", "b", "--snippet", "    fn q(&self) {}\n")
    assert (code, now) == (1, SOURCE)
    assert "it would be there twice" in said


def test_a_second_method_in_the_snippet(run):
    both = "    fn b(&self) {\n        one();\n    }\n\n    fn a(&self) {}\n"
    code, now, said = run(SOURCE, "edit", "--replace", "b", "--snippet", both)
    assert (code, now) == (0, SOURCE.replace("    fn b(&self) {}\n", both)), said
    code, now, said = run(SOURCE.replace("u16", "u8"), "edit", "--replace", "b", "--snippet", both)
    assert (code, now) == (1, SOURCE.replace("u16", "u8"))
    assert "also holds the method 'a'" in said


def test_in_a_batch(run):
    edits = json.dumps([{"replace": "b", "snippet": "    fn a(&self) {}\n"}])
    code, now, said = run(SOURCE, "batch-edit", "--edits", edits)
    assert (code, now) == (0, SOURCE.replace("fn b(", "fn a(")), said


def _different(one, two):
    source = f"{TYPES}{one} {{\n    fn a(&self) {{}}\n}}\n{two} {{\n    fn b(&self) {{}}\n}}\n"
    lines = source.split("\n")
    found = [lines.index(f"    fn {name}(&self) {{}}") + 1 for name in "ab"]
    apart = lines_in_other_impls(source, found[0], [found[1]]) == {found[1]}
    assert apart is (lines_in_other_impls(source, found[1], [found[0]]) == {found[0]})  # either way round
    return apart


@pytest.mark.parametrize(("one", "two"), [
    ("impl C<u8>", "impl C<u16>"), ("impl C<Foo>", "impl C<Bar>"), ("impl C<Vec<u8>>", "impl C<Vec<u16>>"),
    ("impl<T> C<Vec<T>>", "impl<T> C<Option<T>>"), ("impl C<(u8, u8)>", "impl C<(u8, u16)>"), ("impl C<u8, u8>", "impl C<u8, u16>"),
    ("impl C<(u8, u8)>", "impl C<()>"), ("impl C<&u8>", "impl C<&mut u8>"), ("impl C<&'static u8>", "impl C<&u16>"), ("impl C<[u8; 2]>", "impl C<[u16; 2]>"),
    ("impl<T> Of<T> for C<T>", "impl C<u8>"), ("impl Of<u8> for C<u8>", "impl Of<u16> for C<u8>"), ("impl Tr for C<u8>", "impl Tr for C<u16>"),
    ("impl Tr for C<u8>", "impl Two for C<u8>"), ("impl Elsewhere<u8>", "impl Elsewhere<u16>"),
])
def test_types_that_differ_for_certain(one, two):
    assert _different(one, two)


@pytest.mark.parametrize(("one", "two"), [
    ("impl C<u8>", "impl C< u8 >"), ("impl<T> C<T>", "impl C<u8>"), ("impl<T> C<T>", "impl<X> C<X>"), ("impl<Foo> C<Foo>", "impl C<Bar>"),
    ("impl C<&u8>", "impl C<&'static u8>"), ("impl C<String>", "impl C<std::string::String>"), ("impl C<String>", "impl C<Text>"),
    ("impl C<Byte>", "impl C<u8>"), ("impl C<u8>", "impl C<u8, u8>"), ("impl C<(u8)>", "impl C<u8>"), ("impl C</* x */ u8>", "impl C<u8>"),
    ("impl C<[u8; 2]>", "impl C<[u8; 1 + 1]>"), ("impl<T> C<Vec<T>>", "impl C<Vec<u8>>"), ("impl C<Imported>", "impl C<u8>"),
    ("impl C<Any<u8>>", "impl C<Any<u16>>"), ("impl Any<u8>", "impl Any<u16>"), ("impl Elsewhere<u8>", "impl Other<u8>"), ("impl C<Result<u8, u8>>", "impl C<Vec<u8>>"),
])
def test_types_that_can_be_the_same(one, two):
    assert not _different(one, two)


@pytest.mark.parametrize("line", ["type u8 = u16;", "use crate::Other as u8;", "use crate::u8;", "use crate::{u8, Other};"])
def test_a_primitive_name_can_be_any_type(line):
    source = f"{line}\nstruct C<T>(T);\nimpl C<u8> {{\n    fn a() {{}}\n}}\nimpl C<u16> {{\n    fn b() {{}}\n}}\n"
    assert lines_in_other_impls(source, 4, [7]) == set()
    assert lines_in_other_impls(source.replace(line, "// none"), 4, [7]) == {7}


def test_a_parameter_with_the_name_of_a_primitive():
    source = "struct C<T>(T);\nimpl<u8> C<u8> {\n    fn a() {}\n}\nimpl C<u16> {\n    fn b() {}\n}\n"
    assert lines_in_other_impls(source, 3, [6]) == set()
    assert lines_in_other_impls(source.replace("impl<u8> ", "impl "), 3, [6]) == {6}


@pytest.mark.parametrize("line", ["use crate::String;", "use crate::{String, Other};", "use crate::Other as String;", "type String = Vec<u8>;"])
def test_an_imported_name_can_be_any_type(line):
    source = f"{line}\nstruct C<T>(T);\nimpl C<String> {{\n    fn a() {{}}\n}}\nimpl C<Vec<u8>> {{\n    fn b() {{}}\n}}\n"
    assert lines_in_other_impls(source, 4, [7]) == set()
    assert lines_in_other_impls(source.replace(line, "// none"), 4, [7]) == {7}


def test_a_trait_from_elsewhere():
    source = "struct E;\nimpl From<u8> for E {\n    fn a() {}\n}\nimpl From<u16> for E {\n    fn b() {}\n}\n"
    assert lines_in_other_impls(source, 3, [6]) == {6}
