from __future__ import annotations

import io
import math
import os
import select
import stat
import threading
import time
from concurrent.futures import Future
from concurrent.futures import TimeoutError as FutureTimeoutError
from typing import BinaryIO, TextIO

_READ_SIZE = 65_536

def _read_posix_pipe(fd: int, timeout_s: float, deadline: float) -> bytes:
    poller = select.poll()
    poller.register(fd, select.POLLIN)
    chunks: list[bytes] = []
    while True:
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            raise TimeoutError(f"stdin did not reach EOF within {timeout_s:g}s")
        events = poller.poll(math.ceil(min(remaining, 60.0) * 1000))
        if not events:
            continue
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            raise TimeoutError(f"stdin did not reach EOF within {timeout_s:g}s")
        chunk = os.read(fd, _READ_SIZE)
        if not chunk:
            return b"".join(chunks)
        chunks.append(chunk)


def _read_duplicated_fd(fd: int, timeout_s: float, deadline: float) -> bytes:
    duplicate = os.dup(fd)
    stop = threading.Event()
    result: Future[bytes] = Future()

    def read_worker() -> None:
        if not result.set_running_or_notify_cancel():
            return
        chunks: list[bytes] = []
        try:
            while not stop.is_set():
                chunk = os.read(duplicate, _READ_SIZE)
                if not chunk:
                    if not stop.is_set():
                        result.set_result(b"".join(chunks))
                    return
                chunks.append(chunk)
        except OSError as exc:
            if not stop.is_set():
                result.set_exception(exc)
        finally:
            os.close(duplicate)

    worker = threading.Thread(
        target=read_worker, name="fastedit-stdin-reader", daemon=True
    )
    try:
        worker.start()
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            raise FutureTimeoutError
        return result.result(timeout=remaining)
    except FutureTimeoutError as exc:
        raise TimeoutError(f"stdin did not reach EOF within {timeout_s:g}s") from exc
    finally:
        stop.set()
        if result.cancel():
            os.close(duplicate)


def read_stdin(stdin: TextIO | BinaryIO, timeout_s: float, *, binary: bool = False) -> str | bytes:
    """Read stdin through EOF within a deadline without locking Python stdin.

    Real descriptors use raw reads so an incomplete pipe cannot be mistaken
    for a complete payload and a timed-out worker never retains a buffered
    stream lock. Injected streams without a descriptor keep their native read.
    """
    try:
        fd = stdin.fileno()
    except (AttributeError, io.UnsupportedOperation):
        return stdin.buffer.read() if binary else stdin.read()

    deadline = time.monotonic() + timeout_s
    if os.name == "posix" and hasattr(select, "poll") and stat.S_ISFIFO(os.fstat(fd).st_mode):
        raw = _read_posix_pipe(fd, timeout_s, deadline)
    else:
        raw = _read_duplicated_fd(fd, timeout_s, deadline)

    if binary:
        return raw
    if os.name == "nt":
        return io.TextIOWrapper(io.BytesIO(raw), encoding="utf-8", errors="strict").read()
    return raw.decode("utf-8", errors="strict")
