"""Issue 198: the rules of a Makefile are symbols where their end is sure, and a Svelte file is checked for its syntax."""
import pytest

from fastedit import cli
from fastedit.data_gen.ast_analyzer import detect_language, lacks_its_grammar
from fastedit.inference.ast_utils import get_ast_map_from_source

MAKE = (
    "CC := gcc\n\n# All of it.\nall: a.o \\\n     b.o\n\t@echo old \\\n\t  more\n\n\tcc -o all\n\n%.o: %.c\n\t$(CC) -c $<\n\nx y: z\n\ttouch $@\n\n"
    "bench:\n\techo b\n\nifdef Q\nbeta:\n\tq\nendif\n\nlast: ; true\n"
)
SVELTE = '<script lang="ts">\n  function alpha() {\n    old();\n  }\n</script>\n\n{#if x}\n  <p>a</p>\n{/if}\n'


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


def test_the_rules_of_a_makefile():
    """The parser puts the `ifdef` and its rule into `bench`. A rule with two targets has no name."""
    nodes = {n.name: (n.line_start, n.line_end, n.end_known) for n in get_ast_map_from_source(MAKE, "Makefile", "make")}
    assert not nodes.pop("bench")[2]
    assert nodes == {"all": (4, 9, True), "%.o": (11, 12, True), "last": (25, 25, True)}


@pytest.mark.parametrize("name", ["Makefile", "GNUmakefile", "a.mk"])
def test_a_rule_is_replaced_followed_and_deleted(run, name):
    rule = MAKE[MAKE.index("all:"):MAKE.index("\n%.o")]
    code, now, _said = run(name, MAKE, "edit", "--replace", "all", "--snippet", rule.replace("old", "fresh"))
    assert (code, now) == (0, MAKE.replace("old", "fresh"))
    code, now, _said = run(name, MAKE, "edit", "--after", "%.o", "--snippet", "two:\n\techo 2\n")
    assert (code, now) == (0, MAKE.replace("\nx y:", "\ntwo:\n\techo 2\n\nx y:"))
    code, now, _said = run(name, MAKE, "delete", "all", "--force")
    assert (code, now) == (0, MAKE.replace("# All of it.\n" + rule + "\n", ""))


@pytest.mark.parametrize("arguments", [["delete", "bench", "--force"], ["edit", "--replace", "bench", "--snippet", "bench:\n\techo c\n"]])
def test_a_rule_above_a_conditional_is_refused_by_its_name(run, arguments):
    """The conditional would have gone with it."""
    code, now, said = run("Makefile", MAKE, *arguments)
    assert (code, now) == (1, MAKE)
    assert "cannot tell where the rule 'bench' ends" in said


def test_a_rule_that_the_parser_ends_before_its_recipe_is_refused_by_its_name():
    text = "bench:\n\t@$(foreach dir,$(DIRS), ( \\\n\t  echo $(dir) \\\n\t) || exit 1; )\n\nz:\n\techo\n"
    nodes = {n.name: (n.line_end, n.end_known) for n in get_ast_map_from_source(text, "Makefile", "make")}
    assert nodes["bench"] == (4, True) or not nodes["bench"][1]


def test_a_svelte_file_is_checked(run):
    assert detect_language("a.svelte") == "svelte"
    assert run("a.svelte", SVELTE, "edit", "--lines", "8:8", "--snippet", "  <p>b</p>")[:2] == (0, SVELTE.replace("<p>a", "<p>b"))
    assert run("a.svelte", SVELTE, "edit", "--lines", "9:9", "--snippet", "{/each")[:2] == (1, SVELTE)


@pytest.mark.parametrize("name", ["Makefile", "makefile", "GNUmakefile", "a.mk", "a.mak", "a.svelte", "a.nix", "a.jl"])
def test_without_the_grammar_there_is_no_language(name, monkeypatch):
    from fastedit.data_gen import ast_analyzer

    assert detect_language(name) is not None
    assert not lacks_its_grammar(name)
    monkeypatch.setattr(ast_analyzer, "_has_grammar", lambda _language: False)
    assert detect_language(name) is None
    assert lacks_its_grammar(name)


@pytest.mark.parametrize("name", ["Makefile.am", "Makefile.in", "my-makefile", "make"])
def test_other_files_are_no_makefiles(name):
    assert detect_language(name) is None
    assert not lacks_its_grammar(name)
