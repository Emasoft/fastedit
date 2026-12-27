"""Issue 198: the functions of a Zig file are symbols, and the types that a constant names, with their functions."""
import pytest

from fastedit import cli
from fastedit.inference.ast_utils import get_ast_map_from_source

ZIG = (
    'const std = @import("std");\n\n/// Doc.\npub const S = struct {\n    a: u8,\n\n    pub fn get(self: S) u8 {\n        return self.old;\n    }\n\n'
    "    const Inner = enum { one, two };\n};\n\nconst U = union(enum) {\n    x: u8,\n\n    fn get() u8 {\n        return 1;\n    }\n};\n\n"
    "fn alpha(x: u8) u8 {\n    return x;\n}\n\nconst limit = 3;\n\ntest \"alpha\" {\n    _ = alpha(1);\n}\n"
)


@pytest.fixture
def run(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("FASTEDIT_MODEL_PATH", str(tmp_path / "no-model"))

    def command(text, *arguments):
        path = tmp_path / "a.zig"
        path.write_text(text)
        monkeypatch.setattr("sys.argv", ["fastedit", arguments[0], str(path), *arguments[1:]])
        code = 0
        try:
            cli.main()
        except SystemExit as stopped:
            code = stopped.code
        return code, path.read_text(), capsys.readouterr().err

    return command


def test_the_symbols_of_a_zig_file():
    nodes = get_ast_map_from_source(ZIG, "a.zig", "zig")
    assert [(f"{n.parent}.{n.name}" if n.parent else n.name, n.kind, n.line_start, n.line_end) for n in nodes] == [
        ("S", "class", 4, 12), ("S.get", "method", 7, 9), ("S.Inner", "class", 11, 11), ("U", "class", 14, 20), ("U.get", "method", 17, 19),
        ("alpha", "function", 22, 24),
    ]


def test_a_method_is_replaced_and_a_type_deleted(run):
    code, now, _said = run(ZIG, "edit", "--replace", "S.get", "--snippet", "    pub fn get(self: S) u8 {\n        return self.fresh;\n    }\n")
    assert (code, now) == (0, ZIG.replace("old", "fresh"))
    code, now, _said = run(ZIG, "delete", "U", "--force")
    assert (code, now) == (0, ZIG[:ZIG.index("const U")] + ZIG[ZIG.index("fn alpha"):])
    code, now, _said = run(ZIG, "delete", "S", "--force")
    assert (code, now) == (0, ZIG[:ZIG.index("/// Doc.")] + ZIG[ZIG.index("const U"):])


def test_a_function_goes_below_another_one(run):
    code, now, _said = run(ZIG, "edit", "--after", "alpha", "--snippet", "fn two() u8 {\n    return 2;\n}\n")
    assert (code, now) == (0, ZIG.replace("const limit", "fn two() u8 {\n    return 2;\n}\n\nconst limit"))


def test_a_name_of_two_types_needs_the_type(run):
    code, now, said = run(ZIG, "delete", "get", "--force")
    assert (code, now) == (1, ZIG)
    assert "S.get, U.get" in said


def test_a_broken_line_is_refused(run):
    assert run(ZIG, "edit", "--lines", "23:23", "--snippet", "    return (x;")[:2] == (1, ZIG)


def test_a_function_that_the_grammar_misreads_is_refused_by_its_name(run):
    """A call of `await` with four arguments, as in the library of Zig: the function goes on over the one below it."""
    text = "fn cancel(a: u8) void {\n    await(a, 1, 2, 3);\n}\n\nfn other() u8 {\n    return 2;\n}\n"
    code, now, said = run(text, "delete", "cancel", "--force")
    assert (code, now) == (1, text)
    assert "cannot tell where the function 'cancel' ends" in said
