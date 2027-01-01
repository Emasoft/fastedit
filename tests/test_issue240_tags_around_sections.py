"""Issue 240: a pair of tags that reaches across the end of a Markdown section stays whole when the section is edited."""
import json

import pytest

from fastedit import cli
from fastedit.inference.ast_utils import get_ast_map_from_source

NEW = "## New\n\ntext new\n"
A, B = "## A\n\ntext a\n", "## B\n\ntext b\n"
DETAILS = "<details>\n<summary>{}</summary>\n\n"
OPEN, CLOSE = '<div class="x">\n', "</div>\n"


@pytest.fixture
def run(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("FASTEDIT_MODEL_PATH", str(tmp_path / "no-model"))

    def command(text, *arguments):
        path = tmp_path / "a.md"
        path.write_text(text)
        monkeypatch.setattr("sys.argv", ["fastedit", arguments[0], str(path), *arguments[1:]])
        code = 0
        try:
            cli.main()
        except SystemExit as stopped:
            code = stopped.code
        return code, path.read_text(), capsys.readouterr().err

    return command


def _ends(text):
    lines = text.split("\n")
    return {n.name: (lines[n.line_end - 1], lines[n.insert_line - 1]) for n in get_ast_map_from_source(text, "a.md", "markdown")}


def test_an_opening_tag_above_the_next_section(run):
    rest = f"{OPEN}\n{B}\n{CLOSE}"
    source = f"{A}\n{rest}"
    for how in (("edit", "--after", "A", "--snippet", NEW), ("batch-edit", "--edits", json.dumps([{"after": "A", "snippet": NEW}]))):
        assert run(source, *how)[:2] == (0, f"{A}\n{NEW}\n{rest}")
    assert run(source, "delete", "A", "--force")[:2] == (0, rest)
    assert run(source, "edit", "--replace", "A", "--snippet", "## A\n\nfresh\n")[:2] == (0, f"## A\n\nfresh\n\n{rest}")
    assert run(source, "move", "A", "--after", "B")[:2] == (0, f"{rest}\n{A}")


def test_each_section_in_its_own_details(run):
    """The space between two sections holds the end of one block and the start of the next."""
    first, second = DETAILS.format("a"), DETAILS.format("b")
    source = f"{first}{A}\n</details>\n\n{second}{B}\n</details>\n"
    assert run(source, "delete", "A", "--force")[:2] == (0, f"{first}</details>\n\n{second}{B}\n</details>\n")
    assert run(source, "edit", "--after", "A", "--snippet", NEW)[:2] == (0, f"{first}{A}\n</details>\n\n{NEW}\n{second}{B}\n</details>\n")
    assert run(source, "edit", "--after", "B", "--snippet", NEW)[:2] == (0, f"{source}\n{NEW}")
    assert run(source, "move", "A", "--after", "B")[:2] == (0, f"{first}</details>\n\n{second}{B}\n</details>\n\n{A}")


@pytest.mark.parametrize(("source", "last", "insert"), [
    (f"{A}\n{OPEN}\n<!-- m -->\n<a id=\"b\"></a>\n{B}\n{CLOSE}", "text a", "text a"),
    (f"{A}\n<!-- box -->\n{OPEN}\n{B}\n{CLOSE}", "text a", "text a"),
    (f"{A}\n{OPEN}\n{B}\n## C\n\n{CLOSE}", "text a", "text a"),
    (f"{OPEN}\n{A}\n{CLOSE}", "text a", "</div>"),
    (f"{OPEN}\n{A}\n### A1\n\nx\n\n{CLOSE}\n{B}", "x", "</div>"),
], ids=["comment and anchor below", "comment above", "around two sections", "end of the file", "sub section"])
def test_where_a_section_ends(source, last, insert):
    assert _ends(source)["A"] == (last, insert)


@pytest.mark.parametrize(("source", "last"), [
    (f"{A}\n{OPEN}\n{B}", '<div class="x">'),
    (f"{A}\n<explain WHY this changes>\n\n{B}", "<explain WHY this changes>"),
    (f"{A}\n{OPEN}\nx\n\n{CLOSE}\n{B}", "</div>"),
    (f"{A}\n- item\n\n  {OPEN}\n  x\n\n  {CLOSE}\n{B}", "  </div>"),
    (f"{OPEN}\n{A}\n- item\n\n  x\n\n  {CLOSE}\n{B}", "  </div>"),
    (f"{OPEN}\n{A}\n> x\n>\n> {CLOSE}\n{B}", "> </div>"),
    (f"{A}\n```html\n<div>\n```\n\n{B}\n{CLOSE}", "```"),
    (f"{A}\n<br>\n\n{B}\n</br>\n", "<br>"),
    (f"{OPEN}\n{A}\n{CLOSE}\nmore\n\n<b></b>\n\n{B}", "<b></b>"),
    (f"{OPEN}\n<p>\n\n{A}\n</p>\n\nmore\n\n{CLOSE}\n<x>\ny\n</x>\n", "</x>"),
    (f"{A}\n<script>\nlet x = '<div>'\n</script>\n\n{B}\n{CLOSE}", "</script>"),
    (f"{A}\n<!-- <div> -->\n<b></b>\n\n{B}\n{CLOSE}", "<b></b>"),
], ids=["no partner", "placeholder", "whole pair", "list", "end in a list", "end in a quote", "code", "never closed", "tags of its own below text", "closing tags below text", "script", "comment"])
def test_what_stays_in_the_section(source, last):
    """As before: these tags share no pair with another section, or the pairs cannot be kept whole."""
    assert _ends(source)["A"] == (last, last)


def test_text_between_two_blocks(run):
    """The pairs cannot be kept whole, so a delete takes both tags as before. A new section still goes above the second block."""
    first, second = f"{OPEN}\n{A}\n{CLOSE}\nmore\n", f"{OPEN}\n{B}\n{CLOSE}"
    assert _ends(f"{first}\n{second}")["A"] == ('<div class="x">', "more")
    assert run(f"{first}\n{second}", "edit", "--after", "A", "--snippet", NEW)[:2] == (0, f"{first}\n{NEW}\n{second}")


def test_text_in_one_block_with_the_closing_tag(run):
    source = f"{OPEN}\n{A}\n<p>Only in A</p>\n{CLOSE}"
    assert run(source, "delete", "A", "--force")[:2] == (0, f"{OPEN}\n{CLOSE}")
    assert run(f"{source}\n{B}", "move", "A", "--after", "B")[:2] == (0, f"{OPEN}\n{CLOSE}\n{B}\n{A}\n<p>Only in A</p>\n")
    assert _ends(f"{OPEN}\n{A}\n<p>Only\nin A</p></div>\n")["A"] == ("in A</p></div>", "in A</p></div>")


def test_closing_and_opening_tag_in_one_block(run):
    first, second = f"{DETAILS.format('a')}{A}\n</details>\n", f"{DETAILS.format('b')}{B}\n</details>\n"
    assert run(first + second, "edit", "--after", "A", "--snippet", NEW)[:2] == (0, f"{first}\n{NEW}\n{second}")
    assert run(first + second, "delete", "A", "--force")[:2] == (0, f"{DETAILS.format('a')}</details>\n{second}")
    line = first.rstrip("\n") + second
    assert run(line, "delete", "A", "--force")[:2] == (0, f"{DETAILS.format('a')}</details>{second}")


@pytest.mark.parametrize("inner", ["\n\nx\n\n", "\n"])
def test_one_line_closes_a_tag_of_the_section_too(inner):
    source = f"{OPEN}\n{A}\n<section>{inner}</section></div>\n\n{B}"
    assert _ends(source)["A"] == ("</section></div>", "</section></div>")
    source = f"{A}\n<section>{inner}</section><div>\n\n{B}\n</div>\n"
    assert _ends(source)["A"] == ("</section><div>", "</section><div>")


@pytest.mark.parametrize("mark", ['<a id="b"></a>', "<!-- about B -->"])
def test_a_mark_right_below_the_closing_tag(run, mark):
    source = f"{OPEN}\n{A}\n</div>\n{mark}\n\n{B}"
    assert run(source, "delete", "A", "--force")[:2] == (0, f"{OPEN}\n</div>\n{mark}\n\n{B}")
    assert _ends(source)["A"] == ("text a", "</div>")


def test_the_line_that_opens_has_another_tag(run):
    """Its partner stands below it and goes with the block."""
    second = f"<details><summary>\nB\n</summary>\n\n{B}\n</details>\n"
    assert run(f"{A}\n{second}", "delete", "A", "--force")[:2] == (0, second)
    assert run(f"{A}\n{second}", "edit", "--after", "A", "--snippet", NEW)[:2] == (0, f"{A}\n{NEW}\n{second}")


def test_a_long_block_is_read_once():
    """The line of each tag was counted from the start of its block, which took 9 seconds for 20,000 rows."""
    from fastedit.inference.surroundings import Surroundings

    class Counting(bytes):
        searched = 0

        def count(self, what, start, end):
            Counting.searched += end - start
            return super().count(what, start, end)

    around = Surroundings(f"{A}\n<table>\n" + "<tr>\n<td>x</td>\n</tr>\n" * 200 + f"</table>\n\n{B}", "markdown")
    around._bytes = Counting(around._bytes)
    assert len(around._pairs) == 402
    assert Counting.searched <= len(around._bytes)


@pytest.mark.parametrize("last", ["</div> <!-- end of x -->", "<!-- end of x --></div>"])
def test_a_comment_on_the_line_of_the_closing_tag(run, last):
    source = f"{OPEN}\n{A}\n{last}\n\n{B}"
    assert run(source, "delete", "A", "--force")[:2] == (0, f"{OPEN}\n{last}\n\n{B}")
    assert _ends(source)["A"] == ("text a", last)


def test_html_between_the_tags_goes_with_the_section(run):
    source = f"{OPEN}\n{A}\n{CLOSE}\n<p>more</p>\n\n{OPEN}\n{B}\n{CLOSE}"
    assert _ends(source)["A"] == ('<div class="x">', "<p>more</p>")


def test_a_tag_behind_a_comment(run):
    source = f"<!-- box --><div>\n\n{A}\n{CLOSE}"
    assert run(source, "delete", "A", "--force")[:2] == (0, f"<!-- box --><div>\n\n{CLOSE}")


@pytest.mark.parametrize("command", [("delete", "A", "--force"), ("move", "A", "--after", "B")])
def test_the_answer_names_the_tags_that_stay(tmp_path, monkeypatch, capsys, command):
    path = tmp_path / "a.md"
    path.write_text(f"{OPEN}\n{A}\n{CLOSE}\n{B}")
    monkeypatch.setattr("sys.argv", ["fastedit", command[0], str(path), *command[1:]])
    cli.main()
    assert "The tags around it stay, line 7 of the old file closes them." in capsys.readouterr().out


def test_many_tags_are_read_once(monkeypatch):
    """The search for a closing tag in the whole file once ran again for every section."""
    from functools import cached_property

    from fastedit.inference.surroundings import Surroundings

    reads, read = [], Surroundings.__dict__["_pairs"].func
    counting = cached_property(lambda self: (reads.append(1), read(self))[1])
    counting.__set_name__(Surroundings, "_pairs")
    monkeypatch.setattr(Surroundings, "_pairs", counting)
    for text in (f"{OPEN}\n{A}\n{CLOSE}\n" * 50, A * 50 + "<b></b>\n"):
        reads.clear()
        assert len(get_ast_map_from_source(text, "a.md", "markdown")) == 50
        assert len(reads) == 1
