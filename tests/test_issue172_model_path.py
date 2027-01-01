"""Issue 172: a wrong model folder is an error, not a reason to take another model."""

from __future__ import annotations

import os
import subprocess
import sys

import pytest
from time_limit import ENOUGH_TIME

from fastedit import model_download
from fastedit.model_server import ModelRequestError, SharedEngine

NEEDS_NO_MODEL = "def g(a):\n    return 2"
NEEDS_MODEL = "def f(a):\n    # ... existing code ...\n    log(a)\n    y = 3"


@pytest.fixture
def cached_model(tmp_path, monkeypatch):
    """A model in the cache, and no download."""
    cache = tmp_path / "cache"
    model = cache / model_download.DEFAULT_MODEL
    model.mkdir(parents=True)
    (model / "model.safetensors").write_bytes(b"")
    monkeypatch.setattr(model_download, "DEFAULT_CACHE_DIR", cache)
    monkeypatch.setattr(model_download, "_download_model", lambda *a: pytest.fail("no download expected"))
    monkeypatch.chdir(tmp_path)
    return model


def test_a_wrong_path_does_not_lead_to_the_cached_model(tmp_path, monkeypatch, cached_model):
    monkeypatch.setenv("FASTEDIT_MODEL_PATH", str(tmp_path / "wrong"))
    path = model_download.get_model_path()
    assert path == str(tmp_path / "wrong")
    with pytest.raises(ModelRequestError, match="no model folder .*wrong; check FASTEDIT_MODEL_PATH"):
        SharedEngine(path).merge_auto("x = 1\n", "x = 2\n", "python")


@pytest.mark.parametrize("value", [None, ""])
def test_without_a_value_the_cache_is_used(monkeypatch, cached_model, value):
    if value is None:
        monkeypatch.delenv("FASTEDIT_MODEL_PATH", raising=False)
    else:
        monkeypatch.setenv("FASTEDIT_MODEL_PATH", value)
    assert model_download.get_model_path() == str(cached_model)


@pytest.mark.parametrize("way", ["variable", "option"])
def test_the_command_line_names_the_folder(tmp_path, way):
    path = tmp_path / "a.py"
    before = "def f(a):\n    x = 1\n    return x\n"
    path.write_text(before)
    wrong = str(tmp_path / "wrong")
    # An empty folder in the variable of the second case: never the real model.
    env = {**os.environ, "FASTEDIT_BACKEND": "mlx", "FASTEDIT_MODEL_PATH": wrong if way == "variable" else str(tmp_path)}
    option = ["--model-path", wrong] if way == "option" else []

    def edit(*arguments):
        command = [sys.executable, "-m", "fastedit", "edit", str(path), *arguments, *option]
        return subprocess.run(command, capture_output=True, text=True, timeout=ENOUGH_TIME, env=env, check=False)

    refused = edit("--snippet", NEEDS_MODEL)
    assert refused.returncode == 1
    assert "Traceback" not in refused.stderr
    assert "Error: there is no model folder" in refused.stderr
    assert "wrong" in refused.stderr
    assert path.read_text() == before
    assert edit("--after", "f", "--snippet", NEEDS_NO_MODEL).returncode == 0
    assert NEEDS_NO_MODEL in path.read_text()


def test_pull_refuses_a_missing_folder(tmp_path):
    """It downloads nothing there, so it must not say that the model is ready."""
    env = {**os.environ, "FASTEDIT_MODEL_PATH": str(tmp_path / "wrong")}
    done = subprocess.run([sys.executable, "-m", "fastedit", "pull", "--model", "mlx-8bit"], capture_output=True, text=True, timeout=ENOUGH_TIME, env=env, check=False)
    assert done.returncode == 1
    assert "FASTEDIT_MODEL_PATH" in done.stderr
    assert "wrong" in done.stderr
    assert "ready" not in done.stdout
