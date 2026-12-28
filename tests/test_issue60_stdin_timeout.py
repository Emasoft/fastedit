from __future__ import annotations

import io
import os
import subprocess
import sys
import threading
from pathlib import Path

import pytest
from time_limit import ENOUGH_TIME

from fastedit import stdin_io
from fastedit.stdin_io import read_stdin

PROJECT_ROOT = Path(__file__).resolve().parent.parent


def _reader(fd: int) -> io.BufferedReader:
    return os.fdopen(fd, "rb", closefd=False)


def _close_after(fd: int, delay: float) -> threading.Timer:
    timer = threading.Timer(delay, os.close, args=(fd,))
    timer.start()
    return timer


def test_pipe_payload_without_eof_times_out_instead_of_returning_partial_data():
    read_fd, write_fd = os.pipe()
    stdin = _reader(read_fd)
    timer = _close_after(write_fd, 1.0)
    try:
        os.write(write_fd, b"short partial payload")
        with pytest.raises(TimeoutError):
            read_stdin(stdin, 0.05)
    finally:
        stdin.close()
        timer.cancel()
        timer.join()
        try:
            os.close(write_fd)
        except OSError:
            pass
        os.close(read_fd)


def test_pipe_text_waits_for_eof_and_preserves_utf8_and_line_endings():
    read_fd, write_fd = os.pipe()
    stdin = _reader(read_fd)
    try:
        os.write(write_fd, "café\r\nsecond\rthird\r\n".encode())
        os.close(write_fd)
        write_fd = -1
        result = read_stdin(stdin, 1.0)
        if os.name == "nt":
            assert result == "café\nsecond\nthird\n"
        else:
            assert result == "café\r\nsecond\rthird\r\n"
    finally:
        stdin.close()
        os.close(read_fd)
        if write_fd >= 0:
            os.close(write_fd)


def test_pipe_binary_read_preserves_invalid_utf8_bytes():
    read_fd, write_fd = os.pipe()
    stdin = _reader(read_fd)
    payload = b"\xff\x00\xc3(\r\n"
    try:
        os.write(write_fd, payload)
        os.close(write_fd)
        write_fd = -1
        assert read_stdin(stdin, 1.0, binary=True) == payload
    finally:
        stdin.close()
        os.close(read_fd)
        if write_fd >= 0:
            os.close(write_fd)


def test_redirected_file_uses_duplicated_raw_descriptor(tmp_path: Path):
    payload = b"file\xff\x00\r\n"
    source = tmp_path / "input.bin"
    source.write_bytes(payload)
    with source.open("rb") as stdin:
        assert read_stdin(stdin, 1.0, binary=True) == payload


def test_duplicated_descriptor_timeout_uses_worker_and_closes_duplicate(monkeypatch):
    read_fd, write_fd = os.pipe()
    stdin = _reader(read_fd)
    original_dup = os.dup
    original_close = os.close
    duplicated_fd = None
    duplicate_closed = threading.Event()

    def tracked_dup(fd: int) -> int:
        nonlocal duplicated_fd
        duplicated_fd = original_dup(fd)
        return duplicated_fd

    def tracked_close(fd: int) -> None:
        original_close(fd)
        if fd == duplicated_fd:
            duplicate_closed.set()

    monkeypatch.setattr(stdin_io.os, "dup", tracked_dup)
    monkeypatch.setattr(stdin_io.os, "close", tracked_close)
    monkeypatch.setattr(stdin_io.stat, "S_ISFIFO", lambda _mode: False)
    timer = _close_after(write_fd, 1.0)
    try:
        os.write(write_fd, b"fallback partial payload")
        with pytest.raises(TimeoutError):
            read_stdin(stdin, 0.05)
    finally:
        stdin.close()
        timer.cancel()
        timer.join()
        try:
            os.close(write_fd)
        except OSError:
            pass
        os.close(read_fd)
    assert duplicate_closed.wait(1.0)


def test_stream_without_descriptor_uses_text_or_binary_read():
    class InjectedStream:
        def __init__(self, value: str, raw: bytes):
            self.value = value
            self.buffer = io.BytesIO(raw)

        def fileno(self):
            raise io.UnsupportedOperation("no descriptor")

        def read(self):
            return self.value

    text = InjectedStream("hello", b"\xff")
    binary = InjectedStream("unused", b"\xff\x00")
    assert read_stdin(text, 1.0) == "hello"
    assert read_stdin(binary, 1.0, binary=True) == b"\xff\x00"


def test_cli_create_times_out_when_partial_stdin_stays_open(tmp_path: Path):
    target = tmp_path / "created.txt"
    backups = tmp_path / "backups"
    env = os.environ.copy()
    env.update(
        PYTHONPATH=str(PROJECT_ROOT / "src"),
        FASTEDIT_BACKUP_DIR=str(backups),
        FASTEDIT_NO_UPDATE_CHECK="1",
        FASTEDIT_STDIN_TIMEOUT_S="0.1",
    )
    read_fd, write_fd = os.pipe()
    try:
        os.write(write_fd, b"short partial payload")
        completed = subprocess.run(
            [sys.executable, "-m", "fastedit", "create", str(target)],
            cwd=tmp_path,
            env=env,
            stdin=read_fd,
            capture_output=True,
            text=True,
            timeout=ENOUGH_TIME,
            check=False,
        )
    finally:
        os.close(read_fd)
        os.close(write_fd)
    assert completed.returncode == 1
    assert "timed out" in completed.stderr
    assert "Fatal Python error" not in completed.stderr
    assert not target.exists()
