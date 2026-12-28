"""The one way to start ``tldr``: wait for its answer, and ask again while it is busy (issue #182).

``tldr`` puts its commands in a queue of the whole machine. After 90 seconds in it a command gives up with exit
code 75. A time limit here gave up even earlier, and the caller then took "no answer" for "nothing found".

Every command that fastedit gives to ``tldr`` only reads, so it can be given again.
"""

from __future__ import annotations

import contextlib
import contextvars
import subprocess
import sys
import threading
from collections.abc import Iterator

from .split_join import split_lines

_BUSY = 75
_UNKNOWN_FILE_TYPE = 11
# A busy machine can make the supervisor of `tldr` fail once (issue #229). A system that forbids its signals makes it fail
# each time, so this is not repeated without an end, as "busy" is.
_NOT_SUPERVISED = "tldr: governor failed to supervise the job"
_MORE_TRIES = 3
_PAUSE_SECONDS = 1.0
_SILENT_SECONDS = 10.0


class _Waits:
    """The waits of one block of :func:`waits_end_here`, or all those outside of one."""

    def __init__(self) -> None:
        self.stopped = threading.Event()
        self.running: set[subprocess.Popen] = set()


# asyncio hands the context on to its tasks and worker threads, so each wait knows the server session it belongs to.
_waits: contextvars.ContextVar[_Waits] = contextvars.ContextVar("fastedit_tldr_waits", default=_Waits())  # noqa: B039 -- shared on purpose: it is never stopped


class WaitStopped(RuntimeError):
    """The wait was ended from outside, so there is no answer."""


@contextlib.contextmanager
def waits_end_here() -> Iterator[None]:
    """When this block ends, so does every wait for ``tldr`` that began in it, also in a worker thread.

    For the MCP server: Python joins its worker threads before it exits, so a server whose client is gone would live
    on for as long as ``tldr`` takes.
    """
    waits = _Waits()
    token = _waits.set(waits)
    try:
        yield
    finally:
        waits.stopped.set()
        for process in list(waits.running):
            process.terminate()
        with contextlib.suppress(ValueError):  # left in another task than it was entered in
            _waits.reset(token)


def _finish(command: list[str]) -> subprocess.CompletedProcess:
    """Run *command* to its end. ``subprocess.run`` would not tell :func:`waits_end_here` which process it started."""
    waits = _waits.get()
    with subprocess.Popen(command, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True) as process:
        waits.running.add(process)
        try:
            if waits.stopped.is_set():  # after the last look at the running ones
                process.terminate()
            out, err = process.communicate()
        except BaseException:
            process.kill()
            raise
        finally:
            waits.running.discard(process)
    return subprocess.CompletedProcess(command, process.returncode, out, err)


def _say_that_it_waits() -> None:
    print("fastedit: still waiting for tldr (Ctrl-C stops)", file=sys.stderr, flush=True)


def run_tldr(*arguments: str) -> subprocess.CompletedProcess:
    """Run ``tldr`` to its end, however long that takes. FileNotFoundError when it is not installed."""
    notice = threading.Timer(_SILENT_SECONDS, _say_that_it_waits)
    notice.daemon = True
    notice.start()
    try:
        more_tries = _MORE_TRIES
        while True:
            result = _finish(["tldr", *arguments])
            if _waits.get().stopped.is_set():
                raise WaitStopped("the wait for tldr was stopped")
            if result.returncode != _BUSY:
                if not more_tries or result.returncode == 0 or _NOT_SUPERVISED not in (result.stderr or ""):
                    return result
                more_tries -= 1
            _waits.get().stopped.wait(_PAUSE_SECONDS)  # it can also say so at once, when the system has no process to give
    except KeyboardInterrupt:
        print("fastedit: stopped while it waited for tldr", file=sys.stderr)
        raise SystemExit(130) from None
    finally:
        notice.cancel()


def why_no_answer(result: subprocess.CompletedProcess) -> str:
    """Why ``tldr`` gave no answer, or "" when it gave one or does not know this type of file.

    A failed search must not read as "nothing found". The queue itself can fail (1), a file can be too large (6),
    the memory can run out (76), and a signal gives a negative code or one from 128 on.
    """
    if result.returncode in (0, _UNKNOWN_FILE_TYPE):
        return ""
    said = (result.stderr or "").strip()
    return split_lines(said)[0] if said else f"exit code {result.returncode}"
