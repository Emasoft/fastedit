from __future__ import annotations

import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from fastedit import tldr_process
from fastedit.inference.rename import RenameAnalysisError, _run_tldr_references


@pytest.mark.parametrize("failure", [
    FileNotFoundError("tldr"),
    OSError("launch failed"),
])
def test_strict_runner_raises_for_subprocess_failures(monkeypatch, tmp_path, failure):
    def run(*args, **kwargs):
        raise failure

    monkeypatch.setattr(tldr_process, "_finish", run)
    with pytest.raises(RenameAnalysisError, match="tldr references failed"):
        _run_tldr_references("name", tmp_path, strict=True)


def test_strict_runner_rejects_nonzero_exit(monkeypatch, tmp_path):
    monkeypatch.setattr(tldr_process, "_finish", lambda *a, **k: SimpleNamespace(
        returncode=2, stdout="", stderr="index unavailable",
    ))
    with pytest.raises(RenameAnalysisError, match="index unavailable"):
        _run_tldr_references("name", tmp_path, strict=True)


@pytest.mark.parametrize("stdout", [
    "not json", "[]", '{"references": {}}', '{"references": [null]}',
])
def test_strict_runner_rejects_malformed_shapes(monkeypatch, tmp_path, stdout):
    monkeypatch.setattr(tldr_process, "_finish", lambda *a, **k: SimpleNamespace(
        returncode=0, stdout=stdout, stderr="",
    ))
    with pytest.raises(RenameAnalysisError):
        _run_tldr_references("name", tmp_path, strict=True)


def test_strict_runner_rejects_truncation(monkeypatch, tmp_path):
    stdout = json.dumps({"references": [], "truncated": True})
    monkeypatch.setattr(tldr_process, "_finish", lambda *a, **k: SimpleNamespace(
        returncode=0, stdout=stdout, stderr="",
    ))
    with pytest.raises(RenameAnalysisError, match="truncated"):
        _run_tldr_references("name", tmp_path, strict=True)


def test_default_runner_remains_fail_soft(monkeypatch, tmp_path: Path):
    monkeypatch.setattr(tldr_process, "_finish", lambda *a, **k: (_ for _ in ()).throw(
        FileNotFoundError("tldr"),
    ))
    assert _run_tldr_references("name", tmp_path) == {"references": []}
