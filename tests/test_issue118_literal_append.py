"""Issue 118: append and prepend accept --content-is-literal, as create does."""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

import pytest
from time_limit import ENOUGH_TIME

PROJECT_ROOT = Path(__file__).resolve().parent.parent
OPS = ["append", "prepend"]


def run_cli(*args: str, cwd: Path, stdin: str | None = None):
    env = os.environ.copy()
    env["PYTHONPATH"] = str(PROJECT_ROOT / "src")
    return subprocess.run(
        [sys.executable, "-m", "fastedit", *args],
        capture_output=True, text=True, timeout=ENOUGH_TIME, env=env, check=False,
        cwd=str(cwd), input=stdin,
    )


@pytest.fixture
def files(tmp_path: Path):
    """A target and a second file whose path the content can name."""
    target = tmp_path / "list.txt"
    target.write_text("one\n", encoding="utf-8")
    named = tmp_path / "named.txt"
    named.write_text("from the named file\n", encoding="utf-8")
    return target, named


def _written_from_stdin(op: str, text: str, tmp_path: Path) -> str:
    """What the command writes for *text* that no rule can read as a file."""
    other = tmp_path / "expected.txt"
    other.write_text("one\n", encoding="utf-8")
    result = run_cli(op, str(other), "--content", "-", cwd=tmp_path, stdin=text)
    assert result.returncode == 0, result.stderr
    return other.read_text(encoding="utf-8")


@pytest.mark.parametrize("op", OPS)
@pytest.mark.parametrize("kind", ["existing path", "at path", "decorator"])
def test_literal_text_is_written_as_typed(tmp_path: Path, files, op, kind):
    target, named = files
    text = {
        "existing path": str(named),
        "at path": f"@{named}",
        "decorator": "@cache\ndef f():\n    pass",
    }[kind]
    result = run_cli(op, str(target), "--content", text, "--content-is-literal", cwd=tmp_path)
    assert result.returncode == 0, result.stderr
    assert "resolved to an existing file" not in result.stderr
    written = target.read_text(encoding="utf-8")
    assert written == _written_from_stdin(op, text, tmp_path)
    assert text in written


@pytest.mark.parametrize("op", OPS)
def test_help_lists_the_flag(tmp_path: Path, op):
    result = run_cli(op, "--help", cwd=tmp_path)
    assert result.returncode == 0, result.stderr
    assert "--content-is-literal" in result.stdout


@pytest.mark.parametrize("op", OPS)
@pytest.mark.parametrize("prefix", ["", "@"])
def test_without_the_flag_a_named_file_is_still_read(tmp_path: Path, files, op, prefix):
    target, named = files
    result = run_cli(op, str(target), "--content", f"{prefix}{named}", cwd=tmp_path)
    assert result.returncode == 0, result.stderr
    assert ("pass --content-is-literal" in result.stderr) == (prefix == "")
    written = target.read_text(encoding="utf-8")
    assert "from the named file" in written
    assert str(named) not in written


@pytest.mark.parametrize("op", OPS)
def test_stdin_stays_stdin_with_the_flag(tmp_path: Path, files, op):
    """As create does: "-" means piped text, also with the flag."""
    target, _ = files
    result = run_cli(
        op, str(target), "--content", "-", "--content-is-literal", cwd=tmp_path, stdin="piped\n",
    )
    assert result.returncode == 0, result.stderr
    assert "piped" in target.read_text(encoding="utf-8")
