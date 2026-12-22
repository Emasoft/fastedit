"""Issue 101: a new line that reads a variable never replaces the line that set it."""
import subprocess
import sys

import pytest

from fastedit.inference.chunked_merge import _hallucination_reason, chunked_merge
from fastedit.inference.merge import MergeResult
from fastedit.inference.text_match import deterministic_edit


def _model_called(*_args, **_kwargs):
    raise AssertionError("the merge model must not be called")


@pytest.mark.parametrize(("original", "snippet", "expected"), [
    pytest.param(
        "def f(a):\n    x = load(a)\n    return x\n",
        "def f(a):\n    #...\n    x = clean(x)\n    return x\n",
        "def f(a):\n    x = load(a)\n    x = clean(x)\n    return x\n",
        id="argument",
    ),
    pytest.param(
        "def f(a):\n    x = 0\n    return x\n",
        "def f(a):\n    #...\n    x += a\n    return x\n",
        "def f(a):\n    x = 0\n    x += a\n    return x\n",
        id="compound",
    ),
    pytest.param(
        "def f(self):\n    self.n = 0\n    return self.n\n",
        "def f(self):\n    #...\n    self.n = self.n + 1\n    return self.n\n",
        "def f(self):\n    self.n = 0\n    self.n = self.n + 1\n    return self.n\n",
        id="attribute",
    ),
    pytest.param(
        "def f(a):\n    x = load(a)\n    return x\n",
        "def f(a):\n    #...\n    x = merge(\n        a,\n        x,\n    )\n    return x\n",
        "def f(a):\n    x = load(a)\n    x = merge(\n        a,\n        x,\n    )\n    return x\n",
        id="read-on-a-later-line",
    ),
    pytest.param(
        "def f(a):\n    msg = load(a)\n    return msg\n",
        "def f(a):\n    #...\n    msg = f\"{msg}!\"\n    return msg\n",
        "def f(a):\n    msg = load(a)\n    msg = f\"{msg}!\"\n    return msg\n",
        id="f-string",
    ),
    pytest.param(
        "def f(d):\n    d[\"k\"] = 0\n    return d\n",
        "def f(d):\n    #...\n    d[\"k\"] = d[\"k\"] + 1\n    return d\n",
        "def f(d):\n    d[\"k\"] = 0\n    d[\"k\"] = d[\"k\"] + 1\n    return d\n",
        id="string-key",
    ),
    pytest.param(
        "fn f(s: &str) -> String {\n    let x = read(s);\n    done(x)\n}\n",
        "fn f(s: &str) -> String {\n    //...\n    let x = x.trim();\n    done(x)\n}\n",
        "fn f(s: &str) -> String {\n    let x = read(s);\n    let x = x.trim();\n    done(x)\n}\n",
        id="rust-shadowing",
    ),
    pytest.param(
        "func f(x int) int {\n\tx = 2\n\treturn x\n}\n",
        "func f(x int) int {\n\t//...\n\tx += 1\n\treturn x\n}\n",
        "func f(x int) int {\n\tx = 2\n\tx += 1\n\treturn x\n}\n",
        id="go-tabs",
    ),
])
def test_the_line_a_new_line_reads_is_kept(original, snippet, expected):
    assert deterministic_edit(original, snippet) == expected


@pytest.mark.parametrize("new_line", [
    "timeout = 30",
    "timeout = 30  # timeout in seconds",
    "timeout = 'the timeout'",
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


def test_the_first_new_line_for_a_variable_decides():
    # `x = 5` replaces `x = 0`; `x += a` then reads the 5.
    original = "def f(a):\n    x = 0\n    return x\n"
    snippet = "def f(a):\n    #...\n    x = 5\n    x += a\n    return x\n"
    assert deterministic_edit(original, snippet) == (
        "def f(a):\n    x = 5\n    x += a\n    return x\n"
    )


@pytest.mark.parametrize(("original", "snippet"), [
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
        "def f(s):\n    prep(s)\n    if m := one(s):\n        use(m)\n    return s\n",
        "def f(s):\n    prep(s)\n    #...\n    if m := two(s):\n        use(m)\n    return s\n",
        id="condition",
    ),
    pytest.param(
        "func f() {\n  var n: Int? = 0\n  return go(n)\n}\n",
        "func f() {\n  //...\n  var n: Int? = nil\n  return go(n)\n}\n",
        id="optional-type",
    ),
])
def test_arguments_and_headers_still_replace(original, snippet):
    # The name on the right comes from the enclosing scope or the line's own
    # body, so nothing depends on the replaced line.
    merged = deterministic_edit(original, snippet)
    assert merged is not None
    assert len(merged.splitlines()) == len(original.splitlines())
    assert _hallucination_reason(original, merged, snippet) is None


@pytest.mark.parametrize(("original", "snippet", "kept"), [
    pytest.param(
        "app.get('/', (req) => {\n  let x = load(req);\n  send(x);\n});\n",
        "app.get('/', (req) => {\n  //...\n  let x = clean(x);\n  send(x);\n});\n",
        "  let x = load(req);",
        id="statement-inside-a-callback",
    ),
    pytest.param(
        'def f(a):\n    """See (1\n    """\n    x = load(a)\n    return x\n',
        "def f(a):\n    #...\n    x = clean(x)\n    return x\n",
        "    x = load(a)",
        id="unbalanced-docstring",
    ),
    pytest.param(
        "function f(a) {\n  let items = load(a);\n  return items;\n}\n",
        "function f(a) {\n  //...\n  let items = [...items, a];\n  return items;\n}\n",
        "  let items = load(a);",
        id="spread",
    ),
])
def test_statements_that_look_like_arguments_are_kept(original, snippet, kept):
    merged = deterministic_edit(original, snippet)
    assert merged is not None
    assert kept in merged.splitlines()
    assert _hallucination_reason(original, merged, snippet) is None


@pytest.mark.parametrize(("original", "snippet"), [
    pytest.param(
        "def f(data):\n    data = validate(data)\n    return data\n",
        "def f(data):\n    #...\n    data = normalize(data)\n    return data\n",
        id="both-lines-read-it",
    ),
    pytest.param(
        "def f(a):\n    x = load(a)\n    return x\n",
        "def f(a):\n    x = clean(x)\n    #...\n    return x\n",
        id="placed-before-the-line-it-reads",
    ),
])
def test_an_unclear_edit_is_declined(original, snippet):
    assert deterministic_edit(original, snippet) is None


def test_mcp_path_keeps_the_line(tmp_path):
    original = "def f(a):\n    x = load(a)\n    return x\n"
    result = chunked_merge(
        original_code=original, snippet="    #...\n    x = clean(x)\n    return x\n",
        file_path=str(tmp_path / "a.py"), merge_fn=_model_called,
        language="python", replace="f",
    )
    assert result.merged_code == "def f(a):\n    x = load(a)\n    x = clean(x)\n    return x\n"


def test_validator_refuses_a_merge_that_dropped_the_line():
    original = "def f(a):\n    x = load(a)\n    return x\n"
    snippet = "def f(a):\n    #...\n    x = clean(x)\n    return x\n"
    dropped = "def f(a):\n    x = clean(x)\n    return x\n"
    kept = "def f(a):\n    x = load(a)\n    x = clean(x)\n    return x\n"
    assert "uses the name it sets" in _hallucination_reason(original, dropped, snippet)
    assert _hallucination_reason(original, kept, snippet) is None


@pytest.mark.parametrize("new_line", [
    "v = [v for v in a]",
    "v = list(map(lambda v: v + 1, a))",
    "v = a.map(v => v + 1)",
    "v = a.map((k, v) => v + 1)",
    "v = a.map(|v| v + 1)",
    "v = a.map(function (v) { return v })",
    "v = apply(a, func(v int) int { return v })",
])
def test_a_name_the_value_declares_itself_is_declined(new_line):
    # `v` may be the loop variable, so neither reading is certain.
    original = "def f(a):\n    v = 0\n    return v\n"
    snippet = f"def f(a):\n    #...\n    {new_line}\n    return v\n"
    assert deterministic_edit(original, snippet) is None


@pytest.mark.parametrize("name", ["fn", "func", "fun", "function"])
def test_calling_a_function_named_like_a_keyword_is_a_read(name):
    original = "def f(a):\n    x = load(a)\n    return x\n"
    snippet = f"def f(a):\n    #...\n    x = {name}(x)\n    return x\n"
    assert deterministic_edit(original, snippet) == (
        f"def f(a):\n    x = load(a)\n    x = {name}(x)\n    return x\n"
    )


PIPELINE = "def f(data):\n    data = validate(data)\n    return data\n"


@pytest.mark.parametrize(("answer", "expected"), [
    pytest.param(
        "def f(data):\n    data = normalize(data)\n    return data\n", PIPELINE,
        id="model-drops-the-line",
    ),
    pytest.param(
        "def f(data):\n    data = validate(data)\n    data = normalize(data)\n    return data\n",
        "def f(data):\n    data = validate(data)\n    data = normalize(data)\n    return data\n",
        id="model-keeps-the-line",
    ),
])
def test_mcp_path_never_writes_a_merge_that_dropped_the_line(tmp_path, answer, expected):
    calls = []

    def model(*_args, **_kwargs):
        calls.append(1)
        return MergeResult(
            merged_code=answer, tokens_generated=1, latency_ms=0.0,
            tokens_per_second=0.0, parse_valid=True,
        )

    result = chunked_merge(
        original_code=PIPELINE,
        snippet="def f(data):\n    #...\n    data = normalize(data)\n    return data\n",
        file_path=str(tmp_path / "a.py"), merge_fn=model, language="python", replace="f",
    )
    assert calls
    assert result.merged_code == expected


def test_without_a_marker_the_validator_accepts_the_replacement():
    # Nothing says "keep the rest": the snippet restates the whole function.
    snippet = "def f(data):\n    data = normalize(data)\n    return data\n"
    assert _hallucination_reason(PIPELINE, snippet, snippet) is None


def _edit(path, snippet):
    return subprocess.run(
        [sys.executable, "-m", "fastedit", "edit", str(path), "--replace", "f", "--snippet", "-"],
        input=snippet, capture_output=True, text=True, timeout=60, check=False,
    )


@pytest.fixture
def pipeline(tmp_path, monkeypatch):
    monkeypatch.setenv("FASTEDIT_BACKUP_DIR", str(tmp_path / "backups"))
    path = tmp_path / "a.py"
    path.write_text("def f(data):\n    data = validate(data)\n    return data\n", encoding="utf-8")
    return path


def test_cli_refusal_names_both_lines_and_changes_nothing(pipeline):
    before = pipeline.read_bytes()
    r = _edit(pipeline, "def f(data):\n    #...\n    data = normalize(data)\n    return data\n")
    assert r.returncode == 1
    assert "data = normalize(data)" in r.stderr
    assert "data = validate(data)" in r.stderr
    assert pipeline.read_bytes() == before


def test_cli_accepts_the_edit_the_refusal_suggests(pipeline):
    r = _edit(
        pipeline,
        "def f(data):\n    #...\n    data = validate(data)\n    data = normalize(data)\n    return data\n",
    )
    assert r.returncode == 0, r.stderr
    assert pipeline.read_text(encoding="utf-8") == (
        "def f(data):\n    data = validate(data)\n    data = normalize(data)\n    return data\n"
    )
