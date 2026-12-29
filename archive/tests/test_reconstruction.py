"""Tests for pure reconstruction behavior."""

import pytest

from nmix.model import ConfigurationError, GradeSettings
from nmix.presets import current_schema_preset
from nmix.reconstruction import (
    apply_grade,
    build_reconstruction_plan,
    discover_light_indices,
    leftovers_expression,
    sum_expression,
)


def test_discover_light_indices_is_sorted_and_unique() -> None:
    """Discover indices from either diffuse or specular light layers."""
    names = ("specMulti4", "diffMulti2", "diffMulti4", "unrelated")

    assert discover_light_indices(names) == (2, 4)


def test_current_schema_plan_sums_only_available_layers() -> None:
    """Build component operations from a partial current-schema stream."""
    preset = current_schema_preset(light_count=3)
    plan = build_reconstruction_plan(
        ("diffMulti0", "specMulti0", "emission", "custom"), preset
    )

    assert plan.light_indices == (0,)
    assert plan.operations[1].output == "diffuse_light"
    assert plan.operations[2].output == "emission"
    assert "custom" in plan.leftovers_expression


def test_sum_expression_rejects_empty_inputs() -> None:
    """Reject an operation that cannot produce an output."""
    with pytest.raises(ConfigurationError, match="at least one"):
        sum_expression((), output="empty")


def test_leftovers_expression_returns_rgb_when_nothing_is_unknown() -> None:
    """Return the identity expression when all input energy is classified."""
    assert leftovers_expression(("emission",), ("emission",)) == "r, g, b"


def test_apply_grade_handles_mute_and_gamma() -> None:
    """Apply numeric grading and preserve the explicit mute behavior."""
    settings = GradeSettings(gain=(2.0, 1.0, 1.0), gamma=(2.0, 1.0, 1.0))

    assert apply_grade((0.25, 0.5, 0.75), settings) == pytest.approx(
        (0.5**0.5, 0.5, 0.75)
    )
    assert apply_grade((1.0, 1.0, 1.0), GradeSettings(muted=True)) == (0.0, 0.0, 0.0)
