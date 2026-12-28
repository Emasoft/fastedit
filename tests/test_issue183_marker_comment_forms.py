"""Issue 183: a keep-marker in a block comment was written as text, and the lines it stands for were deleted."""

from __future__ import annotations

import subprocess
import sys

import pytest
from time_limit import ENOUGH_TIME

from fastedit.inference.chunked_merge import chunked_merge
from fastedit.inference.markers import is_marker_line, normalize_markers

CSS = "a {\n  x: 1;\n  y: 2;\n  z: 3;\n}\n"
C = "int f(void) {\n    a();\n    b();\n    return 1;\n}\n"
SQL = "CREATE TABLE a (\n  x int,\n  y int,\n  z int\n);\n"
# file, language, target, source, snippet with MARK, expected
CASES = {
    "css": ("a.css", "css", "a", CSS, "a {\n  w: 0;\n  MARK\n  z: 3;\n}\n", CSS.replace("{\n", "{\n  w: 0;\n")),
    "c": ("a.c", "c", "f", C, "int f(void) {\n    a2();\n    MARK\n    return 1;\n}\n", C.replace("{\n", "{\n    a2();\n")),
    "sql": ("a.sql", "sql", "a", SQL, "CREATE TABLE a (\n  w int,\n  MARK\n  z int\n);\n", SQL.replace("(\n", "(\n  w int,\n")),
}
BLOCK = ["/* ... existing code ... */", "/* ... */", "/*...*/", "/** ... rest of the code ... */"]


def _no_model(*_args, **_kwargs):
    raise AssertionError("the model must not be called")


@pytest.mark.parametrize(("case", "marker"), [
    *(("css", m) for m in BLOCK), *(("c", m) for m in BLOCK), *(("sql", m) for m in ["-- ... existing code ...", "-- ...", "--..."]),
])
def test_the_lines_of_the_marker_stay(case, marker):
    name, language, target, source, snippet, expected = CASES[case]
    merged = chunked_merge(source, snippet.replace("MARK", marker), name, _no_model, language=language, replace=target).merged_code
    assert merged == expected


@pytest.mark.parametrize("case", CASES)
def test_the_command_line(tmp_path, monkeypatch, case):
    for variable in ("FASTEDIT_BACKUP_DIR", "FASTEDIT_HUB_DIR", "FASTEDIT_MODEL_PATH"):
        monkeypatch.setenv(variable, str(tmp_path / variable.lower()))
    name, _language, target, source, snippet, expected = CASES[case]
    path = tmp_path / name
    path.write_text(source)
    marker = "-- ... existing code ..." if case == "sql" else BLOCK[0]
    done = subprocess.run(
        [sys.executable, "-m", "fastedit", "edit", str(path), "--replace", target, "--snippet", snippet.replace("MARK", marker)],
        capture_output=True, text=True, timeout=ENOUGH_TIME, check=False,
    )
    assert (done.returncode, path.read_text()) == (0, expected), done.stderr


@pytest.mark.parametrize("line", [
    *BLOCK, "{/* ... */}", "{ /* ... existing code ... */ }", "-- ...", "; ... existing code ...", ";; ...", "% ...", "(* ... existing code ... *)", "/* … */",
])
def test_a_comment_with_only_dots_is_a_marker(line):
    assert is_marker_line(f"  {line}  ")
    assert normalize_markers(f"  {line}\n") in ("  // ... existing code ...\n", "  # ... existing code ...\n")


@pytest.mark.parametrize("line", [
    "/* see ... below */", "/* ... and more */", "x(); /* ... */", "--option ...", "--- ...", "; a ...", "%s ...", "(* a *)", "{...props}", "{/* a */}",
    "- ...", "(...)", "%... %s", "/* existing code */",
])
def test_other_comments_and_code_are_no_marker(line):
    assert not is_marker_line(line)
    assert normalize_markers(line + "\n") == line + "\n"


def test_a_marker_in_a_string_is_text():
    snippet = 'x = """\n/* ... existing code ... */\n"""\n'
    assert normalize_markers(snippet) == snippet
