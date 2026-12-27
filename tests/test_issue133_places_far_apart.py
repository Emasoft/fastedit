"""Issue 133: one snippet for places too far apart for one merge. The model is a stand-in that answers right."""
import pytest

from fastedit.inference.chunked_merge import chunked_merge
from fastedit.inference.merge import MergeResult

MARKER = "    # ... existing code ...\n"
SOURCE = "import re\nimport sys\n\n\n" + "\n\n".join(
    f"def f{i}():\n" + "".join(f"    v{i}_{j} = {j}\n" for j in range(8)) for i in range(40)
)


def _logged(text, *numbers, after=0):
    for i in numbers:
        text = text.replace(f"    v{i}_{after} = {after}\n", f"    v{i}_{after} = {after}\n    log({i})\n")
    return text


def _edit(snippet, change):
    calls = []

    def model(chunk, _snippet, _language):
        calls.append(chunk)
        return MergeResult(change(chunk), True, 1, 1.0, 1.0)

    try:
        return chunked_merge(SOURCE, snippet, "a.py", model, language="python"), calls
    except ValueError as error:
        return str(error), calls


def _add(*numbers):
    return "\n".join(f"def f{i}():\n    v{i}_0 = 0\n    log({i})\n{MARKER}" for i in numbers)


IMPORTS = "import re\nimport sys\nimport os\n\n\n"


@pytest.mark.parametrize("snippet", [
    _add(3, 30), _add(3, 30, 38), IMPORTS + _add(3, 30),  # The last one wrote only the import.
    IMPORTS + _add(0, 30),  # f0 stands right below the imports and shares their part.
    f"def f3():\n    whole()\n\n\ndef f30():\n{MARKER}\n\ndef fresh():\n    pass\n",
], ids=["two functions", "three functions", "with an import", "one below the imports", "a function and a new one"])
def test_places_far_apart_are_refused_before_the_model(snippet):
    refusal, calls = _edit(snippet, lambda text: _logged(text, 0, 3, 30, 38).replace("import sys\n", "import sys\nimport os\n"))
    assert calls == []
    assert "too far apart for one merge: f" in refusal
    assert "f30 (lines 335:343)" in refusal
    assert "batch-edit" in refusal


def test_neighbours_share_one_merge():
    result, calls = _edit(_add(3, 4), lambda text: _logged(text, 3, 4))
    assert (result.merged_code, len(calls)) == (_logged(SOURCE, 3, 4), 1)


def test_an_import_and_a_function_far_below_are_written():
    def change(text):
        return _logged(text, 30).replace("import sys\n", "import sys\nimport os\n")

    result, calls = _edit(IMPORTS + _add(30), change)
    assert (result.merged_code, len(calls)) == (change(SOURCE), 2)


@pytest.mark.parametrize("changed", [(3,), (3, 4)], ids=["alone", "with its neighbour"])
def test_two_functions_of_one_name_are_one_place(changed):
    """The snippet means one of them, and the lines of the other one do not match it."""
    twin = "\n\ndef f3():\n" + "".join(f"    x{j} = {j}\n" for j in range(8))
    result = chunked_merge(
        SOURCE + twin, _add(*changed), "a.py",
        lambda chunk, _snippet, _language: MergeResult(_logged(chunk, *changed), True, 1, 1.0, 1.0),
        language="python",
    )
    assert result.merged_code == _logged(SOURCE, *changed) + twin


def test_a_line_in_the_wrong_place_is_not_written_beside_an_import():
    """Of an edit in two chunks, as the review of pull request 76 asked. The import alone would be half an edit (issue 209)."""
    result, _calls = _edit(
        IMPORTS + _add(30), lambda text: _logged(text, 30, after=5).replace("import sys\n", "import sys\nimport os\n"))
    assert result.merged_code == SOURCE
    assert (result.chunks_rejected, result.chunks_used, result.parse_valid) == (2, 2, False)


def test_the_command_writes_nothing_of_a_half_refused_edit(tmp_path, monkeypatch, capsys):
    from types import SimpleNamespace

    from fastedit import cli

    path = tmp_path / "a.py"
    path.write_text(SOURCE)

    def model(chunk, _snippet, _language):
        right = "import sys" in chunk
        return MergeResult(chunk.replace("import sys\n", "import sys\nimport os\n") if right else "def broken(:\n", right, 1, 1.0, 1.0)

    monkeypatch.setenv("FASTEDIT_BACKUP_DIR", str(tmp_path / "backups"))
    monkeypatch.setattr(cli, "_make_backend_with_overrides", lambda *_a, **_k: ("mlx", SimpleNamespace(merge_auto=model)))
    monkeypatch.setattr("sys.argv", ["fastedit", "edit", str(path), "--snippet", IMPORTS + _add(30)])
    with pytest.raises(SystemExit) as stopped:
        cli.main()
    assert stopped.value.code
    assert path.read_text() == SOURCE
    assert "File unchanged" in "".join(capsys.readouterr())


def test_one_of_two_text_windows_in_a_markdown_file_is_not_written_alone():
    lines = [f"Note {i:04d}: some text." for i in range(3000)]
    source, marker = "\n".join(lines) + "\n", "<!-- ... existing code ... -->"
    snippet = "\n".join([lines[500], "new A", lines[501], marker, lines[2500], "new B", lines[2501]]) + "\n"
    calls = []

    def model(chunk, _snippet, _language):
        calls.append(chunk)
        right = lines[500] in chunk
        return MergeResult(chunk.replace(lines[500] + "\n", lines[500] + "\nnew A\n") if right else "broken", True, 1, 1.0, 1.0)

    result = chunked_merge(source, snippet, "a.md", model, language="markdown")
    assert len({lines[500] in chunk for chunk in calls}) == 2  # Both windows were asked.
    assert result.merged_code == source
    assert result.chunks_rejected == result.chunks_used == 2
