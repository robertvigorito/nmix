"""Shared fixtures; the fake Nuke module must exist before nmix is imported."""

import os
from types import ModuleType

import pytest

import fake_nuke

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
fake_nuke.install()


@pytest.fixture(autouse=True)
def nuke() -> ModuleType:
    """Give every test an empty fake Nuke session.

    Returns:
        The fake ``nuke`` module.
    """
    return fake_nuke.install()
