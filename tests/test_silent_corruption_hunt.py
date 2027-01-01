"""Silent-corruption hunt: byte-level regression tests for fastedit verbs.

Every assertion compares raw BYTES (never decoded strings) so that
line-ending / blank-line / trailing-newline defects cannot hide behind
str equality. See reports/corruption-hunt/ for the investigation writeup.
"""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

from time_limit import ENOUGH_TIME

FASTEDIT = [sys.executable, "-m", "fastedit"]
FIXTURE_NAME = "mod." + "py"


def _run(args: list[str], cwd: Path) -> subprocess.CompletedProcess:
    # ubs:ignore -- a fixed program and a list of arguments, no shell
    return subprocess.run(
        FASTEDIT + args, cwd=cwd, capture_output=True, text=True, timeout=ENOUGH_TIME, check=False
    )


PEP8_SRC = (
    b"import os\n\n\n"
    b"def alpha():\n    return 1\n\n\n"
    b"def beta():\n    return 2\n\n\n"
    b"def gamma():\n    return 3\n"
)


def test_delete_preserves_two_blank_line_separator_style(tmp_path: Path):
    """fastedit delete must not leave a stray extra blank line when the
    file uses PEP 8's 2-blank-line separator between top-level defs."""
    target = tmp_path / FIXTURE_NAME
    target.write_bytes(PEP8_SRC)

    result = _run(["delete", str(target), "beta"], tmp_path)
    assert result.returncode == 0, result.stderr

    expected = (
        b"import os\n\n\n"
        b"def alpha():\n    return 1\n\n\n"
        b"def gamma():\n    return 3\n"
    )
    assert target.read_bytes() == expected

def test_delete_last_symbol_takes_only_the_blank_lines_above_it(tmp_path: Path):
    """Deleting the LAST symbol takes the blank lines above it, and nothing else before it.

    CHANGED 2026-12-25 for issue #144: the rule below left the separator of the
    deleted symbol behind, as blank lines at the end of the file, and in a class
    it made the gap to the next class or function too small. `move` takes that
    separator since issue #136. Whole lines leave and none is rewritten, so the
    bytes that stay are the original ones in every encoding. The six tests named
    below expect the prefix without that separator since then.

    The rule until then:
    ADJUDICATED 2026-09-13, reversing an earlier draft fix. That draft trimmed
    the now-dangling separator blank lines when the deleted symbol ran to EOF,
    arguing they had nothing left to separate. It was DROPPED, because it popped
    entries off a list that includes original_lines[:start_idx] -- the PRESERVED
    PREFIX, i.e. bytes before the deleted span. Measured consequence: six
    byte-exactness tests in the encoding-matrix and CRLF-preservation suites went
    red, because on a CRLF file those trailing blanks are carriage-return entries
    and the preserved prefix stopped matching the original bytes.
    The rule this encodes: delete may consume the separator that FOLLOWS a
    removed symbol (that whitespace is part of the deleted region), but may never
    touch bytes BEFORE it. A file left ending in blank lines is untidy, not
    corrupt; a tool that silently rewrites bytes you did not ask it to change is
    the defect this whole suite exists to catch.
    """
    target = tmp_path / FIXTURE_NAME
    original = b"def alpha():\n    return 1\n\n\ndef beta():\n    return 2\n"
    target.write_bytes(original)

    result = _run(["delete", str(target), "beta"], tmp_path)
    assert result.returncode == 0, result.stderr

    # Byte-for-byte the original prefix, without the separator of the deleted symbol.
    assert target.read_bytes() == original[: original.index(b"\n\n\ndef beta()") + 1]
