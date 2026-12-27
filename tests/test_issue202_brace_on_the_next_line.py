"""Issue 202: a head of several lines is no place that the caller gave for new lines."""
import pytest

from fastedit.inference.chunked_merge import chunked_merge

HEADS = {
    "javascript": ("a.js", "class C {\n    a(x)\n    {\n        old();\n        two();\n    }\n}\n", "init(x)\n{\n    fresh();\n}\n"),
    "java": ("a.java", "class C {\n    @Override\n    int a(int x) {\n        old();\n        two();\n    }\n}\n", "fresh();\n"),
    "c": ("a.c", "int a(\n    int x,\n    int y\n) {\n    old();\n    two();\n}\n", "if (x) {\n    fresh();\n}\n"),
}


def _seen(*arguments, **options):
    calls = []

    def model(chunk, snippet, _language):
        calls.append(chunk)
        raise ValueError("asked")

    try:
        return chunked_merge(*arguments[:3], model, **options).merged_code, calls
    except ValueError as error:
        return str(error), calls


@pytest.mark.parametrize("indent", [0, 4, 8])
@pytest.mark.parametrize("language", HEADS)
def test_new_lines_alone_are_not_put_above_the_old_body(language, indent):
    """They were, with a success message. With a head of one line the model has always been asked."""
    name, source, snippet = HEADS[language]
    snippet = "".join(" " * indent + line for line in snippet.splitlines(True))
    answer, calls = _seen(source, snippet, name, language=language, replace="a")
    assert (answer, len(calls)) == ("asked", 1)


@pytest.mark.parametrize("language", HEADS)
def test_a_marker_or_an_old_line_still_gives_the_place(language):
    name, source, _snippet = HEADS[language]
    lead = next(line for line in source.splitlines() if "old" in line).partition("old")[0]
    for lines in (["fresh();", "// ... existing code ..."], ["old();", "fresh();", "// ... existing code ..."]):
        snippet = "".join(f"{lead}{line}\n" for line in lines)
        answer, calls = _seen(source, snippet, name, language=language, replace="a")
        assert calls == []
        assert answer.count("fresh();") == answer.count("old();") == answer.count("two();") == 1
        assert (answer.index("fresh();") < answer.index("old();")) is (lines[0] == "fresh();")
