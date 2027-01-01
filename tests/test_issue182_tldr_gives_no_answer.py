"""Issue 182: where the symbols come from `tldr`, a missing answer of it is not a missing symbol.

The user, 2026-12-26: "no fallback. if tldr is slow, it should simply wait and retry until it works."
"""

from __future__ import annotations

import asyncio
import json
import os
import shutil
import signal
import subprocess
import sys
import time
from pathlib import Path

import pytest
from time_limit import ENOUGH_TIME

from fastedit import tldr_process
from fastedit.inference.chunked_merge import chunked_merge
from fastedit.inference.symbols import delete_symbol, move_symbol

MISSING, BROKEN, KILLED, MEMORY, QUEUE, UNKNOWN = "missing", "broken", "killed", "too much memory", "no queue", "unknown file"
needs_tldr = pytest.mark.skipif(shutil.which("tldr") is None, reason="needs tldr")
REASONS = {MISSING: "is not installed", BROKEN: "could not be read", KILLED: "exit code -9", MEMORY: "memory budget exceeded", QUEUE: "governor unavailable"}


def _tldr(kind):
    def run(command, **_kwargs):
        assert command[0] == "tldr"
        if kind == MISSING:
            raise FileNotFoundError("tldr")
        code = {UNKNOWN: 11, KILLED: -9, MEMORY: 76, QUEUE: 1}.get(kind, 0)
        return subprocess.CompletedProcess(command, code, stdout="no json", stderr={MEMORY: "tldr: memory budget exceeded\n", QUEUE: "tldr: governor unavailable\n"}.get(kind, ""))

    return run


@pytest.fixture
def properties(tmp_path):
    path = tmp_path / "a.properties"
    path.write_text("A=1\nB=2\n")
    return path


@pytest.mark.parametrize("kind", REASONS)
def test_the_reason_is_named(kind, properties, monkeypatch):
    monkeypatch.setattr(tldr_process, "_finish", _tldr(kind))
    for call in (lambda: delete_symbol(str(properties), "A"), lambda: move_symbol(str(properties), "A", "B")):
        with pytest.raises(ValueError, match=REASONS[kind]) as caught:
            call()
        assert "not found" not in str(caught.value)
        assert "--lines FROM:TO" in str(caught.value)
    assert properties.read_text() == "A=1\nB=2\n"


def test_a_file_that_tldr_does_not_know_has_no_symbols(properties, monkeypatch):
    monkeypatch.setattr(tldr_process, "_finish", _tldr(UNKNOWN))
    with pytest.raises(ValueError, match=r"Symbol 'A' not found in .*Available: \[\]"):
        delete_symbol(str(properties), "A")


def test_the_command_line_without_tldr(properties, tmp_path):
    environment = dict(os.environ, PATH=str(tmp_path), FASTEDIT_BACKUP_DIR=str(tmp_path / "backups"))
    for arguments in (["edit", str(properties), "--replace", "A", "--snippet", "A=9"], ["delete", str(properties), "A", "--force"]):
        done = subprocess.run([sys.executable, "-m", "fastedit", *arguments], capture_output=True, text=True, timeout=ENOUGH_TIME, check=False, env=environment)
        assert done.returncode == 1
        assert "`tldr` is not installed" in done.stderr
        assert "not found" not in done.stderr
    assert Path(properties).read_text() == "A=1\nB=2\n"


def test_a_missing_answer_about_classes_is_named(properties, monkeypatch):
    """`structure` gives the symbols, `extract` the class of each: without that, `K.m` would be "not found"."""
    symbols = '{"files": [{"definitions": [{"name": "m", "kind": "method", "line_start": 1, "line_end": 1}]}]}'

    def run(command, **_options):
        found = command[1] == "structure"
        return subprocess.CompletedProcess(command, 0 if found else 76, stdout=symbols if found else "", stderr="")

    monkeypatch.setattr(tldr_process, "_finish", run)
    with pytest.raises(ValueError, match="gave no answer"):
        delete_symbol(str(properties), "K.m")


@pytest.fixture
def busy_twice(tmp_path, monkeypatch):
    """The real `tldr` behind a program that first says twice that it is busy."""
    program, counter = tmp_path / "bin" / "tldr", tmp_path / "asked"
    program.parent.mkdir()
    program.write_text(
        f"#!/bin/sh\necho x >> '{counter}'\n"
        f"if [ $(grep -c x '{counter}') -le 2 ]; then echo 'tldr: busy, 3 jobs queued, retry' >&2; exit 75; fi\n"
        f"exec '{shutil.which('tldr')}' \"$@\"\n"
    )
    program.chmod(0o755)
    monkeypatch.setenv("PATH", f"{program.parent}{os.pathsep}{os.environ['PATH']}")
    monkeypatch.setenv("FASTEDIT_BACKUP_DIR", str(tmp_path / "backups"))
    return counter


@needs_tldr
@pytest.mark.parametrize(("arguments", "text"), [
    (["edit", "a.properties", "--replace", "A", "--snippet", "A=9"], "A=9\nB=2\n"),
    (["delete", "a.properties", "A"], "B=2\n"), (["move", "a.properties", "A", "--after", "B"], "B=2\nA=1\n"),
    (["search", "A", "."], "A=1\nB=2\n"), (["rename-all", ".", "old", "new"], "A=1\nB=2\n"),
], ids=lambda value: value[0] if isinstance(value, list) else "")
def test_a_busy_tldr_is_asked_again(properties, busy_twice, arguments, text):
    code = properties.with_name("a.py")
    code.write_text("def old():\n    return 1\n\n\nold()\n")
    done = subprocess.run(
        [sys.executable, "-m", "fastedit", *arguments], cwd=properties.parent, capture_output=True, text=True, timeout=ENOUGH_TIME, check=False,
    )
    assert done.returncode == 0, done.stderr
    assert "busy" not in done.stderr
    assert busy_twice.read_text().count("x") >= 3
    assert properties.read_text() == text
    assert ("new()" in code.read_text()) is (arguments[0] == "rename-all")


def test_there_is_no_time_limit_and_a_long_wait_is_shown(monkeypatch, capsys):
    monkeypatch.setattr(tldr_process, "_SILENT_SECONDS", 0.05)
    limits = []

    class Slow(subprocess.Popen):
        def communicate(self, input=None, timeout=None):
            limits.append(timeout)
            return super().communicate(input, timeout)

    monkeypatch.setattr(tldr_process.subprocess, "Popen", lambda _command, **options: Slow([sys.executable, "-c", "import time; time.sleep(0.5); print('answer')"], **options))
    assert tldr_process.run_tldr("structure", "a.py").stdout == "answer\n"
    assert limits == [None]
    assert capsys.readouterr().err.count("still waiting for tldr") == 1


@pytest.mark.parametrize(("name", "language", "source"), [
    ("a.swift", "swift", "extension C {\n    func a() -> Int {\n        return 1\n    }\n}\n"),
    ("a.rs", "rust", "impl C {\n    fn a(&self) -> i32 {\n        1\n    }\n}\n"),
])
def test_a_complete_class_is_replaced_when_tldr_was_busy(name, language, source, monkeypatch):
    """Another parser took over, called the method "<anonymous>" and the class was refused for it."""
    monkeypatch.setattr(tldr_process, "_PAUSE_SECONDS", 0)
    answers = [75, 75, 0]
    definitions = '{"files": [{"definitions": [{"name": "a", "kind": "method", "line_start": 2, "line_end": 4}]}]}'

    def run(command, **_options):
        return subprocess.CompletedProcess(command, answers.pop(0) if answers else 0, stdout=definitions, stderr="")

    monkeypatch.setattr(tldr_process, "_finish", run)
    snippet = source.replace("1", "2")
    merged = chunked_merge(source, snippet, name, lambda *_a, **_k: pytest.fail("the model was asked"), language=language, replace="C")
    assert merged.merged_code == snippet
    assert not answers


@pytest.mark.parametrize("kind", [BROKEN, KILLED, MEMORY, QUEUE])
def test_an_edit_is_refused_when_the_names_in_the_snippet_are_not_known(kind, monkeypatch):
    """No other parser takes over, and the reason is named."""
    monkeypatch.setattr(tldr_process, "_finish", _tldr(kind))
    source = "impl C {\n    fn a(&self) -> i32 {\n        1\n    }\n}\n"
    with pytest.raises(ValueError, match=REASONS[kind]):
        chunked_merge(source, source.replace("1", "2"), "a.rs", lambda *_a, **_k: pytest.fail("the model was asked"), language="rust", replace="C")


@pytest.mark.skipif(sys.platform == "win32", reason="needs a shell script and SIGINT")
def test_ctrl_c_ends_the_wait_without_a_traceback(properties, tmp_path):
    program = tmp_path / "bin" / "tldr"
    program.parent.mkdir()
    program.write_text(f"#!/bin/sh\ntouch '{tmp_path / 'started'}'\nexec sleep 120\n")
    program.chmod(0o755)
    environment = dict(os.environ, PATH=f"{program.parent}{os.pathsep}{os.environ['PATH']}", FASTEDIT_BACKUP_DIR=str(tmp_path / "backups"))
    # Tests that run as a job in the background inherit that Ctrl-C is ignored.
    start = "import runpy, signal; signal.signal(signal.SIGINT, signal.default_int_handler); runpy.run_module('fastedit', run_name='__main__')"
    waiting = subprocess.Popen(
        [sys.executable, "-c", start, "edit", str(properties), "--replace", "A", "--snippet", "A=9"],
        env=environment, stderr=subprocess.PIPE, text=True, start_new_session=True,
    )
    end = time.monotonic() + ENOUGH_TIME
    while not (tmp_path / "started").exists() and time.monotonic() < end:
        time.sleep(0.05)
    os.killpg(waiting.pid, signal.SIGINT)
    _out, err = waiting.communicate(timeout=ENOUGH_TIME)
    assert waiting.returncode == 130
    assert "stopped while it waited for tldr" in err
    assert "Traceback" not in err
    assert properties.read_text() == "A=1\nB=2\n"


def test_a_failed_signature_check_is_said(tmp_path, monkeypatch):
    """It read as "not changed", so the callers were not checked and nobody was told."""
    from fastedit.inference.caller_safety import compute_signature_impact_note

    monkeypatch.setattr(tldr_process, "_finish", _tldr(QUEUE))
    note = compute_signature_impact_note(
        old_code="def a(x):\n    return x\n", new_code="def a(x, y):\n    return x\n", symbol="a", language="python",
        file_path=tmp_path / "a.py", project_root=tmp_path,
    )
    assert "not known whether the signature of 'a' changed (tldr: governor unavailable)" in note


def test_tldr_that_cannot_start_is_no_unchanged_signature(tmp_path, monkeypatch):
    from fastedit.inference.caller_safety import signature_changed

    def refuse(_command):
        raise PermissionError(13, "Permission denied")

    monkeypatch.setattr(tldr_process, "_finish", refuse)
    with pytest.raises(Exception, match="could not be started"):
        signature_changed("def a(x):\n    pass\n", "def a(x, y):\n    pass\n", "a", "python")


def test_a_wait_ends_with_its_block_and_later_ones_do_not(monkeypatch):
    """One stop flag for the whole process made every lookup after a server session fail."""
    answers = []

    async def session():
        with tldr_process.waits_end_here():
            waiting = asyncio.create_task(asyncio.to_thread(tldr_process.run_tldr, "structure", str(2 * ENOUGH_TIME)))
            await asyncio.sleep(0.5)
        with pytest.raises(tldr_process.WaitStopped):
            await waiting
        answers.append(await asyncio.to_thread(tldr_process.run_tldr, "short"))

    code = "import sys, time; time.sleep(int(sys.argv[2]) if sys.argv[1] == 'structure' else 0); print('answer')"
    real = subprocess.Popen
    monkeypatch.setattr(tldr_process.subprocess, "Popen", lambda command, **options: real([sys.executable, "-c", code, *command[1:]], **options))
    began = time.monotonic()
    asyncio.run(session())
    assert time.monotonic() - began < ENOUGH_TIME
    assert [answer.stdout for answer in [*answers, tldr_process.run_tldr("short")]] == ["answer\n"] * 2


@pytest.mark.skipif(sys.platform == "win32", reason="needs a shell script")
def test_the_server_ends_with_its_client_while_tldr_does_not_answer(tmp_path):
    """Python waits for its worker threads, so the server lived on until `tldr` answered."""
    pytest.importorskip("mcp")
    program = tmp_path / "bin" / "tldr"
    program.parent.mkdir()
    program.write_text(f"#!/bin/sh\necho $$ > '{tmp_path / 'started'}'\nexec sleep 120\n")
    program.chmod(0o755)
    environment = dict(
        os.environ, PATH=f"{program.parent}{os.pathsep}{os.environ['PATH']}", FASTEDIT_BACKUP_DIR=str(tmp_path / "backups"),
        FASTEDIT_MODEL_PATH=str(tmp_path),
    )
    server = subprocess.Popen(
        [sys.executable, "-c", "from fastedit.mcp_server import main; main()"],
        env=environment, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, text=True,
    )
    try:
        for message in (
            {"id": 1, "method": "initialize", "params": {"protocolVersion": "2025-03-26", "capabilities": {}, "clientInfo": {"name": "t", "version": "1"}}},
            {"method": "notifications/initialized"},
            {"id": 2, "method": "tools/call", "params": {"name": "fast_search", "arguments": {"query": "A", "path": str(tmp_path)}}},
        ):
            server.stdin.write(json.dumps({"jsonrpc": "2.0", **message}) + "\n")
            server.stdin.flush()
        end = time.monotonic() + ENOUGH_TIME
        started = tmp_path / "started"  # the shell makes the file first and writes the number a moment later
        while not (started.exists() and started.read_text().strip()) and time.monotonic() < end:
            time.sleep(0.05)
        server.stdin.close()
        server.wait(timeout=ENOUGH_TIME)
        with pytest.raises(ProcessLookupError):
            os.kill(int(started.read_text()), 0)
    finally:
        server.kill()


def test_the_read_tools_of_the_server_do_not_stop_other_requests(monkeypatch):
    """They ran on the event loop, so a wait for `tldr` would have stopped the whole server."""
    from fastedit.mcp import tools_read

    def slow(command, **_options):
        time.sleep(0.6)
        return subprocess.CompletedProcess(command, 0, stdout="found", stderr="")

    monkeypatch.setattr(tldr_process, "_finish", slow)

    async def both():
        search = asyncio.create_task(tools_read.fast_search("a", ".", mode="references"))
        await asyncio.sleep(0.1)
        early = not search.done()
        return early, await search

    assert asyncio.run(both()) == (True, "found")


def test_every_test_is_a_project_of_its_own(tmp_path):
    from fastedit.inference.caller_safety import _find_project_root

    root = _find_project_root(tmp_path / "a.py")
    assert root == tmp_path.parent.resolve()
    assert sorted(entry.name for entry in root.iterdir()) == ["pyproject.toml", "t"]
