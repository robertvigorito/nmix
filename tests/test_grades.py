"""Tests for grade state and presets."""

import json
from pathlib import Path

import pytest

from nmix.builder import NmixGroupBuilder
from nmix.grades import get_grades, is_edited, reset_layer
from nmix.presets import load_preset, save_preset


def test_reset_restores_defaults_and_keeps_switches() -> None:
    """Reset grades without touching mute."""
    group = NmixGroupBuilder(["key", "fill"]).build_all()
    assert not is_edited(group, "key")
    group.node("Grade_key")["add"].setValue(0.5)
    group["key_mute"].setValue(True)
    assert is_edited(group, "key")
    assert not is_edited(group, "fill")

    reset_layer(group, "key")

    assert not is_edited(group, "key")
    assert group["key_mute"].value() is True


def test_preset_round_trip_reports_missing_layers(tmp_path: Path) -> None:
    """Apply shared lights and name the ones the node lacks."""
    source = NmixGroupBuilder(["key", "fill"], name="A").build_all()
    source.node("Grade_key")["white"].setValue(2.0)
    source.node("Saturation_key")["saturation"].setValue(0.5)
    source["key_mute"].setValue(True)
    target = NmixGroupBuilder(["key", "rim"], name="B").build_all()
    path = tmp_path / "preset.json"

    save_preset(source, path)

    assert load_preset(target, path) == ["fill"]
    assert get_grades(target, "key") == get_grades(source, "key")
    assert not is_edited(target, "rim")


@pytest.mark.parametrize(
    "content",
    [
        "not json",
        "[]",
        json.dumps({"format": "nmix", "version": 99, "layers": {}}),
        json.dumps({"format": "nmix", "version": 1, "layers": {"key": {"gain": 2}}}),
    ],
)
def test_invalid_preset_changes_nothing(tmp_path: Path, content: str) -> None:
    """Reject files that are not valid presets."""
    group = NmixGroupBuilder(["key"]).build_all()
    path = tmp_path / "preset.json"
    path.write_text(content, encoding="utf-8")

    with pytest.raises(ValueError):
        load_preset(group, path)

    assert not is_edited(group, "key")
