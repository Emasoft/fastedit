"""Issue 198: the outermost bindings of a Nix file are symbols."""
import pytest

from fastedit import cli
from fastedit.inference.ast_utils import get_ast_map_from_source

NIX = (
    "{ pkgs, lib, ... }:\n\nlet\n  # Note.\n  greet = name: ''\n    hello ${name}\n  '';\nin\n{\n  # Doc.\n  services.nginx = {\n    enable = true;\n"
    "    old = 1;\n  };\n\n  packages = [ pkgs.git ];\n  \"a b\" = 2;\n}\n"
)


@pytest.fixture
def run(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("FASTEDIT_MODEL_PATH", str(tmp_path / "no-model"))

    def command(text, *arguments):
        path = tmp_path / "a.nix"
        path.write_text(text)
        monkeypatch.setattr("sys.argv", ["fastedit", arguments[0], str(path), *arguments[1:]])
        code = 0
        try:
            cli.main()
        except SystemExit as stopped:
            code = stopped.code
        return code, path.read_text(), capsys.readouterr().err

    return command


def _symbols(text):
    return [(n.name, n.kind, n.line_start, n.line_end) for n in get_ast_map_from_source(text, "a.nix", "nix")]


def test_the_symbols_of_a_nix_file():
    assert _symbols(NIX) == [
        ("greet", "attribute", 5, 7), ("services.nginx", "attribute", 11, 14), ("packages", "attribute", 16, 16), ('"a b"', "attribute", 17, 17),
    ]
    assert _symbols("pkgs.mkDerivation {\n  name = \"x\";\n  meta = {\n    a = 1;\n  };\n}\n") == [("name", "attribute", 2, 2), ("meta", "attribute", 3, 5)]


def test_a_binding_alone_is_one_symbol():
    """It is no valid file. Read as one it gave the names inside of it."""
    assert _symbols("  env = {\n    a = 1;\n    b = 2;\n  };\n") == [("env", "attribute", 1, 4)]
    assert _symbols("{ broken") == []


def test_a_binding_is_replaced_followed_and_deleted(run):
    binding = NIX[NIX.index("  services"):NIX.index("\n  packages")]
    code, now, _said = run(NIX, "edit", "--replace", "services.nginx", "--snippet", binding.replace("old", "fresh"))
    assert (code, now) == (0, NIX.replace("old", "fresh"))
    code, now, _said = run(NIX, "edit", "--after", "packages", "--snippet", "  more = 3;\n")
    assert code == 0
    assert now.replace("\n\n  more = 3;\n\n", "\n").replace("\n  more = 3;", "") == NIX
    code, now, _said = run(NIX, "delete", "greet", "--force")
    assert code == 0
    assert "Note." not in now
    assert "hello" not in now
    assert "  # Doc.\n  services.nginx = {" in now


@pytest.mark.parametrize("snippet", ["  services.nginx = {\n    enable = ;\n  };\n", "  services.nginx = {\n"])
def test_a_broken_binding_is_refused(run, snippet):
    assert run(NIX, "edit", "--replace", "services.nginx", "--snippet", snippet)[:2] == (1, NIX)


def test_a_broken_line_is_refused(run):
    assert run(NIX, "edit", "--lines", "13:13", "--snippet", "    old = ;")[:2] == (1, NIX)
