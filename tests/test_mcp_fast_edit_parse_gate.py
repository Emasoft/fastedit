"""Step 8 (B10): MCP ``fast_edit`` must refuse to write parse-invalid output.

The bug: the CLI refuses to persist a merge that broke the parse
(``cli._refuse_if_edit_broke_parse`` — "merged output for {path} has parse
errors; refusing to write. The file is unchanged.") while the MCP
``fast_edit`` tool wrote the same garbage to disk with only a warning
("Warning: merged output has parse errors in {language}. Wrote to {file_path}
anyway."). That asymmetry is a primary cause of "corrupting the edited file
beyond saving" for MCP users.

Contract locked down here:

1. A ``fast_edit`` whose merged output fails the parse check does NOT write
   and returns an error in the CLI refusal's style, describing the parse
   failure and suggesting smaller edits. File content is unchanged on disk.
2. The escape hatch is explicit opt-in: ``force=True`` restores today's
   write-with-warning behavior, word for word.
3. Fail-loud refusals are not overridable: ``chunks_rejected >= chunks_used``
   still refuses even with ``force=True``.
4. No detected language is the Step-D2 SUPPORTED structureless path: it
   reaches the merge with ``language=None`` and the parse gate stays inert.

The unit under test is the tool's WRITE GATE, not the merge itself, so
``chunked_merge`` is stubbed at the ``tools_edit`` module boundary with a
``ChunkedMergeResult`` carrying the parse validity under test. This keeps
the tests hermetic: no model, no backend, no network.
"""

from __future__ import annotations

import asyncio
import contextlib
import json
from collections import defaultdict

import pytest

from fastedit.inference.ast_utils import ChunkedMergeResult
from fastedit.mcp import tools_edit
from fastedit.mcp.backup import BackupStore
from fastedit.mcp.server import mcp as fastmcp_server

# A valid Python file, and a parse-invalid merged output for it (the kind of
# thing a hallucinating merge produces). The stub hands back the broken text
# directly — how chunked_merge produced it is out of scope for this gate.
PY_ORIGINAL = "def existing():\n    return 1\n"
PY_BROKEN = "def existing(:\n    return 1\n"


# ---------------------------------------------------------------------------
# Harness: fake server context (no FastMCP runtime, no model, no network)
# ---------------------------------------------------------------------------


class _FakeRequestContext:
    """Mimics ``mcp.server.fastmcp.Context.request_context``."""

    def __init__(self, lifespan_context):
        self.lifespan_context = lifespan_context


class _FakeClientContext:
    """Mimics the object ``mcp.get_context()`` returns inside a tool call."""

    def __init__(self, lifespan_context):
        self.request_context = _FakeRequestContext(lifespan_context)


class _FakeEngine:
    """Engine handed out by the fake backend. Never used: chunked_merge is
    stubbed in every test, so merge_fn is never invoked."""

    def merge_auto(self, *a, **kw):  # pragma: no cover - assertion guard
        raise AssertionError("merge_fn must not be called; chunked_merge is stubbed")


class _FakeBackend:
    """Stands in for ModelPool/LLMEngine: acquire() yields a dummy engine."""

    @contextlib.asynccontextmanager
    async def acquire(self):
        yield _FakeEngine()


class _FakeMcp:
    """Stand-in for the FastMCP instance imported into ``tools_edit``."""

    def __init__(self, lifespan_context):
        self._lifespan_context = lifespan_context

    def get_context(self):
        return _FakeClientContext(self._lifespan_context)


def _install_fake_mcp(monkeypatch):
    """Point ``tools_edit.mcp`` at a fake context; disable the update check."""
    lifespan_context = {
        "backend_kind": "mlx",
        # Never loads a model: chunked_merge is stubbed in every test, so
        # acquire() yields an engine whose merge_auto is never invoked.
        "backend": _FakeBackend(),
        "snapshots": {},
        "backups": BackupStore(),
        "file_locks": defaultdict(asyncio.Lock),
    }
    monkeypatch.setattr(tools_edit, "mcp", _FakeMcp(lifespan_context))
    monkeypatch.setenv("FASTEDIT_NO_UPDATE_CHECK", "1")
    return lifespan_context


def _stub_merge_result(monkeypatch, result: ChunkedMergeResult):
    """Replace ``tools_edit.chunked_merge`` with a stub returning *result*.

    Both call paths inside the tool (``asyncio.to_thread`` and the direct
    zero-model call) resolve the name from module globals at call time, so
    the stub covers each of them.
    """
    monkeypatch.setattr(tools_edit, "chunked_merge", lambda *a, **kw: result)


def _result(
    merged_code: str,
    parse_valid: bool,
    chunks_used: int = 1,
    chunks_rejected: int = 0,
    retries: int = 0,
) -> ChunkedMergeResult:
    return ChunkedMergeResult(
        merged_code=merged_code,
        parse_valid=parse_valid,
        chunks_used=chunks_used,
        chunk_regions=[],
        model_tokens=12,
        latency_ms=40.0,
        chunks_rejected=chunks_rejected,
        retries=retries,
    )


def _call(tool_coroutine):
    """Run one tool invocation to completion."""
    return asyncio.run(tool_coroutine)


# ---------------------------------------------------------------------------
# B10: the parse gate
# ---------------------------------------------------------------------------


class TestFastEditParseGate:
    def test_parse_invalid_merge_refuses_and_leaves_file_untouched(
        self, tmp_path, monkeypatch,
    ):
        """(a) Parse-invalid merged output: no write, CLI-style error."""
        _install_fake_mcp(monkeypatch)
        _stub_merge_result(monkeypatch, _result(PY_BROKEN, parse_valid=False))

        target = tmp_path / "mod.py"
        target.write_text(PY_ORIGINAL)

        message = _call(tools_edit.fast_edit(
            file_path=str(target), edit_snippet=PY_BROKEN, replace="existing",
        ))

        assert message.startswith("Error"), message
        # Describes the parse failure, in the CLI refusal's voice.
        assert "parse errors" in message, message
        assert "refusing to write" in message, message
        assert "unchanged" in message, message
        # Actionable: suggests smaller edits (and names the force escape hatch).
        assert "smaller edits" in message, message
        assert "force=True" in message, message
        # Disk is untouched.
        assert target.read_text() == PY_ORIGINAL

    def test_parse_invalid_merge_force_true_writes_with_warning(
        self, tmp_path, monkeypatch,
    ):
        """(b) force=True restores the old escape hatch: write + warning."""
        _install_fake_mcp(monkeypatch)
        _stub_merge_result(monkeypatch, _result(PY_BROKEN, parse_valid=False))

        target = tmp_path / "mod.py"
        target.write_text(PY_ORIGINAL)

        message = _call(tools_edit.fast_edit(
            file_path=str(target), edit_snippet=PY_BROKEN, replace="existing",
            force=True,
        ))

        assert message.startswith("Warning"), message
        assert "parse errors in python" in message, message
        assert "Wrote to" in message, message
        assert "anyway" in message, message
        # The (parse-invalid) merged output IS on disk — the caller opted in.
        assert target.read_text() == PY_BROKEN

    def test_chunks_rejected_refusal_not_overridable_by_force(
        self, tmp_path, monkeypatch,
    ):
        """(c) chunks_rejected >= chunks_used refuses with AND without force.

        Fail-loud refusals are not escape hatches: force only covers the
        parse gate, never the hallucination refusal.
        """
        _install_fake_mcp(monkeypatch)
        _stub_merge_result(monkeypatch, _result(
            PY_BROKEN, parse_valid=True, chunks_used=2, chunks_rejected=2,
        ))

        target = tmp_path / "mod.py"
        target.write_text(PY_ORIGINAL)

        without_force = _call(tools_edit.fast_edit(
            file_path=str(target), edit_snippet=PY_BROKEN, replace="existing",
        ))
        assert without_force.startswith("Error"), without_force
        assert "reject" in without_force, without_force
        assert target.read_text() == PY_ORIGINAL

        with_force = _call(tools_edit.fast_edit(
            file_path=str(target), edit_snippet=PY_BROKEN, replace="existing",
            force=True,
        ))
        assert with_force.startswith("Error"), with_force
        assert "reject" in with_force, with_force
        assert target.read_text() == PY_ORIGINAL

    def test_partial_rejection_still_writes_with_warning_regardless_of_force(
        self, tmp_path, monkeypatch,
    ):
        """Partial rejection (rejected < used) keeps its write-with-warning
        behavior — unchanged by the new parse gate, with or without force."""
        _install_fake_mcp(monkeypatch)
        merged = "def existing():\n    return 42\n"
        _stub_merge_result(monkeypatch, _result(
            merged, parse_valid=True, chunks_used=3, chunks_rejected=1,
        ))

        for force in (False, True):
            target = tmp_path / f"mod_{force}.py"
            target.write_text(PY_ORIGINAL)
            message = _call(tools_edit.fast_edit(
                file_path=str(target), edit_snippet="x", replace="existing",
                force=force,
            ))
            assert message.startswith("Warning"), message
            assert "rejected" in message, message
            assert "Partial edit applied" in message, message
            assert target.read_text() == merged

    def test_structureless_txt_reaches_the_merge_and_writes(self, tmp_path,
                                                            monkeypatch):
        """(d) Step D2: no detected language is the SUPPORTED AST-less path.

        The pre-D2 extension allowlist refused ``.txt`` at the door; since
        the structureless pipeline exists (D1 trait battery + D2 text
        anchor windows), ``language=None`` rides into ``chunked_merge`` and
        an accepted merge is written — the parse gate stays inert (there
        is no grammar to parse, so ``if language and not parse_valid``
        never fires; the pipeline's own battery is the gate).
        """
        _install_fake_mcp(monkeypatch)
        captured: dict = {}

        def _capture_merge(**kwargs):
            captured.update(kwargs)
            return _result("plain text, now edited.\n", parse_valid=True)

        monkeypatch.setattr(tools_edit, "chunked_merge", _capture_merge)

        target = tmp_path / "notes.txt"
        target.write_text("plain text\n")

        message = _call(tools_edit.fast_edit(
            file_path=str(target), edit_snippet="whatever",
        ))

        assert message.startswith("Applied edit to"), message
        assert target.read_text() == "plain text, now edited.\n"
        # The structureless file reached the pipeline with language=None —
        # the D2 text-anchor path's precondition.
        assert captured["language"] is None

    def test_parse_valid_edit_still_writes_and_reports_applied(
        self, tmp_path, monkeypatch,
    ):
        """Guard: a clean merge is unaffected — written, 'Applied edit'."""
        _install_fake_mcp(monkeypatch)
        merged = "def existing():\n    return 2\n"
        _stub_merge_result(monkeypatch, _result(merged, parse_valid=True))

        target = tmp_path / "mod.py"
        target.write_text(PY_ORIGINAL)

        message = _call(tools_edit.fast_edit(
            file_path=str(target), edit_snippet="def existing(): ...",
        ))

        assert message.startswith("Applied edit to"), message
        assert target.read_text() == merged


# ---------------------------------------------------------------------------
# Schema: force must be documented in the tool's input schema
# ---------------------------------------------------------------------------


def test_fast_edit_input_schema_documents_force():
    """The registered input schema declares ``force`` as an optional boolean
    defaulting to False, with the intended-use description, so host LLMs can
    discover the escape hatch without writing it blind."""
    tools = asyncio.run(fastmcp_server.list_tools())
    fast_edit_tool = next(t for t in tools if t.name == "fast_edit")
    force = fast_edit_tool.inputSchema["properties"]["force"]
    assert force.get("type") == "boolean"
    assert force.get("default") is False
    assert "parse check" in force.get("description", "")


# ---------------------------------------------------------------------------
# Step A3: validation retries surfaced in the metrics segment
# ---------------------------------------------------------------------------


class TestRetryMetricsSuffix:
    """When a merge consumed validation retries, the metrics segment of the
    success/warning message says so (`, N validation retries`); with no
    retries the message shape is byte-stable with pre-A3 output."""

    def test_fast_edit_reports_retries(self, tmp_path, monkeypatch):
        _install_fake_mcp(monkeypatch)
        merged = "def existing():\n    return 2\n"
        _stub_merge_result(monkeypatch, _result(merged, parse_valid=True, retries=3))

        target = tmp_path / "mod.py"
        target.write_text(PY_ORIGINAL)
        message = _call(tools_edit.fast_edit(
            file_path=str(target), edit_snippet="x", replace="existing",
        ))

        assert message.startswith("Applied edit to"), message
        assert ", 3 validation retries" in message, message

    def test_fast_edit_reports_a_single_retry_in_the_singular(self, tmp_path, monkeypatch):
        _install_fake_mcp(monkeypatch)
        merged = "def existing():\n    return 2\n"
        _stub_merge_result(monkeypatch, _result(merged, parse_valid=True, retries=1))

        target = tmp_path / "mod.py"
        target.write_text(PY_ORIGINAL)
        message = _call(tools_edit.fast_edit(
            file_path=str(target), edit_snippet="x", replace="existing",
        ))

        assert ", 1 validation retry" in message, message
        assert ", 1 validation retries" not in message, message

    def test_fast_edit_zero_retries_keeps_the_shape_stable(
        self, tmp_path, monkeypatch,
    ):
        _install_fake_mcp(monkeypatch)
        merged = "def existing():\n    return 2\n"
        _stub_merge_result(monkeypatch, _result(merged, parse_valid=True, retries=0))

        target = tmp_path / "mod.py"
        target.write_text(PY_ORIGINAL)
        message = _call(tools_edit.fast_edit(
            file_path=str(target), edit_snippet="x", replace="existing",
        ))

        assert message.startswith("Applied edit to"), message
        assert "validation retr" not in message, message

    def test_fast_batch_edit_reports_retries(self, tmp_path, monkeypatch):
        _install_fake_mcp(monkeypatch)
        merged = "def existing():\n    return 2\n"
        monkeypatch.setattr(
            tools_edit, "batch_chunked_merge",
            lambda *a, **kw: _result(merged, parse_valid=True, retries=2),
        )

        target = tmp_path / "mod.py"
        target.write_text(PY_ORIGINAL)
        message = _call(tools_edit.fast_batch_edit(
            file_path=str(target),
            edits='[{"snippet": "x", "replace": "existing"}]',
        ))

        assert message.startswith("Applied 1 edits to"), message
        assert ", 2 validation retries" in message, message

    def test_fast_batch_edit_zero_retries_keeps_the_shape_stable(
        self, tmp_path, monkeypatch,
    ):
        _install_fake_mcp(monkeypatch)
        merged = "def existing():\n    return 2\n"
        monkeypatch.setattr(
            tools_edit, "batch_chunked_merge",
            lambda *a, **kw: _result(merged, parse_valid=True, retries=0),
        )

        target = tmp_path / "mod.py"
        target.write_text(PY_ORIGINAL)
        message = _call(tools_edit.fast_batch_edit(
            file_path=str(target),
            edits='[{"snippet": "x", "replace": "existing"}]',
        ))

        assert message.startswith("Applied 1 edits to"), message
        assert "validation retr" not in message, message

    def test_fast_multi_edit_aggregates_retries_in_the_summary(
        self, tmp_path, monkeypatch,
    ):
        _install_fake_mcp(monkeypatch)
        merged = "def existing():\n    return 2\n"
        monkeypatch.setattr(
            tools_edit, "batch_chunked_merge",
            lambda *a, **kw: _result(merged, parse_valid=True, retries=2),
        )

        target = tmp_path / "mod.py"
        target.write_text(PY_ORIGINAL)
        message = _call(tools_edit.fast_multi_edit(
            file_edits=(
                f'[{{"file_path": "{target}", '
                f'"edits": [{{"snippet": "x", "replace": "existing"}}]}}]'
            ),
        ))

        assert "ok" in message, message
        assert ", 2 validation retries" in message, message

    def test_fast_multi_edit_zero_retries_keeps_the_shape_stable(
        self, tmp_path, monkeypatch,
    ):
        _install_fake_mcp(monkeypatch)
        merged = "def existing():\n    return 2\n"
        monkeypatch.setattr(
            tools_edit, "batch_chunked_merge",
            lambda *a, **kw: _result(merged, parse_valid=True, retries=0),
        )

        target = tmp_path / "mod.py"
        target.write_text(PY_ORIGINAL)
        message = _call(tools_edit.fast_multi_edit(
            file_edits=(
                f'[{{"file_path": "{target}", '
                f'"edits": [{{"snippet": "x", "replace": "existing"}}]}}]'
            ),
        ))

        assert "ok" in message, message
        assert "validation retr" not in message, message


# ---------------------------------------------------------------------------
# Issue 101: the real merge runs, and its refusal reaches the client
# ---------------------------------------------------------------------------

_LOAD = "def f(a):\n    x = load(a)\n    return x\n"
_CLEAN = "def f(a):\n    #...\n    x = clean(x)\n    return x\n"


def _assert_own_variable_refusal(message, path):
    assert message.startswith("Error:")
    assert "'x = clean(x)' names the variable that 'x = load(a)' sets" in message
    assert path.read_text(encoding="utf-8") == _LOAD


def test_issue101_fast_edit_returns_the_refusal(tmp_path, monkeypatch):
    _install_fake_mcp(monkeypatch)
    path = tmp_path / "a.py"
    path.write_text(_LOAD, encoding="utf-8")
    message = asyncio.run(tools_edit.fast_edit(str(path), _CLEAN, replace="f"))
    _assert_own_variable_refusal(message, path)


def test_issue101_fast_batch_edit_returns_the_refusal(tmp_path, monkeypatch):
    _install_fake_mcp(monkeypatch)
    path = tmp_path / "a.py"
    path.write_text(_LOAD, encoding="utf-8")
    message = asyncio.run(tools_edit.fast_batch_edit(
        str(path), json.dumps([{"snippet": _CLEAN, "replace": "f"}]),
    ))
    _assert_own_variable_refusal(message, path)


# ---------------------------------------------------------------------------
# Issue 105: a whole new function, through the real merge
# ---------------------------------------------------------------------------

_OLD_GO = "function go(h) {\n  drop(h)\n  log(h)\n  return h\n}\n"
_NEW_GO = "function go(h) {\n  one(h)\n  two(h)\n  log(h)\n  return h\n}\n"
_SHORT_GO = "function go(h) {\n  one(h)\n  return h\n}\n"


def _fast_edit(path, snippet):
    return asyncio.run(tools_edit.fast_edit(str(path), snippet, replace="go"))


def _fast_batch_edit(path, snippet):
    return asyncio.run(tools_edit.fast_batch_edit(
        str(path), json.dumps([{"snippet": snippet, "replace": "go"}]),
    ))


def test_issue105_mcp_tools_write_the_whole_function(tmp_path, monkeypatch):
    _install_fake_mcp(monkeypatch)
    path = tmp_path / "a.mjs"
    for tool in (_fast_edit, _fast_batch_edit):
        path.write_text(_OLD_GO, encoding="utf-8")
        message = tool(path, _NEW_GO)
        assert path.read_text(encoding="utf-8") == _NEW_GO, message


def test_issue105_mcp_tools_refuse_to_guess_what_is_dropped(tmp_path, monkeypatch):
    _install_fake_mcp(monkeypatch)
    path = tmp_path / "a.mjs"
    path.write_text(_OLD_GO, encoding="utf-8")
    for tool in (_fast_edit, _fast_batch_edit):
        message = tool(path, _SHORT_GO)
        assert "leaves out 2 lines, starting with 'drop(h)'" in message
        assert path.read_text(encoding="utf-8") == _OLD_GO


def _fast_multi_edit(path, snippet):
    return asyncio.run(tools_edit.fast_multi_edit(json.dumps([
        {"file_path": str(path), "edits": [{"snippet": snippet, "replace": "go"}]},
    ])))


def test_issue105_mcp_tools_name_the_removed_lines(tmp_path, monkeypatch):
    _install_fake_mcp(monkeypatch)
    path = tmp_path / "a.mjs"
    swapped = "function go(h) {\n  one(h)\n  two(h)\n  return h\n}\n"
    for tool in (_fast_edit, _fast_batch_edit, _fast_multi_edit):
        path.write_text(_OLD_GO, encoding="utf-8")
        message = tool(path, swapped)
        assert path.read_text(encoding="utf-8") == swapped, message
        assert "2 original lines are not in the snippet, so they were changed or removed" in message


# ---------------------------------------------------------------------------
# Issue 106: a class edit through the MCP tools
# ---------------------------------------------------------------------------

_CLASS = "class go {\n  a() {\n    return 1\n  }\n  b() {\n    return 2\n  }\n}\n"


def test_issue106_mcp_tools_refuse_to_delete_a_method(tmp_path, monkeypatch):
    _install_fake_mcp(monkeypatch)
    path = tmp_path / "a.ts"
    path.write_text(_CLASS, encoding="utf-8")
    snippet = "class go {\n  x = 1\n  b() {\n    return 2\n  }\n}\n"
    for tool in (_fast_edit, _fast_batch_edit, _fast_multi_edit):
        message = tool(path, snippet)
        assert "leaves out go.a, so" in message
        assert "To rename a member, first change its definition with" in message
        assert path.read_text(encoding="utf-8") == _CLASS


def test_issue115_mcp_tools_refuse_to_delete_a_nested_class(tmp_path, monkeypatch):
    _install_fake_mcp(monkeypatch)
    path = tmp_path / "a.py"
    original = "class go:\n    x = 1\n\n    class In:\n        def m(self):\n            return 2\n"
    path.write_text(original, encoding="utf-8")
    for tool in (_fast_edit, _fast_batch_edit, _fast_multi_edit):
        message = tool(path, "class go:\n    x = 2\n")
        assert "leaves out go.In, so" in message
        assert path.read_text(encoding="utf-8") == original


@pytest.mark.parametrize(("original", "snippet"), [
    ("class go:\n    x = 1\n\n    class In:\n        def m(self):\n            return 2\n\n        def k(self):\n            return 3\n",
     "class go:\n    x = 2\n\n    class In:\n        def m(self):\n            return 2\n"),
    ("class go:\n    @property\n    def x(self):\n        return 1\n\n    @x.setter\n    def x(self, v):\n        self.y = v\n",
     "class go:\n    @property\n    def x(self):\n        return 9\n"),
], ids=["method inside a nested class", "setter"])
def test_issue115_mcp_tools_write_no_loss_inside_or_beside(tmp_path, monkeypatch, original, snippet):
    _install_fake_mcp(monkeypatch)
    path = tmp_path / "a.py"
    path.write_text(original, encoding="utf-8")
    for tool in (_fast_edit, _fast_batch_edit, _fast_multi_edit):
        message = tool(path, snippet)
        assert "leaves out go." in message
        assert path.read_text(encoding="utf-8") == original


def test_issue106_mcp_tools_place_a_field_at_the_end_of_the_class(tmp_path, monkeypatch):
    _install_fake_mcp(monkeypatch)
    path = tmp_path / "a.ts"
    for tool in (_fast_edit, _fast_batch_edit, _fast_multi_edit):
        path.write_text(_CLASS, encoding="utf-8")
        message = tool(path, "class go {\n  x = 1\n}\n")
        assert path.read_text(encoding="utf-8") == _CLASS[:-2] + "  x = 1\n}\n", message


def test_issue189_mcp_tools_say_when_nothing_changed(tmp_path, monkeypatch):
    _install_fake_mcp(monkeypatch)
    path = tmp_path / "a.ts"
    path.write_text(_CLASS, encoding="utf-8")
    before = path.stat()
    for tool in (_fast_edit, _fast_batch_edit, _fast_multi_edit):
        message = tool(path, _CLASS)
        assert f"No change resulted from the edits to {path}" in message, message
        assert "Applied 1 edit" not in message, message
    assert "Applied 0 edit(s) across 0 of 1 file(s)." in message
    assert (path.stat().st_mtime_ns, path.stat().st_ino) == (before.st_mtime_ns, before.st_ino)


def test_issue127_mcp_tools_change_a_method_beside_a_marker(tmp_path, monkeypatch):
    _install_fake_mcp(monkeypatch)
    path = tmp_path / "a.ts"
    for tool in (_fast_edit, _fast_batch_edit, _fast_multi_edit):
        path.write_text(_CLASS, encoding="utf-8")
        message = tool(path, "class go {\n  // ... existing code ...\n  b() {\n    return 9\n  }\n}\n")
        assert path.read_text(encoding="utf-8") == _CLASS.replace("return 2", "return 9"), message


# ---------------------------------------------------------------------------
# Issue 112: a failure of the shared model belongs to one edit
# ---------------------------------------------------------------------------


def test_issue112_a_model_failure_does_not_hide_the_files_already_written(tmp_path, monkeypatch):
    from fastedit.model_server import ModelRequestError

    _install_fake_mcp(monkeypatch)
    merge = tools_edit.batch_chunked_merge

    def failing(*args, **kwargs):
        if kwargs["file_path"].endswith("b.mjs"):
            raise ModelRequestError("the shared model process ended")
        return merge(*args, **kwargs)

    monkeypatch.setattr(tools_edit, "batch_chunked_merge", failing)
    paths = [tmp_path / name for name in ("a.mjs", "b.mjs", "c.mjs")]
    for path in paths:
        path.write_text(_OLD_GO, encoding="utf-8")
    message = asyncio.run(tools_edit.fast_multi_edit(json.dumps([
        {"file_path": str(path), "edits": [{"snippet": _NEW_GO, "replace": "go"}]}
        for path in paths
    ])))
    assert [path.read_text(encoding="utf-8") for path in paths] == [_NEW_GO, _OLD_GO, _NEW_GO]
    assert "2 of 3 file(s); 1 file(s) not written" in message
    assert "b.mjs: the shared model process ended" in message
    assert "file unchanged" in message


def test_issue112_an_http_backend_takes_no_model_slot(tmp_path, monkeypatch):
    from fastedit.inference.merge import MergeResult
    from fastedit.resource_hub import acquire_slot

    context = _install_fake_mcp(monkeypatch)

    class Http:
        def merge_auto(self, _original, _snippet, _language=None):
            return MergeResult("alpha\nbeta two\ngamma\ndelta\n", True, 1, 1.0, 1.0)

    context.update(backend_kind="llm", backend=Http())
    monkeypatch.setenv("FASTEDIT_HUB_DIR", str(tmp_path / "hub"))
    monkeypatch.setenv("FASTEDIT_SLOT_WAIT_TIMEOUT_S", "0.1")
    path = tmp_path / "a.txt"
    path.write_text("alpha\nbeta\ngamma\ndelta\n", encoding="utf-8")
    slot = acquire_slot("model")  # As the shared process does while it is loaded.
    try:
        message = asyncio.run(tools_edit.fast_edit(str(path), "alpha\nbeta two\ngamma\ndelta\n"))
    finally:
        slot.release()
    assert path.read_text(encoding="utf-8") == "alpha\nbeta two\ngamma\ndelta\n", message


# ---------------------------------------------------------------------------
# Issue 111: the MCP tools write a complete class, as the CLI does
# ---------------------------------------------------------------------------


def test_issue111_mcp_tools_write_a_complete_class(tmp_path, monkeypatch):
    _install_fake_mcp(monkeypatch)
    path = tmp_path / "a.ts"
    changed = _CLASS.replace("return 1", "return 9")
    added = _CLASS[:-2] + "  c() {\n    return 3\n  }\n}\n"
    for snippet in (changed, added):
        for tool in (_fast_edit, _fast_batch_edit, _fast_multi_edit):
            path.write_text(_CLASS, encoding="utf-8")
            message = tool(path, snippet)
            assert path.read_text(encoding="utf-8") == snippet, message


def test_issue111_a_method_is_renamed_first_then_the_class_is_written(tmp_path, monkeypatch):
    from fastedit.mcp import tools_ast

    context = _install_fake_mcp(monkeypatch)
    monkeypatch.setattr(tools_ast, "mcp", _FakeMcp(context))
    path = tmp_path / "a.ts"
    path.write_text(_CLASS, encoding="utf-8")
    snippet = _CLASS.replace("a()", "z()").replace("return 1", "return 9")
    assert "To rename a member, first change its definition with" in _fast_edit(path, snippet)
    assert path.read_text(encoding="utf-8") == _CLASS
    asyncio.run(tools_ast.fast_rename(str(path), "a", "z"))
    message = _fast_edit(path, snippet)
    assert path.read_text(encoding="utf-8") == snippet, message


# ---------------------------------------------------------------------------
# Issue 123: one of two methods with the same name
# ---------------------------------------------------------------------------


def test_issue123_mcp_tools_write_a_qualified_method(tmp_path, monkeypatch):
    _install_fake_mcp(monkeypatch)
    path = tmp_path / "a.ts"
    original = _CLASS + _CLASS.replace("class go", "class K")
    edit = {"snippet": "a() {\n  return 9\n}\n", "replace": "K.a"}
    expected = _CLASS + _CLASS.replace("class go", "class K").replace("return 1", "return 9")
    for call in (
        lambda: tools_edit.fast_edit(str(path), edit["snippet"], replace="K.a"),
        lambda: tools_edit.fast_batch_edit(str(path), json.dumps([edit])),
        lambda: tools_edit.fast_multi_edit(json.dumps([{"file_path": str(path), "edits": [edit]}])),
    ):
        path.write_text(original, encoding="utf-8")
        message = asyncio.run(call())
        assert path.read_text(encoding="utf-8") == expected, message


# ---------------------------------------------------------------------------
# Issue 107: the message names the lines that were kept
# ---------------------------------------------------------------------------


def test_issue107_mcp_tools_name_the_kept_lines(tmp_path, monkeypatch):
    _install_fake_mcp(monkeypatch)
    path = tmp_path / "a.py"
    head = "def go(h):\n    a = load(h)\n    log(h)\n"
    for tool in (_fast_edit, _fast_batch_edit, _fast_multi_edit):
        path.write_text(head + "    send(a)\n    return a\n", encoding="utf-8")
        message = tool(path, head + "    check(a)\n    done(a)\n")
        assert "2 original lines of 'go' that the snippet does not list were kept, starting with 'send(a)'" in message
        assert path.read_text(encoding="utf-8") == head + "    check(a)\n    done(a)\n    send(a)\n    return a\n"
