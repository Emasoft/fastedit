"""Issue 240: a pair of tags that reaches across the end of a Markdown section stays whole when the section is edited."""
import json
import sys

import pytest

from fastedit import cli
from fastedit.data_gen.ast_analyzer import parse_code
from fastedit.inference.ast_utils import get_ast_map_from_source
from fastedit.inference.symbols import move_symbol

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


def test_one_line_closes_a_tag_of_the_section_too(run):
    """With a text between them the two tags of the section cannot stay, so the line goes with it."""
    source = f"{OPEN}\n{A}\n<section>\n\nx\n\n</section></div>\n\n{B}"
    assert _ends(source)["A"] == ("</section></div>", "</section></div>")
    source = f"{A}\n<section>\n\nx\n\n</section><div>\n\n{B}\n</div>\n"
    assert _ends(source)["A"] == ("</section><div>", "</section><div>")
    empty = f"<section>\n</section></div>\n\n{B}"
    assert run(f"{OPEN}\n{A}\n{empty}", "delete", "A", "--force")[:2] == (0, f"{OPEN}\n{empty}")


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


@pytest.mark.parametrize("line", ["<p>Only in A</p><div>", "<p>Only in A</p></div><div>", "<img src='a.png'><div>", "<!-- c --><progress></progress><div>", "<ul><li></li></ul><div>"])
def test_content_before_the_opening_tag_is_not_left_behind(run, line):
    before = f"{OPEN}\n" if "</div>" in line else ""
    assert run(f"{before}{A}\n{line}\n\n{B}\n{CLOSE}", "delete", "A", "--force")[:2] == (0, f"{before}{B}\n{CLOSE}")


@pytest.mark.parametrize(("text", "last"), [
    (f"<x-box>\n\n{A.rstrip()}\n</x-box>\n\n{B}", "text a"),
    (f"{A.rstrip()}\n<x-box>\n\n{B}\n</x-box>\n", "text a"),
    (f"{A}\n<br><div>\n\n{B}\n{CLOSE}", "text a"),
    (f"{OPEN}\n{A}\nUse `</div>` here\n\n{B}\n{CLOSE}", "Use `</div>` here"),
    (f"{OPEN}\n{A}\nUse \\</div> here\n\n{B}\n{CLOSE}", "Use \\</div> here"),
    (f"{A}\n{OPEN}\nplain\n\n{B}\n{CLOSE}", '<div class="x">\n\nplain'),
], ids=["closes below a text", "opens below a text", "behind a line break", "code", "escaped", "text in the next block"])
def test_tags_in_a_paragraph(text, last):
    assert _ends(text)["A"][0] == last.rsplit("\n", 1)[-1]


def test_a_comment_over_several_lines_before_the_tag(run):
    second = f"<!-- a\n\nb --> <div>\n\n{B}\n{CLOSE}"
    assert run(f"{A}\n{second}", "delete", "A", "--force")[:2] == (0, second)


def test_a_comment_and_a_tag_right_above_the_heading(run):
    """They go with the section when the partner does, and stay when that stays."""
    line = "<!-- c --><table>\n"
    assert run(f"{A}\n{line}{B}\n</table>\n\nmore\n", "delete", "B", "--force")[:2] == (0, A)
    assert run(f"{A}\n{line}{B}\n</table>\n", "delete", "B", "--force")[:2] == (0, f"{A}\n{line}</table>\n")


def test_a_new_section_does_not_go_into_a_pair_on_the_line_of_the_closing_tag(run):
    source = f"{OPEN}\n{A}\n</div><table>\n\n</table>\n"
    assert run(source, "edit", "--after", "A", "--snippet", NEW)[:2] == (0, f"{source}\n{NEW}")


def test_a_long_block_takes_time_in_proportion():
    """The line of each tag was counted from the start of its block, which took 9 seconds for 20,000 rows."""
    from fastedit.inference import html_pairs

    class Counting(bytes):
        read = 0

        def __getitem__(self, part):
            found = super().__getitem__(part)
            if isinstance(part, slice):
                Counting.read += len(found)
            return found

    text = f"{A}\n<table>\n" + "<tr>\n<td>x</td>\n</tr>\n" * 200 + f"</table>\n\n{B}"
    root = parse_code(text, "markdown").root_node
    pairs = html_pairs.TagPairs(Counting(text.encode()), text.split("\n"), root, "markdown")
    assert len(pairs._tags) == 402
    assert Counting.read <= 2 * len(text)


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


def test_the_tags_are_read_once(monkeypatch):
    """The search for a closing tag in the whole file once ran again for every section."""
    from fastedit.inference import surroundings

    reads, read = [], surroundings.TagPairs
    monkeypatch.setattr(surroundings, "TagPairs", lambda *arguments: (reads.append(1), read(*arguments))[1])
    for text in (f"{OPEN}\n{A}\n{CLOSE}\n" * 50, A * 50 + "<b></b>\n"):
        reads.clear()
        assert len(get_ast_map_from_source(text, "a.md", "markdown")) == 50
        assert len(reads) == 1


MARKERS = [("BEGIN step 1.1", "END step 1.1"), ("BEGIN tool 5 block", "END tool block"), ("x:start", "x:end"), ("BEGIN A.B C.MD V1 BLOCK", "END A.B C.MD BLOCK"), ("Begin section: One", "End section: One"), ("X_START", "X_END"), ("x", "/x"), ("x: rules", "/x"), ("a:b-start - do not edit", "a:b-end"), ("BEGIN docs/a.md", "END docs/a.md"), ("docs/a.md", "/docs/a.md"), ("START x made by y", "END x made by y, keep it"), ("BEGIN x: do not edit", "END x")]


@pytest.mark.parametrize(("start", "end"), MARKERS)
def test_start_and_end_comments_are_a_pair(run, start, end):
    """A tool replaces what stands between them, so both stay and a new section goes below the second."""
    start, end = f"<!-- {start} -->\n", f"<!-- {end} -->\n"
    for gap in ("\n", ""):
        source = f"{start}\n{A}{gap}{end}\n{B}"
        assert run(source, "delete", "A", "--force")[:2] == (0, f"{start}\n{end}\n{B}")
        assert run(source, "edit", "--after", "A", "--snippet", NEW)[:2] == (0, f"{start}\n{A}{gap}{end}\n{NEW}\n{B}")
    source = f"{start}\n{A}\n{end}<a id=\"b\"></a>\n{B}"
    assert run(source, "delete", "B", "--force")[1].rstrip("\n") == f"{start}\n{A}\n{end}".rstrip("\n")
    inside = f"{A}\n{start}\nx\n\n{end}\n{B}"
    assert run(inside, "delete", "A", "--force")[:2] == (0, B)


@pytest.mark.parametrize(("start", "end"), [("x:start", "y:end"), ("note", "x:end"), ("x:start", "x:start"), ("the start of it", "the end of it is open"), ("Begin section: One", "End section: Two"), ("x is a note", "/x"), ("BEGIN docs/a.md", "END docs/b.md"), ("docs/a:start", "docs/b:end"), ("docs/a", "/docs/b"), ("BEGIN x#1", "END x#2"), ("BEGIN step 1", "END step 2"), ("BEGIN step 1.1", "END step 1.2"), ("BEGIN step v1", "END step v2"), ("BEGIN section: Getting Started", "END section: Getting Help")])
def test_comments_that_are_no_pair(start, end):
    assert _ends(f"<!-- {start} -->\n\n{A}\n<!-- {end} -->\n\n{B}")["A"] == ("text a", "text a")


def test_markers_that_touch_the_heading(run):
    """The form of issue 215: both markers stay when the section between them goes, as tags do."""
    start, end = "<!-- x:start -->\n", "<!-- x:end -->\n"
    assert run(f"{A}\n{start}{B}\n{end}", "delete", "B", "--force")[:2] == (0, f"{A}\n{start}{end}")
    assert run(f"{A}\n{start}{B}{end}", "delete", "A", "--force")[:2] == (0, f"{start}{B}{end}")


@pytest.mark.parametrize("line", ["<p>Only in A</p>", "<img src='a.png'>", "<div>Only in A</div>"])
def test_content_in_a_block_that_goes_on_is_not_left_behind(run, line):
    """Only a summary stays with the block: it is about all of it. The rest was written above the next heading."""
    assert run(f"{A}\n<div>\n{line}\n\n{B}\n{CLOSE}", "delete", "A", "--force")[:2] == (0, f"{B}\n{CLOSE}")


@pytest.mark.parametrize("text", ["Use the <summary> tag.", "<p>Use <summary> here</p>"])
def test_a_text_about_the_summary_tag(text):
    """It is never closed, and what stands further down in the file is no summary."""
    assert _ends(f"# T\n\n{text}\n\n{A}\n<div>\n<p>Only in A</p>\n\n{B}\n{CLOSE}")["A"][0] == "<p>Only in A</p>"


@pytest.mark.parametrize("summary", ["Using List<String>", "cmd <file>", "a\n<b>b</b>\nc", "\n\n**B** and more\n\n", "\n\n<b>B</b>\n\n", "\n\nSome **bold** title", "\n\n<b>B</b> and"])
def test_a_placeholder_in_a_summary(run, summary):
    second = f"<details>\n<summary>{summary}</summary>\n\n{B}\n</details>\n"
    assert run(f"{A}\n{second}", "delete", "A", "--force")[:2] == (0, second)


def test_content_beside_a_summary_with_blank_lines(run):
    block = "<details>\n{}<summary>\n\n**B**\n\n</summary>\n{}\n"
    for before, after in (("<p>Only in A</p>\n", ""), ("", "<p>Only in A</p>\n"), ("", "\nOnly in A\n"), ("", "<b></b> Only in A\n")):
        assert "Only in A" not in run(f"{A}\n{block.format(before, after)}{B}\n</details>\n", "delete", "A", "--force")[1]


def test_content_behind_the_end_of_a_summary(run):
    source = f"{A}\n<details>\n<summary>\n\n**B**\n\nmore</summary> Only in A\n\n{B}\n</details>\n"
    assert "Only in A" not in run(source, "delete", "A", "--force")[1]


@pytest.mark.parametrize("tag", ["div", "details"])
def test_another_tag_that_opens_on_the_line_of_the_summary(run, tag):
    source = f"{A}\n<section>\n<{tag}><summary>\n\n**B**\n\n</summary> Only in A </{tag}>\n\n{B}\n</section>\n"
    assert run(source, "delete", "A", "--force")[:2] == (0, f"{B}\n</section>\n")


@pytest.mark.parametrize(("one", "two"), [("section: One", "section: Two"), ("step 3", "step 1.1")])
def test_the_start_marker_of_another_part_stays(run, one, two):
    """Content behind the end marker keeps the end of the section down there, so that marker goes with it."""
    rest = f"<!-- BEGIN {two} -->\n\n{B}\n<!-- END {two} -->\n"
    source = f"<!-- BEGIN {one} -->\n\n{A}\n<!-- END {one} --> **more**\n\n{rest}"
    assert run(source, "delete", "A", "--force")[:2] == (0, f"<!-- BEGIN {one} -->\n\n{rest}")


@pytest.mark.parametrize("shape", ["starts above, ends in order", "starts above, ends reversed", "starts in the section", "tags above", "tags with text", "starts in a summary"])
def test_the_work_grows_evenly(shape):
    """Counted in executed lines, so a busy machine does not matter: for each row all open tags were counted again once."""
    from fastedit.inference import html_pairs

    def work(many):
        numbers = range(many)
        starts, ends = [f"<!-- BEGIN step {n} -->\n" for n in numbers], [f"<!-- END step {n} -->\n" for n in numbers]
        source = "\n".join({
            "starts above, ends in order": [*starts, A, *ends, B],
            "starts above, ends reversed": [*starts, A, *ends[::-1], B],
            "starts in the section": [A, *starts, B, *ends[::-1]],
            "tags with text": [A, *["<div>\n\nx\n"] * many, B, *["</div>\n"] * many],
            "starts in a summary": [A, "<summary>\n", *starts, "x\n\n</summary>\n", B, *ends[::-1]],
            "tags above": [*["<div>\n"] * many, A, *["</div>\n"] * many, B],
        }[shape])
        lines = 0

        def count(frame, event, _):
            nonlocal lines
            if frame.f_code.co_filename != html_pairs.__file__:
                return None
            lines += event == "line"
            return count

        before = sys.gettrace()
        sys.settrace(count)
        try:
            get_ast_map_from_source(source, "a.md", "markdown")
        finally:
            sys.settrace(before)
        return lines

    assert work(800) < 2.5 * work(400)


@pytest.mark.parametrize(("start", "end"), [("<div>", "</div>"), ("<!-- x:start -->", "<!-- x:end -->")])
@pytest.mark.parametrize("rest", ["", "\n## C\n\ntext c\n"])
@pytest.mark.parametrize("line_end", ["\n", "\r\n"])
def test_a_section_that_moves_below_a_closing_tag(tmp_path, start, end, rest, line_end):
    """The gap of the old place was copied, and without one the heading stood right below the tag: no heading then (issue #246)."""
    path = tmp_path / "a.md"
    path.write_bytes(f"{A}{start}\n\n{B}\n{end}\n{rest}".replace("\n", line_end).encode())
    expected = f"{start}\n\n{B}\n{end}\n\n{A}{rest}".replace("\n", line_end)
    assert move_symbol(str(path), "A", "B").merged_code == expected
