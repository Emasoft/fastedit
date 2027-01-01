"""Issue 192: the methods of a generic Rust impl have the name of their type."""
import subprocess
import sys

import pytest
from time_limit import ENOUGH_TIME

from fastedit.inference.ast_utils import get_ast_map_from_source

STRUCT = "struct C<T> {\n    x: T,\n}\n\n"
SOURCE = STRUCT + "impl<T> C<T> {\n    fn a(&self) {}\n\n    fn b(&self) {}\n}\n"


def _run(tmp_path, source, *arguments):
    (tmp_path / "a.rs").write_text(source)
    done = subprocess.run(
        [sys.executable, "-m", "fastedit", arguments[0], "a.rs", *arguments[1:]],
        cwd=tmp_path, capture_output=True, text=True, timeout=ENOUGH_TIME, check=False,
    )
    return done.returncode, (tmp_path / "a.rs").read_text(), done.stderr


@pytest.mark.parametrize(("head", "parent"), [
    ("impl<T> C<T>", "C"), ("impl C<u8>", "C"), ("impl<T> m::C<T>", "C"), ("impl m::C", "C"), ("impl C", "C"),
    ("impl [u8]", ""), ("impl<T> Tr for C<T>", "Tr"),
    # Only a trait that is a plain name gives its name.
    ("impl<T> From<T> for C<T>", "C"), ("impl From<u8> for C", "C"), ("impl<T> m::Tr for C<T>", "C"), ("impl<T> m::Tr<T> for C<T>", "C"),
    ("unsafe impl<T> Tr<T> for C<T>", "C"),
])
def test_the_type_of_a_method(head, parent):
    method = get_ast_map_from_source(f"{head} {{\n    fn a(&self) {{}}\n}}\n", "a.rs")[-1]
    assert (method.name, method.parent) == ("a", parent)


def test_a_method_is_deleted_by_its_whole_name(tmp_path):
    code, text, err = _run(tmp_path, SOURCE, "delete", "C.a", "--force")
    assert (code, text) == (0, SOURCE.replace("    fn a(&self) {}\n\n", "")), err


def test_the_type_alone_is_still_the_struct(tmp_path):
    code, text, err = _run(tmp_path, SOURCE, "edit", "--replace", "C", "--snippet", "struct C<T> {\n    y: T,\n}\n")
    assert (code, text) == (0, SOURCE.replace("x: T", "y: T")), err


def test_one_name_in_two_impls_is_refused(tmp_path):
    source = STRUCT + "impl C<u8> {\n    fn a(&self) {}\n}\n\nimpl C<u16> {\n    fn a(&self) {}\n}\n"
    code, text, err = _run(tmp_path, source, "delete", "C.a", "--force")
    assert (code, text) == (1, source)
    assert "'C.a' is ambiguous" in err


@pytest.mark.parametrize("heads", [("impl C", "impl C<u16>"), ("impl C<u16>", "impl C")])
def test_one_name_in_an_impl_with_and_without_parameters_is_refused(tmp_path, heads):
    """Only the first of these is a symbol itself; the method of the other one must still count."""
    source = "struct C<T = u8>(T);\n\n" + "\n".join(f"{head} {{\n    fn a(&self) {{}}\n}}\n" for head in heads)
    code, text, err = _run(tmp_path, source, "delete", "C.a", "--force")
    assert (code, text) == (1, source)
    assert "'C.a' is ambiguous" in err
