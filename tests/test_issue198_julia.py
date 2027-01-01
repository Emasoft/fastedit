"""Issue 198: the functions, macros and types of a Julia file are symbols."""
import sys

import pytest

from fastedit import cli
from fastedit.inference.ast_utils import get_ast_map_from_source

JULIA = '''module M
"""
    alpha(x)

Doc.
"""
function alpha(x::T)::Int where T
    old(x)
end

"One line."
beta(x) = x + 1
Base.show(io, s::S) = 1
function Base.push!(q::S, x)
end

struct S{T} <: A
    a::Int
    S(a) = new(a)
end

macro m(x)
end
abstract type A end
@inline delta(x) = 4

function gamma end
(s::S)(x) = 2
v = 3
v[1] = 2
@test mean(y) ≈ 0 atol=0.2
@eval Base.$f(x) = 1
end
'''


@pytest.fixture
def run(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("FASTEDIT_MODEL_PATH", str(tmp_path / "no-model"))

    def command(text, *arguments):
        path = tmp_path / "a.jl"
        path.write_text(text)
        monkeypatch.setattr("sys.argv", ["fastedit", arguments[0], str(path), *arguments[1:]])
        code = 0
        try:
            cli.main()
        except SystemExit as stopped:
            code = stopped.code
        return code, path.read_text(), capsys.readouterr().err

    return command


def test_the_symbols_of_a_julia_file():
    """`function gamma end` only announces a name, `(s::S)(x)` has none, `Base.$f` stands for several, and the others are no functions."""
    nodes = get_ast_map_from_source(JULIA, "a.jl", "julia")
    assert [(f"{n.parent}.{n.name}" if n.parent else n.name, n.kind, n.line_start, n.line_end) for n in nodes] == [
        ("alpha", "function", 7, 9), ("beta", "function", 12, 12), ("Base.show", "function", 13, 13), ("Base.push!", "function", 14, 15),
        ("S", "class", 17, 20), ("S.S", "method", 19, 19), ("@m", "function", 22, 23), ("A", "class", 24, 24), ("delta", "function", 25, 25),
    ]


@pytest.mark.parametrize("name", ["alpha", "beta"])
def test_the_text_above_a_function_goes_with_it(run, name):
    """It would document the next function."""
    code, now, _said = run(JULIA, "delete", name, "--force")
    gone = {"alpha": JULIA[JULIA.index('"""'):JULIA.index('"One')], "beta": '"One line."\nbeta(x) = x + 1\n'}[name]
    assert (code, now) == (0, JULIA.replace(gone, ""))


@pytest.mark.parametrize(("name", "old", "new"), [
    ("alpha", "function alpha(x::T)::Int where T\n    old(x)\nend\n", "function alpha(x::T)::Int where T\n    fresh(x)\nend\n"),
    ("Base.show", "Base.show(io, s::S) = 1\n", "Base.show(io, s::S) = 2\n"), ("@m", "macro m(x)\nend\n", "macro m(x)\n    x\nend\n"),
])
def test_a_function_is_replaced(run, name, old, new):
    assert run(JULIA, "edit", "--replace", name, "--snippet", new)[:2] == (0, JULIA.replace(old, new))


def test_a_function_goes_below_another_one(run):
    code, now, _said = run(JULIA, "edit", "--after", "alpha", "--snippet", "function two()\n    2\nend\n")
    assert (code, now) == (0, JULIA.replace('"One line."', 'function two()\n    2\nend\n\n"One line."'))


def test_functions_of_one_name_are_refused_with_their_lines(run):
    text = "f(x::Int) = 1\n\nf(x::String) = 2\n"
    code, now, said = run(text, "delete", "f", "--force")
    assert (code, now) == (1, text)
    assert "L1-1, L3-3" in said


def test_a_broken_line_is_refused(run):
    assert run(JULIA, "edit", "--lines", "8:8", "--snippet", "    old(x")[:2] == (1, JULIA)


NEW = "function alpha(x::T)::Int where T\n    fresh(x)\nend\n"


@pytest.mark.parametrize("doc", ['"""\n    alpha(x)\n\nNew.\n"""\n', '"New."\n'])
def test_a_new_text_above_a_function_takes_the_place_of_the_old_one(run, doc):
    old = JULIA[JULIA.index('"""'):JULIA.index('\n"One')]
    assert run(JULIA, "edit", "--replace", "alpha", "--snippet", doc + NEW)[:2] == (0, JULIA.replace(old, doc + NEW))


def test_without_a_new_text_the_old_one_stays(run):
    old = JULIA[JULIA.index("function alpha"):JULIA.index('\n"One')]
    assert run(JULIA, "edit", "--replace", "alpha", "--snippet", NEW)[:2] == (0, JULIA.replace(old, NEW))


@pytest.mark.parametrize("name", ["Base.push!", "S", "@m"])
def test_a_definition_without_a_text_gets_one(run, name):
    start = {"Base.push!": "function Base.push!", "S": "struct S", "@m": "macro m"}[name]
    whole = JULIA[JULIA.index(start):]
    whole = whole[:whole.index("\nend\n") + 5]
    assert run(JULIA, "edit", "--replace", name, "--snippet", '"New."\n' + whole)[:2] == (0, JULIA.replace(whole, '"New."\n' + whole))


@pytest.mark.parametrize("definition", [
    "@inline alpha(x) = {}\n", "Base.@propagate_inbounds function alpha(x)\n    {}\nend\n",
    "@inline @fastmath function alpha(x)\n    {}\nend\n",
])
def test_a_new_text_above_a_function_behind_a_macro(run, definition):
    before, after = "beta() = 1\n\n", "\ngamma() = 2\n"
    source = before + '"""\nOld.\n"""\n' + definition.format(1) + after
    snippet = '"""\nNew.\n"""\n' + definition.format(2)
    assert run(source, "edit", "--replace", "alpha", "--snippet", snippet)[:2] == (0, before + snippet + after)


def test_the_first_definition_of_a_file_gets_a_text(run):
    snippet = '"New."\nalpha() = 2\n'
    assert run("alpha() = 1\n\nbeta() = 1\n", "edit", "--replace", "alpha", "--snippet", snippet)[:2] == (
        0, snippet + "\nbeta() = 1\n")


# Valid since Julia 1.8, but the grammar does not know a `const` field and lets the type end with the function below it.
CONST_FIELD = (
    "mutable struct S\n    const a::Int\n    @atomic b::Int\nend\n\nfunction g(x::Int=0)\n    1\nend\n\n"
    "@inline function h(x)\n    2\nend\n\nshort(x) =\n    3\n"
)


def test_a_type_that_the_grammar_misreads_is_refused_by_its_name(run):
    code, now, said = run(CONST_FIELD, "delete", "S", "--force")
    assert (code, now) == (1, CONST_FIELD)
    assert "cannot tell where" in said


@pytest.mark.parametrize("name, text", [("h", "@inline function h(x)\n    2\nend\n"), ("short", "short(x) =\n    3\n")])
def test_the_functions_of_such_a_file_are_still_edited(run, name, text):
    new = text.replace("2", "20").replace("3", "30")
    assert run(CONST_FIELD, "edit", "--replace", name, "--snippet", new, "--snippet-is-literal")[:2] == (
        0, CONST_FIELD.replace(text, new))


def test_a_misread_file_is_split_into_lines_once():
    """Issue 233: once for each symbol took 13 seconds for 4,000 functions."""
    text = CONST_FIELD + "".join(f"function f{k}(x)\n    x\nend\n\n" for k in range(50))
    whole, count = text.encode(), 0

    def watch(_frame, event, called):
        nonlocal count
        count += event == "c_call" and called.__name__ == "split" and getattr(called, "__self__", None) == whole

    sys.setprofile(watch)
    try:
        nodes = get_ast_map_from_source(text, "a.jl", "julia")
    finally:
        sys.setprofile(None)
    assert len(nodes) > 50
    assert count == 1
