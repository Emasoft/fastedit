"""Issue 110: a write asks for the stat of leftover temp files only, not of every file in the folder."""

import os

from fastedit.mcp import backup


def test_the_sweep_asks_stat_only_for_names_of_its_own_temp_files(tmp_path, monkeypatch):
    for name in ("a.txt", "b.txt", ".a.txt.abcd1234.tmp", ".b.txt.abcd1234.tmp", ".a.txt.ABCD1234.tmp"):
        (tmp_path / name).write_text("x")
        os.utime(tmp_path / name, (0, 0))
    asked = []

    class Entry:
        def __init__(self, entry):
            self.name, self.path, self._entry = entry.name, entry.path, entry

        def stat(self, **kwargs):
            asked.append(self.name)
            return self._entry.stat(**kwargs)

    class Scan:
        def __init__(self, directory):
            with real(directory) as scan:
                self._entries = [Entry(entry) for entry in scan]

        def __enter__(self):
            return iter(self._entries)

        def __exit__(self, *_):
            return None

    real = os.scandir
    with monkeypatch.context() as patch:
        patch.setattr(backup.os, "scandir", Scan)
        stale = [path.name for path in backup._stale_temp_files(tmp_path, prefix="a.txt")]
    assert stale == asked == [".a.txt.abcd1234.tmp"]
