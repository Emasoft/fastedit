"""Issue 117: rare leftovers of the shared model. No real model is loaded."""
import asyncio
import os
import tempfile
import threading
import time
from pathlib import Path

import pytest

from fastedit import model_server
from fastedit.inference.merge import MergeResult
from fastedit.mcp.server import ModelPool
from fastedit.model_server import (
    ModelRequestError,
    ModelServerUnavailable,
    SharedEngine,
)
from fastedit.resource_hub import acquire_slot

needs_sockets = pytest.mark.skipif(not hasattr(os, "getuid"), reason="the shared process needs Unix sockets")


class Engine:
    def __init__(self, _path):
        pass

    def merge_auto(self, original, snippet):
        return MergeResult(original + snippet, True, 1, 1.0, 1.0)


@pytest.fixture
def long_hub(tmp_path, monkeypatch):
    hub = tmp_path / ("h" * 100)  # The path of a socket in it is too long for a socket.
    hub.mkdir()
    monkeypatch.setenv("FASTEDIT_HUB_DIR", str(hub))
    return hub


@needs_sockets
def test_programs_with_other_temporary_folders_share_one_socket(long_hub, monkeypatch):
    """Each took its own folder for the socket, so one could not reach the process of the other."""
    paths = set()
    for _program in range(2):
        with tempfile.TemporaryDirectory(dir="/tmp") as folder:  # Short enough to hold a socket.
            monkeypatch.setenv("TMPDIR", folder)
            monkeypatch.setattr(tempfile, "tempdir", folder)
            paths.add(model_server.socket_path())
    assert len(paths) == 1


@needs_sockets
def test_a_link_to_the_hub_leads_to_the_same_socket(long_hub, tmp_path, monkeypatch):
    direct = model_server.socket_path()
    (tmp_path / "link").symlink_to(long_hub)
    monkeypatch.setenv("FASTEDIT_HUB_DIR", str(tmp_path / "link"))
    assert model_server.socket_path() == direct


@needs_sockets
def test_without_a_folder_for_the_socket_the_model_loads_here(long_hub, monkeypatch):
    make = Path.mkdir

    def mkdir(self, *args, **kwargs):
        if self.name == f"fastedit-{os.getuid()}":
            raise PermissionError(13, "Permission denied", str(self))
        return make(self, *args, **kwargs)

    monkeypatch.setattr(Path, "mkdir", mkdir)
    monkeypatch.setenv("FASTEDIT_SHARED_MODEL", "1")
    with pytest.raises(ModelServerUnavailable, match="Permission denied"):
        model_server.socket_path()
    engine = SharedEngine("model", Engine)
    assert engine.merge_auto("a", "b").merged_code == "ab"
    engine.close()


@needs_sockets
def test_a_folder_of_another_user_is_refused(long_hub, monkeypatch):
    """The folder is made by the real user, and the program believes that it is another one."""
    other = os.getuid() + 990117
    monkeypatch.setattr(os, "getuid", lambda: other)
    folder = Path(f"/tmp/fastedit-{other}")
    folder.mkdir(mode=0o700)
    try:
        with pytest.raises(ModelServerUnavailable, match="not private to this user"):
            model_server.socket_path()
    finally:
        folder.rmdir()


def test_the_slot_is_free_when_the_memory_cannot_be_freed(monkeypatch):
    monkeypatch.setenv("FASTEDIT_SHARED_MODEL", "0")
    monkeypatch.setenv("FASTEDIT_SLOT_WAIT_TIMEOUT_S", "0.1")

    def fail():
        raise RuntimeError("free failed")

    engine = SharedEngine("model", Engine)
    engine.merge_auto("a", "b")
    monkeypatch.setattr(model_server, "_free_model_memory", fail)
    with pytest.raises(RuntimeError, match="free failed"):
        engine.close()
    acquire_slot("model", reentrant=False).release()


def test_a_cancelled_edit_leaves_the_queue_for_the_slot(monkeypatch):
    monkeypatch.setenv("FASTEDIT_SHARED_MODEL", "0")
    monkeypatch.setenv("FASTEDIT_SLOT_WAIT_TIMEOUT_S", "60")
    waiting, outcome = threading.Event(), []
    acquire = model_server.acquire_slot

    def announced(*args, **kwargs):
        waiting.set()
        return acquire(*args, **kwargs)

    monkeypatch.setattr(model_server, "acquire_slot", announced)
    engine = SharedEngine("model", Engine)

    def merge():
        try:
            engine.merge_auto("a", "b")
        except ModelRequestError as error:
            outcome.append(str(error))

    slot = acquire_slot("model")
    try:
        thread = threading.Thread(target=merge, daemon=True)
        thread.start()
        assert waiting.wait(20)
        start = time.monotonic()
        engine.close()
        thread.join(30)  # Half of its limit; it looks twice a second.
        assert not thread.is_alive(), f"still in the queue after {time.monotonic() - start:.0f}s"
    finally:
        slot.release()
    assert outcome == ["this edit has ended, so its merge does not run"]


def test_a_cancelled_call_of_the_server_ends_its_waiting_thread(tmp_path, monkeypatch):
    """Through the pool, whose own thread closes the engine."""
    (tmp_path / "model").mkdir()
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("FASTEDIT_SHARED_MODEL", "0")
    monkeypatch.setenv("FASTEDIT_SLOT_WAIT_TIMEOUT_S", "60")
    monkeypatch.setattr(model_server, "_build_mlx_engine", Engine)
    waiting, ended = threading.Event(), threading.Event()
    acquire = model_server.acquire_slot

    def announced(*args, **kwargs):
        waiting.set()
        try:
            return acquire(*args, **kwargs)
        finally:
            ended.set()

    monkeypatch.setattr(model_server, "acquire_slot", announced)

    async def edit():
        async with ModelPool("model").acquire() as engine:
            await asyncio.to_thread(engine.merge_auto, "a", "b")

    async def scenario():
        call = asyncio.create_task(edit())
        assert await asyncio.to_thread(waiting.wait, 20)
        call.cancel()
        with pytest.raises(asyncio.CancelledError):
            await call
        return await asyncio.to_thread(ended.wait, 30)  # Half of its limit; it looks twice a second.

    slot = acquire_slot("model")
    try:
        assert asyncio.run(scenario()), "the thread still waits for the slot"
    finally:
        slot.release()
