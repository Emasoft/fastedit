"""Issue 198: Scala, Lua and GraphQL files are edited with their grammar when it is installed; without it, the answer says so."""
import asyncio

import pytest

from fastedit import cli
from fastedit.data_gen import ast_analyzer
from fastedit.data_gen.ast_analyzer import detect_language, lacks_its_grammar
from fastedit.inference.ast_utils import code_behind, get_ast_map_from_source
from fastedit.inference.merge import MergeResult

FILES = {
    "scala": ("a.scala", "class C {\n  // Note.\n  def alpha(x: Int): Int = {\n      old()\n  }\n\n  def z(): Int = 2\n}\n",
              "  def alpha(x: Int): Int = {\n      fresh()\n  }\n", "      old( {"),
    "lua": ("a.lua", "-- Note.\nfunction alpha(x)\n  old()\nend\n\nlocal function z()\n  return 2\nend\n",
            "function alpha(x)\n  fresh()\nend\n", "  old( {"),
    "graphql": ("a.graphql", "# Note.\ntype alpha {\n  old: Int\n}\n\ntype z {\n  two: Int\n}\n",
                "type alpha {\n  fresh: Int\n}\n", "  old: ( {"),
}


@pytest.fixture
def without_grammars(monkeypatch):
    monkeypatch.setattr(ast_analyzer, "_has_grammar", lambda _language: False)


@pytest.fixture
def run(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("FASTEDIT_MODEL_PATH", str(tmp_path / "no-model"))

    def command(name, text, *arguments):
        path = tmp_path / name
        path.write_text(text)
        monkeypatch.setattr("sys.argv", ["fastedit", arguments[0], str(path), *arguments[1:]])
        code = 0
        try:
            cli.main()
        except SystemExit as stopped:
            code = stopped.code
        return code, path.read_text(), capsys.readouterr().err

    return command


@pytest.mark.parametrize("language", FILES)
def test_a_whole_new_symbol_below_a_comment_keeps_no_old_line(run, language):
    name, text, snippet, _broken = FILES[language]
    code, now, said = run(name, text, "edit", "--replace", "alpha", "--snippet", snippet)
    assert (code, now) == (0, text.replace("old", "fresh"))
    assert "not checked" not in said


@pytest.mark.parametrize("language", FILES)
def test_a_line_that_breaks_the_file_is_refused(run, language):
    name, text, _snippet, broken = FILES[language]
    line = next(k for k, row in enumerate(text.splitlines(), 1) if "old" in row)
    code, now, said = run(name, text, "edit", "--lines", f"{line}:{line}", "--snippet", broken)
    assert (code, now) == (1, text)
    assert "has parse errors; refusing to write" in said


@pytest.mark.parametrize("name", [*(form[0] for form in FILES.values()), "a.sbt", "a.sc", "a.gql", "a.graphqls", "A.SCALA"])
def test_the_language_depends_on_the_grammar(name, monkeypatch):
    assert detect_language(name) in FILES
    assert not lacks_its_grammar(name)
    monkeypatch.setattr(ast_analyzer, "_has_grammar", lambda _language: False)
    assert detect_language(name) is None
    assert lacks_its_grammar(name)


def test_a_language_of_the_default_install_needs_no_look_at_its_grammar(without_grammars):
    assert detect_language("a.py") == "python"
    assert not lacks_its_grammar("a.py")
    assert not lacks_its_grammar("a.txt")


@pytest.mark.parametrize("language", FILES)
def test_without_the_grammar_a_write_says_that_nothing_was_checked(run, without_grammars, language):
    name, text, _snippet, _broken = FILES[language]
    line = next(k for k, row in enumerate(text.splitlines(), 1) if "old" in row)
    code, now, said = run(name, text, "edit", "--lines", f"{line}:{line}", "--snippet", text.splitlines()[line - 1].replace("old", "fresh"))
    assert (code, now) == (0, text.replace("old", "fresh"))
    assert f"{name} was not checked, because the grammar for this type of file is not installed" in said
    assert "`all-grammars`" in said


@pytest.mark.parametrize("arguments", [("read",), ("edit", "--lines", "1:99", "--delete")], ids=["read", "a refused edit"])
def test_without_a_write_there_is_no_note(run, without_grammars, arguments):
    assert "not checked" not in run(*FILES["lua"][:2], *arguments)[2]


def test_create_checks_no_file_and_says_nothing(run, without_grammars):
    assert "not checked" not in run("a.lua", "x = 1\n", "create", "--force", "--content", "x = 2\n")[2]


@pytest.mark.parametrize("missing", [True, False])
def test_the_mcp_answer_carries_the_note(tmp_path, monkeypatch, missing):
    pytest.importorskip("mcp")
    from fastedit.mcp import backup

    if missing:
        monkeypatch.setattr(ast_analyzer, "_has_grammar", lambda _language: False)

    @backup.says_what_is_unchecked
    async def tool(name):
        for file in (name, name, "b.py"):
            backup._atomic_write(tmp_path / file, "x = 1\n")
        return "Applied."

    said = asyncio.run(tool("a.lua"))
    assert said.startswith("Applied.")
    assert said.count("a.lua") == int(missing)
    assert "b.py" not in said


def test_every_mcp_tool_that_writes_carries_the_note():
    pytest.importorskip("mcp")
    from fastedit.mcp import tools_ast, tools_edit

    for module, names in ((tools_edit, "edit batch_edit multi_edit"), (tools_ast, "delete move rename rename_all move_to_file")):
        for name in names.split():
            assert hasattr(getattr(module, f"fast_{name}"), "__wrapped__"), name


WITHOUT_BRACES = (
    "class C {\n  def a(x: Int): Int =\n    f(x)\n    // mine\n\n  /** Doc. */\n  def b(): Int =\n    g()\n"
    "  val v = 1\n  def c(): Int = 1\n  def d(): Int =\n    h()\n}\n"
)


def test_a_scala_function_without_braces_ends_at_its_own_last_line():
    """Its syntax node ends at the first word of the next definition."""
    nodes = get_ast_map_from_source(WITHOUT_BRACES, "a.scala", "scala")
    assert [(n.name, n.line_start, n.line_end) for n in nodes] == [("C", 1, 13), ("a", 2, 4), ("b", 7, 8), ("c", 10, 10), ("d", 11, 12)]


@pytest.mark.parametrize(("symbol", "gone"), [
    ("a", "  def a(x: Int): Int =\n    f(x)\n    // mine\n\n"), ("b", "  /** Doc. */\n  def b(): Int =\n    g()\n"), ("d", "  def d(): Int =\n    h()\n"),
])
def test_delete_leaves_the_line_below_such_a_function(run, symbol, gone):
    code, now, _said = run("a.scala", WITHOUT_BRACES, "delete", symbol, "--force")
    assert (code, now) == (0, WITHOUT_BRACES.replace(gone, ""))


def test_no_line_of_such_a_function_counts_as_code_behind_it():
    nodes = get_ast_map_from_source(WITHOUT_BRACES, "a.scala", "scala")
    assert {code_behind(n, WITHOUT_BRACES.splitlines(True)) for n in nodes} == {""}


@pytest.mark.parametrize("name", ["a.scala", "a.sc", "a.sbt"])
def test_delete_leaves_the_comment_of_the_next_function_at_the_left_margin(run, name):
    text = "def a(x: Int): Int =\n  f(x)\n\n/** Doc. */\ndef b(): Int =\n  g()\n\n// Last.\nval v = 1\n"
    code, now, _said = run(name, text, "delete", "a", "--force")
    assert (code, now) == (0, text.replace("def a(x: Int): Int =\n  f(x)\n\n", ""))
    code, now, _said = run(name, text, "delete", "b", "--force")
    assert (code, now) == (0, text.replace("/** Doc. */\ndef b(): Int =\n  g()\n\n", ""))


@pytest.mark.parametrize("language", FILES)
def test_after_finds_the_symbol(run, language):
    name, text, _snippet, _broken = FILES[language]
    new = {"scala": "  def y(): Int = 3\n", "lua": "local function y()\n  return 3\nend\n", "graphql": "type y {\n  three: Int\n}\n"}[language]
    code, now, _said = run(name, text, "edit", "--after", "z", "--snippet", new)
    assert code == 0
    assert now.index(new.strip()) > now.index("z")


@pytest.mark.parametrize("missing", [True, False])
def test_real_mcp_tools_carry_the_note(tmp_path, monkeypatch, missing):
    pytest.importorskip("mcp")
    from collections import defaultdict
    from types import SimpleNamespace

    from fastedit.mcp import tools_ast, tools_edit
    from fastedit.mcp.backup import BackupStore

    def model(chunk, _snippet, _language):
        assert missing, "with its grammar the edit needs no model"
        return MergeResult(chunk.replace("return 2\n", "return 2\n  -- new\n"), True, 1, 1.0, 1.0)

    if missing:
        monkeypatch.setattr(ast_analyzer, "_has_grammar", lambda _language: False)
    state = {
        "file_locks": defaultdict(asyncio.Lock), "backups": BackupStore(), "snapshots": {}, "backend_kind": "llm",
        "backend": SimpleNamespace(merge_auto=model),
    }
    context = SimpleNamespace(request_context=SimpleNamespace(lifespan_context=state))
    monkeypatch.setattr(tools_edit, "mcp", SimpleNamespace(get_context=lambda: context))
    monkeypatch.setattr(tools_ast, "mcp", SimpleNamespace(get_context=lambda: context))
    path = tmp_path / "a.lua"
    path.write_text(FILES["lua"][1])
    for said in (
        asyncio.run(tools_edit.fast_edit(file_path=str(path), edit_snippet="local function z()\n  return 2\n  -- new\nend\n", replace="z")),
        asyncio.run(tools_ast.fast_delete(file_path=str(path), symbol="z", force=True)),
    ):
        assert not said.startswith(("Error", "Refused")), said
        assert ("a.lua was not checked" in said) is missing
    assert "function z()" not in path.read_text()


def test_a_markdown_section_in_a_list_item_leaves_the_next_heading(run):
    """Its syntax node ends in the line of that heading too, so `delete` took both."""
    text = "# Top\n\n  - item\n    # One\n    # Two\n    text\n"
    code, now, _said = run("a.md", text, "delete", "One", "--force")
    assert (code, now) == (0, text.replace("    # One\n", ""))
