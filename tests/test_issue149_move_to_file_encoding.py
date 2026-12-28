"""Issues 149, 151 and 155: move-to-file keeps the encoding, the line ends and the header of every file it writes."""

from __future__ import annotations

import ast
import subprocess
import sys

import pytest
from time_limit import ENOUGH_TIME

from fastedit.inference import move_to_file as module

A, B = "def a():\n    return 'café'\n", "def b():\n    return 'été'\n"


@pytest.fixture
def move(tmp_path, monkeypatch):
    monkeypatch.setenv("FASTEDIT_BACKUP_DIR", str(tmp_path / "backups"))
    root = tmp_path / "project"
    root.mkdir()
    subprocess.run(["git", "init", "-q", str(root)], check=True, timeout=ENOUGH_TIME)

    def run(files, symbol="a", dry_run=False):
        for name, data in files.items():
            (root / name).write_bytes(data)
        source, target = list(files)[:2]
        try:
            module.move_to_file(symbol, str(root / source), str(root / target), None, root, dry_run)
        except ValueError as error:
            return str(error), {name: (root / name).read_bytes() for name in files}
        return "", {name: (root / name).read_bytes() for name in files}

    return run


@pytest.mark.parametrize("encoding", ["latin-1", "utf-8", "utf-8-sig"])
def test_both_files_keep_their_encoding(move, encoding):
    error, result = move({"s.py": f"{A}\n\n{B}".encode(encoding), "t.py": "# très\nx = 1\n".encode(encoding)})
    assert not error
    assert result["s.py"].decode(encoding).strip() == B.strip()
    assert result["t.py"].decode(encoding).strip() == f"# très\nx = 1\n\n{A}".strip()
    assert result["s.py"].startswith(b"\xef\xbb\xbf") == result["t.py"].startswith(b"\xef\xbb\xbf") == (encoding == "utf-8-sig")


@pytest.mark.parametrize(("source", "target"), [("latin-1", "utf-8"), ("utf-8", "latin-1")])
def test_text_is_not_converted_between_two_encodings(move, source, target):
    files = {"s.py": f"{A}\n\n{B}".encode(source), "t.py": "# très\nx = 1\n".encode(target)}
    error, result = move(files)
    assert "different encodings" in error
    assert result == files


def test_an_ascii_symbol_can_go_to_a_file_with_another_encoding(move):
    error, result = move({"s.py": f"def a():\n    return 1\n\n\n{B}".encode("latin-1"), "t.py": "# très\n".encode()})
    assert not error
    assert B in result["s.py"].decode("latin-1")
    assert result["t.py"].decode() == "# très\n\ndef a():\n    return 1\n\n"


def test_a_utf_16_target_is_refused(move):
    files = {"s.py": A.encode(), "t.py": "x = 1\n".encode("utf-16")}
    error, result = move(files)
    assert "UTF-16" in error
    assert result == files


def test_a_file_with_an_import_keeps_its_encoding_and_line_ends(move):
    """Ruby names the file, so fastedit finds the import itself; `tldr` leaves Latin-1 files out."""
    error, result = move({
        "s.rb": b"def a\n  1\nend\n", "t.rb": b"def x\n  2\nend\n", "u.rb": "# \xfcber\r\nrequire_relative 's'\r\n\r\nputs a\r\n".encode("latin-1"),
    })
    assert not error
    assert result["u.rb"] == "# \xfcber\r\nrequire_relative 't'\r\n\r\nputs a\r\n".encode("latin-1")


def test_an_import_in_a_crlf_file_changes_only_its_line(move):
    error, result = move({"s.py": f"{A}\n\n{B}".encode(), "t.py": b"x = 1\n", "u.py": b"from s import a, b\r\n\r\nprint(a(), b())\r\n"})
    assert not error
    lines = result["u.py"].decode().split("\r\n")
    assert sorted(lines[:-3]) == ["from s import b", "from t import a"]
    assert lines[-3:] == ["", "print(a(), b())", ""]


def test_no_file_is_written_when_a_name_does_not_fit_one_of_them(move):
    files = {"s.rb": b"def a\n  1\nend\n", "\u0142.rb": b"def x\n  2\nend\n", "u.rb": "# \xfcber\nrequire_relative 's'\n".encode("latin-1")}
    for dry_run in (True, False):
        error, result = move(files, dry_run=dry_run)
        assert "content cannot be encoded with 'latin-1'" in error
        assert result == files


def test_no_file_is_written_when_one_changes_during_the_move(move, monkeypatch):
    real = module._insert_into_destination

    def changed(path, *rest):
        path.write_bytes(b"y = 2\n# changed\n")
        return real(path, *rest)

    monkeypatch.setattr(module, "_insert_into_destination", changed)
    source = f"{A}\n\n{B}".encode()
    error, result = move({"s.py": source, "t.py": b"x = 1\n"})
    assert "t.py cannot be written" in error
    assert "changed on disk" in error
    assert result == {"s.py": source, "t.py": b"y = 2\n# changed\n"}


@pytest.mark.parametrize("full", [False, True], ids=["source changed", "disk full"])
def test_a_stop_between_two_writes_names_what_was_written_and_loses_nothing(move, tmp_path, monkeypatch, full):
    from fastedit.mcp import backup

    real = backup._atomic_write

    def write(path, *rest, **options):
        if full and path.name == "s.py":
            raise OSError(28, "No space left on device")
        real(path, *rest, **options)
        if path.name == "t.py" and not full:
            (path.parent / "s.py").write_bytes(b"# changed\n")

    monkeypatch.setattr(backup, "_atomic_write", write)
    error, result = move({"s.py": f"{A}\n\n{B}".encode(), "t.py": b"x = 1\n"})
    assert ("s.py was not written ([Errno 28] No space left" if full else "s.py was not written (it changed on disk") in error
    assert "t.py. `fastedit undo`" in error
    assert A in result["t.py"].decode()
    root = tmp_path / "project"
    done = subprocess.run([sys.executable, "-m", "fastedit", "undo", str(root / "t.py")], capture_output=True, text=True, timeout=ENOUGH_TIME, check=False)
    assert done.returncode == 0, done.stderr
    assert (root / "t.py").read_bytes() == b"x = 1\n"


@pytest.mark.parametrize(("ext", "header", "comment", "body", "other"), [
    ("py", "# -*- coding: latin-1 -*-\n", "", "def a():\n    return 1\n", "def b():\n    return 'café'\n"),
    ("py", "#!/usr/bin/env python\n# vim: set fileencoding=latin-1 :\n", "# about a\n", "def a():\n    return 1\n", "def b():\n    return 'café'\n"),
    ("py", "# Licence\n# coding: latin-1\n", "# about a\n", "def a():\n    return 1\n", "def b():\n    return 'café'\n"),
    ("rb", "# frozen_string_literal: true\n", "# about a\n", "def a\n  1\nend\n", "def b\n  2\nend\n"),
    ("js", "// @ts-check\n", "// about a\n", "function a() {\n  return 1;\n}\n", "function b() {\n  return 2;\n}\n"),
    ("py", "\n# coding: latin-1\n", "", "def a():\n    return 1\n", "def b():\n    return 'café'\n"),
    ("js", "\n\n// @ts-check\n", "// about a\n", "function a() {\n  return 1;\n}\n", "function b() {\n  return 2;\n}\n"),
    ("py", "", "# about a, not a header\n", "def a():\n    return 1\n", "def b():\n    return 2\n"),
    ("py", "", "# Helper.\n# It reads bytes.\n# Decoding: utf-8 only\n", "def a():\n    return 1\n", "def b():\n    return 2\n"),
    ("rb", "", "# Decoding: turns bytes into text\n", "def a\n  1\nend\n", "def b\n  2\nend\n"),
    ("js", "", "// encoding: utf-8 only\n", "function a() {\n  return 1;\n}\n", "function b() {\n  return 2;\n}\n"),
], ids=["coding", "shebang and coding", "licence and coding", "ruby", "javascript", "coding below a blank line", "javascript below blank lines", "no header", "coding in line 3", "no encoding name", "coding in javascript"])
def test_the_header_of_the_file_stays(move, ext, header, comment, body, other):
    error, result = move({f"s.{ext}": f"{header}{comment}{body}\n\n{other}".encode("latin-1"), f"t.{ext}": b""})
    assert not error
    source, target = result[f"s.{ext}"], result[f"t.{ext}"]
    assert source.decode("latin-1").startswith(header)
    assert "about a" not in source.decode("latin-1")
    assert target.decode().strip() == f"{comment}{body}".strip()
    if ext == "py":
        compile(source, "s.py", "exec")


@pytest.mark.parametrize("first", ["", "\n", " \t\n", "#!/usr/bin/env python\n", "# note\n", "  # note\n", "\f\n"])
@pytest.mark.parametrize("coding", [
    "# coding: latin-1\n", "  # coding: latin-1\n", "\t# coding=latin-1\n", "\f# coding: latin-1\n", "# -*- coding: latin-1 -*-\n",
    "#coding:latin-1\n", "# vim: set fileencoding=latin-1 :\n",
])
def test_python_can_read_the_source_after_the_move(move, first, coding):
    """Every form of the coding line that PEP 263 allows, in line 1 and in line 2."""
    source = f"{first}{coding}def a():\n    return 1\n\n\ndef b():\n    return 'café'\n".encode("latin-1")
    compile(source, "s.py", "exec")
    error, result = move({"s.py": source, "t.py": b"x = 1\n"})
    assert not error
    assert b"def a" not in result["s.py"]
    assert "'café'" in ast.unparse(ast.parse(result["s.py"]))
