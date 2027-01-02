"""Issue 255: the name of a type means its definition, also when an `impl` or an `extension` adds to it."""
from pathlib import Path

import pytest

from fastedit.batch_refactor import BatchRenameError, plan_symbol_rename
from fastedit.inference.chunked_merge import chunked_merge
from fastedit.inference.move_to_file import move_to_file
from fastedit.inference.symbols import delete_symbol, move_symbol

RUST = "struct P;\n\nimpl P {\n    fn a() {}\n}\n\nimpl Clone for P {\n    fn clone(&self) -> Self { P }\n}\n"
SWIFT = "struct P {\n    let a: Int\n}\n\nextension P {\n    func b() {}\n}\n"


def _no_model(*_, **__):
    raise AssertionError("the merge model was asked")


@pytest.mark.parametrize(("name", "source", "old", "new"), [
    ("p.rs", RUST, "struct P;\n", "struct P(u8);\n"),
    ("p.swift", SWIFT, "struct P {\n    let a: Int\n}\n", "struct P {\n    let a: Int\n    let b: Int\n}\n"),
])
def test_the_name_is_the_definition(name, source, old, new):
    language = {"rs": "rust", "swift": "swift"}[name.split(".")[1]]
    replaced = chunked_merge(source, new, name, _no_model, language=language, replace="P")
    assert replaced.merged_code == source.replace(old, new, 1)
    added = chunked_merge(source, "struct Q {}\n", name, _no_model, language=language, after="P")
    assert added.merged_code == source.replace(old, old + "\nstruct Q {}\n", 1)


@pytest.mark.parametrize(("language", "source"), [
    ("rust", "mod a {\n    struct P;\n}\n\nmod b {\n    struct P;\n}\n\nimpl a::P {}\n"),
    ("rust", "use x::P;\n\nmod a {\n    struct P;\n}\n\nimpl P {}\n"),
    ("swift", "struct Outer {\n    struct P {}\n}\n\nextension P {\n    func b() {}\n}\n"),
])
def test_another_type_of_that_name_stays_ambiguous(language, source):
    with pytest.raises(ValueError, match="ambiguous"):
        chunked_merge(source, "struct P { }\n", "p", _no_model, language=language, replace="P")


@pytest.mark.parametrize("command", [
    lambda path: delete_symbol(path, "P"),
    lambda path: move_symbol(path, "P", "Q"),
    lambda path: move_to_file("P", path, path.replace("p.rs", "q.rs"), None, project_root=Path(path).parent),
    lambda path: plan_symbol_rename(Path(path).parent, path, "P", "R"),
])
def test_the_definition_does_not_leave_its_impl_alone(tmp_path, command):
    path = tmp_path / "p.rs"
    path.write_text(RUST + "\nstruct Q;\n")
    (tmp_path / "q.rs").write_text("struct R;\n")
    with pytest.raises((ValueError, BatchRenameError), match="ambiguous"):
        command(str(path))
