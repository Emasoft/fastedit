"""Issue 229: when the supervisor of `tldr` fails once, fastedit asks again; when it always fails, it says so."""
import pytest

from fastedit import tldr_process

FAILED = "tldr: governor failed to supervise the job: Operation not permitted (os error 1)"


@pytest.fixture
def tldr(tmp_path, monkeypatch):
    """A `tldr` that fails *times* times, says *text* and then answers. It gives back how often it was started."""
    monkeypatch.setattr(tldr_process, "_PAUSE_SECONDS", 0)
    program, count = tmp_path / "tldr", tmp_path / "count"
    count.write_text("")
    monkeypatch.setenv("PATH", f"{tmp_path}:/usr/bin:/bin")

    def make(times, text, code=1):
        program.write_text(
            f"#!/bin/sh\necho x >> '{count}'\nif [ $(grep -c x '{count}') -le {times} ]; then echo '{text}' >&2; exit {code}; fi\necho answer\n"
        )
        program.chmod(0o755)
        return lambda: count.read_text().count("x")

    return make


@pytest.mark.parametrize("times", [1, 3])
def test_it_is_asked_again(tldr, times):
    starts = tldr(times, FAILED)
    result = tldr_process.run_tldr("structure", "a.py")
    assert (result.returncode, result.stdout, starts()) == (0, "answer\n", times + 1)


def test_it_is_not_asked_without_an_end(tldr):
    starts = tldr(1000, FAILED)
    result = tldr_process.run_tldr("structure", "a.py")
    assert tldr_process.why_no_answer(result) == FAILED
    assert starts() == 4


def test_another_failure_is_not_repeated(tldr):
    starts = tldr(1000, "tldr: no such file")
    assert tldr_process.run_tldr("structure", "a.py").returncode == 1
    assert starts() == 1


def test_a_busy_tldr_is_still_asked_until_it_answers(tldr):
    starts = tldr(6, "tldr: busy, 3 jobs queued, retry", code=75)
    assert tldr_process.run_tldr("structure", "a.py").stdout == "answer\n"
    assert starts() == 7
