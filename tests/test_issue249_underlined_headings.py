"""Issue #249: a Markdown heading underlined with === or --- begins a section, as a # heading does."""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

import pytest

from fastedit.inference.ast_utils import (
    _markdown_heading_depth,
    get_ast_map_from_source,
)
from fastedit.inference.symbols import delete_symbol, move_symbol

SRC = Path(__file__).resolve().parents[1] / "src"


def _map(text: str) -> list[tuple]:
    return [(n.name, n.line_start, n.line_end, n.parent, n.insert_line) for n in get_ast_map_from_source(text, "a.md")]


def _names(text: str) -> list[str]:
    return [n.name for n in get_ast_map_from_source(text, "a.md")]


def _file(tmp_path: Path, text: str) -> Path:
    file = tmp_path / "a.md"
    file.write_bytes(text.encode())
    return file


def _cli(tmp_path: Path, *args: str) -> subprocess.CompletedProcess:
    env = {
        **os.environ, "PYTHONPATH": str(SRC), "FASTEDIT_MODEL_PATH": str(tmp_path / "no-model"),
        "FASTEDIT_BACKUP_DIR": str(tmp_path / "backups"),
    }
    return subprocess.run(
        [sys.executable, "-m", "fastedit", *args], capture_output=True, text=True, env=env, cwd=tmp_path, check=False,
    )


# Each pair has the same lines; the second one writes "# x" and a blank line where the first underlines "x".
@pytest.mark.parametrize(("underlined", "marked"), [
    ("## A\n\nTwo\n---\n\nkeep\n", "## A\n\n## Two\n\n\nkeep\n"),
    ("Top\n===\n\nt\n\n## sub\n\ns\n\nTwo\n---\n\nu\n", "# Top\n\n\nt\n\n## sub\n\ns\n\n## Two\n\n\nu\n"),
    ("# H\n\nh\n\nTwo\n---\n\nt\n\n### deep\n\nd\n\nNext\n====\n\nn\n",
     "# H\n\nh\n\n## Two\n\n\nt\n\n### deep\n\nd\n\n# Next\n\n\nn\n"),
    ("intro\n\nTwo\n---\nbody\n", "intro\n\n## Two\n\nbody\n"),
    ("---\ntitle: x\n---\n\nT\n---\nb\n", "---\ntitle: x\n---\n\n## T\n\nb\n"),
    ("## A\r\n\r\nTwo\r\n---\r\n\r\nkeep\r\n", "## A\r\n\r\n## Two\r\n\r\n\r\nkeep\r\n"),
    ("## A\n\n<div>\n\nTwo\n---\n\nx\n\n</div>\n\nB\n---\n\nb\n", "## A\n\n<div>\n\n## Two\n\n\nx\n\n</div>\n\n## B\n\n\nb\n"),
    ("## A\n\na\n\n<!-- about Two -->\nTwo\n---\n\nt\n", "## A\n\na\n\n<!-- about Two -->\n## Two\n\n\nt\n"),
], ids=["issue", "level-1", "nesting", "preamble", "front-matter", "crlf", "html-tags", "comment"])
def test_the_map_is_that_of_the_hash_headings(underlined: str, marked: str) -> None:
    assert _map(underlined) == _map(marked)


def test_a_heading_of_several_lines_is_one_symbol() -> None:
    assert _map("## A\n\nLong\nheading\n---\n\nb\n") == [("A", 1, 1, None, 1), ("Long heading", 3, 7, None, 7)]


@pytest.mark.parametrize("text", [
    "---\ntitle: x\n---\n\nbody\n",
    "text\n\n---\n\nmore\n",
    "- item\n---\n",
    "> quote\n---\n",
    "| a |\n|---|\n| 1 |\n",
    "- item\n\n  Sub\n  ---\n",
    "> Quoted\n> ===\n",
    "```\nX\n---\n```\n",
    "text\n\n    code\n---\n",
], ids=["front-matter", "divider", "list", "quote", "table", "in-list", "in-quote", "fence", "indented-code"])
def test_no_heading_and_no_symbol(text: str) -> None:
    assert _names(text) == []


def test_a_heading_without_a_last_line_end_is_seen() -> None:
    assert _names("## A\n\nTwo\n---") == ["A", "Two"]


def test_read_lists_it(tmp_path: Path) -> None:
    file = _file(tmp_path, "## A\n\n" + "a\n" * 100 + "\nTwo\n---\n\nb\n")
    assert "Two" in _cli(tmp_path, "read", str(file)).stdout


@pytest.mark.parametrize(("symbol", "left"), [
    ("A", "Two\n---\n\nkeep\n"), ("Two", "## A\n\na\n"),
])
def test_delete_takes_one_section(tmp_path: Path, symbol: str, left: str) -> None:
    file = _file(tmp_path, "## A\n\na\n\nTwo\n---\n\nkeep\n")
    assert delete_symbol(str(file), symbol).merged_code == left


def test_delete_does_not_join_the_next_heading_to_the_text_above(tmp_path: Path) -> None:
    file = _file(tmp_path, "intro\n## B\nb\n\nC\n---\n\nc\n")
    assert delete_symbol(str(file), "B").merged_code == "intro\n\nC\n---\n\nc\n"


@pytest.mark.parametrize(("text", "symbol", "after", "moved"), [
    ("A\n---\n\na\n\nB\n---\n\nb\n\nC\n---\n\nc\n", "B", "C", "A\n---\n\na\n\nC\n---\n\nc\n\nB\n---\n\nb\n"),
    # The section above a heading, or the heading itself, comes to stand right below other text.
    ("## A\na\n## B\nb\n\nC\n---\n\nc\n## D\nd\n", "D", "A", "## A\na\n## D\nd\n## B\nb\n\nC\n---\n\nc\n"),
    ("## A\na\n## B\n\nb\n## C\nD\n---\nd\n\n## E\ne\n", "B", "E", None),
], ids=["whole", "neighbour", "seam"])
def test_move_keeps_each_heading(tmp_path: Path, text: str, symbol: str, after: str, moved: str | None) -> None:
    result = move_symbol(str(_file(tmp_path, text)), symbol, after).merged_code
    assert sorted(_names(result)) == sorted(_names(text))
    assert moved is None or result == moved


def test_move_puts_a_blank_line_above_a_heading_that_meets_text(tmp_path: Path) -> None:
    text = "## A\na\n## B\n\nC\n---\n\nc\n\n## D\nd\n"
    result = move_symbol(str(_file(tmp_path, text)), "C", "A").merged_code
    assert result.startswith("## A\na\n\nC\n---\n") and sorted(_names(result)) == sorted(_names(text))


@pytest.mark.parametrize(("anchor", "snippet", "result"), [
    ("Top", "## new part\n\nn", "Top\n===\n## new part\n\nn\n\nt\n\nTwo\n---\n\nw\n"),
    ("Two", "### new part\n\nn", "Top\n===\n\nt\n\nTwo\n---\n### new part\n\nn\n\nw\n"),
    ("Top", "New part\n===\n\nn", "Top\n===\n\nt\n\nTwo\n---\n\nw\n\nNew part\n===\n\nn\n"),
    ("Two", "## new part\n\nn", "Top\n===\n\nt\n\nTwo\n---\n\nw\n\n## new part\n\nn\n"),
], ids=["deeper-than-1", "deeper-than-2", "same-level-underlined", "same-level-hash"])
def test_after_lands_beside_the_whole_heading(tmp_path: Path, anchor: str, snippet: str, result: str) -> None:
    file = _file(tmp_path, "Top\n===\n\nt\n\nTwo\n---\n\nw\n")
    done = _cli(tmp_path, "edit", str(file), "--after", anchor, "--snippet", snippet)
    assert done.returncode == 0, done.stderr
    assert file.read_text() == result


@pytest.mark.parametrize("snippet", ["Two\n---\n\nnew", "New\n---\n\nkeep", "Two\n===\n\nnew"])
def test_replace_with_a_heading(tmp_path: Path, snippet: str) -> None:
    file = _file(tmp_path, "## A\n\na\n\nTwo\n---\n\nkeep\n")
    done = _cli(tmp_path, "edit", str(file), "--replace", "Two", "--snippet", snippet)
    assert done.returncode == 0, done.stderr
    assert file.read_text() == f"## A\n\na\n\n{snippet}\n"


@pytest.mark.parametrize("snippet", ["Two\nkeep", "Two\n\nkeep", "Two", "keep"])
def test_replace_does_not_lose_the_heading(tmp_path: Path, snippet: str) -> None:
    text = "## A\n\na\n\nTwo\n---\n\nkeep\n"
    file = _file(tmp_path, text)
    done = _cli(tmp_path, "edit", str(file), "--replace", "Two", "--snippet", snippet)
    assert done.returncode == 0 and "Two\n---\n" in file.read_text() or done.returncode == 1 and file.read_text() == text


def test_replace_does_not_join_the_next_heading_to_the_new_text(tmp_path: Path) -> None:
    text = "## B\nC\n---\n\nc\n"
    file = _file(tmp_path, text)
    done = _cli(tmp_path, "edit", str(file), "--replace", "B", "--snippet", "## B\nmore")
    assert (done.returncode, file.read_text()) == (1, text)
    assert "blank line" in done.stderr


@pytest.mark.parametrize(("text", "anchor", "snippet", "result"), [
    ("T\n---", "T", "### new part\n\nn", "T\n---\n### new part\n\nn"),
    ("## A\n\ntext", "A", "New part\n---\n\nn", "## A\n\ntext\n\nNew part\n---\n\nn"),
], ids=["below-the-heading", "below-the-section"])
def test_after_the_last_line_without_a_line_end(tmp_path: Path, text: str, anchor: str, snippet: str, result: str) -> None:
    file = _file(tmp_path, text)
    done = _cli(tmp_path, "edit", str(file), "--after", anchor, "--snippet", snippet)
    assert done.returncode == 0, done.stderr
    assert file.read_text() == result


def test_batch_edit_does_not_join_the_next_heading_to_the_new_text(tmp_path: Path) -> None:
    text = "## B\nC\n---\n\nc\n"
    file = _file(tmp_path, text)
    done = _cli(tmp_path, "batch-edit", str(file), "--edits", '[{"replace": "B", "snippet": "## B\\nmore"}]')
    assert (done.returncode, file.read_text()) == (1, text)
    assert "would lose the heading" in done.stderr + done.stdout


def test_batch_edit_replaces_and_inserts(tmp_path: Path) -> None:
    file = _file(tmp_path, "Top\n===\n\nt\n\nTwo\n---\n\nw\n")
    edits = '[{"replace": "Two", "snippet": "Two\\n---\\n\\nnew"}, {"after": "Top", "snippet": "## first part\\n\\nf"}]'
    done = _cli(tmp_path, "batch-edit", str(file), "--edits", edits)
    assert done.returncode == 0, done.stderr
    assert file.read_text() == "Top\n===\n## first part\n\nf\n\nt\n\nTwo\n---\n\nnew\n"


# The text and its underline are one anchor of the text-match, not two: counted as two, the old body stayed below the new one.
@pytest.mark.parametrize(("head", "lead"), [
    ("Two\n-----", ""),
    ("Two words\n=========", ""),
    ("Long\nheading\n-----", ""),
    ("Title\n-----", "<!-- note -->\n\n"),
], ids=["level-2", "level-1", "two-lines", "comment-first"])
def test_replace_leaves_no_old_body(tmp_path: Path, head: str, lead: str) -> None:
    file = _file(tmp_path, f"{head}\n\nold one\nold two\n\nNext\n=====\n\nn\n")
    name = " ".join(head.split("\n")[:-1])
    done = _cli(tmp_path, "edit", str(file), "--replace", name, "--snippet", f"{lead}{head}\n\nnew one\nnew two\n\n")
    assert done.returncode == 0, done.stderr
    assert file.read_text() == f"{lead}{head}\n\nnew one\nnew two\n\nNext\n=====\n\nn\n"


def test_a_marker_below_the_underline_adds_at_the_end_of_the_section(tmp_path: Path) -> None:
    file = _file(tmp_path, "Two\n-----\n\nfirst line here\n\nNext\n=====\n\nn\n")
    snippet = "Two\n-----\n\n<!-- ... existing code ... -->\nadded at the end\n\n"
    done = _cli(tmp_path, "edit", str(file), "--replace", "Two", "--snippet", snippet)
    assert done.returncode == 0, done.stderr
    assert file.read_text() == "Two\n-----\n\nfirst line here\nadded at the end\n\nNext\n=====\n\nn\n"


@pytest.mark.parametrize("lead", ["<br>", "---", "Lead text"])
def test_replace_may_start_above_the_heading(tmp_path: Path, lead: str) -> None:
    file = _file(tmp_path, "X\n===\n\nx\n\n## B\n\nb\n")
    done = _cli(tmp_path, "edit", str(file), "--replace", "B", "--snippet", f"{lead}\n\n## B\n\nnew\n")
    assert done.returncode == 0, done.stderr
    assert file.read_text() == f"X\n===\n\nx\n\n{lead}\n\n## B\n\nnew\n"


def test_replace_may_rename_a_heading_below_a_tag(tmp_path: Path) -> None:
    file = _file(tmp_path, "X\n===\n\nx\n\n## B\n\nb\n")
    done = _cli(tmp_path, "edit", str(file), "--replace", "B", "--snippet", "<br>\n\n## New\n\nnew\n")
    assert done.returncode == 0, done.stderr
    assert file.read_text() == "X\n===\n\nx\n\n<br>\n\n## New\n\nnew\n"


def test_replace_does_not_leave_only_a_deeper_heading(tmp_path: Path) -> None:
    text = "X\n===\n\nx\n\nB\n===\n\nb\n"
    file = _file(tmp_path, text)
    done = _cli(tmp_path, "edit", str(file), "--replace", "B", "--snippet", "B\n\n## sub\n\nb\n")
    assert (done.returncode, file.read_text()) == (1, text)


def test_delete_counts_the_lines_of_the_section_not_the_blank_line_it_adds(tmp_path: Path) -> None:
    file = _file(tmp_path, "# R\ntext\n## A\na\n\nNext\n---\nb\n")
    assert delete_symbol(str(file), "A").lines_removed == 3


def test_delete_does_not_turn_an_indented_heading_into_list_text(tmp_path: Path) -> None:
    text = "- a\n\n## B\nb\n\n  C\n---\nc\n"
    file = _file(tmp_path, text)
    with pytest.raises(ValueError, match="would be no heading"):
        delete_symbol(str(file), "B")
    done = _cli(tmp_path, "delete", str(file), "B", "--force")
    assert (done.returncode, file.read_text()) == (1, text)
    assert "Traceback" not in done.stderr


@pytest.mark.parametrize(("heading", "level"), [
    ("# A", 1), ("### A\n", 3), ("Two\n---", 2), ("Top\n===", 1), ("Two\r\n---\r\n", 2), ("Long\nheading\n===", 1),
    ("# A\u2028B", 1), ("# A\x0cB", 1), ("A\u2028B\n---", 2),
])
def test_the_level_of_a_heading_is_read_with_the_line_model_of_the_file(heading: str, level: int) -> None:
    # str.splitlines() also ends a line at U+2028 and at a form feed, so a "#" heading with one of them counted as underlined.
    assert _markdown_heading_depth(heading) == level


@pytest.mark.parametrize("mark", ["\u2028", "\u2029", "\x0c", "\x0b", "\x85", "\x1c", "\x1d", "\x1e"])
def test_after_a_hash_heading_with_a_line_mark_in_its_text(tmp_path: Path, mark: str) -> None:
    # Counted with str.splitlines(), the "#" heading looked underlined, and a deeper heading went behind its whole section.
    file = _file(tmp_path, f"# A{mark}B\n\ntext\n\n# Z\n\nz\n")
    done = _cli(tmp_path, "edit", str(file), "--after", f"A{mark}B", "--snippet", "## new part\n\nn")
    assert done.returncode == 0, done.stderr
    assert file.read_bytes().decode() == f"# A{mark}B\n## new part\n\nn\n\ntext\n\n# Z\n\nz\n"
