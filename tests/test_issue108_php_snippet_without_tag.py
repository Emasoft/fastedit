"""Issue 108: PHP code without ``<?php`` is plain text to the parser, so a whole function went to the model."""

from __future__ import annotations

import json
import subprocess
import sys

import pytest
from time_limit import ENOUGH_TIME

from fastedit.data_gen.ast_analyzer import parse_diagnostics
from fastedit.inference.ast_utils import get_ast_map_from_source
from fastedit.inference.chunked_merge import chunked_merge
from fastedit.inference.symbols import BatchEdit, batch_chunked_merge

FUNCTION = "<?php\nfunction go($h) {\n    drop($h);\n    log($h);\n    return $h;\n}\n"
NEW_FUNCTION = "function go($h) {\n    one($h);\n    two($h);\n    log($h);\n    return $h;\n}\n"
STAY = "    public function stay() {\n        return 1;\n    }\n"
CLASS = f"<?php\nclass K {{\n    public function go($h) {{\n        drop($h);\n        return $h;\n    }}\n\n{STAY}}}\n"
NEW_METHOD = "    public function go($h) {\n        one($h);\n        two($h);\n        return $h;\n    }\n"
# file, target, snippet, the file afterwards
CASES = {
    "function": (FUNCTION, "go", NEW_FUNCTION, "<?php\n" + NEW_FUNCTION),
    "function with CRLF": (
        FUNCTION.replace("\n", "\r\n"), "go", NEW_FUNCTION, ("<?php\n" + NEW_FUNCTION).replace("\n", "\r\n"),
    ),
    "method": (CLASS, "K.go", NEW_METHOD, f"<?php\nclass K {{\n{NEW_METHOD}\n{STAY}}}\n"),
    "method with a return type": (
        CLASS.replace("($h) {", "($h): ?int {"), "go", NEW_METHOD.replace("($h) {", "($h): ?int {"),
        f"<?php\nclass K {{\n{NEW_METHOD}\n{STAY}}}\n".replace("($h) {", "($h): ?int {"),
    ),
    "static method": (
        CLASS.replace("public function go", "public static function go"), "go", NEW_METHOD.replace("public function", "public static function"),
        f"<?php\nclass K {{\n{NEW_METHOD}\n{STAY}}}\n".replace("public function go", "public static function go"),
    ),
    "class": (
        CLASS, "K", f"class K {{\n{NEW_METHOD}\n{STAY}}}\n", f"<?php\nclass K {{\n{NEW_METHOD}\n{STAY}}}\n",
    ),
    "interface": (
        "<?php\ninterface I {\n    public function a();\n}\n", "I",
        "interface I {\n    public function a(int $x);\n}\n", "<?php\ninterface I {\n    public function a(int $x);\n}\n",
    ),
}


def _no_model(*_args, **_kwargs):
    raise AssertionError("the model must not be called")


@pytest.mark.parametrize("case", CASES)
def test_the_library_and_the_batch(case):
    source, symbol, snippet, expected = CASES[case]
    merged = chunked_merge(source, snippet, "a.php", _no_model, language="php", replace=symbol).merged_code
    assert merged == expected
    batch = batch_chunked_merge(source, [BatchEdit(snippet=snippet, replace=symbol)], "a.php", _no_model, language="php")
    assert batch.merged_code == expected


@pytest.mark.parametrize("case", ["function", "method", "class"])
def test_the_command_line(tmp_path, monkeypatch, case):
    monkeypatch.setenv("FASTEDIT_BACKUP_DIR", str(tmp_path / "backups"))
    source, symbol, snippet, expected = CASES[case]
    path = tmp_path / "a.php"
    for args in (
        ["edit", str(path), "--replace", symbol, "--snippet", snippet],
        ["batch-edit", str(path), "--edits", json.dumps([{"replace": symbol, "snippet": snippet}])],
    ):
        path.write_text(source)
        done = subprocess.run(
            [sys.executable, "-m", "fastedit", *args], capture_output=True, text=True, timeout=ENOUGH_TIME, check=False,
        )
        assert done.returncode == 0, done.stderr
        assert path.read_text() == expected, args[0]


def test_a_class_that_leaves_out_a_method_is_refused():
    with pytest.raises(ValueError, match="leaves out K.stay"):
        chunked_merge(CLASS, f"class K {{\n{NEW_METHOD}}}\n", "a.php", _no_model, language="php", replace="K")


def test_a_second_function_in_the_snippet_is_refused():
    with pytest.raises(ValueError, match=r"additional symbol\(s\) \['other'\]"):
        chunked_merge(FUNCTION, NEW_FUNCTION + "\nfunction other() {\n    x();\n}\n", "a.php", _no_model,
                      language="php", replace="go")


@pytest.mark.parametrize(("name", "source", "snippet"), [
    ("a.php", "<?php\nfunction go() {\n    a();\n}\n\nfunction other() {\n    b();\n}\n",
     "function go() {\n    c();\n}\n\nfunction other() {\n    b();\n}\n"),
    ("a.js", "function go() {\n    a();\n}\n\nfunction other() {\n    b();\n}\n",
     "function go() {\n    c();\n}\n\nfunction other() {\n    b();\n}\n"),
], ids=["php", "javascript"])
def test_the_command_line_refuses_a_second_function(tmp_path, monkeypatch, name, source, snippet):
    """The swap wrote `other` twice with exit 0, once the PHP snippet could be read."""
    monkeypatch.setenv("FASTEDIT_BACKUP_DIR", str(tmp_path / "backups"))
    path = tmp_path / name
    path.write_text(source)
    done = subprocess.run(
        [sys.executable, "-m", "fastedit", "edit", str(path), "--replace", "go", "--snippet", snippet],
        capture_output=True, text=True, timeout=ENOUGH_TIME, check=False,
    )
    assert done.returncode == 1, done.stderr
    assert "'other'" in done.stderr
    assert path.read_text() == source


def test_preserve_siblings_does_not_write_a_method_twice():
    snippet = "class K {\n    public function go($h) {\n        return 2;\n    }\n}\n"
    merged = chunked_merge(CLASS, snippet, "a.php", _no_model, language="php", replace="K", preserve_siblings=True)
    assert merged.merged_code.count("function go(") == 1
    assert "function stay(" in merged.merged_code
    assert merged.merged_code.count("<?php") == 1


def test_a_piece_without_the_tag_keeps_its_line_numbers():
    piece = "function go() {\n    return 1;\n}\n"
    assert [(n.name, n.line_start, n.line_end) for n in get_ast_map_from_source(piece, "a.php")] == [("go", 1, 3)]
    assert [(n.line_start, n.line_end) for n in get_ast_map_from_source("<?php\n" + piece, "a.php")] == [(2, 4)]


def test_a_page_of_html_is_still_no_code():
    """A template can have no PHP at all. Read as code, each of its lines would be an error."""
    page = "<ul>\n  <li>one & two</li>\n</ul>\n"
    assert parse_diagnostics(page, "php").is_valid
    assert get_ast_map_from_source(page, "a.php") == []


def test_the_command_line_names_a_fault_in_the_snippet(tmp_path, monkeypatch):
    """It read as plain text, which has no faults, and went to the model."""
    monkeypatch.setenv("FASTEDIT_BACKUP_DIR", str(tmp_path / "backups"))
    path = tmp_path / "a.php"
    path.write_text(FUNCTION)
    done = subprocess.run(
        [sys.executable, "-m", "fastedit", "edit", str(path), "--replace", "go", "--snippet", "function go($h) {\n    one($h;\n}\n"],
        capture_output=True, text=True, timeout=ENOUGH_TIME, check=False,
    )
    assert done.returncode == 1
    assert "is not valid php" in done.stderr
    assert path.read_text() == FUNCTION
