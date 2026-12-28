"""Issue 175: move-to-file only changes an import that leads to the source file."""

from __future__ import annotations

import asyncio
import shutil
import subprocess
import sys
from collections import defaultdict
from pathlib import Path
from types import SimpleNamespace

import pytest
from time_limit import ENOUGH_TIME

from fastedit.inference.move_to_file import (
    _import_leads_to,
    _rewrite_rust_import_line,
    move_to_file,
)

pytestmark = pytest.mark.skipif(shutil.which("tldr") is None, reason="needs tldr")
PY, USE = "def a():\n    return {}\n", "\n\nprint(a())\n"
TS = "export function a() {{\n  return {};\n}}\n"
RS = "pub fn a() -> i32 {{\n    {}\n}}\n"
RS_TWO, RS_USE = {"src/p/mod.rs": RS.format(1), "src/o.rs": RS.format(9)}, "\n\npub fn f() {\n    a();\n}\n"
KT = "package {}\n\nfun a(): Int {{\n    return 1\n}}\n"
PHP = "<?php\nnamespace {};\n\nfunction {}() {{\n    return {};\n}}\n"
TARGET = {".php": PHP.format("Q", "x", 3), ".py": "x = 1\n", ".ts": "export const x = 1;\n", ".rs": "pub fn x() -> i32 {\n    3\n}\n", ".kt": "package r\n\nval x = 1\n"}


@pytest.fixture
def root(tmp_path, monkeypatch):
    monkeypatch.setenv("FASTEDIT_BACKUP_DIR", str(tmp_path / "backups"))
    folder = tmp_path / "project"
    folder.mkdir()
    subprocess.run(["git", "init", "-q", str(folder)], check=True, timeout=ENOUGH_TIME)
    return folder


def _write(root, files):
    for name, text in files.items():
        (root / name).parent.mkdir(parents=True, exist_ok=True)
        (root / name).write_text(text)


def _move(root, source, target, others, user, text):
    """What becomes of *user*: "changed", "listed" for manual review, or "left"."""
    _write(root, {target: TARGET[Path(target).suffix], **others, user: text})
    plan = move_to_file("a", str(root / source), str(root / target), None, root)
    reviews = [e for e in plan.import_rewrites if e["manual_review"] and Path(e["file"]).name == Path(user).name]
    if (root / user).read_text() != text:
        return "changed"
    return "listed" if reviews else "left"


@pytest.mark.parametrize(("source", "target", "others", "user", "text", "expected"), [
    ("s.py", "t.py", {"s.py": PY.format(1), "o.py": PY.format(9)}, "u.py", "from o import a" + USE, "left"),
    ("s.py", "t.py", {"s.py": PY.format(1), "o.py": PY.format(9)}, "u.py", "from s import a" + USE, "changed"),
    ("p/s.py", "p/t.py", {"p/s.py": PY.format(1), "p/o.py": PY.format(9)}, "p/u.py", "from .o import a" + USE, "left"),
    ("p/s.py", "p/t.py", {"p/s.py": PY.format(1), "o.py": PY.format(9)}, "p/q/u.py", "from ..s import a" + USE, "changed"),
    ("x/s.py", "x/t.py", {"x/s.py": PY.format(1), "y/s.py": PY.format(9)}, "u.py", "from y.s import a" + USE, "left"),
    ("p/s.py", "p/t.py", {"p/s.py": PY.format(1), "p/o.py": PY.format(9)}, "u.py", "from p import a" + USE, "listed"),
    ("s.py", "t.py", {"s.py": PY.format(1)}, "u.py", "from json import a" + USE, "listed"),
    ("utils/logging.py", "t.py", {"utils/logging.py": PY.format(1)}, "u.py", "from logging import a" + USE, "listed"),
    ("src/s.py", "src/t.py", {"src/s.py": PY.format(1)}, "tests/u.py", "from s import a" + USE, "changed"),
    ("p/s.py", "p/t.py", {"p/s.py": PY.format(1), "o.py": PY.format(9)}, "u.py", "from p.s import (\n    a,\n)" + USE, "listed"),
    ("p/s.ts", "p/t.ts", {"p/s.ts": TS.format(1), "o.ts": TS.format(9)}, "u.ts", "import { a,\n  b } from './p/s';\n\nconsole.log(a());\n", "listed"),
    ("p/s.py", "p/t.py", {"p/s.py": PY.format(1), "p/k.py": "class K:\n    def a(self):\n        return 9\n"}, "u.py", "from p import a" + USE, "changed"),
    ("P/s.php", "Q/t.php", {"P/s.php": PHP.format("P", "a", 1)}, "u.php", "<?php\nuse function P\\a;\n\necho a();\n", "changed"),
    ("s.ts", "t.ts", {"s.ts": TS.format(1), "o.ts": TS.format(9)}, "u.ts", "import { a } from './o';\n\nconsole.log(a());\n", "left"),
    ("s.ts", "t.ts", {"s.ts": TS.format(1), "o.ts": TS.format(9)}, "u.ts", "import { a } from './s.js';\n\nconsole.log(a());\n", "changed"),
    ("p/index.ts", "p/t.ts", {"p/index.ts": TS.format(1), "o.ts": TS.format(9)}, "u.ts", "import { a } from './p';\n\na();\n", "changed"),
    ("s.ts", "t.ts", {"s.ts": TS.format(1)}, "u.ts", "import { a } from 'react';\n\nconsole.log(a());\n", "listed"),
    ("src/s.rs", "src/t.rs", {"src/s.rs": RS.format(1), "src/o.rs": RS.format(9)}, "src/main.rs", "use crate::o::a;\n\nfn main() {\n    a();\n}\n", "left"),
    ("src/s.rs", "src/t.rs", {"src/s.rs": RS.format(1), "src/o.rs": RS.format(9)}, "src/main.rs", "use crate::s::a as b;\n\nfn main() {\n    b();\n}\n", "changed"),
    ("src/lib.rs", "src/t.rs", {"src/lib.rs": RS.format(1), "build.rs": RS.format(9)}, "src/u.rs", "use crate::a;\n\npub fn f() {\n    a();\n}\n", "listed"),
    ("src/lib.rs", "src/t.rs", {"src/lib.rs": RS.format(1)}, "src/u.rs", "use crate::a;\n\npub fn f() {\n    a();\n}\n", "changed"),
    ("src/s.rs", "src/t.rs", {"src/s.rs": RS.format(1), "src/o.rs": RS.format(9)}, "src/main.rs", "use crate::{s::a, o::b};\n\nfn main() {\n    a();\n}\n", "changed"),
    ("src/s.rs", "src/t.rs", {"src/s.rs": RS.format(1), "src/o.rs": RS.format(9)}, "src/main.rs", "use crate::{o::a, s::b};\n\nfn main() {\n    a();\n}\n", "left"),
    ("p/s.kt", "r/t.kt", {"p/s.kt": KT.format("p"), "q/o.kt": KT.format("q")}, "u.kt", "import q.a\n\nval k = a()\n", "left"),
    ("p/s.kt", "r/t.kt", {"p/s.kt": KT.format("p"), "q/o.kt": KT.format("q")}, "u.kt", "import p.a\n\nval k = a()\n", "changed"),
    ("src/p/mod.rs", "src/t.rs", RS_TWO, "src/p/u.rs", "use super::a;" + RS_USE, "changed"),
    ("src/o.rs", "src/t.rs", RS_TWO, "src/p/u.rs", "use super::a;" + RS_USE, "left"),
    ("src/o.rs", "src/t.rs", RS_TWO, "src/p/u.rs", "use super::super::o::a;" + RS_USE, "changed"),
    ("src/p/s.rs", "src/t.rs", {"src/p/s.rs": RS.format(1), "src/s.rs": RS.format(9)}, "src/p/mod.rs", "use self::s::a;" + RS_USE, "changed"),
    ("src/p/mod.rs", "src/t.rs", RS_TWO, "src/p/u.rs", "mod tests {\n    use super::a;\n    fn f() { a(); }\n}\n", "listed"),
], ids=["another module", "the source", "relative, another", "two dots", "same file name", "package with two", "library", "library with the file's name",
        "src folder", "several lines", "several lines, the name in the first", "a method of the name", "php function", "ts another", "ts the source", "ts index", "ts library", "rust another", "rust alias", "rust crate root with two", "rust crate root", "rust group", "rust group, another", "kotlin another", "kotlin the source",
        "rust super", "rust super, another", "rust super twice", "rust self", "rust super in a module of the file"])
def test_only_an_import_that_leads_to_the_source_is_changed(root, source, target, others, user, text, expected):
    assert _move(root, source, target, others, user, text) == expected


@pytest.mark.parametrize(("source", "target", "source_text", "text", "expected"), [
    ("s.py", "t.py", PY.format(1), "from s import a" + USE, "from t import a"),
    ("s.py", "t.py", PY.format(1), "import s\n\nprint(s.a())\n", None),
    ("s.ts", "t.ts", TS.format(1), 'import { a } from "./s";\n\na();\n', 'import { a } from "./t";'),
    ("p/s.kt", "r/t.kt", KT.format("p"), "import p.a\n\nval k = a()\n", "import r.a"),
], ids=["python", "python module", "ts", "kotlin"])
def test_an_import_in_the_first_line_of_a_file_with_a_bom(root, source, target, source_text, text, expected):
    """None as the expected line: the file keeps its text and is listed."""
    _write(root, {source: source_text, target: TARGET[Path(target).suffix]})
    user = root / f"u{Path(source).suffix}"
    user.write_text(text, encoding="utf-8-sig")
    plan = move_to_file("a", str(root / source), str(root / target), None, root)
    after = user.read_bytes().decode()
    assert after == "\ufeff" + (text.replace(text.split("\n")[0], expected) if expected else text)
    assert any(e["manual_review"] and e["line"] == 3 for e in plan.import_rewrites) is (expected is None)


@pytest.mark.parametrize(("family", "line", "file", "expected"), [
    ("elixir", "alias Foo.MyMod, as: M", "lib/foo/my_mod.ex", True), ("elixir", "alias Foo.Bar", "lib/foo/zz.ex", False),
    ("csharp", "using P.a;", "P/a.cs", True), ("php", "use P\\a;", "P/s.php", True), ("php", "use function P\\a;", "P/s.php", True), ("scala", "import p.{a, b}", "p/s.scala", True),
    ("rust", "pub use crate::s::a;", "src/s.rs", True), ("java", "import Foo;", "Foo.java", True), ("python", "    a,", "s.py", None), ("ts", "import { a,", "s.ts", None),
    ("rust", "use crate::{p::s::{a, z}, o::y};", "src/lib.rs", None), ("rust", "use crate::{p::s::{a, z}, o::y};", "src/p/s.rs", None),
])
def test_the_path_of_an_import_line(tmp_path, family, line, file, expected):
    assert _import_leads_to(family, line, "a", tmp_path / "u", tmp_path / file, tmp_path) is expected


@pytest.mark.parametrize(("line", "expected"), [
    ("use super::{a, b};", "use super::b;"), ("pub use self::{a, b as c};", "pub use self::b as c;"),
    ("use super::{o::a, s::b};", "use super::s::b;"), ("use crate::{self::o::{a, b}, q};", "use crate::{self::o::b, q};"),
])
def test_what_stays_of_a_rust_group_keeps_its_path(line, expected):
    """``super`` and ``self`` were dropped: ``use ::b;``."""
    text, split, _reason = _rewrite_rust_import_line(line + "\n", "a", "crate::t")
    assert (split, text.splitlines()[0]) == (True, expected)


@pytest.mark.parametrize(("source", "target", "class_text", "user", "text", "expected"), [
    ("P/a.cs", "Q/T.cs", "namespace P;\n\npublic class a {\n}\n", "U.cs", "using P.a;\n\nclass U {\n    a k;\n}\n", "using Q.a;"),
    ("P/s.php", "Q/t.php", "<?php\nnamespace P;\n\nfunction a() {\n    return 1;\n}\n", "U.php", "<?php\nuse function P\\a;\n\necho a();\n", "use function Q\\a;"),
    ("P/a.php", "Q/T.php", "<?php\nnamespace P;\n\nclass a {\n}\n", "U.php", "<?php\nuse P\\a;\n\nclass U extends a {\n}\n", "use Q\\a;"),
    ("p/a.scala", "q/T.scala", "package p\n\nclass a {\n}\n", "U.scala", "import p.a\n\nclass U extends a {\n}\n", "import q.a"),
], ids=["csharp", "php function", "php", "scala"])
def test_the_text_of_the_new_import(root, source, target, class_text, user, text, expected):
    _write(root, {source: class_text, target: class_text.replace("P;", "Q;").replace("package p", "package q").replace("class a", "class T").replace("a()", "x()"), user: text})
    move_to_file("a", str(root / source), str(root / target), None, root)
    assert expected in (root / user).read_text().splitlines()


@pytest.mark.parametrize(("text", "expected"), [("from o import a\n\nx = a()\n", "refused"), ("from json import a\n\nx = a()\n", "listed")])
def test_the_target_imports_the_name_from_elsewhere(root, text, expected):
    files = {"s.py": PY.format(1), "o.py": PY.format(9), "t.py": text}
    _write(root, files)
    if expected == "refused":
        with pytest.raises(ValueError, match="imports another 'a' in line 1"):
            move_to_file("a", str(root / "s.py"), str(root / "t.py"), None, root)
        assert {name: (root / name).read_text() for name in files} == files
        return
    plan = move_to_file("a", str(root / "s.py"), str(root / "t.py"), None, root)
    assert [(Path(e["file"]).name, e["line"]) for e in plan.import_rewrites if e["manual_review"]] == [("t.py", 1)]


@pytest.mark.parametrize(("suffix", "text", "refused"), [
    (".py", "from o import a as other\n\nx = other()\n", False), (".py", "from o import a as other, a\n\nx = a()\n", True),
    (".ts", 'import { a as other } from "./o";\n\nexport const x = other();\n', False),
    (".ts", 'import { a } from "./o";\n\nexport const x = a();\n', True),
])
def test_the_target_can_import_another_one_under_another_name(root, suffix, text, refused):
    body = {".py": PY, ".ts": TS}[suffix]
    source, target = root / f"s{suffix}", root / f"t{suffix}"
    _write(root, {source.name: body.format(1), f"o{suffix}": body.format(9), target.name: text})
    if refused:
        with pytest.raises(ValueError, match="imports another 'a' in line 1"):
            move_to_file("a", str(source), str(target), None, root)
        assert target.read_text() == text
        return
    move_to_file("a", str(source), str(target), None, root)
    assert target.read_text().startswith(text)
    assert body.format(1) in target.read_text()


@pytest.mark.parametrize("way", ["command line", "MCP tool"])
def test_the_program_calls_the_same_function_after_the_move(root, way):
    _write(root, {"s.py": PY.format(1), "o.py": PY.format(9), "t.py": "x = 1\n", "u.py": "from o import a\n\nprint(a())\n", "v.py": "from s import a\n\nprint(a())\n"})
    source, target = str(root / "s.py"), str(root / "t.py")
    if way == "command line":
        subprocess.run([sys.executable, "-m", "fastedit", "move-to-file", "a", source, target], capture_output=True, timeout=ENOUGH_TIME, check=True, cwd=root)
    else:
        tools_ast = pytest.importorskip("fastedit.mcp.tools_ast")
        context = SimpleNamespace(request_context=SimpleNamespace(lifespan_context={"file_locks": defaultdict(asyncio.Lock)}))
        with pytest.MonkeyPatch.context() as patch:
            patch.setattr(tools_ast, "mcp", SimpleNamespace(get_context=lambda: context))
            asyncio.run(tools_ast.fast_move_to_file("a", source, target))
    values = [subprocess.run([sys.executable, name], cwd=root, capture_output=True, text=True, timeout=ENOUGH_TIME, check=True).stdout for name in ("u.py", "v.py")]
    assert values == ["9\n", "1\n"]
