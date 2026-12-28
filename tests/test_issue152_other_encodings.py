"""Issue 152: delete and move-to-file see the uses of a symbol in files that are not UTF-8."""

from __future__ import annotations

import asyncio
import os
import subprocess
import sys
from collections import defaultdict
from pathlib import Path
from types import SimpleNamespace

import pytest
from time_limit import ENOUGH_TIME

from fastedit import tldr_process
from fastedit.inference import rename
from fastedit.inference.caller_safety import (
    CallerSearchFailed,
    check_cross_file_callers,
    compute_signature_impact_note,
)
from fastedit.inference.move_to_file import move_to_file

SOURCE = "def a():\n    return 1\n\n\ndef b():\n    return 2\n"
USER = "# über a, not a use\nfrom s import a\n\nprint(a(), 'é a')\n"


@pytest.fixture
def project(tmp_path, monkeypatch):
    monkeypatch.setenv("FASTEDIT_BACKUP_DIR", str(tmp_path / "backups"))
    root = tmp_path / "project"
    root.mkdir()
    subprocess.run(["git", "init", "-q", str(root)], check=True, timeout=ENOUGH_TIME)
    (root / "s.py").write_text(SOURCE)
    (root / "t.py").write_text("x = 1\n")
    return root


def _fastedit(*arguments):
    done = subprocess.run([sys.executable, "-m", "fastedit", *map(str, arguments)], capture_output=True, text=True, timeout=ENOUGH_TIME, check=False)
    return done.stdout + done.stderr


def _tool(name):
    tools_ast = pytest.importorskip("fastedit.mcp.tools_ast")
    from fastedit.mcp.backup import BackupStore

    def call(**arguments):
        state = {"file_locks": defaultdict(asyncio.Lock), "backups": BackupStore()}
        context = SimpleNamespace(request_context=SimpleNamespace(lifespan_context=state))
        with pytest.MonkeyPatch.context() as patch:
            patch.setattr(tools_ast, "mcp", SimpleNamespace(get_context=lambda: context))
            return asyncio.run(getattr(tools_ast, name)(**arguments))

    return call


@pytest.mark.parametrize("encoding", ["latin-1", "utf-8"])
@pytest.mark.parametrize("way", ["command line", "MCP tool"])
def test_delete_refuses_with_a_caller_in_any_encoding(project, encoding, way):
    (project / "u.py").write_bytes(USER.encode(encoding))
    if way == "MCP tool":
        answer = _tool("fast_delete")(file_path=str(project / "s.py"), symbol="a")
    else:
        answer = _fastedit("delete", project / "s.py", "a")
    assert "Refused: 'a' has 2 reference(s) in 1 other file(s)" in answer
    assert (project / "s.py").read_text() == SOURCE


@pytest.mark.parametrize("encoding", ["latin-1", "utf-8"])
@pytest.mark.parametrize("way", ["command line", "MCP tool"])
def test_move_to_file_rewrites_an_import_in_any_encoding(project, encoding, way):
    (project / "u.py").write_bytes(USER.encode(encoding))
    if way == "MCP tool":
        answer = _tool("fast_move_to_file")(symbol="a", from_file=str(project / "s.py"), to_file=str(project / "t.py"))
    else:
        answer = _fastedit("move-to-file", "a", project / "s.py", project / "t.py")
    assert "Moved: a" in answer
    assert (project / "u.py").read_bytes() == USER.replace("from s ", "from t ").encode(encoding)


def test_the_note_about_a_changed_signature_counts_the_caller(project):
    (project / "u.py").write_bytes(USER.encode("latin-1"))
    note = compute_signature_impact_note(
        old_code=SOURCE, new_code=SOURCE.replace("a()", "a(x)"), symbol="a", language="python", file_path=project / "s.py", project_root=project,
    )
    assert "a has 2 caller(s) in 1 file(s)" in (note or "")


def test_delete_goes_on_when_the_name_is_only_in_a_comment_or_a_string(project):
    (project / "u.py").write_bytes("# über a\nx = 'é a'\n".encode("latin-1"))
    assert "Deleted function 'a'" in _fastedit("delete", project / "s.py", "a")


def _repository(path):
    path.mkdir(parents=True, exist_ok=True)
    subprocess.run(["git", "init", "-q", str(path)], check=True, timeout=ENOUGH_TIME)


def _folders_with_a_caller(root, encoding, git, main_language):
    """One caller in each of many folders; the folders where the caller check finds one."""
    root.mkdir()
    if git:
        _repository(root)
        (root / ".gitignore").write_text("ignored/\n")
    (root / "s.py").write_text(SOURCE)
    if main_language == "js":
        for number in range(200):
            (root / f"f{number}.js").write_text("export const x = 1;\n")
    folders = rename.DEFAULT_IGNORE_DIRS | rename._NEVER_SEARCHED_DIRS | {
        "sub", "site-packages", "third_party", ".hidden", "ignored", "bin", "obj", "pyvenv", "doxygen", "nested", "three.js",
    }
    for folder in folders:
        if folder in ("nested", "three.js"):
            _repository(root / folder)
        (root / folder / "deep").mkdir(parents=True, exist_ok=True)
        (root / folder / "deep" / "u.py").write_bytes(USER.encode(encoding))
    (root / "pyvenv" / "pyvenv.cfg").write_text("home = x\n")
    (root / "doxygen" / "doxygen.css").write_text("")
    refs = check_cross_file_callers(file_path=root / "s.py", symbol="a", project_root=root)
    return {Path(ref["file"]).resolve().relative_to(root.resolve()).parts[0] for ref in refs}


@pytest.mark.parametrize("main_language", ["python", "js"])
@pytest.mark.parametrize("git", [True, False])
def test_no_folder_that_tldr_searches_is_left_out(tmp_path, git, main_language):
    """`tldr` answers for the callers in UTF-8, the search beside it for those in Latin-1."""
    by_tldr = _folders_with_a_caller(tmp_path / "utf8", "utf-8", git, main_language)
    beside = _folders_with_a_caller(tmp_path / "latin1", "latin-1", git, main_language)
    assert {"sub", "nested", "three.js", "pyvenv"} <= by_tldr
    assert ("build" in by_tldr) is (main_language == "js")  # so both rules of tldr are really compared
    assert by_tldr <= beside
    assert beside - by_tldr <= {"bin", "build", "dist", "obj", "out", "doxygen"}
    assert ("ignored" in beside) is not git


@pytest.mark.parametrize("git", [True, False])
def test_a_link_back_to_the_root_is_not_followed(tmp_path, git):
    if git:
        _repository(tmp_path)
    (tmp_path / "u.py").write_bytes(USER.encode("latin-1"))
    (tmp_path / "loop").symlink_to(".")
    (tmp_path / "linked.py").symlink_to("u.py")
    assert [(Path(ref["file"]).name, ref["line"]) for ref in rename.with_files_tldr_misreads({"references": []}, "a", tmp_path)["references"]] == [("u.py", 2), ("u.py", 4)]


def test_uses_in_several_files_and_languages_keep_their_file(tmp_path):
    (tmp_path / "sub").mkdir()
    for path in (tmp_path / "u.py", tmp_path / "sub" / "u.py"):
        path.write_bytes(USER.encode("latin-1"))
    (tmp_path / "u.js").write_bytes("// über\nimport { a } from './s';\r\na();\n".encode("latin-1"))
    (tmp_path / "old.py").write_bytes("# über\rfrom s import a\ra()\r".encode("latin-1"))
    refs = rename.with_files_tldr_misreads({"references": []}, "a", tmp_path)["references"]
    assert sorted((str(Path(ref["file"]).relative_to(tmp_path)), ref["line"]) for ref in refs) == [
        ("old.py", 2), ("old.py", 3), ("sub/u.py", 2), ("sub/u.py", 4), ("u.js", 2), ("u.js", 3), ("u.py", 2), ("u.py", 4),
    ]


def test_more_uses_than_one_search_of_tldr_returns(tmp_path):
    """One search ends at 10,000 hits: the rest of the files would be missing without a word."""
    for number in range(3):
        (tmp_path / f"u{number}.py").write_bytes(("# über\nfrom s import a\n" + "a()\n" * 6000).encode("latin-1"))
    refs = rename.with_files_tldr_misreads({"references": []}, "a", tmp_path)["references"]
    assert len(refs) == 3 * 6001
    assert len({ref["file"] for ref in refs}) == 3


@pytest.mark.skipif(sys.platform == "win32" or not hasattr(os, "geteuid") or os.geteuid() == 0, reason="needs a folder that is really locked")
@pytest.mark.parametrize("git", [True, False, "submodule"])
def test_a_locked_folder_is_not_taken_for_no_callers(tmp_path, git):
    locked = tmp_path / "locked"
    locked.mkdir()
    (tmp_path / "s.py").write_text(SOURCE)
    (locked / "u.py").write_bytes(USER.encode("latin-1"))
    if git:
        _repository(tmp_path)
        entry = ["add", "locked/u.py"] if git is True else ["update-index", "--add", "--cacheinfo", f"160000,{'1' * 40},locked"]
        subprocess.run(["git", "-C", str(tmp_path), *entry], check=True, timeout=ENOUGH_TIME)
    locked.chmod(0)
    try:
        with pytest.raises(CallerSearchFailed, match="locked"):
            check_cross_file_callers(file_path=tmp_path / "s.py", symbol="a", project_root=tmp_path)
    finally:
        locked.chmod(0o755)


def test_a_project_that_a_repository_around_it_ignores_is_searched(tmp_path):
    _repository(tmp_path)
    (tmp_path / ".gitignore").write_text("scratch/\n")
    root = tmp_path / "scratch" / "app"
    root.mkdir(parents=True)
    (root / "s.py").write_text(SOURCE)
    (root / "u.py").write_bytes(USER.encode("latin-1"))
    assert len(check_cross_file_callers(file_path=root / "s.py", symbol="a", project_root=root)) == 2


def test_a_submodule_that_is_not_checked_out_does_not_stop_a_deletion(project):
    (project / "three.js").mkdir()
    subprocess.run(
        ["git", "-C", str(project), "update-index", "--add", "--cacheinfo", f"160000,{'1' * 40},three.js"], check=True, timeout=ENOUGH_TIME,
    )
    assert "Deleted function 'a'" in _fastedit("delete", project / "s.py", "a")


@pytest.mark.parametrize(("ext", "name", "text", "lines"), [
    ("js", "a", "// über a\nimport { a } from './s';\nconsole.log('é a', a());\n", [2, 3]),
    ("rb", "a", "# über a\nputs 'é', a\n", [2]),
    ("java", "Helper", "// über\nclass U { Helper h; }\n", [2]),
    ("c", "helper", "/* über */\r\nint u(void) { return helper(); }\r\n", [2]),
])
def test_the_uses_are_found_in_other_languages(tmp_path, ext, name, text, lines):
    path = tmp_path / f"u.{ext}"
    path.write_bytes(text.encode("latin-1"))
    refs = rename.with_files_tldr_misreads({"references": []}, name, tmp_path)["references"]
    assert [ref["line"] for ref in refs] == lines
    assert {ref["file"] for ref in refs} == {str(path)}


# Every type in Language::from_extension of tldr 0.4.1.
TLDR_EXTENSIONS = """
    py pyi pyw ts tsx js jsx mjs cjs go rs java c h cpp cc cxx c++ hpp hh hxx h++ rb rake kt kts json jsonl ndjson jsonc json5 yaml yml toml
    xml svg xsd xsl html htm xhtml css sh bash zsh ksh tex sty cls ltx dtx log md markdown mdx txt text csv tsv swift cs scala php lua luau
    ex exs ml mli
"""


def test_no_file_type_that_tldr_searches_is_left_out(tmp_path):
    """The review of pull request 160: `.scala` and 18 other types were missing.

    Every file has the same line. For some types, such as `.csv`, tldr reports no use in it, so they are not compared.
    """
    seen = {}
    for encoding in ("utf-8", "latin-1"):
        root = tmp_path / encoding
        root.mkdir()
        (root / "s.py").write_text("def alpha():\n    return 1\n")
        for extension in TLDR_EXTENSIONS.split():
            (root / f"u.{extension}").write_bytes("alpha(1)\n\n\u00fc\n".encode(encoding))
        refs = check_cross_file_callers(file_path=root / "s.py", symbol="alpha", project_root=root)
        seen[encoding] = {Path(ref["file"]).name for ref in refs}
    assert {"u.py", "u.scala", "u.pyi", "u.lua"} <= seen["utf-8"]
    assert seen["utf-8"] <= seen["latin-1"]


def test_rename_all_changes_every_file_type_that_tldr_searches(tmp_path):
    """Type stubs such as `.pyi` kept the old name, with exit code 0."""
    (tmp_path / "s.py").write_text("def alpha():\n    return 1\n")
    for extension in TLDR_EXTENSIONS.split():
        (tmp_path / f"u.{extension}").write_text("alpha(1)\n")
    found = {Path(ref["file"]).name for ref in check_cross_file_callers(file_path=tmp_path / "s.py", symbol="alpha", project_root=tmp_path)}
    answer = _fastedit("rename-all", tmp_path, "alpha", "beta")
    assert {"u.pyi", "u.scala", "u.lua", "u.rake"} <= found
    assert {name for name in found if (tmp_path / name).read_text() != "beta(1)\n"} == set(), answer


def test_move_to_file_rewrites_a_scala_import_in_latin_1(tmp_path, monkeypatch):
    monkeypatch.setenv("FASTEDIT_BACKUP_DIR", str(tmp_path / "backups"))
    root = tmp_path / "project"
    (root / "p").mkdir(parents=True)
    (root / "q").mkdir()
    (root / "p" / "A.scala").write_text("package p\n\nclass Alpha {\n}\n\nclass Beta {\n}\n")
    (root / "q" / "T.scala").write_text("package q\n\nclass X {\n}\n")
    user = "// \u00fcber\nimport p.Alpha\n\nclass U {\n  val a = new Alpha\n}\n"
    (root / "U.scala").write_bytes(user.encode("latin-1"))
    move_to_file("Alpha", str(root / "p" / "A.scala"), str(root / "q" / "T.scala"), None, root)
    text = (root / "U.scala").read_bytes().decode("latin-1")
    assert "import p.Alpha" not in text
    assert text.startswith("// \u00fcber\nimport q.")


def test_a_file_in_utf_16_or_binary_is_left_alone(tmp_path):
    (tmp_path / "w.py").write_bytes(USER.encode("utf-16"))
    (tmp_path / "x.py").write_bytes(b"\xff\x00\x01 a \x00\xfe")
    assert rename.with_files_tldr_misreads({"references": []}, "a", tmp_path)["references"] == []


@pytest.mark.parametrize("fault", ["file cannot be read", "tldr fails"])
def test_a_failed_search_is_not_taken_for_no_callers(project, monkeypatch, fault):
    (project / "u.py").write_bytes(USER.encode("latin-1"))
    if fault == "tldr fails":
        real = tldr_process._finish
        monkeypatch.setattr(tldr_process, "_finish", lambda command: (
            subprocess.CompletedProcess(command, 3, "", "broken") if "fastedit-references-" in str(command) else real(command)
        ))
    else:
        real = Path.read_bytes

        def read(path):
            if path.name == "u.py":
                raise PermissionError(13, "Permission denied")
            return real(path)

        monkeypatch.setattr(Path, "read_bytes", read)
    with pytest.raises(CallerSearchFailed, match="cannot be read" if fault == "file cannot be read" else "broken"):
        check_cross_file_callers(file_path=project / "s.py", symbol="a", project_root=project)
