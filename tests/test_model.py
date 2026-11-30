"""Tests for the pure nmix configuration model."""

import pytest

from nmix.model import ChannelLayer, ChannelPreset, ConfigurationError, GradeSettings


def test_channel_layer_accepts_a_light_index() -> None:
    """Build a valid per-light layer description."""
    layer = ChannelLayer(name="diffMulti3", role="diffuse", light_index=3)

    assert layer.light_index == 3


def test_grade_settings_rejects_non_positive_gamma() -> None:
    """Reject gamma values that cannot be used for grading."""
    with pytest.raises(ConfigurationError, match="gamma"):
        GradeSettings(gamma=(1.0, 0.0, 1.0))


def test_preset_rejects_duplicate_layer_names() -> None:
    """Reject ambiguous presets with repeated layer names."""
    layer = ChannelLayer(name="emission", role="emission")

    with pytest.raises(ConfigurationError, match="duplicate"):
        ChannelPreset(name="default", layers=(layer, layer))
