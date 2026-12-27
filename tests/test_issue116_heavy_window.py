"""Issue 116: the limit on big-file edits did not hold inside one MCP server."""

from __future__ import annotations

import asyncio
import contextlib
import dataclasses
import json
import threading
from concurrent.futures import ThreadPoolExecutor

import pytest

pytest.importorskip("mcp")

from test_mcp_fast_edit_parse_gate import _install_fake_mcp, _result

from fastedit import resource_hub
from fastedit.mcp import tools_edit

OLD, NEW = "def a():\n    return 1\n", "def a():\n    return 2\n"
TOOLS = ["fast_edit", "fast_batch_edit", "fast_multi_edit"]


@pytest.fixture
def big_files(tmp_path, monkeypatch):
    """One heavy slot, a short wait between two looks at it, and four files that count as big."""
    limits = dataclasses.replace(resource_hub.load_limits(), max_heavy_jobs=1, heavy_file_bytes=1, slot_wait_timeout_s=20)
    monkeypatch.setenv("FASTEDIT_HUB_DIR", str(tmp_path / "hub"))
    monkeypatch.setenv("FASTEDIT_BACKUP_DIR", str(tmp_path / "backups"))
    monkeypatch.setattr(resource_hub, "load_limits", lambda: limits)
    monkeypatch.setattr(resource_hub, "_POLL_INTERVAL_S", 0.02)
    paths = [tmp_path / f"big{number}.py" for number in range(4)]
    for path in paths:
        path.write_text(OLD)
    return paths


@pytest.fixture
def inside(monkeypatch):
    """How many edits are inside the heavy window at once: now, and at most. The lock of the file is the next thing they take."""
    count = {"now": 0, "most": 0}
    take = tools_edit.edit_lock_or_refusal

    @contextlib.asynccontextmanager
    async def counted(path):
        count["now"] += 1
        count["most"] = max(count["most"], count["now"])
        try:
            async with take(path) as refusal:
                yield refusal
        finally:
            count["now"] -= 1

    monkeypatch.setattr(tools_edit, "edit_lock_or_refusal", counted)
    return count


def _slot_is_free() -> bool:
    try:
        fd = resource_hub._open_and_lock(resource_hub._slot_file("heavy", 0))
    except OSError:
        return False
    resource_hub.os.close(fd)
    return True


async def _until_the_slot_is_free() -> bool:
    for _ in range(500):
        if _slot_is_free():
            return True
        await asyncio.sleep(0.01)
    return False


def _use(monkeypatch, tool: str, merge):
    """The call of *tool* for one file, with *merge* in the place of the merge."""
    _install_fake_mcp(monkeypatch)
    monkeypatch.setattr(tools_edit, "chunked_merge", merge)
    monkeypatch.setattr(tools_edit, "batch_chunked_merge", merge)
    edit = {"replace": "a", "snippet": NEW}

    def call(path):
        if tool == "fast_edit":
            return tools_edit.fast_edit(file_path=str(path), edit_snippet=NEW, replace="a")
        if tool == "fast_batch_edit":
            return tools_edit.fast_batch_edit(file_path=str(path), edits=json.dumps([edit]))
        return tools_edit.fast_multi_edit(file_edits=json.dumps([{"file_path": str(path), "edits": [edit]}]))

    return call


@pytest.mark.parametrize("threads", [1, 2])
@pytest.mark.parametrize("tool", TOOLS)
def test_one_edit_is_inside_at_a_time(big_files, inside, monkeypatch, tool, threads):
    """More calls than threads, so that a thread that has a slot is asked for the next one."""
    call = _use(monkeypatch, tool, lambda original_code, *_args, **_kwargs: _result(original_code.replace("1", "2"), parse_valid=True))

    async def all_of_them():
        asyncio.get_running_loop().set_default_executor(ThreadPoolExecutor(threads))
        return await asyncio.gather(*(call(path) for path in big_files))

    messages = asyncio.run(all_of_them())
    assert not any(message.startswith("Error") for message in messages), messages
    assert [path.read_text() for path in big_files] == [NEW] * 4
    assert inside["most"] == 1
    assert _slot_is_free()


def test_a_call_that_is_cancelled_while_it_waits_takes_no_slot(big_files, monkeypatch):
    call = _use(monkeypatch, "fast_edit", lambda *_args, **_kwargs: pytest.fail("the edit went on"))
    holder = resource_hub._open_and_lock(resource_hub._slot_file("heavy", 0))

    async def run():
        waiting = asyncio.create_task(call(big_files[0]))
        await asyncio.sleep(0.1)
        waiting.cancel()
        with pytest.raises(asyncio.CancelledError):
            await waiting
        resource_hub.os.close(holder)
        await asyncio.sleep(0.2)  # a thread that still waits would take it now
        assert _slot_is_free()

    asyncio.run(run())
    assert big_files[0].read_text() == OLD


@pytest.mark.parametrize("tool", TOOLS)
def test_the_slot_of_a_cancelled_edit_is_free_when_its_merge_has_ended(big_files, monkeypatch, tool):
    started, go_on = threading.Event(), threading.Event()

    def merge(original_code, *_args, **_kwargs):
        started.set()
        go_on.wait(20)
        return _result(original_code.replace("1", "2"), parse_valid=True)

    call = _use(monkeypatch, tool, merge)

    async def run():
        running = asyncio.create_task(call(big_files[0]))
        if not await asyncio.to_thread(started.wait, 20):
            pytest.fail("the merge did not start")
        running.cancel()
        with pytest.raises(asyncio.CancelledError):
            await running
        try:
            assert not _slot_is_free()
        finally:
            go_on.set()
        assert await _until_the_slot_is_free()

    asyncio.run(run())
    assert big_files[0].read_text() == OLD


def test_a_wait_that_is_too_long_is_a_refusal(big_files, monkeypatch):
    limits = dataclasses.replace(resource_hub.load_limits(), slot_wait_timeout_s=0)
    monkeypatch.setattr(resource_hub, "load_limits", lambda: limits)

    async def run():
        async with tools_edit.heavy_window_or_refusal(big_files[0]), tools_edit.heavy_window_or_refusal(big_files[1]) as refusal:
            assert refusal is not None
            assert "queued too long for a heavy slot" in refusal

    asyncio.run(run())


@pytest.mark.usefixtures("big_files")
def test_a_thread_still_shares_its_own_slot():
    first = resource_hub.acquire_slot("heavy")
    second = resource_hub.acquire_slot("heavy")
    assert second is first
    second.release()
    assert not _slot_is_free()
    first.release()
    assert _slot_is_free()
