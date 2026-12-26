"""Issue 143: `name@top` names the definition that is no member, and the refusal offers it."""

from __future__ import annotations

import asyncio
import json
import subprocess
import sys
from collections import defaultdict
from types import SimpleNamespace

import pytest

from fastedit.batch_refactor import BatchRenameError, plan_symbol_rename
from fastedit.inference import caller_safety
from fastedit.inference.ast_utils import _resolve_symbol, get_ast_map_from_source
from fastedit.inference.chunked_merge import chunked_merge, delete_symbol

METHOD = "class K:\n    def last(self):\n        return 1\n"
FUNCTION = "def last():\n    return 3\n"
SOURCE = f"{METHOD}\n\n{FUNCTION}"
NEW = "def last():\n    return 4\n"
ADDED = "def added():\n    return 5\n"


def _fastedit(folder, *arguments):
    return subprocess.run(
        [sys.executable, "-m", "fastedit", *arguments], cwd=folder, capture_output=True, text=True, check=False,
    )


@pytest.fixture
def project(tmp_path, monkeypatch):
    monkeypatch.setenv("FASTEDIT_BACKUP_DIR", str(tmp_path / "backups"))
    folder = tmp_path / "project"
    (folder / ".git").mkdir(parents=True)
    (folder / "a.py").write_text(SOURCE)
    return folder


def test_the_refusal_names_a_form_that_works(project):
    refused = _fastedit(project, "delete", "a.py", "last", "--force")
    assert refused.returncode == 1
    assert "Qualify it as one of: K.last, last@top" in refused.stderr
    assert (project / "a.py").read_text() == SOURCE
    assert _fastedit(project, "delete", "a.py", "last@top", "--force").returncode == 0
    assert (project / "a.py").read_text() == METHOD


@pytest.mark.parametrize(("arguments", "expected"), [
    (("edit", "a.py", "--replace", "last@top", "--snippet", NEW), f"{METHOD}\n\n{NEW}"),
    (("edit", "a.py", "--after", "last@top", "--snippet", ADDED), f"{SOURCE}\n\n{ADDED}"),
    (("batch-edit", "a.py", "--edits", json.dumps([{"replace": "last@top", "snippet": NEW}])), f"{METHOD}\n\n{NEW}"),
    (("multi-edit", "--file-edits", json.dumps([{"file_path": "a.py", "edits": [{"after": "last@top", "snippet": ADDED}]}])),
     f"{SOURCE}\n\n{ADDED}"),
    (("move", "a.py", "last@top", "--after", "K"), SOURCE),
], ids=["replace", "after", "batch-edit", "multi-edit", "move"])
def test_every_command_takes_the_form(project, arguments, expected):
    done = _fastedit(project, *arguments)
    assert done.returncode == 0, done.stderr
    assert (project / "a.py").read_text() == expected


def test_move_takes_the_form_as_target(project):
    (project / "a.py").write_text(f"def one():\n    return 1\n\n\n{SOURCE}")
    done = _fastedit(project, "move", "a.py", "one", "--after", "last@top")
    assert done.returncode == 0, done.stderr
    assert (project / "a.py").read_text() == f"{SOURCE}\n\ndef one():\n    return 1\n"


def test_delete_still_looks_for_callers(project):
    (project / "b.py").write_text("from a import last\n\nlast()\n")
    refused = _fastedit(project, "delete", "a.py", "last@top")
    assert refused.returncode == 2, refused.stdout + refused.stderr
    assert (project / "a.py").read_text() == SOURCE


def test_the_caller_search_gets_the_name_without_the_form(project, monkeypatch):
    asked = []
    monkeypatch.setattr(caller_safety, "_run_tldr_references_workspace", lambda symbol, root: asked.append(symbol) or {})
    caller_safety.check_cross_file_callers(file_path=project / "a.py", symbol="last@top", project_root=project)
    assert asked == ["last"]


def test_move_to_file_writes_the_name_without_the_form(project):
    (project / "b.py").write_text("")
    (project / "c.py").write_text("from a import last\n\nlast()\n")
    done = _fastedit(project, "move-to-file", "last@top", "a.py", "b.py")
    assert done.returncode == 0, done.stderr
    assert (project / "a.py").read_text().rstrip() == METHOD.rstrip()
    assert (project / "b.py").read_text().strip() == FUNCTION.strip()
    assert (project / "c.py").read_text() == "from b import last\n\nlast()\n"


def test_move_to_file_names_the_form_and_takes_it_as_anchor(project):
    (project / "b.py").write_text("")
    refused = _fastedit(project, "move-to-file", "last", "a.py", "b.py")
    assert "a.py: Symbol 'last' is ambiguous: 2 definitions match. Qualify it as one of: K.last, last@top" in refused.stderr
    (project / "b.py").write_text(f"{SOURCE}\n\ndef end():\n    return 9\n")
    (project / "c.py").write_text("def moved():\n    return 0\n")
    done = _fastedit(project, "move-to-file", "moved", "c.py", "b.py", "--after", "last@top")
    assert done.returncode == 0, done.stderr
    text = (project / "b.py").read_text()
    assert text.startswith(f"{SOURCE}\ndef moved():\n    return 0\n")
    assert text.endswith("def end():\n    return 9\n")


def test_a_name_that_only_a_member_has_is_not_found_at_top(project):
    (project / "a.py").write_text(METHOD)
    refused = _fastedit(project, "delete", "a.py", "last@top", "--force")
    assert refused.returncode == 1
    assert "not found" in refused.stderr
    assert (project / "a.py").read_text() == METHOD


@pytest.mark.parametrize(("name", "source"), [
    ("a.py", SOURCE),
    ("a.js", "class K {\n  last() { return 1 }\n}\nfunction last() { return 3 }\n"),
    ("a.rb", "class K\n  def last\n    1\n  end\nend\n\ndef last\n  3\nend\n"),
    ("a.json", '{\n  "last": 1,\n  "a": {\n    "last": 2\n  }\n}\n'),
    ("a.ts", "namespace N {\n  export function last() {}\n}\nexport function last() {}\nclass K { last() {} }\n"),
    ("a.go", "package p\ntype K struct{}\nfunc (k K) last() int { return 1 }\nfunc last() int { return 3 }\n"),
    ("a.rs", "struct K;\nimpl K {\n    fn last(&self) {}\n}\nfn last() {}\n"),
])
def test_every_offered_form_stands_for_one_definition(name, source):
    nodes = get_ast_map_from_source(source, name)
    with pytest.raises(ValueError, match="ambiguous") as refused:
        _resolve_symbol("last", nodes)
    _, _, offered = str(refused.value).partition("one of: ")
    forms = offered.split(". ")[0].split(", ") if offered else []
    found = [_resolve_symbol(form, nodes) for form in forms]
    assert None not in found
    assert len({id(node) for node in found}) == len(forms)
    # What no name tells apart is said with its lines.
    assert (len(forms) < sum(node.name == "last" for node in nodes)) == ("--lines FROM:TO" in str(refused.value))


@pytest.mark.parametrize("name", ["last", "last@top"])
def test_move_to_file_takes_the_comment_above_along(project, name):
    (project / "a.py").write_text(f"def one():\n    pass\n\n\n# about last\n{FUNCTION}")
    (project / "b.py").write_text("")
    done = _fastedit(project, "move-to-file", name, "a.py", "b.py")
    assert done.returncode == 0, done.stderr
    assert (project / "b.py").read_text() == f"# about last\n{FUNCTION}"


def test_a_literal_name_comes_first_and_a_leading_dot_is_not_the_form():
    nodes = get_ast_map_from_source(".last {\n  x: 1;\n}\nheader {\n  x: 2;\n}\n", "a.css")
    assert _resolve_symbol(".last", nodes).name == ".last"
    assert _resolve_symbol(".header", nodes) is None
    assert _resolve_symbol("header@top", nodes).name == "header"


def test_a_key_that_ends_in_the_form_comes_first():
    """`config.key@top` changed `config.key` (review of pull request 195)."""
    nodes = get_ast_map_from_source('{\n  "config": {\n    "key@top": 1,\n    "key": 2\n  }\n}\n', "a.json")
    assert [_resolve_symbol(name, nodes).line_start for name in ("config.key@top", "key@top", "config.key")] == [3, 3, 4]
    source = '{\n  "config": {\n    "key@top": 1,\n    "key": 2\n  }\n}\n'
    merged = chunked_merge(source, "9", "a.json", None, language="json", replace="config.key@top").merged_code
    assert merged == source.replace(": 1", ": 9")


@pytest.mark.parametrize(("name", "source", "symbol", "snippet"), [
    ("a.yaml", "c:\n  k@top: 1\n  k: 2\n", "c.k@top", "  k@top: 9\n"), ("a.toml", '["t@top"]\nx = 1\n\n[t]\nx = 2\n', "t@top", '["t@top"]\nx = 9\n'),
])
def test_such_a_key_in_other_formats(tmp_path, name, source, symbol, snippet):
    language = "yaml" if name.endswith("yaml") else "toml"
    merged = chunked_merge(source, snippet, name, None, language=language, replace=symbol).merged_code
    assert merged == source.replace("1", "9")
    path = tmp_path / name
    path.write_text(source)
    left = delete_symbol(str(path), symbol, language).merged_code
    assert "@top" not in left
    assert "2" in left


def test_batch_symbol_rename_refuses_a_name_that_a_method_has_too(tmp_path):
    """The engine renames by name, so it would rename the method and its calls as well."""
    (tmp_path / "a.py").write_text(SOURCE)
    with pytest.raises(BatchRenameError, match="ambiguous bare name"):
        plan_symbol_rename(tmp_path, "a.py", "last@top", "final")


@pytest.mark.parametrize(("module", "tool", "arguments", "expected"), [
    ("tools_edit", "fast_edit", {"replace": "last@top", "edit_snippet": NEW}, f"{METHOD}\n\n{NEW}"),
    ("tools_edit", "fast_edit", {"after": "last@top", "edit_snippet": ADDED}, f"{SOURCE}\n\n{ADDED}"),
    ("tools_edit", "fast_batch_edit", {"edits": json.dumps([{"replace": "last@top", "snippet": NEW}])}, f"{METHOD}\n\n{NEW}"),
    ("tools_edit", "fast_multi_edit", {"replace": "last@top", "snippet": NEW}, f"{METHOD}\n\n{NEW}"),
    ("tools_ast", "fast_delete", {"symbol": "last@top", "force": True}, METHOD),
    ("tools_ast", "fast_move", {"symbol": "last@top", "after": "K"}, SOURCE),
])
def test_the_mcp_tools_take_the_form(project, monkeypatch, module, tool, arguments, expected):
    pytest.importorskip("mcp")
    from fastedit.mcp import tools_ast, tools_edit
    from fastedit.mcp.backup import BackupStore

    tools = {"tools_ast": tools_ast, "tools_edit": tools_edit}[module]
    state = {
        "file_locks": defaultdict(asyncio.Lock), "backups": BackupStore(), "snapshots": {},
        "backend_kind": "vllm", "backend": SimpleNamespace(merge_auto=None),
    }
    context = SimpleNamespace(request_context=SimpleNamespace(lifespan_context=state))
    monkeypatch.setattr(tools, "mcp", SimpleNamespace(get_context=lambda: context))
    path = project / "a.py"
    if tool == "fast_multi_edit":
        arguments = {"file_edits": json.dumps([{"file_path": str(path), "edits": [arguments]}])}
    else:
        arguments = {"file_path": str(path), **arguments}
    answer = asyncio.run(getattr(tools, tool)(**arguments))
    assert not answer.startswith(("Error", "Refused")), answer
    assert path.read_text() == expected, answer


# --- what a definition belongs to when it stands in no class ---

GO = "package p\n\nfunc (k *K[T]) last() int {\n\treturn 1\n}\n"
CPP = "void N::K::last() {\n  one();\n}\n"
RUST = "mod m {\n    pub fn last() {}\n}\n"
TYPESCRIPT = "namespace N {\n  export function last() {}\n}\n"


@pytest.mark.parametrize(("name", "source", "path"), [
    ("a.go", GO, "K.last"), ("a.cpp", CPP, "N.K.last"), ("a.cpp", CPP, "K.last"), ("a.rs", RUST, "m.last"), ("a.ts", TYPESCRIPT, "N.last"),
    ("a.rb", "def K.last\n  1\nend\n", "K.last"), ("a.php", "<?php\nnamespace N {\nfunction last() {}\n}\n", "N.last"),
])
def test_its_owner_names_it_and_it_is_not_at_the_top(name, source, path):
    nodes = get_ast_map_from_source(source, name)
    assert _resolve_symbol(path, nodes) is _resolve_symbol("last", nodes) is not None
    assert _resolve_symbol("last@top", nodes) is None


@pytest.mark.parametrize(("name", "source"), [
    ("a.js", "export default class {\n  last() {}\n}\nfunction last() {}\n"), ("a.js", "module.exports = { last() {} };\nfunction last() {}\n"),
    ("a.py", "if X:\n    def last(): pass\n"), ("a.ts", "export function last() {}\n"), ("a.cpp", "template <class T>\nT last(T t) { return t; }\n"),
])
def test_a_wrapper_is_no_owner_but_a_class_without_a_name_is(name, source):
    nodes = get_ast_map_from_source(source, name)
    assert _resolve_symbol("last@top", nodes) is nodes[-1]


def test_a_go_type_and_a_method_with_its_name():
    source = 'package p\n\ntype Error struct {\n\tA int\n}\n\nfunc (e E) Error() string {\n\treturn "a"\n}\n'
    nodes = get_ast_map_from_source(source, "a.go")
    with pytest.raises(ValueError, match="Qualify it as one of: E.Error, Error@top"):
        _resolve_symbol("Error", nodes)
    assert [_resolve_symbol(name, nodes).line_start for name in ("Error@top", "E.Error")] == [3, 7]


@pytest.mark.parametrize(("name", "source"), [("a.go", GO), ("a.cpp", CPP), ("a.rs", RUST)])
def test_delete_and_move_to_file_find_nothing_at_the_top(project, name, source):
    (project / name).write_text(source)
    (project / f"b{name[1:]}").write_text("")
    for arguments in (("delete", name, "last@top", "--force"), ("move-to-file", "last@top", name, f"b{name[1:]}")):
        refused = _fastedit(project, *arguments)
        assert (refused.returncode, "not found" in refused.stderr) == (1, True), refused.stderr
    assert (project / name).read_text() == source


@pytest.mark.parametrize("name", ["last", "last@top"])
def test_a_field_does_not_move_to_another_file(project, name):
    source = "class K {\n  last = 3;\n  go() { return 1; }\n}\n"
    (project / "a.ts").write_text(source)
    (project / "b.ts").write_text("const x = 1;\n")
    refused = _fastedit(project, "move-to-file", name, "a.ts", "b.ts")
    assert refused.returncode == 1
    assert "is a part of the class 'K'" in refused.stderr or "not found" in refused.stderr
    assert ((project / "a.ts").read_text(), (project / "b.ts").read_text()) == (source, "const x = 1;\n")


@pytest.mark.parametrize("arguments", [
    ("batch-edit", "a.py", "--edits", json.dumps([{"replace": "last@top", "snippet": NEW}])),
    ("multi-edit", "--file-edits", json.dumps([{"file_path": "a.py", "edits": [{"replace": "last@top", "snippet": NEW}]}])),
], ids=["batch-edit", "multi-edit"])
def test_a_miss_does_not_reach_the_model(project, monkeypatch, arguments):
    monkeypatch.setenv("FASTEDIT_MODEL_PATH", str(project / "none"))
    (project / "a.py").write_text(METHOD)
    refused = _fastedit(project, *arguments)
    assert refused.returncode == 1
    assert "'last@top' not found" in refused.stderr
    assert (project / "a.py").read_text() == METHOD


def test_rename_says_that_it_takes_a_bare_name(project):
    for arguments in (("rename", "a.py"), ("rename-all", ".")):
        refused = _fastedit(project, *arguments, "last@top", "final")
        assert refused.returncode == 1
        assert "rename takes a bare name, such as 'last'" in refused.stderr
    assert (project / "a.py").read_text() == SOURCE
