"""Issues 261, 262 and 263: the package in a dotted import, the place of a moved definition, and ``__all__``.

The real CLI is run, and the Python and JavaScript results are loaded.
"""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest
from time_limit import ENOUGH_TIME

pytestmark = pytest.mark.skipif(shutil.which("tldr") is None, reason="needs tldr")
SRC = str(Path(__file__).resolve().parent.parent / "src")
A = "def f():\n    return 1\n\n\ndef keep():\n    return 2\n"


def _run(command: list[str], folder: Path, env: dict | None = None) -> subprocess.CompletedProcess:
    return subprocess.run(
        command, capture_output=True, text=True, timeout=ENOUGH_TIME, cwd=str(folder), check=False,
        env={**os.environ, **(env or {})},
    )


def _move(tmp_path: Path, files: dict[str, str], source: str, target: str, symbol: str, *extra: str):
    folder = tmp_path / "project"
    for name, text in {"pyproject.toml": "", **files}.items():
        (folder / name).parent.mkdir(parents=True, exist_ok=True)
        (folder / name).write_text(text)
    run = _run(
        [sys.executable, "-m", "fastedit", "move-to-file", symbol, source, target, *extra], folder,
        {"PYTHONPATH": SRC, "FASTEDIT_BACKUP_DIR": str(tmp_path / "backups")},
    )
    return folder, run


def _loads(folder: Path, statement: str) -> None:
    run = _run([sys.executable, "-B", "-c", statement], folder)
    assert run.returncode == 0, run.stderr


# --- 261: the name of the package ------------------------------------------------------------------------

# Per language: the folder, the ending, the text before a class, and the import of a name.
LANGUAGES = {
    "java": ("src/main/java/com", "java", "package com.{0};\n\n", "import com.{0}.Helper;"),
    "kotlin": ("src/main/kotlin/com", "kt", "package com.{0}\n\n", "import com.{0}.Helper"),
    "scala": ("src/main/scala/com", "scala", "package com\npackage {0}\n\n", "import com.{0}.Helper"),
    "csharp": ("code/Com", "cs", "namespace Com.{0};\n\n", "using Com.{0}.Helper;"),
    "php": ("src/App", "php", "<?php\nnamespace App\\{0};\n\n", "use App\\{0}\\Helper;"),
}


def _move_class(tmp_path: Path, language: str, source_head: str, target_head: str, old_import: str):
    base, ending, _head, _import = LANGUAGES[language]
    open_tag = "<?php\n" if language == "php" else ""
    source, target, user = (f"{base}/{name}.{ending}" for name in ("x/A", "y/B", "z/U"))
    files = {
        source: (source_head or open_tag) + "class Helper {}\n\nclass Keep {}\n",
        target: (target_head or open_tag) + "class B {}\n",
        user: open_tag + old_import + "\n\nclass U {}\n",
    }
    folder, run = _move(tmp_path, files, source, target, "Helper")
    assert run.returncode == 0, run.stderr
    return (folder / user).read_text(), open_tag + old_import + "\n\nclass U {}\n", run.stdout


@pytest.mark.parametrize("language", sorted(LANGUAGES))
def test_the_package_line_of_the_target_names_the_import(tmp_path, language):
    _base, _ending, head, imported = LANGUAGES[language]
    text, before, _out = _move_class(tmp_path, language, head.format("x"), head.format("y"), imported.format("x"))
    assert text == before.replace(imported.format("x"), imported.format("y"))


def test_without_package_lines_the_old_import_shows_where_names_start(tmp_path):
    text, _before, _out = _move_class(tmp_path, "java", "", "", "import com.x.Helper;")
    assert text.startswith("import com.y.Helper;\n")


@pytest.mark.parametrize(("language", "source_head", "target_head", "old_import"), [
    ("java", "package com.x;\n\n", "", "import com.x.Helper;"),  # the target is in no package
    ("java", "", "", "import org.other.Helper;"),  # neither tells
    ("php", "", "", "use App\\X\\Helper;"),
    ("csharp", "namespace Com.X;\n\n", "namespace Com.Y\n{\n}\n", "using Com.X.Helper;"),  # a block: not at its end
    ("scala", "package com.x\n\n", "package com {\n}\n", "import com.x.Helper"),
], ids=["no package", "java unknown", "php unknown", "csharp block", "scala block"])
def test_an_import_whose_package_is_not_known_is_listed(tmp_path, language, source_head, target_head, old_import):
    text, before, out = _move_class(tmp_path, language, source_head, target_head, old_import)
    assert text == before
    assert "manual review" in out


@pytest.mark.parametrize(("user", "expected"), [
    ("crates/c/src/u.rs", "use crate::b::foo;\n"),
    ("crates/d/src/u.rs", "use crate::a::foo;\n"),  # another crate: ``crate`` is not that of the target
], ids=["same crate", "other crate"])
def test_a_rust_path_starts_at_the_crate_of_the_target(tmp_path, user, expected):
    files = {
        "crates/c/Cargo.toml": "", "crates/d/Cargo.toml": "", "crates/c/src/a.rs": "pub fn foo() {}\n\npub fn k() {}\n",
        "crates/c/src/b.rs": "pub fn e() {}\n", user: "use crate::a::foo;\n",
    }
    folder, run = _move(tmp_path, files, "crates/c/src/a.rs", "crates/c/src/b.rs", "foo")
    assert run.returncode == 0, run.stderr
    assert (folder / user).read_text() == expected


# --- 262: a definition that the target uses when it is loaded ----------------------------------------------

@pytest.mark.parametrize(("symbol", "use"), [
    ("f", "y = f()\n"),
    ("f", "y = f\n"),
    ("f", "@f\ndef g():\n    pass\n"),
    ("f", "def g(x=f()):\n    pass\n"),
    ("f", "class K:\n    x = f()\n"),
    ("C", "class D(C):\n    pass\n"),
    ("f", "def main():\n    return f()\n\n\nif main():\n    pass\n"),
], ids=["call", "assignment", "decorator", "default", "class body", "base class", "through a function"])
@pytest.mark.parametrize("imported", ["from .a import {}\n", "from .a import *\n"], ids=["name", "star"])
def test_a_moved_definition_stands_above_its_first_use(tmp_path, symbol, use, imported):
    source = "def f(*args):\n    return 1\n\n\nclass C:\n    pass\n"
    files = {"pkg/__init__.py": "", "pkg/a.py": source, "pkg/b.py": imported.format(symbol) + "\n" + use}
    folder, run = _move(tmp_path, files, "pkg/a.py", "pkg/b.py", symbol)
    assert run.returncode == 0, run.stderr
    _loads(folder, "import pkg.b")


def test_a_definition_that_is_not_used_at_load_time_goes_to_the_end(tmp_path):
    files = {"pkg/a.py": A, "pkg/b.py": "from .a import f\n\n\ndef g():\n    return f()\n"}
    folder, run = _move(tmp_path, files, "pkg/a.py", "pkg/b.py", "f")
    assert run.returncode == 0, run.stderr
    assert (folder / "pkg/b.py").read_text().endswith("def f():\n    return 1\n\n")
    _loads(folder, "import pkg.b; pkg.b.g()")


@pytest.mark.parametrize(("moved", "target", "extra", "line"), [
    ("def f(x=LIMIT):\n    return x\n", "from .a import f\n\ny = f()\nLIMIT = 3\n", (), 3),
    ("def f():\n    return 1\n", "from .a import f\n\ny = f()\n\n\ndef g():\n    pass\n", ("--after", "g"), 3),
], ids=["needs a later name", "after its use"])
def test_a_move_without_a_right_place_is_refused_with_the_line(tmp_path, moved, target, extra, line):
    source = "LIMIT = 1\n\n\n" + moved
    folder, run = _move(tmp_path, {"pkg/a.py": source, "pkg/b.py": target}, "pkg/a.py", "pkg/b.py", "f", *extra)
    assert run.returncode != 0
    assert f"line {line}" in run.stderr
    assert (folder / "pkg/a.py").read_text() == source
    assert (folder / "pkg/b.py").read_text() == target


@pytest.mark.skipif(shutil.which("node") is None, reason="needs node")
@pytest.mark.parametrize(("moved", "use", "first"), [
    ("export const f = () => 1;\n", "export const y = f();\n", True),
    ("export class f {}\n", "export class D extends f {}\n", True),
    ("export const f = () => 1;\n", "function g() {\n  return f();\n}\nexport const y = g();\n", True),
    ("export function f() {\n  return 1;\n}\n", "export const y = f();\n", False),  # a declaration is hoisted
    ("export const f = () => 1;\n", "export function g() {\n  return f();\n}\n", False),
    ("export const f = () => 1;\n", "/*\n  Title\n\n  More.\n*/\nexport const y = f();\n", True),  # not into it
    ("export const f = () => 1;\n", "function g(x = f()) {\n  return x;\n}\nexport const y = g();\n", True),
], ids=["const", "class", "through a function", "function declaration", "used later", "below a comment", "in a default"])
def test_javascript_loads_after_the_move(tmp_path, moved, use, first):
    files = {"package.json": '{"type": "module"}', "a.js": moved + "export const keep = 2;\n",
             "b.js": 'import { f } from "./a.js";\n\n' + use}
    folder, run = _move(tmp_path, files, "a.js", "b.js", "f")
    assert run.returncode == 0, run.stderr
    text = (folder / "b.js").read_text()
    assert (text.index(moved) < text.index(use.splitlines()[-1])) is first
    loaded = _run(["node", "-e", 'import("./b.js")'], folder)
    assert loaded.returncode == 0, loaded.stderr


# --- 263: __all__ ------------------------------------------------------------------------------------------

@pytest.mark.parametrize(("before", "after"), [
    ('__all__ = ["f", "keep"]\n', '__all__ = ["keep"]\n'),
    ("__all__ = ['keep', 'f']\n", "__all__ = ['keep']\n"),
    ('__all__ = [\n    "keep",\n    "f",  # moved\n]\n', '__all__ = [\n    "keep",\n]\n'),
    ('__all__ = [\n    # names\n    "f", "keep"\n]\n', '__all__ = [\n    # names\n    "keep"\n]\n'),
    ('__all__ = ("f", "keep")\n', '__all__ = ("keep",)\n'),
    ('__all__ = "keep", "f"\n', '__all__ = "keep",\n'),
    ('__all__: list[str] = ["f"]\n', "__all__: list[str] = []\n"),
    ('__all__ = "f",\n', "__all__ = ()\n"),
    ('__all__ = ("f",)\n', "__all__ = ()\n"),
    ('__all__ = ("f"),\n', "__all__ = ()\n"),
    ('__all__ = (\n    # the names\n    "f",\n)\n', "__all__ = (\n    # the names\n)\n"),
], ids=["first", "last", "own line", "two on a line", "tuple", "no parentheses", "only", "only, no parentheses", "only, tuple",
        "only, a name in brackets", "only, tuple with a comment"])
def test_the_name_leaves_all(tmp_path, before, after):
    folder, run = _move(
        tmp_path, {"pkg/a.py": before + "\n\n" + A, "pkg/b.py": "x = 1\n"}, "pkg/a.py", "pkg/b.py", "f")
    assert run.returncode == 0, run.stderr
    assert (folder / "pkg/a.py").read_text().startswith(after)
    assert "__all__" not in run.stderr
    _loads(folder, "from pkg.a import *")


@pytest.mark.parametrize("statement", [
    '__all__ = ["f"] + ["keep"]\n',
    '__all__ = ["keep"]\n__all__ += ["f"]\n',
    '__all__ = ["keep"]\n__all__.append("f")\n',
], ids=["sum", "added", "appended"])
def test_an_all_that_is_not_one_plain_list_is_named_in_a_warning(tmp_path, statement):
    folder, run = _move(
        tmp_path, {"pkg/a.py": statement + "\n\n" + A, "pkg/b.py": "x = 1\n"}, "pkg/a.py", "pkg/b.py", "f")
    assert run.returncode == 0, run.stderr
    assert (folder / "pkg/a.py").read_text().startswith(statement)
    assert "__all__" in run.stderr and "line 1" in run.stderr


def test_a_name_that_the_all_of_the_target_lacks_is_said(tmp_path):
    files = {"pkg/a.py": A, "pkg/b.py": '__all__ = ["x"]\nx = 1\n'}
    _folder, run = _move(tmp_path, files, "pkg/a.py", "pkg/b.py", "f")
    assert run.returncode == 0, run.stderr
    assert "`f` is not in the __all__" in run.stderr


# --- what a review of the three fixes found ----------------------------------------------------------------

@pytest.mark.parametrize("target", [
    'from .a import f\nHELP = """\n# title"""\ny = f()\n',  # the "#" line is a part of the string, not a comment
    "from .a import f\n\ndata = f()\n",  # ``f`` has a local of that name
    "from .a import f\n\ndef deco(x):\n    return x\n\ng = lambda: f()\nLIMIT = 3\ny = g()\n",
], ids=["hash in a string", "a local of the moved one", "through a lambda"])
def test_the_moved_definition_loads_where_it_is_put(tmp_path, target):
    source = "def f():\n    data = 1\n    return data\n"
    folder, run = _move(tmp_path, {"pkg/a.py": source, "pkg/b.py": target}, "pkg/a.py", "pkg/b.py", "f")
    assert run.returncode == 0, run.stderr
    _loads(folder, "import pkg.b")


def test_a_lambda_that_is_only_named_is_no_use_at_load_time(tmp_path):
    source = "def deco(g):\n    return g\n\n\n@deco\ndef f():\n    return 1\n"
    target = "from .a import f\n\ng = lambda: f()\n\n\ndef deco(x):\n    return x\n"
    folder, run = _move(tmp_path, {"pkg/a.py": source, "pkg/b.py": target}, "pkg/a.py", "pkg/b.py", "f")
    assert run.returncode == 0, run.stderr
    _loads(folder, "import pkg.b; pkg.b.g()")


@pytest.mark.parametrize(("moved", "target", "extra", "line"), [
    ("def f():\n    return LIMIT\n", "from .a import f\n\ny = f()\nLIMIT = 3\n", (), 4),
    ("def f(x=LIMIT):\n    return x\n", "from .a import f\n\ndef g():\n    pass\nLIMIT = 3\ny = f()\n", ("--after", "g"), 5),
], ids=["its body needs a later name", "above what it needs"])
def test_a_definition_is_not_put_where_a_name_it_reads_is_not_set(tmp_path, moved, target, extra, line):
    source = "LIMIT = 1\n\n\n" + moved
    folder, run = _move(tmp_path, {"pkg/a.py": source, "pkg/b.py": target}, "pkg/a.py", "pkg/b.py", "f", *extra)
    assert run.returncode != 0
    assert f"line {line}" in run.stderr
    assert (folder / "pkg/b.py").read_text() == target


def test_a_name_that_the_body_reads_is_only_warned_of_when_the_use_may_not_call_it(tmp_path):
    source = "LIMIT = 1\n\n\ndef f():\n    return LIMIT\n"
    target = "from .a import f\n\nclass H:\n    def h(self):\n        return f()\n\nx = H()\nLIMIT = 3\n"
    folder, run = _move(tmp_path, {"pkg/a.py": source, "pkg/b.py": target}, "pkg/a.py", "pkg/b.py", "f")
    assert run.returncode == 0, run.stderr
    assert "reads 'LIMIT', which is set only in line 8" in run.stderr
    _loads(folder, "import pkg.b; assert pkg.b.x.h() == 3")


@pytest.mark.parametrize("use", ['TABLE = {"x": f}', "TABLE = [f]"])
def test_a_name_in_a_table_is_no_call(tmp_path, use):
    source = "LIMIT = 1\n\n\ndef f():\n    return LIMIT\n"
    target = f"from .a import f\n\n{use}\nLIMIT = 3\n"
    folder, run = _move(tmp_path, {"pkg/a.py": source, "pkg/b.py": target}, "pkg/a.py", "pkg/b.py", "f")
    assert run.returncode == 0, run.stderr
    assert "reads 'LIMIT', which is set only in line 4" in run.stderr
    _loads(folder, "import pkg.b; assert pkg.b.f() == 3")


@pytest.mark.parametrize("use", ["y = f()", "@f\ndef k():\n    pass"])
def test_a_call_or_a_decorator_is_one(tmp_path, use):
    source = "LIMIT = 1\n\n\ndef f(*a):\n    return LIMIT\n"
    target = f"from .a import f\n\n{use}\nLIMIT = 3\n"
    folder, run = _move(tmp_path, {"pkg/a.py": source, "pkg/b.py": target}, "pkg/a.py", "pkg/b.py", "f")
    assert run.returncode != 0 and "LIMIT" in run.stderr
    assert (folder / "pkg/b.py").read_text() == target


@pytest.mark.parametrize(("ending", "use"), [
    (".js", "function g(x = f()) {\n  return x;\n}\nexport const y = g();\n"),
    (".js", "function g({ x = f() } = {}) {\n  return x;\n}\nexport const y = g();\n"),
    (".ts", "function g(x: number = f()): number {\n  return x;\n}\nexport const y = g();\n"),
    (".ts", "function g(a: number, x?: number, z = f()): number {\n  return z;\n}\nexport const y = g(1);\n"),
], ids=["js", "js pattern", "ts typed", "ts optional before"])
def test_a_call_in_the_default_of_a_parameter_is_a_use_at_load_time(tmp_path, ending, use):
    # The name that a default reads is no parameter: counted as one, the moved constant went below the call.
    moved = "export const f = () => 1;\n"
    files = {"package.json": "{}", f"a{ending}": moved + "export const keep = 2;\n", f"b{ending}": 'import { f } from "./a";\n\n' + use}
    folder, run = _move(tmp_path, files, f"a{ending}", f"b{ending}", "f")
    assert run.returncode == 0, run.stderr
    text = (folder / f"b{ending}").read_text()
    assert text.index(moved) < text.index("export const y")


def test_a_typescript_definition_that_needs_a_later_abstract_class_is_refused(tmp_path):
    target = 'import { f } from "./a";\nconst y = new f();\nabstract class Base {}\n'
    files = {"package.json": "{}", "a.ts": "abstract class Base {}\nexport class f extends Base {}\n", "b.ts": target}
    folder, run = _move(tmp_path, files, "a.ts", "b.ts", "f")
    assert run.returncode != 0
    assert "line 3" in run.stderr
    assert (folder / "b.ts").read_text() == target


def test_a_scala_package_object_is_not_the_package_of_the_file(tmp_path):
    head = "package com.y\n\npackage object util {{\n}}\n\n"
    text, before, _out = _move_class(tmp_path, "scala", "package com.x\n\n", head.format(), "import com.x.Helper")
    assert text == before.replace("import com.x.Helper", "import com.y.Helper")
