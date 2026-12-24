"""Issue 147: the MCP tools for move and delete keep the encoding of the file."""

from __future__ import annotations

import asyncio
from collections import defaultdict
from types import SimpleNamespace

import pytest

pytest.importorskip("mcp")

from fastedit.mcp import tools_ast
from fastedit.mcp.backup import BackupStore

SOURCE = "# é\ndef a():\n    return 'café'\n\n\ndef b():\n    return 2\n"


@pytest.mark.parametrize("encoding", ["latin-1", "utf-8", "utf-8-sig"])
@pytest.mark.parametrize(("tool", "arguments"), [("fast_move", {"symbol": "a", "after": "b"}), ("fast_delete", {"symbol": "b", "force": True})])
def test_the_file_keeps_its_encoding(tmp_path, monkeypatch, encoding, tool, arguments):
    monkeypatch.setenv("FASTEDIT_BACKUP_DIR", str(tmp_path / "backups"))
    state = {"file_locks": defaultdict(asyncio.Lock), "backups": BackupStore()}
    context = SimpleNamespace(request_context=SimpleNamespace(lifespan_context=state))
    monkeypatch.setattr(tools_ast, "mcp", SimpleNamespace(get_context=lambda: context))
    path = tmp_path / "a.py"
    path.write_bytes(SOURCE.encode(encoding))
    asyncio.run(getattr(tools_ast, tool)(file_path=str(path), **arguments))
    result = path.read_bytes()
    assert result != SOURCE.encode(encoding)
    assert result.decode(encoding).startswith("# é\n")
    assert "def a():\n    return 'café'\n" in result.decode(encoding)
