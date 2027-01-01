"""Issue 227: what a step of an edit says is shown when the model is asked or the edit fails, not after a right edit."""
import contextlib
import json
import logging
import subprocess
import sys

import pytest
from time_limit import ENOUGH_TIME

from fastedit.inference.chunked_merge import chunked_merge
from fastedit.inference.inner_steps import InnerSteps, holds_inner_steps, inner_step
from fastedit.inference.merge import MergeResult

KOTLIN = "class C {\n    // Note.\n    fun alpha(x: Int): Int {\n        one()\n        s31()\n        three()\n    }\n}\n"
WHOLE = "    fun alpha(x: Int): Int {\n        one()\n        s186()\n        three()\n    }\n"
PYTHON = "def alpha(x):\n    one(x)\n    two(x)\n    three(x)\n    return x\n\n\ndef z():\n    return 1\n"
BODY = "    one(x)\n    fresh(x)\n    three(x)\n"  # some lines of the body: only the model can place them


@pytest.fixture
def run(tmp_path, monkeypatch):
    monkeypatch.setenv("FASTEDIT_BACKUP_DIR", str(tmp_path / "backups"))
    monkeypatch.setenv("FASTEDIT_MODEL_PATH", str(tmp_path / "no-model"))

    def command(name, text, *arguments):
        path = tmp_path / name
        path.write_text(text)
        done = subprocess.run(
            [sys.executable, "-m", "fastedit", arguments[0], str(path), *arguments[1:]],
            capture_output=True, text=True, timeout=ENOUGH_TIME, check=False,
        )
        return done.returncode, path.read_text(), done.stderr

    return command


@pytest.mark.parametrize("command", ["edit", "batch-edit"])
def test_a_right_edit_without_the_model_says_nothing_of_its_steps(run, command):
    arguments = ("--replace", "alpha", "--snippet", WHOLE) if command == "edit" else ("--edits", json.dumps([{"replace": "alpha", "snippet": WHOLE}]))
    assert run("a.kt", KOTLIN, command, *arguments) == (0, KOTLIN.replace("s31", "s186"), "")


def test_a_line_that_is_left_out_is_still_named(tmp_path, run):
    path = tmp_path / "a.py"
    path.write_text(PYTHON)
    done = subprocess.run(
        [sys.executable, "-m", "fastedit", "edit", str(path), "--replace", "alpha", "--snippet", "def alpha(x):\n    one(x)\n    three(x)\n    return x\n"],
        capture_output=True, text=True, timeout=ENOUGH_TIME, check=False,
    )
    assert path.read_text() == PYTHON.replace("    two(x)\n", "")
    assert "1 original line is not in the snippet and was removed: 'two(x)'" in done.stdout


def test_a_refused_edit_says_the_reason_before_the_error(run):
    source = "object A {\n  def alpha(): Int = {\n    old()\n  }\n}\n"
    code, now, said = run("a.scala", source, "edit", "--replace", "alpha", "--snippet", "  def alpha(): Int = {\n    new()\n  }\n")
    assert (code, now) == (1, source)
    assert said.index("unmentioned original line dropped: 'old()'") < said.index("has parse errors; refusing to write")


def test_the_reason_comes_before_the_request(caplog):
    told = []

    def model(chunk, _snippet, _language):
        told.append([record.message for record in caplog.records if record.levelno == logging.WARNING])
        return MergeResult(chunk.replace("two(x)", "fresh(x)"), True, 1, 1.0, 1.0)

    result = chunked_merge(PYTHON, BODY, "a.py", model, language="python", replace="alpha")
    assert result.model_tokens
    assert any("falling through to the model" in message for message in told[0])


def test_the_reason_comes_before_the_error_that_there_is_no_model(run):
    source = "# T\n\n## alpha\n\none\ntwo\nthree\n\n## z\n\nx\n"
    code, now, said = run("a.md", source, "edit", "--replace", "alpha", "--snippet", "## alpha\n\none\nfresh\n")
    assert (code, now) == (1, source)
    assert said.index("would delete original lines the snippet does not restate") < said.index("Error: there is no model folder")


def test_in_a_batch_only_the_edit_that_asks_says_its_reason(run):
    first = PYTHON[:PYTHON.index("\n\n\n") + 1].replace("alpha", "z")
    source = PYTHON[:PYTHON.index("def z")] + first
    edits = [{"replace": "z", "snippet": first.replace("two(x)", "s186()")}, {"replace": "alpha", "snippet": BODY}]
    code, _now, said = run("a.py", source, "batch-edit", "--edits", json.dumps(edits))
    assert code == 1
    assert said.index("replace='alpha'") < said.index("Error: ")
    assert "replace='z'" not in said  # its message waited too, and it needed no model


def test_a_batch_that_is_refused_at_its_end_says_the_reason(run):
    source = "object A {\n  def alpha(): Int = {\n    old()\n  }\n}\n"
    edits = json.dumps([{"replace": "alpha", "snippet": "  def alpha(): Int = {\n    new()\n  }\n"}])
    code, now, said = run("a.scala", source, "batch-edit", "--edits", edits)
    assert (code, now) == (1, source)
    assert said.index("unmentioned original line dropped: 'old()'") < said.index("has parse errors; refusing to write")


def test_several_files(run, tmp_path):
    right, source = tmp_path / "b.kt", "object A {\n  def alpha(): Int = {\n    old()\n  }\n}\n"
    right.write_text(KOTLIN)

    def files(snippet):
        return json.dumps([
            {"file_path": str(right), "edits": [{"replace": "alpha", "snippet": WHOLE}]},
            {"file_path": str(tmp_path / "a.scala"), "edits": [{"replace": "alpha", "snippet": snippet}]},
        ])

    (tmp_path / "a.scala").write_text(source)
    for snippet, code in (("  def alpha(): Int = {\n    new()\n  }\n", 1), ("  def alpha(): Int = {\n    fresh()\n  }\n", 0)):
        done = subprocess.run(
            [sys.executable, "-m", "fastedit", "multi-edit", "--file-edits", files(snippet)],
            capture_output=True, text=True, timeout=ENOUGH_TIME, check=False,
        )
        assert done.returncode == code, done.stderr
        assert ("old()" in done.stderr) is bool(code)
        assert "s31()" not in done.stderr  # the file before it was right
    assert right.read_text() == KOTLIN.replace("s31", "s186")


def test_a_part_of_an_edit_does_not_tell_its_failure(caplog):
    """A class snippet is first tried member by member, and what fails there is not the end of the edit."""
    log = logging.getLogger("fastedit.test")

    @holds_inner_steps
    def part(*_arguments):
        inner_step(log, "of the part")
        raise ValueError

    @holds_inner_steps
    def whole(*_arguments):
        with contextlib.suppress(ValueError):
            part("", "", "", None)
        return "right"

    with InnerSteps().held():
        assert whole("", "", "", None) == "right"
    assert not caplog.records


@pytest.mark.parametrize("ends", [KeyboardInterrupt, SystemExit, ValueError])
def test_every_exception_tells_what_waits(caplog, ends):
    steps, log = InnerSteps(), logging.getLogger("fastedit.test")
    with pytest.raises(ends), steps.held():
        inner_step(log, "one %s", "reason")
        assert not caplog.records
        raise ends
    assert [record.message for record in caplog.records] == ["one reason"]
    steps.tell()
    assert len(caplog.records) == 1  # once


def test_outside_of_an_edit_it_is_told_at_once(caplog):
    inner_step(logging.getLogger("fastedit.test"), "one %s", "reason")
    assert [(record.levelno, record.message) for record in caplog.records] == [(logging.WARNING, "one reason")]


def test_what_waited_goes_to_the_log(caplog):
    caplog.set_level(logging.INFO, "fastedit.chunked_merge")
    chunked_merge(KOTLIN, WHOLE, "a.kt", None, language="kotlin", replace="alpha")
    found = [record.levelno for record in caplog.records if "falling through to the model" in record.message]
    assert found == [logging.INFO]
