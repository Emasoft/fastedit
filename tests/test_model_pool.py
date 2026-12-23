"""Issue 112: the MCP pool holds no model of its own.

It used to load ``size`` engines and keep them for as long as the server ran.
"""
import asyncio
import logging
import threading
import time
from concurrent.futures import ThreadPoolExecutor

import pytest

from fastedit import model_server
from fastedit.inference.merge import MergeResult
from fastedit.mcp.server import ModelPool
from fastedit.resource_hub import SlotWaitTimeout, acquire_slot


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


@pytest.mark.parametrize("threads", [1, 4])
def test_edits_at_once_never_load_a_second_model(monkeypatch, threads):
    """The pool reuses a thread before the model of its last edit is unloaded."""
    loaded, most = set(), []

    class Counted(FakeEngine):
        def __init__(self, path):
            super().__init__(path)
            loaded.add(id(self))
            most.append(len(loaded))

    unload = model_server.SharedEngine._unload

    def slow_unload(self):
        time.sleep(0.05)
        if self._own_engine is not None:
            loaded.discard(id(self._own_engine))
        unload(self)

    monkeypatch.setenv("FASTEDIT_SLOT_WAIT_TIMEOUT_S", "10")
    monkeypatch.setattr(model_server, "_build_mlx_engine", Counted)
    monkeypatch.setattr(model_server.SharedEngine, "_unload", slow_unload)
    pool = ModelPool("model")

    async def edit():
        async with pool.acquire() as engine:
            return await asyncio.to_thread(engine.merge_auto, "a", "b")

    async def scenario():
        asyncio.get_running_loop().set_default_executor(ThreadPoolExecutor(threads))
        return await asyncio.gather(*(edit() for _ in range(6)))

    assert [r.merged_code for r in asyncio.run(scenario())] == ["ab"] * 6
    assert most == [1] * 6


def test_a_cancelled_edit_keeps_its_slot_until_its_model_is_unloaded(monkeypatch):
    loading, go_on = threading.Event(), threading.Event()

    class Slow(FakeEngine):
        def __init__(self, path):
            super().__init__(path)
            loading.set()
            go_on.wait(10)

    monkeypatch.setattr(model_server, "_build_mlx_engine", Slow)

    async def edit():
        async with ModelPool("model").acquire() as engine:
            await asyncio.to_thread(engine.merge_auto, "a", "b")

    async def scenario():
        task = asyncio.create_task(edit())
        await asyncio.to_thread(loading.wait, 10)
        task.cancel()
        with pytest.raises(asyncio.CancelledError):
            await task
        monkeypatch.setenv("FASTEDIT_SLOT_WAIT_TIMEOUT_S", "0.1")
        try:
            with pytest.raises(SlotWaitTimeout):  # The model is still loading.
                acquire_slot("model")
        finally:
            go_on.set()

    asyncio.run(scenario())  # Ends after the thread of the merge has ended.
    acquire_slot("model").release()


def test_a_failed_load_can_be_tried_again(monkeypatch):
    class Broken(FakeEngine):
        def __init__(self, path):
            super().__init__(path)
            if self.built == 1:
                raise RuntimeError("no such model")

    engine = model_server.SharedEngine("model", Broken)
    with pytest.raises(RuntimeError, match="no such model"):
        engine.merge_auto("a", "b")
    assert engine.merge_auto("a", "b").merged_code == "ab"
    engine.close()
    acquire_slot("model").release()
