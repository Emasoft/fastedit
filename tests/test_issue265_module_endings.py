"""Issue 265: move-to-file with .mts, .cts and .mjs files, and imports it did not read or name in .mts, .cts, .cjs, .pyi and .pyw files."""
from pathlib import Path

import pytest

from fastedit.inference.caller_safety import check_cross_file_callers
from fastedit.inference.move_to_file import move_to_file
from fastedit.inference.rename import do_cross_file_rename, do_rename_ast

TS = "export function f() { return 1; }\nexport function g() { return 2; }\n"
PY = "def f():\n    return 1\n\n\ndef g():\n    return 2\n"


def _move(root, files, source, target):
    (root / "package.json").write_text("{}\n")
    for name, text in files.items():
        (root / name).write_text(text)
    return move_to_file("f", str(root / source), str(root / target), None, root)


@pytest.mark.parametrize(("source", "target", "caller", "old", "new"), [
    ("a.ts", "b.ts", "i.mts", "./a.js", "./b.js"),
    ("a.ts", "b.ts", "i.cts", "./a.js", "./b.js"),
    ("a.js", "b.js", "i.mjs", "./a.js", "./b.js"),
    ("a.js", "b.js", "i.cjs", "./a.js", "./b.js"),
    ("a.mts", "b.mts", "i.ts", "./a.mjs", "./b.mjs"),
    ("a.cts", "b.cts", "i.ts", "./a.cjs", "./b.cjs"),
    ("a.mjs", "b.mjs", "i.js", "./a.mjs", "./b.mjs"),
    ("a.mts", "b.mts", "i.mts", "./a.mts", "./b.mts"),
    ("a.ts", "b.mts", "i.ts", "./a", "./b.mjs"),  # without an ending the new file would not be found
    ("a.js", "b.mjs", "i.js", "./a", "./b.mjs"),
    ("a.ts", "b.mts", "i.ts", "./a.js", "./b.mjs"),  # the ending of the file that is built, not of the source
    ("a.ts", "b.cts", "i.ts", "./a.js", "./b.cjs"),
    ("a.mts", "b.ts", "i.ts", "./a.mjs", "./b.js"),
])
def test_an_import_is_rewritten(tmp_path, source, target, caller, old, new):
    line = "import {{ f }} from \"{}\";\nf();\n"
    _move(tmp_path, {source: TS, target: "export const z = 1;\n", caller: line.format(old)}, source, target)
    assert (tmp_path / caller).read_text() == line.format(new)
    assert "function f" in (tmp_path / target).read_text()


@pytest.mark.parametrize("caller", ["i.pyi", "i.pyw"])
def test_a_python_import_is_rewritten(tmp_path, caller):
    _move(tmp_path, {"a.py": PY, "b.py": "Z = 1\n", caller: "from a import f\n\nx = f()\n"}, "a.py", "b.py")
    assert (tmp_path / caller).read_text() == "from b import f\n\nx = f()\n"


@pytest.mark.parametrize(("source", "target", "caller", "line"), [
    ("a.ts", "b.ts", "i.mts", "export * from \"./a.js\";\n"),
    ("a.js", "b.js", "i.cjs", "export * from \"./a.js\";\n"),
    ("a.py", "b.py", "i.pyi", "from a import *\n"),
    ("a.py", "b.py", "i.pyw", "from a import *\n"),
])
def test_a_star_is_named_for_review(tmp_path, source, target, caller, line):
    text, rest = (PY, "Z = 1\n") if source == "a.py" else (TS, "export const z = 1;\n")
    plan = _move(tmp_path, {source: text, target: rest, caller: line}, source, target)
    assert [Path(r["file"]).name for r in plan.import_rewrites if r["manual_review"]] == [caller]

@pytest.mark.parametrize("ending", [".pyi", ".pyw"])
def test_a_file_without_known_symbols_is_still_refused(tmp_path, ending):
    with pytest.raises(ValueError, match="nsupported"):
        _move(tmp_path, {f"a{ending}": PY, "b.py": "Z = 1\n"}, f"a{ending}", "b.py")


@pytest.mark.parametrize("caller", ["i.mts", "i.cts"])
def test_tldr_does_not_search_these(tmp_path, caller):
    (tmp_path / "package.json").write_text("{}\n")
    (tmp_path / "a.ts").write_text(TS)
    use = "import { f } from \"./a.js\";\nf();\n"
    (tmp_path / caller).write_text(use)
    assert [Path(c["file"]).name for c in check_cross_file_callers(tmp_path / "a.ts", "f", tmp_path)] == [caller, caller]
    assert do_rename_ast(str(tmp_path / caller), "f", "zz")[1] == 2
    plan = do_cross_file_rename(tmp_path, "f", "zz")
    assert {path.name: entry[:2] for path, entry in plan.items()}[caller] == (use.replace("f }", "zz }").replace("f()", "zz()"), 2)


def test_a_commonjs_file_is_no_place_to_move_from_or_to(tmp_path):
    for source, target in (("a.js", "b.cjs"), ("a.cjs", "b.js")):
        with pytest.raises(ValueError, match="nsupported"):
            _move(tmp_path, {source: TS, target: "module.exports = { k: 1 };\n"}, source, target)


def test_a_require_is_named_for_review(tmp_path):
    line = "const { f } = require(\"./a.js\");\nf();\n"
    plan = _move(tmp_path, {"a.js": TS, "b.js": "export const z = 1;\n", "i.cjs": line}, "a.js", "b.js")
    assert (tmp_path / "i.cjs").read_text() == line
    assert "i.cjs" in {Path(r["file"]).name for r in plan.import_rewrites if r["manual_review"]}
