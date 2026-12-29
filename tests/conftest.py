"""Shared fixtures; the fake Nuke module must exist before nmix is imported."""

import os
from pathlib import Path
from types import ModuleType

import pytest

import fake_nuke

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
fake_nuke.install()

from nmix import prebuilt  # noqa: E402


@pytest.fixture(autouse=True)
def nuke(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> ModuleType:
    """Give every test an empty fake Nuke session and no ready-made nodes.

    The fake cannot open the real files, so tests write their own.

    Args:
        monkeypatch: Pytest patching helper.
        tmp_path: Temporary folder.

    Returns:
        The fake ``nuke`` module.
    """
    monkeypatch.setattr(prebuilt, "PREBUILT_DIR", tmp_path / "groups")
    return fake_nuke.install()
