"""Issue 179: a build stage in a Dockerfile is all its instructions, not only its FROM."""

from __future__ import annotations

import json
import subprocess
import sys

import pytest
from time_limit import ENOUGH_TIME

from fastedit.data_gen.ast_analyzer import detect_language
from fastedit.inference.ast_utils import get_ast_map_from_source
from fastedit.inference.chunked_merge import chunked_merge

BUILD = "FROM a AS build\n# why\nRUN x \\\n  && y\nCOPY . .\n"
RUN = "# about run\nFROM b AS run\nRUN z\n"
CODE = f"ARG V=1\n{BUILD}\n{RUN}"
REST = BUILD.split("\n", 1)[1]


@pytest.fixture
def fastedit(tmp_path, monkeypatch):
    for name in ("FASTEDIT_BACKUP_DIR", "FASTEDIT_HUB_DIR", "FASTEDIT_MODEL_PATH"):
        monkeypatch.setenv(name, str(tmp_path / name.lower()))

    def run(name, command, *arguments):
        path = tmp_path / name
        path.write_text(CODE)
        done = subprocess.run(
            [sys.executable, "-m", "fastedit", command, str(path), *arguments],
            capture_output=True, text=True, timeout=ENOUGH_TIME, check=False,
        )
        assert done.returncode == 0, done.stderr
        return path.read_text()
    return run


@pytest.mark.parametrize("name", ["Dockerfile", "Dockerfile.dev", "a.dockerfile"])
def test_the_commands_take_the_whole_stage(fastedit, name):
    new = "FROM a AS build\n# why\nRUN q\nCOPY . /app\nRUN r\n"
    assert fastedit(name, "edit", "--replace", "build", "--snippet", new) == f"ARG V=1\n{new}\n{RUN}"
    assert fastedit(name, "batch-edit", "--edits", json.dumps([{"replace": "build", "snippet": new}])) == f"ARG V=1\n{new}\n{RUN}"
    assert fastedit(name, "delete", "build") == f"ARG V=1\n{RUN}"
    assert fastedit(name, "move", "build", "--after", "run") == f"ARG V=1\n{RUN}\n{BUILD}"
    test = "FROM c AS test\nRUN t\n"
    assert fastedit(name, "edit", "--after", "build", "--snippet", test) == f"ARG V=1\n{BUILD}\n{test}\n{RUN}"


@pytest.mark.parametrize("snippet", ["FROM c:2 AS build\n", "FROM --platform=x \\\n  c:2 AS build\n"], ids=["one line", "two lines"])
def test_a_snippet_of_only_the_from_changes_only_that(fastedit, snippet):
    assert fastedit("Dockerfile", "edit", "--replace", "build", "--snippet", snippet) == f"ARG V=1\n{snippet}{REST}\n{RUN}"


def _no_model(*_args, **_kwargs):
    raise AssertionError("the model must not be called")


def test_the_library_with_a_keep_marker_and_with_the_next_stage():
    snippet = "FROM a AS build\n# ... existing code ...\nCOPY . .\nRUN new\n"
    merged = chunked_merge(CODE, snippet, "Dockerfile", _no_model, language="dockerfile", replace="build").merged_code
    assert merged == f"ARG V=1\n{BUILD}RUN new\n\n{RUN}"
    with pytest.raises(ValueError, match="also holds the stage 'run'"):
        chunked_merge(CODE, f"{BUILD}\n{RUN}", "Dockerfile", _no_model, language="dockerfile", replace="build")


def test_the_lines_of_a_stage():
    spans = [(n.name, n.line_start, n.line_end) for n in get_ast_map_from_source(CODE, "Dockerfile")]
    assert spans == [("build", 2, 6), ("run", 9, 10)]


@pytest.mark.parametrize(("name", "language"), [
    ("Dockerfile", "dockerfile"), ("dockerfile", "dockerfile"), ("Dockerfile.prod", "dockerfile"), ("Containerfile", "dockerfile"),
    ("dockerfile.py", "python"), ("MyDockerfile", None), ("Jenkinsfile", None), (".dockerfile", None),
])
def test_the_language_by_file_name(name, language):
    assert detect_language(f"/some/folder/{name}") == language
