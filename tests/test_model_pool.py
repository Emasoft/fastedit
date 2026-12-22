"""Issue 112: the MCP pool holds no model of its own.

It used to load ``size`` engines and keep them for as long as the server ran.
"""
import asyncio
import logging

import pytest

from fastedit import model_server
from fastedit.inference.merge import MergeResult
from fastedit.mcp.server import ModelPool
from fastedit.resource_hub import acquire_slot


class FakeEngine:
    built = 0

    def __init__(self, _path):
        type(self).built += 1

    def merge_auto(self, original, snippet, language=None):
        return MergeResult(original + snippet, True, 1, 1.0, 1.0)


@pytest.fixture(autouse=True)
def _engine_in_this_process(monkeypatch):
    monkeypatch.setenv("FASTEDIT_SHARED_MODEL", "0")
    monkeypatch.setenv("FASTEDIT_SLOT_WAIT_TIMEOUT_S", "2")
    monkeypatch.setattr(model_server, "_build_mlx_engine", FakeEngine)
    FakeEngine.built = 0


def _merge(pool):
    async def scenario():
        async with pool.acquire() as engine:
            return await asyncio.to_thread(engine.merge_auto, "a", "b")

    return asyncio.run(scenario())


def test_acquire_alone_loads_nothing():
    async def scenario():
        async with ModelPool("model").acquire():
            pass

    asyncio.run(scenario())
    assert FakeEngine.built == 0


def test_a_server_gives_its_model_and_its_slot_back_after_each_edit():
    pool = ModelPool("model")
    assert _merge(pool).merged_code == "ab"
    acquire_slot("model").release()  # Another process can load a model now.
    assert _merge(pool).merged_code == "ab"
    assert FakeEngine.built == 2


def test_a_larger_pool_adds_no_copies(caplog):
    with caplog.at_level(logging.WARNING, logger="fastedit.mcp"):
        pool = ModelPool("model", size=3)
    assert "FASTEDIT_POOL_SIZE=3 is ignored" in caplog.text
    _merge(pool)
    assert FakeEngine.built == 1
