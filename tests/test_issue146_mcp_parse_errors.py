"""Issue 146: the MCP tools for move and delete do not break a file that parses."""

from __future__ import annotations

import asyncio
from collections import defaultdict
from types import SimpleNamespace

import pytest

pytest.importorskip("mcp")

from fastedit.inference import symbols
from fastedit.mcp import tools_ast
from fastedit.mcp.backup import BackupStore

ONLY_METHOD = "class K:\n    def go(self):\n        return 1\n\n\nclass L:\n    def be(self):\n        return 3\n"


@pytest.fixture
def call(tmp_path, monkeypatch):
    monkeypatch.setenv("FASTEDIT_BACKUP_DIR", str(tmp_path / "backups"))
    state = {"file_locks": defaultdict(asyncio.Lock), "backups": BackupStore()}
    context = SimpleNamespace(request_context=SimpleNamespace(lifespan_context=state))
    monkeypatch.setattr(tools_ast, "mcp", SimpleNamespace(get_context=lambda: context))
    path = tmp_path / "a.py"

    def run(source, tool, **arguments):
        path.write_text(source)
        answer = asyncio.run(getattr(tools_ast, tool)(file_path=str(path), **arguments))
        return answer, path.read_text()

    return run


MOVE = ("fast_move", {"symbol": "K.go", "after": "L.be"})
DELETE = ("fast_delete", {"symbol": "K.go", "force": True})


@pytest.mark.parametrize(("tool", "arguments"), [MOVE, DELETE])
def test_an_edit_that_breaks_a_file_is_refused(call, tool, arguments):
    answer, text = call(ONLY_METHOD, tool, **arguments)
    assert "has parse errors; refusing to write" in answer
    assert text == ONLY_METHOD


@pytest.mark.parametrize(("tool", "arguments", "kept"), [
    ("fast_move", {"symbol": "a", "after": "b"}, True), ("fast_delete", {"symbol": "a", "force": True}, False),
])
def test_a_broken_file_can_still_be_edited(call, tool, arguments, kept):
    source = "def a():\n    return 1\n\n\ndef b():\n    return 2\n\n\ndef bad(:\n    pass\n"
    answer, text = call(source, tool, **arguments)
    assert answer.startswith("Warning: parse errors after")
    assert text != source
    assert ("def a()" in text) is kept
    assert "def bad(:" in text


def test_a_move_whose_result_has_no_symbols_is_refused(tmp_path, monkeypatch):
    """No real file is known that gives this, so the symbol map of the result is replaced."""
    path = tmp_path / "a.py"
    source = "def a():\n    return 1\n\n\ndef b():\n    return 2\n"
    path.write_text(source)
    real = symbols.get_ast_map_from_source
    monkeypatch.setattr(symbols, "get_ast_map_from_source", lambda code, *rest: real(code, *rest) if code == source else [])
    with pytest.raises(ValueError, match="would not stand beside"):
        symbols.move_symbol(str(path), "a", "b", "python")
