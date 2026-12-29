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


def test_exposure_is_edited_and_reset_in_its_own_unit() -> None:
    """Treat zero stops as the default, and return to a gain of one on reset."""
    group = NmixGroupBuilder(["key"]).build_all()
    group["key_use_exposure"].setValue(True)
    assert not is_edited(group, "key")

    group["key_gain"].setValue(1.0)
    assert is_edited(group, "key")

    reset_layer(group, "key")
    assert not is_edited(group, "key")
    assert group["key_use_exposure"].value() is False
    assert group["key_gain"].value(0) == 1.0
    assert group["key_gain"].label == "gain"


def test_preset_round_trip_reports_missing_layers(tmp_path: Path) -> None:
    """Apply shared lights and name the ones the node lacks."""
    source = NmixGroupBuilder(["key", "fill"], name="A").build_all()
    source["key_gain"].setValue(2.0)
    source.node("Saturation_key")["saturation"].setValue(0.5)
    source["key_mute"].setValue(True)
    source["key_use_exposure"].setValue(True)
    source["key_gain"].setValue(3.0)
    target = NmixGroupBuilder(["key", "rim"], name="B").build_all()
    path = tmp_path / "preset.json"

    save_preset(source, path)

    assert load_preset(target, path) == (["key"], ["fill"])
    assert get_grades(target, "key") == get_grades(source, "key")
    assert target.node("Grade_key")["white"].value(0) == 8.0
    assert target["key_gain"].label == "exposure"
    assert not is_edited(target, "rim")


def test_file_from_before_exposure_still_loads(tmp_path: Path) -> None:
    """Accept exports that do not mention exposure."""
    group = NmixGroupBuilder(["key"]).build_all()
    group["key_use_exposure"].setValue(True)
    path = tmp_path / "old.json"
    layers = {"key": {"gain": "2.0 2.0 2.0 2.0", "mute": True}}
    preset = {"format": "nmix", "version": 1, "layers": layers}
    path.write_text(json.dumps(preset), encoding="utf-8")

    assert load_preset(group, path) == (["key"], [])
    assert group.node("Grade_key")["white"].value(0) == 2.0
    assert group["key_mute"].value() is True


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
