"""This fork must never be mistaken for, or published as, upstream fastedits."""

import tomllib
from pathlib import Path

from fastedit.update_check import INSTALL_COMMAND, _parse_version

ROOT = Path(__file__).resolve().parent.parent
PROJECT = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))["project"]


def test_the_version_carries_the_fork_suffix():
    number, _, suffix = PROJECT["version"].partition("+")
    assert number and suffix.startswith("fork")


def test_pypi_uploads_are_blocked():
    assert "Private :: Do Not Upload" in PROJECT["classifiers"]


def test_update_comparison_ignores_the_suffix():
    assert _parse_version("0.8.0+fork") == (0, 8, 0)
    assert _parse_version("0.8.0+fork.2") == (0, 8, 0)
    assert _parse_version("0.7.6") < _parse_version("0.8.0+fork")


def test_the_update_command_uses_the_fork_installer():
    assert INSTALL_COMMAND.endswith("Emasoft/fastedit/main/scripts/install-fork.sh | bash")
