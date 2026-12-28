"""Issue 101: a marker edit never deletes a line its new line may depend on."""
import subprocess
import sys

import pytest
from time_limit import ENOUGH_TIME

from fastedit.inference.chunked_merge import _hallucination_reason, chunked_merge
from fastedit.inference.merge import MergeResult
from fastedit.inference.text_match import _reads_own_target, deterministic_edit


@pytest.mark.parametrize("new_line", [
    "x = clean(x)",
    "x += a",
    "x = 10 // x",
    "x = a // max(x, 1)",
    "x = a // len(x)",
    "x = #x",
    "x = 5  # x is the limit",
    "x = a\n        .merge(x)",
    "x = a +\n    x",
    "x = fn(x) or {}",
    "x = a | x | b",
    "x = x if x else 1",
    'x = f"{x}!"',
    'x = f"{x:>{w}}"',
    'x = f"""\n{x}\n"""',
    "x = `\n${x}\n`",
    "x = <<~EOS\n#{x}\nEOS",
    'x = "%(x)s" % locals()',
    'x = "$x:b"',
    "x = [*x, a]",
    "x = merge(\n        a,\n        x,\n    )",
    # The value declares the name itself. Telling this from a use needs a
    # parser per language, so it is refused as well.
    "x = [x for x in a]",
    "x = a.map(x => x + 1)",
])
@pytest.mark.parametrize("old_line", ["x = load(a)", "x = check(x)"])
def test_a_new_line_that_names_its_variable_is_declined(old_line, new_line):
    original = f"def f(a):\n    {old_line}\n    return x\n"
    snippet = f"def f(a):\n    #...\n    {new_line}\n    return x\n"
    assert deterministic_edit(original, snippet) is None


@pytest.mark.parametrize(("kept", "new_line"), [
    # Several lines set the variable, so no single one can be replaced.
    ("    x = load(a)\n    x = check(x)\n", "x = clean(x)"),
    # The operator is not read as an assignment to `x`.
    ("    x = load(a)\n", "x **= 2"),
])
def test_a_new_line_with_no_single_counterpart_is_added(kept, new_line):
    original = f"def f(a):\n{kept}    return x\n"
    snippet = f"def f(a):\n    #...\n    {new_line}\n    return x\n"
    assert deterministic_edit(original, snippet) == (
        f"def f(a):\n{kept}    {new_line}\n    return x\n"
    )


@pytest.mark.parametrize(("original", "snippet"), [
    pytest.param(
        "def f(self):\n    self.n = 0\n    return self.n\n",
        "def f(self):\n    #...\n    self.n = self.n + 1\n    return self.n\n",
        id="attribute",
    ),
    pytest.param(
        'def f(d):\n    d["k"] = 0\n    return d\n',
        'def f(d):\n    #...\n    d["k"] = d["k"] + 1\n    return d\n',
        id="string-key",
    ),
    pytest.param(
        "fn f(s: &str) -> String {\n    let x = read(s);\n    done(x)\n}\n",
        "fn f(s: &str) -> String {\n    //...\n    let x = x.trim();\n    done(x)\n}\n",
        id="rust-shadowing",
    ),
    pytest.param(
        "func f(x int) int {\n\tx = 2\n\treturn x\n}\n",
        "func f(x int) int {\n\t//...\n\tx += 1\n\treturn x\n}\n",
        id="go-tabs",
    ),
    pytest.param(
        "function f(a) {\n  let items = load(a);\n  return items;\n}\n",
        "function f(a) {\n  //...\n  let items = [...items, a];\n  return items;\n}\n",
        id="spread",
    ),
    pytest.param(
        "app.get('/', (req) => {\n  let x = load(req);\n  send(x);\n});\n",
        "app.get('/', (req) => {\n  //...\n  let x = clean(x);\n  send(x);\n});\n",
        id="statement-inside-a-callback",
    ),
    pytest.param(
        'def f(a):\n    """See (1\n    """\n    x = load(a)\n    return x\n',
        "def f(a):\n    #...\n    x = clean(x)\n    return x\n",
        id="unbalanced-docstring",
    ),
    pytest.param(
        "def f(a):\n    x = load(a)\n    return x\n",
        "def f(a):\n    x = clean(x)\n    #...\n    return x\n",
        id="new-line-above-the-marker",
    ),
    pytest.param(
        "def f(alpha,\n      bravo):\n    x = load(alpha)\n    return x\n",
        "def f(alpha,\n      bravo):\n    #...\n    x = clean(x)\n    return x\n",
        id="wrapped-signature",
    ),
    pytest.param(
        "def f(alpha,\n      bravo):\n    x=load(alpha)\n    return x\n",
        "def f(alpha,\n      bravo):\n    #...\n    x=clean(x)\n    return x\n",
        id="wrapped-signature-no-spaces",
    ),
    pytest.param(
        "function f(a) {\n  if (a.ready &&\n      a.open) {\n    x = load(a);\n    send(x);\n  }\n}\n",
        "function f(a) {\n  if (a.ready &&\n      a.open) {\n    //...\n    x = clean(x);\n    send(x);\n  }\n}\n",
        id="wrapped-condition",
    ),
    pytest.param(
        "def f(l) do\n  Enum.map(l, fn a ->\n    x = load(a)\n    send(x)\n  end)\nend\n",
        "def f(l) do\n  Enum.map(l, fn a ->\n    #...\n    x = clean(x)\n    send(x)\n  end)\nend\n",
        id="elixir-block",
    ),
    pytest.param(
        "pcall(function()\n  x=load(a)\n  send(x)\nend)\n",
        "pcall(function()\n  //...\n  x=clean(x)\n  send(x)\nend)\n",
        id="lua-block-no-spaces",
    ),
    pytest.param(
        "function A({value}) {\n  return <Foo\n    value={old}\n    onChange={go}\n  />;\n}\n",
        "function A({value}) {\n  return <Foo\n    //...\n    value={value}\n    onChange={go}\n  />;\n}\n",
        id="jsx-attribute",
    ),
    pytest.param(
        "def f(a):\n    go(a)\n    if x := load(a):\n        use(x)\n    return a\n",
        "def f(a):\n    go(a)\n    #...\n    if x := clean(x):\n        use(x)\n    return a\n",
        id="condition-that-reads-it",
    ),
    pytest.param(
        "function f(a) {\n  go(a);\n  while (x = first(a)) {\n    use(x);\n  }\n  stop(a);\n}\n",
        "function f(a) {\n  go(a);\n  //...\n  while (x = next(x)) {\n    use(x);\n  }\n  stop(a);\n}\n",
        id="loop-that-reads-it",
    ),
    pytest.param(
        "def f(a):\n    return Client(\n        host=a,\n        port=1,\n        retries=3\n    )\n",
        "def f(a):\n    return Client(\n        host=a,\n        #...\n        retries=retries\n    )\n",
        id="last-keyword-argument",
    ),
    pytest.param(
        "def f(a):\n    return Client(\n        host=a,\n        retries=3,\n        log=log,\n    )\n",
        "def f(a):\n    return Client(\n        #...\n        retries=retries,\n        log=log,\n    )\n",
        id="keyword-argument",
    ),
    pytest.param(
        "def f(a):\n    c = Client(host=a,\n               retries=3)\n    return c\n",
        "def f(a):\n    c = Client(host=a,\n               #...\n               retries=retries)\n    return c\n",
        id="aligned-keyword-argument",
    ),
    pytest.param(
        "function f(a) {\n  var y = 1,\n    x = load(a),\n    z = 2;\n  send(x);\n}\n",
        "function f(a) {\n  var y = 1,\n    //...\n    x = clean(x),\n    z = 2;\n  send(x);\n}\n",
        id="declaration-list",
    ),
    pytest.param(
        "def f(a):\n    x={}\n    return x\n",
        "def f(a):\n    #...\n    x={**x, 'k': a}\n    return x\n",
        id="dict-without-spaces",
    ),
    pytest.param(
        "run(a,\n    function () {\n      x = load(a);\n      send(x);\n    });\n",
        "run(a,\n    function () {\n      //...\n      x = clean(x);\n      send(x);\n    });\n",
        id="callback-on-a-wrapped-line",
    ),
])
def test_an_edit_that_may_need_the_old_line_is_declined(original, snippet):
    assert deterministic_edit(original, snippet) is None


@pytest.mark.parametrize("new_line", [
    "timeout = 30",
    "timeout = 30  # seconds",
    "timeout = 30  # don't change",
    "timeout = 'the timeout'",
    "timeout = f'{a}'",
    "timeout = 1 << a",
    "timeout = 'http://timeout'",
    "timeout = self.timeout",
    "timeout = read(timeout=30)",
    "timeout = timeout_for(a)",
])
def test_a_new_line_that_does_not_read_the_variable_still_replaces(new_line):
    original = "def f(a):\n    timeout = 10\n    return timeout\n"
    snippet = f"def f(a):\n    #...\n    {new_line}\n    return timeout\n"
    assert deterministic_edit(original, snippet) == (
        f"def f(a):\n    {new_line}\n    return timeout\n"
    )


@pytest.mark.parametrize(("comment", "declined"), [
    ("the limit", False),
    # `//` divides in Python, so a comment that names the variable is refused.
    ("n is the limit", True),
    ("the limit, not n", True),
])
def test_a_slash_comment(comment, declined):
    original = "func f() int {\n\tn := 3\n\treturn n\n}\n"
    merged = f"func f() int {{\n\tn := 5 // {comment}\n\treturn n\n}}\n"
    snippet = merged.replace("{\n", "{\n\t//...\n", 1)
    assert deterministic_edit(original, snippet) == (None if declined else merged)


def test_a_closing_brace_ends_the_value():
    original = "run(a, function () {\n  go(a)\n  x = 1\n}, x)\n"
    snippet = "run(a, function () {\n  //...\n  x = 5\n}, x)\n"
    assert deterministic_edit(original, snippet) == original.replace("x = 1", "x = 5")


def test_the_first_new_line_for_a_variable_decides():
    # `x = 5` replaces `x = 0`; `x += a` then reads the 5.
    original = "def f(a):\n    x = 0\n    return x\n"
    snippet = "def f(a):\n    #...\n    x = 5\n    x += a\n    return x\n"
    assert deterministic_edit(original, snippet) == (
        "def f(a):\n    x = 5\n    x += a\n    return x\n"
    )


@pytest.mark.parametrize(("original", "snippet"), [
    pytest.param(
        "def f(s):\n    prep(s)\n    if m := one(s):\n        use(m)\n    return s\n",
        "def f(s):\n    prep(s)\n    #...\n    if m := two(s):\n        use(m)\n    return s\n",
        id="condition",
    ),
    pytest.param(
        "function f(n) {\n  go(n);\n  for (let i = 0; i < n; i++)\n    use(i);\n  stop(n);\n}\n",
        "function f(n) {\n  go(n);\n  //...\n  for (let i = 1; i < n; i++)\n    use(i);\n  stop(n);\n}\n",
        id="loop-counter",
    ),
    pytest.param(
        "func f() {\n  var n: Int? = 0\n  return go(n)\n}\n",
        "func f() {\n  //...\n  var n: Int? = nil\n  return go(n)\n}\n",
        id="optional-type",
    ),
])
def test_headers_and_optional_types_still_replace(original, snippet):
    merged = deterministic_edit(original, snippet)
    assert merged is not None
    assert len(merged.splitlines()) == len(original.splitlines())
    assert _hallucination_reason(original, merged, snippet) is None


ORIGINAL = "def f(a):\n    x = load(a)\n    return x\n"
SNIPPET = "def f(a):\n    #...\n    x = clean(x)\n    return x\n"
ADDED = "def f(a):\n    x = load(a)\n    x = clean(x)\n    return x\n"
REPLACED = "def f(a):\n    x = clean(x)\n    return x\n"


def test_validator_refuses_it_without_spaces_too():
    snippet = "def f(a):\n    #...\n    x=clean(x)\n    return x\n"
    dropped = "def f(a):\n    x=clean(x)\n    return x\n"
    original = "def f(a):\n    x=load(a)\n    return x\n"
    assert "uses the name it sets" in _hallucination_reason(original, dropped, snippet)


def test_validator_refuses_a_marker_merge_that_dropped_the_line():
    assert "uses the name it sets" in _hallucination_reason(ORIGINAL, REPLACED, SNIPPET)
    assert _hallucination_reason(ORIGINAL, ADDED, SNIPPET) is None


# An assignment target, and how a value refers to the variable it sets.
TARGETS = {
    "x": "x", "let mut x": "x", "let x: T": "x", "x: dict[str, int]": "x",
    "var x int": "x", "var x, y int": "y", "unsigned long x": "x", "std::string x": "x",
    "self.x": "self.x", "p->x": "p->x", "x[0]": "x[0]", 'd["x"]': 'd["x"]', "*x": "*x",
    "$x": "$x", "@x": "@x", "my ($x)": "$x", "export X": "$X",
    "let Ok(Some(x))": "x", "let Point { x, y }": "x", "const { x }": "x",
    "const { a: x }": "x", "const [x, y]": "x", "(y, x)": "x", "x, *y": "x",
}
READS = [
    "go({0})", "{0} + 1", "a if {0} else b", "a | {0} | b", "a // len({0})", "!{0}",
    "go(k={0})", "go(\n        a,\n        {0},\n    )", "a +\n    {0}",
    "a\n        .merge({0})", "go({0}) else {{ return }}", "{{ let q = 1; q + {0} }}",
    "foo::<'a>({0})", "go(\"it's\", {0})", 'f"{{{0}:>{{w}}}}"',
    'f"""\nfoo; it\'s\n{{{0}}}\n"""', "`\n${{{0}}}; b\n`", "<<~EOS\n#{{{0}}}\nEOS",
]


@pytest.mark.parametrize("target", TARGETS)
def test_no_target_and_value_lose_the_line(target):
    template = "def f(a):\n    go(a)\n{}    return done\n"
    old = f"    {target} = load(a)\n"
    original = template.format(old)
    for value in READS:
        new = f"    {target} = {value.format(TARGETS[target])}\n"
        snippet = template.format(f"    #...\n{new}")
        assert deterministic_edit(original, snippet) is None, value
        assert _hallucination_reason(original, template.format(new), snippet), value


@pytest.mark.parametrize("target", TARGETS)
@pytest.mark.parametrize("value", ["5", "go(q)", "'text'", "q << 2", "new Foo(1)"])
def test_every_target_still_takes_a_value_that_does_not_name_it(target, value):
    template = "def f(a):\n    go(a)\n{}    return done\n"
    new = f"    {target} = {value}\n"
    merged = deterministic_edit(
        template.format(f"    {target} = load(a)\n"), template.format(f"    #...\n{new}"),
    )
    assert merged == template.format(new)


@pytest.mark.parametrize(("target", "value"), [
    # The value spells the variable differently from the target.
    ('d["n"]', 'd.get("n", 0) + 1'), ('d["n"]', "d['n'] + 1"), ("x[0]", "go(x)"),
    ('d["my key"]', "go(d)"), ("self.d[k]", "go(self.d)"),
    # An element next to a plain name: both count.
    ('d["n"], x', "0, x + 1"), ("x, d[a[0], 1]", "x + 1, 0"), ("d[a[0]], x", "0, x + 1"),
    # Another element of the same container may alias this one.
    ('d["n"]', 'd["m"]'),
    # The object that holds the attribute is handed over.
    ("user.total", "add_tax(user)"), ("a.b.n", "go(a)"), ("a.b.n", "go(a.b)"),
    ("p->n", "go(p)"), ("$this->n", "go($this)"), ("self.d[k]", "go(self)"),
    ("user.total", 'f"""\n{user}\n"""'), ("user.total", 'f"""\nfor {user}.\n"""'),
    # A plain string that runs over several lines.
    ("x", '"first\n$x last"'), ("x", "'first\n' + x"),
])
def test_other_spellings_and_long_strings_are_declined(target, value):
    template = "def f(a):\n    go(a)\n{}    return done\n"
    snippet = template.format(f"    #...\n    {target} = {value}\n")
    original = template.format(f"    {target} = load(a)\n")
    assert deterministic_edit(original, snippet) is None


@pytest.mark.parametrize(("target", "value"), [
    ("const h", "() => { const y = 1; return y; }"), ("let x", "{ let q = 1; q }"),
    ("a[i]", "b[i]"), ("self.n", "n"), ("self.n", "self.m + 1"), ('d["n"], x', "0, 1"),
    ("const { x }", "{}"), ("let Some(x)", "go()"), ("(y, x)", "(1, 2)"),
    ("user.total", "user.base + 1"), ("a.b.n", "a.b.m"), ("p->n", "p->m"),
    ("user.total", 'f"""\n{user.base}\n"""'),
    # The documented limit: the text cannot show what the method reads.
    ("user.total", "user.add_tax()"),
])
def test_shared_words_that_are_not_the_variable_still_replace(target, value):
    template = "def f(a):\n    go(a)\n{}    return done\n"
    new = f"    {target} = {value}\n"
    snippet = template.format(f"    #...\n{new}")
    assert deterministic_edit(template.format(f"    {target} = 0\n"), snippet) == template.format(new)


@pytest.mark.parametrize("value", ['dedent("""\n    text; more\n    """)', "1 <<SHIFT", 'items << "done"'])
def test_the_value_ends_with_its_statement(value):
    lines = f"x = {value}\nreturn x".split("\n")
    assert not _reads_own_target(lines, 0)


@pytest.mark.parametrize("value", [
    '{"key": x}', "{x}", 'load(a) or {"key": x}', "(a, x)", "[x]", '{\n        "key": x,\n    }',
    'load(b) or {\n        "key": x,\n    }', 'a if b else {\n        "key": x,\n    }',
    "load(b) or \\\n            x", "(load(b) or\n            x)", "load(b) \\\n            or x",
])
def test_a_header_that_reads_its_variable_is_declined(value):
    original = "def f(a):\n    go(a)\n    if x := load(a):\n        use(x)\n    return a\n"
    snippet = f"def f(a):\n    go(a)\n    #...\n    if x := {value}:\n        use(x)\n    return a\n"
    assert deterministic_edit(original, snippet) is None


LOOP = "function f(a) {\n  go(a);\n  while (x = load(a)) {\n    use(x);\n  }\n  end(a);\n}\n"
BRANCH = "func f(a) {\n  go(a)\n  if let x = load(a) {\n    use(x)\n  }\n  end(a)\n}\n"


@pytest.mark.parametrize(("original", "old", "new", "declined"), [
    (LOOP, "while (x = load(a)) {", "while (x = next(a) ||\n      x) {", True),
    (LOOP, "while (x = load(a)) {", "while (x = next(a)\n      || x) {", True),
    (LOOP, "while (x = load(a)) {", "while (x = a ? b :\n      x) {", True),
    (LOOP, "while (x = load(a)) {", "while (x = {\n      k: x\n    }) {", True),
    (LOOP, "while (x = load(a)) {", "while (x = next(a)) {", False),
    (LOOP, "while (x = load(a)) {", "while (x = next(a) ||\n      b) {", False),
    (BRANCH, "if let x = load(a) {", "if let x = clean(x) {", True),
    (BRANCH, "if let x = load(a) {", "if let x = read(a)\n     && clean(x) {", False),  # the new x (issue 102)
    # Reads the new `x`, but `&&` also joins two parts of one value.
    (BRANCH, "if let x = load(a) {", "if let x = read(a) && x.ok {", False),  # the new x (issue 102)
    (BRANCH, "if let x = load(a) {", "if let x = read(a) {", False),
    (BRANCH, "if let x = load(a) {", "if let x = read(a), x.ok {", False),
])
def test_brace_language_headers(original, old, new, declined):
    snippet = original.replace(f"  {old}", f"  //...\n  {new}")
    expected = None if declined else original.replace(old, new)
    assert deterministic_edit(original, snippet) == expected


def test_a_label_in_an_interpolating_string_is_declined():
    # `total` is only a label here, but `"$total"` and `f"{total:>{w}}"` are
    # uses, and where an expression starts depends on the language.
    original = "def f(a):\n    total = 0\n    return total\n"
    snippet = 'def f(a):\n    #...\n    total = f"total: {a}"\n    return total\n'
    assert deterministic_edit(original, snippet) is None


def _model_called(*_args, **_kwargs):
    raise AssertionError("the merge model must not be called")


def _chunked(tmp_path, original, snippet):
    return chunked_merge(
        original_code=original, snippet=snippet, file_path=str(tmp_path / "a.py"),
        merge_fn=_model_called, language="python", replace="f",
    ).merged_code


CALL = "def f(a):\n    return Client(\n        host=a,\n        retries=3,\n        log=1,\n    )\n"


@pytest.mark.parametrize(("original", "snippet", "old_line"), [
    pytest.param(ORIGINAL, SNIPPET, "x = load(a)", id="statement"),
    pytest.param(
        CALL,
        "def f(a):\n    return Client(\n        #...\n        retries=retries,\n        log=1,\n    )\n",
        "retries=3,", id="argument",
    ),
    pytest.param(
        CALL,
        "def f(a):\n    return Client(\n        host=a,\n        #...\n        retries=retries,\n        #...\n        log=1,\n    )\n",
        "retries=3,", id="between-two-markers",
    ),
    pytest.param(
        CALL, "def f(a):\n        #...\n        retries=retries,\n        #...\n",
        "retries=3,", id="one-anchor",
    ),
])
def test_mcp_path_refuses_without_asking_the_model(tmp_path, original, snippet, old_line):
    with pytest.raises(ValueError, match="names the variable that") as refused:
        _chunked(tmp_path, original, snippet)
    assert old_line in str(refused.value)
    assert "--lines" not in str(refused.value)  # the MCP tools have no such edit


@pytest.mark.parametrize(("original", "whole"), [
    pytest.param(ORIGINAL, REPLACED, id="statement"),
    pytest.param(CALL, CALL.replace("retries=3", "retries=retries"), id="argument"),
])
def test_mcp_path_replaces_the_line_with_a_whole_function(tmp_path, original, whole):
    assert _chunked(tmp_path, original, whole) == whole


@pytest.fixture
def source(tmp_path, monkeypatch):
    monkeypatch.setenv("FASTEDIT_BACKUP_DIR", str(tmp_path / "backups"))
    path = tmp_path / "a.py"
    path.write_text(ORIGINAL, encoding="utf-8")
    return path


def _edit(path, snippet):
    return subprocess.run(
        [sys.executable, "-m", "fastedit", "edit", str(path), "--replace", "f", "--snippet", "-"],
        input=snippet, capture_output=True, text=True, timeout=ENOUGH_TIME, check=False,
    )


def test_cli_refusal_names_both_lines_and_changes_nothing(source):
    r = _edit(source, SNIPPET)
    assert r.returncode == 1
    assert "x = clean(x)" in r.stderr
    assert "restate 'x = load(a)' directly above it" in r.stderr
    assert "--lines" in r.stderr
    assert source.read_text(encoding="utf-8") == ORIGINAL


@pytest.mark.parametrize(("snippet", "expected"), [
    pytest.param(
        "def f(a):\n    #...\n    x = load(a)\n    x = clean(x)\n    return x\n", ADDED, id="add",
    ),
    pytest.param(REPLACED, REPLACED, id="replace"),
])
def test_cli_accepts_both_edits_the_refusal_suggests(source, snippet, expected):
    r = _edit(source, snippet)
    assert r.returncode == 0, r.stderr
    assert source.read_text(encoding="utf-8") == expected


def test_mcp_path_without_a_symbol_rejects_a_model_merge_that_dropped_the_line(tmp_path):
    # No symbol is named, so the merge model places the edit and the validator
    # is what protects the line.
    calls = []

    def model(*_args, **_kwargs):
        calls.append(1)
        return MergeResult(
            merged_code=REPLACED, tokens_generated=1, latency_ms=0.0,
            tokens_per_second=0.0, parse_valid=True,
        )

    merged = chunked_merge(
        original_code=ORIGINAL, snippet=SNIPPET, file_path=str(tmp_path / "a.py"),
        merge_fn=model, language="python",
    ).merged_code
    assert calls
    assert merged == ORIGINAL
