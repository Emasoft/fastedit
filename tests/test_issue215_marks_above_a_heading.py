"""Issue 215: a comment or an anchor right above a Markdown heading belongs to that heading."""
import json

import pytest

from fastedit import cli

NEW = "## New\n\ntext new\n"
MARKS = {
    "one line": "<!-- tool:start -->\n", "several lines": "<!--\ntool:start\n\nkeep\n-->\n", "two": "<!-- a -->\n<!-- tool:start -->\n",
    "says end inside": "<!-- the end of the list is open -->\n", "link definition": "[//]: # (tool:start)\n", "comment as a link": "[comment]: <> (tool:start)\n",
    "anchor": '<a id="two"></a>\n', "anchor with quotes": '<a id="two" title="a > b"></a>\n', "anchor with a name": '<a name="two"></a>\n', "comment and tag": '<!-- box --><div>\n', "comment and quotes": '<!-- box --><span title="a > b"></span>\n', "comment and anchor": '<!-- TOC --><a name="two"></a>\n',
}
RIGHT_BELOW_TEXT = ("one line", "several lines", "two", "says end inside", "comment and anchor", "comment and tag", "comment and quotes")  # the others are a part of the paragraph there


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


def _parts(mark):
    return "# Title\n\n", "## One\n\ntext one\n", f"{mark}## Two\n\ntext two\n<!-- last -->\n"


CASES = [(name, gap) for name in MARKS for gap in ("\n", "") if gap or name in RIGHT_BELOW_TEXT]


@pytest.mark.parametrize(("name", "gap"), CASES)
@pytest.mark.parametrize("command", ["edit", "batch-edit"])
def test_a_new_section_goes_above_the_mark(run, command, name, gap):
    title, one, two = _parts(MARKS[name])
    how = ("--after", "One", "--snippet", NEW) if command == "edit" else ("--edits", json.dumps([{"after": "One", "snippet": NEW}]))
    code, now, said = run(title + one + gap + two, command, *how)
    assert (code, now) == (0, f"{title}{one}\n{NEW}\n{two}"), said


@pytest.mark.parametrize(("name", "gap"), CASES)
def test_the_mark_stays_when_the_section_above_goes(run, name, gap):
    title, one, two = _parts(MARKS[name])
    assert run(title + one + gap + two, "delete", "One", "--force")[:2] == (0, title + two)
    code, now, said = run(title + one + gap + two, "edit", "--replace", "One", "--snippet", "## One\n\nfresh\n\ntext one\n")
    assert (code, now.endswith(two), "fresh" in now) == (0, True, True), said


@pytest.mark.parametrize("name", MARKS)
def test_the_mark_goes_with_its_heading(run, name):
    title, one, two = _parts(MARKS[name])
    assert run(title + one + "\n" + two, "delete", "Two", "--force")[:2] == (0, title + one)


@pytest.mark.parametrize("mark", ["<!-- tool:end -->\n", "<!-- END tool -->\n", "<!-- /tool -->\n"])
@pytest.mark.parametrize(("above", "below"), [("\n", "\n"), ("\n", ""), ("", "")])
def test_an_end_marker_stays_when_the_section_above_goes(run, mark, above, below):
    """The start marker stands above the section and stays too."""
    start, rest = "# Title\n\n<!-- tool:start -->\n\n", f"{mark}{below}## Two\n\ntext two\n"
    assert run(f"{start}## One\n\ntext one\n{above}{rest}", "delete", "One", "--force")[:2] == (0, start + rest)


def test_an_end_marker_right_below_the_text_goes_with_it(run):
    """With a blank line below it, it is the last line of the section, like any comment there. Without its start it is no pair."""
    source = "# Title\n\n<!-- start -->\n\n## One\n\ntext one\n<!-- tool:end -->\n\n## Two\n\ntext two\n"
    assert run(source, "delete", "One", "--force")[:2] == (0, "# Title\n\n<!-- start -->\n\n## Two\n\ntext two\n")


@pytest.mark.parametrize("link", ["[Back][top]", "[top]", "[TOP][]", "the [top]: a link", "[Back][top](note)", "[a][][top](x)", "[![x](y.png)][top](note)", "[![x](y.png)][top]", "[a\nb][ Top ]"])
@pytest.mark.parametrize("definition", ["[top]: #\n", "[top]: <>\n", '[top]: # "Up"\n'])
def test_a_definition_that_a_link_uses_is_no_comment(run, link, definition):
    title, one, two = "# Title\n\n", f"## One\n\nSee {link}.\n\n", "## Two\n\ntext two\n"
    assert run(title + one + definition + two, "delete", "Two", "--force")[:2] == (0, title + one + definition)


def test_the_label_of_a_used_definition_in_another_case(run):
    title, one, two = "# Title\n\n", "## One\n\n[Back][übersicht]\n\n[Übersicht]: #\n", "## Two\n\ntext two\n"
    assert run(title + one + two, "delete", "Two", "--force")[:2] == (0, title + one)


@pytest.mark.parametrize("sample", ["- item\n\n    [//]: # (x)\n", "> [//]: # (x)\n", "- [//]: # (x)\n", "Write `[//]: # (x)` above it.\n", "```\n[//]: # (x)\n```\n", "    [//]: <> (x)\n"])
def test_a_comment_as_a_link_elsewhere_is_no_link(run, sample):
    title, one, two = f"# Title\n\n{sample}\n", "## One\n\ntext one\n\n", "[//]: # (tool:start)\n## Two\n\ntext two\n"
    assert run(title + one + two, "delete", "One", "--force")[:2] == (0, title + two)


@pytest.mark.parametrize("link", ["[comment](https://example.com)", '[Comment](a_(b) "title")', "[comment][other]", "[comment][not defined]", "[comment]()"])
def test_the_text_of_a_link_is_not_its_label(run, link):
    """GitHub issue 239: such a link uses no definition of that name, so the comment stays one."""
    title, one, two = "# Title\n\n", f"## One\n\nSee {link}.\n\n[other]: https://example.com\n\n", "[comment]: <> (tool:start)\n## Two\n\ntext two\n"
    assert run(title + one + two, "delete", "One", "--force")[:2] == (0, title + two)


@pytest.mark.parametrize("line", ["<!-- note --><p>Only in One</p>\n", "<!-- logo --><img src='a.png'>\n", "<!-- a --><hr>\n", "<!-- a --><input>\n", "<!-- a --><video src='a.mp4'></video>\n", "<!-- a --><meter></meter>\n", "<!-- a -->&nbsp;\n", "<!-- a\nb --> Only in One\n", "<!-- note --><p>Only in One</p></div>\n"])
@pytest.mark.parametrize("gap", ["\n", ""])
def test_text_behind_a_comment_belongs_to_the_section(run, line, gap):
    """GitHub issue 242: a block that starts with a comment was taken for one, also with text behind it."""
    title, one, two = "# Title\n\n", "## One\n\ntext one\n\n", "## Two\n\ntext two\n"
    assert run(title + one + line + gap + two, "delete", "One", "--force")[:2] == (0, title + two)
    assert run(title + one + line + gap + two, "delete", "Two", "--force")[1].rstrip("\n") == (title + one + line).rstrip("\n")


@pytest.mark.parametrize("last", ["<!-- tool:start -->\n", "text <a id='x'></a>\n", "[two]: https://example.com\n", "```\n<!-- tool:start -->\n```\n"])
def test_what_belongs_to_the_section(run, last):
    """A comment below the text with a blank line under it, an anchor in a sentence, a link that is used, and code."""
    source = f"# Title\n\n## One\n\ntext one\n{'' if last.startswith('<') else chr(10)}{last}\n## Two\n\ntext two\n"
    assert run(source, "delete", "One", "--force")[:2] == (0, "# Title\n\n## Two\n\ntext two\n")
