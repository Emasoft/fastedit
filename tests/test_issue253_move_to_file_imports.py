"""Issues 253 and 254: the imports that move-to-file rewrites can be loaded, and re-exports are not left silently.

The real CLI is run, because it is the part that chooses the folder that is searched. Python results are imported.
"""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

import pytest
from time_limit import ENOUGH_TIME

pytestmark = pytest.mark.skipif(shutil.which("tldr") is None, reason="needs tldr")
SRC = str(Path(__file__).resolve().parent.parent / "src")
PY = "def f():\n    return 1\n\n\ndef keep():\n    return 2\n"
TS = "export function f(): number {\n  return 1;\n}\n\nexport function keep(): number {\n  return 2;\n}\n"


@pytest.fixture
def tmp_path():
    """The shared one stands below a pyproject.toml, and a folder without a marker is what is tested here."""
    with tempfile.TemporaryDirectory() as folder:
        yield Path(folder).resolve()


def _write(folder: Path, files: dict[str, str]) -> None:
    for name, text in files.items():
        (folder / name).parent.mkdir(parents=True, exist_ok=True)
        (folder / name).write_text(text)


def _move(tmp_path: Path, files: dict[str, str], source: str, target: str, *, marker: bool, symbol: str = "f",
          cwd: Path | None = None) -> tuple[Path, str]:
    folder = tmp_path / "project"
    _write(folder, files)
    if marker:
        (folder / "pyproject.toml").write_text("")
    run = subprocess.run(
        [sys.executable, "-m", "fastedit", "move-to-file", symbol, str(folder / source) if cwd else source,
         str(folder / target) if cwd else target],
        capture_output=True, text=True, timeout=ENOUGH_TIME, cwd=str(cwd or folder), check=False,
        env={**os.environ, "PYTHONPATH": SRC, "FASTEDIT_BACKUP_DIR": str(tmp_path / "backups")},
    )
    assert run.returncode == 0, run.stderr
    return folder, run.stdout + run.stderr


def _imports(folder: Path, module: str) -> None:
    run = subprocess.run(
        [sys.executable, "-B", "-c", f"import {module}"], capture_output=True, text=True,
        timeout=ENOUGH_TIME, cwd=str(folder), check=False,
    )
    assert run.returncode == 0, run.stderr


def _package(*folders: str) -> dict[str, str]:
    return {f"{folder}/__init__.py": "" for folder in folders}


@pytest.mark.parametrize("marker", [False, True], ids=["no marker", "marker"])
@pytest.mark.parametrize(("files", "target", "user", "text", "expected"), [
    (_package("pkg"), "pkg/b.py", "pkg/c.py", "from .a import f\n", "from .b import f\n"),
    ({}, "pkg/b.py", "pkg/c.py", "from .a import f\n", "from .b import f\n"),
    (_package("pkg", "pkg/x", "pkg/y"), "pkg/x/b.py", "pkg/y/c.py", "from ..a import f\n", "from ..x.b import f\n"),
    (_package("pkg", "pkg/x"), "pkg/x/b.py", "pkg/c.py", "from .a import f, keep\n",
     "from .a import keep\nfrom .x.b import f\n"),
], ids=["same package", "without __init__", "two dots", "split"])
def test_a_relative_import_stays_relative(tmp_path, marker, files, target, user, text, expected):
    folder, _out = _move(tmp_path, {**files, "pkg/a.py": PY, target: "x = 1\n", user: text}, "pkg/a.py", target, marker=marker)
    assert (folder / user).read_text() == expected
    _imports(folder, user.removesuffix(".py").replace("/", "."))


def test_a_root_level_import_is_found_without_a_marker(tmp_path):
    folder, _out = _move(
        tmp_path, {**_package("pkg"), "pkg/a.py": PY, "pkg/b.py": "x = 1\n", "main.py": "from pkg.a import f, keep\n"},
        "pkg/a.py", "pkg/b.py", marker=False,
    )
    assert (folder / "main.py").read_text() == "from pkg.a import keep\nfrom pkg.b import f\n"
    _imports(folder, "main")


def test_the_current_folder_is_not_searched(tmp_path):
    """It can hold other projects. Nothing but a marker or ``__init__.py`` says what belongs together."""
    files = {"one/a.py": PY, "one/b.py": "x = 1\n", "two/main.py": "from one.a import f\n", "main.py": "from one.a import f\n"}
    folder, out = _move(tmp_path, files, "one/a.py", "one/b.py", marker=False)
    assert (folder / "two/main.py").read_text() == (folder / "main.py").read_text() == "from one.a import f\n"
    assert f"looked for under {(folder / 'one').resolve()} only" in out


def test_the_folder_of_the_outermost_package_is_searched_from_anywhere(tmp_path):
    elsewhere = tmp_path / "elsewhere"
    elsewhere.mkdir()
    folder, _out = _move(
        tmp_path, {**_package("pkg"), "pkg/a.py": PY, "pkg/b.py": "x = 1\n", "main.py": "from pkg.a import f\n"},
        "pkg/a.py", "pkg/b.py", marker=False, cwd=elsewhere,
    )
    assert (folder / "main.py").read_text() == "from pkg.b import f\n"


def test_without_a_marker_the_answer_names_the_folder_that_was_searched(tmp_path):
    folder, out = _move(tmp_path, {"a.py": PY, "b.py": "x = 1\n"}, "a.py", "b.py", marker=False)
    assert f"looked for under {folder.resolve()} only" in out


@pytest.mark.parametrize("marker", [False, True], ids=["no marker", "marker"])
@pytest.mark.parametrize("folders", [("p", "q"), ("src/p", "src/q")], ids=["flat", "src layout"])
def test_a_relative_import_that_cannot_reach_the_target(tmp_path, marker, folders):
    """``..q.b`` would leave the top package, so the module is named from the folder above the packages."""
    p, q = folders
    files = {**_package(p, q), f"{p}/a.py": PY, f"{p}/c.py": "from .a import f\n", f"{q}/b.py": "x = 1\n"}
    folder, _out = _move(tmp_path, files, f"{p}/a.py", f"{q}/b.py", marker=marker)
    assert (folder / p / "c.py").read_text() == "from q.b import f\n"
    _imports((folder / p).parent, "p.c")


@pytest.mark.parametrize("marker", [False, True], ids=["no marker", "marker"])
def test_a_relative_import_with_no_package_to_start_from(tmp_path, marker):
    """Without ``__init__.py`` only a marked folder says which folder ``q.b`` starts from; else it is listed."""
    files = {"p/a.py": PY, "p/c.py": "from .a import f\n", "q/b.py": "x = 1\n"}
    folder, out = _move(tmp_path, files, "p/a.py", "q/b.py", marker=marker)
    if marker:
        assert (folder / "p/c.py").read_text() == "from q.b import f\n"
        _imports(folder, "p.c")
    else:
        assert (folder / "p/c.py").read_text() == "from .a import f\n"
        assert "c.py:1 [manual review]" in out


def test_an_absolute_import_keeps_the_folder_that_it_starts_from(tmp_path):
    """``proj.pkg.b`` was written when the searched folder is above the one that imports start from."""
    folder, _out = _move(
        tmp_path, {"proj/pkg/a.py": PY, "proj/pkg/b.py": "x = 1\n", "proj/main.py": "from pkg.a import f\n"},
        "proj/pkg/a.py", "proj/pkg/b.py", marker=True,
    )
    assert (folder / "proj/main.py").read_text() == "from pkg.b import f\n"
    _imports(folder / "proj", "main")


@pytest.mark.parametrize(("suffix", "text", "expected"), [
    (".ts", 'export { f } from "./a";\n', 'export { f } from "./b";\n'),
    (".js", "export {f} from './a.js'\n", "export {f} from './b.js'\n"),
    (".ts", 'export type { f } from "./a";\n', 'export type { f } from "./b";\n'),
    (".ts", 'export { f as g } from "./a";\n', 'export { f as g } from "./b";\n'),
    (".ts", 'export { f, keep } from "./a";\n', 'export { keep } from "./a";\nexport { f } from "./b";\n'),
    (".js", "export { keep, f as g } from './a'\n", "export { keep } from './a'\nexport { f as g } from './b'\n"),
], ids=["only the name", "js extension", "type", "alias", "split", "split alias"])
def test_a_named_reexport_follows_the_symbol(tmp_path, suffix, text, expected):
    files = {f"a{suffix}": TS.replace("(): number", "()"), f"b{suffix}": "export const x = 1;\n", f"i{suffix}": text}
    folder, _out = _move(tmp_path, files, f"a{suffix}", f"b{suffix}", marker=True)
    assert (folder / f"i{suffix}").read_text() == expected


def test_a_reexport_in_the_destination_is_dropped(tmp_path):
    folder, _out = _move(
        tmp_path, {"a.ts": TS, "b.ts": 'export { f } from "./a";\nexport const x = 1;\n'}, "a.ts", "b.ts", marker=True,
    )
    assert "from" not in (folder / "b.ts").read_text()


@pytest.mark.parametrize(("source", "target", "source_text", "text", "line"), [
    ("a.ts", "b.ts", TS, 'export const y = 2;\nexport * from "./a";\n', 2),
    ("a.js", "b.js", TS.replace("(): number", "()"), "export * as ns from './a'\n", 1),
    ("a.ts", "b.ts", TS, 'export {\n  keep,\n  f,\n} from "./a";\n', 1),
    ("a.ts", "b.ts", TS.replace("export function f", "function f") + "\nexport { f };\n", 'export * from "./a";\n', 1),
    ("p/a.py", "p/b.py", PY, "from .a import *\n", 1),
    ("p/a.py", "p/b.py", PY, "x = 1\nfrom p.a import *\n", 2),
], ids=["ts star", "js star as", "ts several lines", "ts exported below", "python relative star", "python star"])
def test_a_reexport_that_is_not_changed_is_listed(tmp_path, source, target, source_text, text, line):
    user = f"{Path(source).parent}/i{Path(source).suffix}".removeprefix("./")
    folder, out = _move(
        tmp_path, {source: source_text, target: "x = 1\n" if target.endswith(".py") else "export const x = 1;\n", user: text},
        source, target, marker=True,
    )
    assert (folder / user).read_text() == text
    assert f"{Path(user).name}:{line} [manual review]" in out
    assert "no import to change was found" not in out


@pytest.mark.parametrize(("source", "target", "symbol", "source_text", "text"), [
    ("a.ts", "b.ts", "f", TS, 'export * from "./other";\n'),
    ("a.ts", "b.ts", "f", TS.replace("export function f", "function f"), 'export * from "./a";\n'),
    ("a.py", "b.py", "f", PY, "from other import *\n"),
    ("a.py", "b.py", "_f", PY.replace("def f", "def _f"), "from a import *\n"),
], ids=["another ts file", "not exported", "another python module", "private in python"])
def test_a_star_that_did_not_bring_the_name_is_not_listed(tmp_path, source, target, symbol, source_text, text):
    suffix = Path(source).suffix
    other = PY if suffix == ".py" else TS
    files = {source: source_text, target: "x = 1\n" if suffix == ".py" else "export const x = 1;\n",
             f"other{suffix}": other.replace("f()", "z()"), f"i{suffix}": text}
    _folder, out = _move(tmp_path, files, source, target, marker=True, symbol=symbol)
    assert f"i{suffix}" not in out


@pytest.mark.parametrize(("target", "text", "expected"), [
    ("b.ts", "export{ f } from './a';\n", "export{ f } from './b';\n"),
    ("b.tsx", 'export { f } from "./a.ts";\n', 'export { f } from "./b.tsx";\n'),
    ("b.tsx", 'export { f } from "./a.js";\n', 'export { f } from "./b.js";\n'),
    ("b.ts", "import { f } from './a.js';\n", "import { f } from \"./b.js\";\n"),
    ("b.ts", "export { f } from \"./a.jsx\";\n", "export { f } from \"./b.js\";\n"),
], ids=["no space", "ending of the file", "ending that stands for it", "on an import line", "jsx for a ts file"])
def test_a_reexport_keeps_a_path_that_resolves(tmp_path, target, text, expected):
    folder, _out = _move(tmp_path, {"a.ts": TS, target: "export const x = 1;\n", "i.ts": text}, "a.ts", target, marker=True)
    assert (folder / "i.ts").read_text() == expected


@pytest.mark.parametrize(("source", "target", "symbol", "source_text", "text"), [
    ("p/a.py", "p/b.py", "m", "class K:\n    def m(self):\n        return 1\n\n    def n(self):\n        return 2\n",
     "from p.a import *\n"),
    ("p/a.py", "p/b.py", "f", PY, '"""Use:\nfrom p.a import *\n"""\n'),
    ("a.ts", "b.ts", "f", TS, '/*\nexport * from "./a";\n*/\n'),
], ids=["a method", "in a docstring", "in a comment"])
def test_a_star_that_hands_nothing_on_is_not_listed(tmp_path, source, target, symbol, source_text, text):
    python = source.endswith(".py")
    user = "i.py" if python else "i.ts"
    dest = "class J:\n    def z(self):\n        return 0\n" if python else "export const x = 1;\n"
    _folder, out = _move(tmp_path, {source: source_text, target: dest, user: text}, source, target, marker=True, symbol=symbol)
    assert f"{user}:" not in out


def test_without_a_marker_a_module_is_not_named_from_the_searched_folder(tmp_path):
    """``src.main.java.com.y.Helper`` is no package, so the wider folder is not searched for Java."""
    main = "package com.z;\n\nimport com.x.Helper;\n\nclass M {}\n"
    files = {
        "src/com/x/A.java": "package com.x;\n\nclass A {}\n\nclass Helper {}\n",
        "src/com/y/B.java": "package com.y;\n\nclass B {}\n", "src/com/z/M.java": main,
    }
    folder, _out = _move(tmp_path, files, "src/com/x/A.java", "src/com/y/B.java", marker=False, symbol="Helper")
    assert (folder / "src/com/z/M.java").read_text() == main


def test_a_private_name_can_move_to_a_file_that_reexports_the_same_name(tmp_path):
    """A re-export binds no name in its file, so a function that is not exported does not conflict with it."""
    files = {
        "a.ts": "function f() {\n  return 1;\n}\n\nexport const k = f();\n",
        "b.ts": 'export { f } from "./o";\n', "o.ts": TS,
    }
    folder, _out = _move(tmp_path, files, "a.ts", "b.ts", marker=True)
    assert "function f()" in (folder / "b.ts").read_text()


def test_a_marked_folder_that_is_a_package_does_not_make_the_import_climb_out_of_it(tmp_path):
    """``..q.b`` would leave the top package when the imports start from the project folder."""
    files = {**_package("p", "q"), "__init__.py": "", "p/a.py": PY, "p/c.py": "from .a import f\n", "q/b.py": "x = 1\n"}
    folder, _out = _move(tmp_path, files, "p/a.py", "q/b.py", marker=True)
    assert (folder / "p/c.py").read_text() == "from q.b import f\n"
    _imports(folder, "p.c")


def test_the_home_folder_is_not_searched_when_it_holds_the_packages(tmp_path, monkeypatch):
    monkeypatch.setenv("HOME", str(tmp_path / "project"))
    other = "from scripts.a import f\n"
    files = {**_package("scripts"), "scripts/a.py": PY, "scripts/b.py": "x = 1\n", "other/m.py": other}
    folder, _out = _move(tmp_path, files, "scripts/a.py", "scripts/b.py", marker=False, cwd=tmp_path / "project" / "scripts")
    assert (folder / "other/m.py").read_text() == other
