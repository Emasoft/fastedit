"""Issue 256: `--after-imports` finds the imports of languages whose symbol map does not list them."""
import json

import pytest

from fastedit import cli
from fastedit.data_gen.ast_analyzer import canonical_language_name, detect_language
from fastedit.inference.ast_utils import (
    _IMPORT_CALLS,
    _IMPORT_STATEMENTS,
    get_ast_map_from_source,
)

# For each language in the tables: the name of a file, its imports and what stands below them.
FILES = {
    "css": ("a.css", '@import "a.css";\n', "\na { b: c; }\n"),
    "julia": ("a.jl", "using A\nimport B\n", "\nfunction a() end\n"),
    "kotlin": ("a.kt", "package p\n\nimport a.b\nimport c.d as e\n", "\nfun a() {}\n"),
    "perl": ("a.pl", "use strict;\nuse A;\n", "\nsub a { 1 }\n"),
    "scala": ("a.scala", "package p\n\nimport a.b\nimport c.{d, e}\n", "\nobject A {}\n"),
    "c": ("a.c", '#include <a.h>\n#include "b.h"\n', "\nint a(void) { return 1; }\n"),
    "c_sharp": ("a.cs", "using System;\nusing A = B.C;\n", "\nclass A {}\n"),
    "cpp": ("a.cpp", "#include <a>\n", "\nint a() { return 1; }\n"),
    "go": ("a.go", 'package m\n\nimport "fmt"\nimport (\n\t"os"\n)\n', "\nfunc a() {}\n"),
    "java": ("A.java", "package p;\n\nimport java.util.List;\n", "\nclass A {}\n"),
    "php": ("a.php", "<?php\nuse B\\C;\n", "\nfunction a() {}\n"),
    "ruby": ("a.rb", '# x\nrequire "a"\nrequire_relative "b"\n', "\nclass A\nend\n"),
    "rust": ("a.rs", "//! doc\nextern crate q;\npub use a::{\n    b,\n};\n", "\nfn a() {}\n"),
    "swift": ("a.swift", "import Foundation\n@testable import X\n", "\nfunc a() {}\n"),
}
SNIPPETS = {
    "css": "/* x */", "julia": "using X", "kotlin": "import x.Y", "perl": "use X;", "scala": "import x.Y",
    "c": "int x;", "c_sharp": "using X;", "cpp": "int x;", "go": "var x = 1", "java": "import x.Y;", "php": "use X\\Y;", "ruby": 'require "x"', "rust": "use x::y;", "swift": "import Y",
}


@pytest.fixture
def run(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("FASTEDIT_MODEL_PATH", str(tmp_path / "no-model"))

    def command(name, text, *arguments):
        path = tmp_path / name
        path.write_bytes(text.encode())
        monkeypatch.setattr("sys.argv", ["fastedit", arguments[0], str(path), *arguments[1:]])
        code = 0
        try:
            cli.main()
        except SystemExit as stopped:
            code = stopped.code
        return code, path.read_bytes().decode(), capsys.readouterr().err

    return command


@pytest.mark.parametrize("line_end", ["\n", "\r\n"])
@pytest.mark.parametrize("language", FILES)
def test_the_new_line_goes_below_the_imports(run, language, line_end):
    name, imports, rest = FILES[language]
    if detect_language(name) is None:
        pytest.skip("needs the all-grammars extra")
    source, new = (imports + rest).replace("\n", line_end), SNIPPETS[language]
    expected = f"{imports}\n{new}\n{rest}".replace("\n", line_end)
    assert run(name, source, "edit", "--after-imports", "--snippet", new)[:2] == (0, expected)
    assert run(name, source, "batch-edit", "--edits", json.dumps([{"after": "imports", "snippet": new}]))[:2] == (0, expected)


@pytest.mark.parametrize(("name", "source"), [
    ("a.go", "package m\n\nfunc a() {}\n"),
    ("a.rb", 'puts "a"\n\nclass A\n  require "b"\nend\n'),
    ("a.rs", "fn a() {\n    use b::c;\n}\n"),
    ("a.lua", 'local a = require("a")\n\nfunction b() end\n'),
])
def test_without_imports_at_the_top_level_nothing_is_written(run, name, source):
    code, text, error = run(name, source, "edit", "--after-imports", "--snippet", "x = 1")
    assert (code, text) == (1, source)
    assert "'imports' not found" in error
    assert "top level of the file" in error


@pytest.mark.parametrize(("name", "imports", "rest"), [
    ("a.rs", "const A: u8 = 1;\nuse a::b;\n", "\nfn a() {}\n\nuse c::d;\n"),
    ("a.rs", "mod z;\nuse a::b;\n", "\nfn a() {}\n"),
    ("a.pl", "package A;\nuse strict;\n", "\nsub a { 1 }\n"),
    ("a.cs", "namespace A;\n\nusing System;\n", "\nclass B {}\n"),
    ("a.rb", 'require "a"\n# for the start\nrequire "b"\n', 'start_the_app\nrequire "c"\n\nclass A\nend\n'),
    ("a.c", "#include <a.h>\n", "#define X 1\n#include <b.h>\n\nint a(void) { return X; }\n"),
])
def test_the_first_run_of_imports_counts(run, name, imports, rest):
    if detect_language(name) is None:
        pytest.skip("needs the all-grammars extra")
    assert run(name, imports + rest, "edit", "--after-imports", "--snippet", "use x;")[1].startswith(imports + "\nuse x;\n")


def test_a_symbol_with_the_name_comes_first(run):
    source = 'package m\n\nimport "fmt"\n\nfunc imports() {}\n'
    assert run("a.go", source, "edit", "--after", "imports", "--snippet", "var x = 1")[1] == source + "\nvar x = 1\n"


def test_the_symbol_map_stays_as_it_is():
    for name, imports, rest in FILES.values():
        assert "imports" not in [node.name for node in get_ast_map_from_source(imports + rest, name) or []]


def test_the_help_names_the_languages(run, capsys, monkeypatch):
    known = {"c_sharp": "C#", "cpp": "C++", "css": "CSS", "php": "PHP"}
    languages = {*_IMPORT_STATEMENTS, *_IMPORT_CALLS}
    assert languages == {canonical_language_name(language) for language in languages}
    assert languages == {*FILES}  # so each one is tried with a file that fastedit knows
    monkeypatch.setenv("COLUMNS", "1000")
    monkeypatch.setattr("sys.argv", ["fastedit", "edit", "--help"])
    with pytest.raises(SystemExit):
        cli.main()
    text = " ".join(capsys.readouterr().out.split()).split("include guard of a header. For ")[1].split(" and TypeScript")[0]
    assert {*text.split(", ")} == {*(known.get(language, language.capitalize()) for language in languages), "JavaScript", "Python"}
