"""Issue 212: a parse that hangs is ended by its processor time, and a slow machine is waited for."""
import importlib.util
import signal

import pytest

from fastedit.data_gen import ast_analyzer
from fastedit.data_gen.ast_analyzer import (
    ParseWatchdogTimeout,
    bounded_parse_diagnostics,
)

PROGRAM = ast_analyzer._WATCHDOG_WORKER_PROGRAM
PARSE = "diagnostics = analyzer._parse_diagnostics_unguarded(source, sys.argv[2])\n"
needs_the_limit = pytest.mark.skipif(importlib.util.find_spec("resource") is None, reason="Windows has no limit on processor time")


@pytest.fixture
def worker(monkeypatch):
    """Put *code* into the program of the worker: before all of it, or in the place of the parse."""
    assert PROGRAM.count(PARSE) == 1
    # The limits here are short. On an overloaded machine the worker gets a second of processor time only after more
    # than the 20 to 40 seconds that the clock would allow, and it is the processor time that is tested.
    monkeypatch.setattr(ast_analyzer, "_CLOCK_PER_PROCESSOR_SECOND", 600)

    def change(before="", parse=PARSE):
        monkeypatch.setattr(ast_analyzer, "_WATCHDOG_WORKER_PROGRAM", before + PROGRAM.replace(PARSE, parse))

    return change


@needs_the_limit
def test_a_worker_that_starts_late_is_waited_for(worker):
    worker(before="import time\ntime.sleep(2.5)\n")
    assert bounded_parse_diagnostics("x = 1\n", "python", timeout_seconds=1).is_valid


@needs_the_limit
def test_the_processor_time_of_the_start_does_not_count(worker):
    worker(before="import time\nwhile time.process_time() < 1.5:\n    pass\n")
    assert bounded_parse_diagnostics("x = 1\n", "python", timeout_seconds=1).is_valid


@needs_the_limit
@pytest.mark.parametrize("limit", [0.5, 1])
def test_a_parse_that_hangs_is_ended(worker, limit):
    worker(parse="while True:\n    pass\n")
    with pytest.raises(ParseWatchdogTimeout) as caught:
        bounded_parse_diagnostics("x = 1\n", "python", timeout_seconds=limit)
    assert caught.value.timeout_seconds == limit


@needs_the_limit
@pytest.mark.parametrize("how", ["ignored", "blocked"])
def test_a_parse_that_hangs_is_ended_when_the_program_keeps_the_signal_away(worker, how):
    """The worker inherits both from the program that holds fastedit."""
    worker(parse="while True:\n    pass\n")
    before = signal.getsignal(signal.SIGXCPU)
    try:
        if how == "ignored":
            signal.signal(signal.SIGXCPU, signal.SIG_IGN)
        else:
            signal.pthread_sigmask(signal.SIG_BLOCK, {signal.SIGXCPU})
        with pytest.raises(ParseWatchdogTimeout):
            bounded_parse_diagnostics("x = 1\n", "python", timeout_seconds=1)
    finally:
        signal.signal(signal.SIGXCPU, before)
        signal.pthread_sigmask(signal.SIG_UNBLOCK, {signal.SIGXCPU})


@pytest.mark.parametrize("parse", ["import os, signal\nos.kill(os.getpid(), signal.SIGTERM)\n", "raise SystemExit(3)\n"])
def test_a_crash_is_no_parse_that_hangs(worker, parse):
    worker(parse=parse)
    with pytest.raises(RuntimeError, match="worker for 'python' failed") as caught:
        bounded_parse_diagnostics("x = 1\n", "python")
    assert not isinstance(caught.value, ParseWatchdogTimeout)


@needs_the_limit
def test_a_worker_that_never_works_is_ended_by_the_clock(worker, monkeypatch):
    monkeypatch.setattr(ast_analyzer, "_CLOCK_PER_PROCESSOR_SECOND", 2)
    worker(before="import time\ntime.sleep(600)\n")
    with pytest.raises(RuntimeError, match="did not end in 2 seconds") as caught:
        bounded_parse_diagnostics("x = 1\n", "python", timeout_seconds=1)
    assert not isinstance(caught.value, ParseWatchdogTimeout)


def test_without_such_a_limit_the_clock_counts(worker, monkeypatch):
    """As on Windows."""
    monkeypatch.setattr(ast_analyzer, "_can_limit_processor_time", lambda: False)
    worker(before="import time\ntime.sleep(600)\n")
    with pytest.raises(ParseWatchdogTimeout):
        bounded_parse_diagnostics("x = 1\n", "python", timeout_seconds=1)
    worker()
    assert bounded_parse_diagnostics("x = 1\n", "python").is_valid


def test_none_is_no_limit(worker):
    worker(before="import sys\nassert not sys.argv[3]\n")
    assert bounded_parse_diagnostics("x = 1\n", "python", timeout_seconds=None).is_valid


@needs_the_limit
def test_a_lower_limit_of_the_user_stays(worker):
    """A hard limit that is set already cannot be raised, and asking for it would be an error."""
    worker(before="import resource\nresource.setrlimit(resource.RLIMIT_CPU, (5, 5))\n")
    assert bounded_parse_diagnostics("x = 1\n", "python").is_valid


@needs_the_limit
def test_only_the_soft_limit_is_set(worker):
    """Linux ends a process at its hard limit with SIGKILL, which would look like a crash."""
    worker(parse=(
        "assert resource.getrlimit(resource.RLIMIT_CPU) == (allowed, hard) and allowed < 20\n"
        "assert hard == resource.RLIM_INFINITY\n" + PARSE
    ))
    assert bounded_parse_diagnostics("x = 1\n", "python").is_valid
