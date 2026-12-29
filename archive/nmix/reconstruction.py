"""Pure reconstruction and grading operations for nmix."""

import math
import re
from collections.abc import Iterable
from dataclasses import dataclass

from nmix.model import ChannelPreset, ConfigurationError, GradeSettings

_LIGHT_LAYER_PATTERN = re.compile(r"^(?:diff|spec)Multi(?P<index>[0-9]+)$")


@dataclass(frozen=True, slots=True)
class PlanOperation:
    """Describe one deterministic reconstruction operation.

    Args:
        name: Stable operation name.
        inputs: Input layer names used by the operation.
        output: Output layer or expression name.

    Returns:
        An immutable reconstruction operation.
    """

    name: str
    inputs: tuple[str, ...]
    output: str


@dataclass(frozen=True, slots=True)
class ReconstructionPlan:
    """Describe the complete pure reconstruction plan.

    Args:
        light_indices: Light indices available in the input stream.
        operations: Ordered operations for a Nuke adapter to execute.
        leftovers_expression: Expression for unclassified RGB energy.

    Returns:
        An immutable reconstruction plan.
    """

    light_indices: tuple[int, ...]
    operations: tuple[PlanOperation, ...]
    leftovers_expression: str


def discover_light_indices(layer_names: Iterable[str]) -> tuple[int, ...]:
    """Discover light indices from diffuse and specular layer names.

    Args:
        layer_names: Layer names available on the input stream.

    Returns:
        Sorted unique zero-based light indices.
    """
    indices = {
        int(match.group("index"))
        for layer_name in layer_names
        if (match := _LIGHT_LAYER_PATTERN.fullmatch(layer_name)) is not None
    }
    return tuple(sorted(indices))


def sum_expression(layer_names: Iterable[str], output: str) -> PlanOperation:
    """Create a deterministic RGB sum operation.

    Args:
        layer_names: Layer names to add together.
        output: Name of the output layer or expression.

    Returns:
        A sum operation whose input order is stable.

    Raises:
        ConfigurationError: If no input layers are supplied.
    """
    inputs = tuple(sorted(set(layer_names)))
    if not inputs:
        raise ConfigurationError("a sum operation requires at least one input")
    return PlanOperation(
        name=f"sum_{output}",
        inputs=inputs,
        output=output,
    )


def leftovers_expression(available_layers: Iterable[str], excluded_layers: Iterable[str]) -> str:
    """Build the RGB expression for energy outside known components.

    Args:
        available_layers: RGB layers present in the input stream.
        excluded_layers: Layers already represented by explicit components.

    Returns:
        A Nuke-style RGB expression containing stable layer ordering.
    """
    available = set(available_layers)
    excluded = set(excluded_layers)
    remaining = tuple(sorted(available - excluded))
    if not remaining:
        return "r, g, b"
    terms = " + ".join(f"{layer}.{{channel}}" for layer in remaining)
    return ", ".join(f"{{channel}} - ({terms.format(channel=channel)})" for channel in "rgb")


def build_reconstruction_plan(layer_names: Iterable[str], preset: ChannelPreset) -> ReconstructionPlan:
    """Build a deterministic plan from input layers and a channel preset.

    Args:
        layer_names: Layer names available on the input stream.
        preset: Schema describing known layers and their roles.

    Returns:
        An ordered reconstruction plan for a Nuke adapter.
    """
    available = set(layer_names)
    known_layers = tuple(layer.name for layer in preset.layers if layer.name in available)
    operations = [PlanOperation(name="copy_input", inputs=tuple(sorted(available)), output="input")]
    for role in sorted({layer.role for layer in preset.layers}):
        role_layers = tuple(layer.name for layer in preset.layers if layer.role == role and layer.name in available)
        if role_layers:
            operations.append(sum_expression(role_layers, role))
    return ReconstructionPlan(
        light_indices=discover_light_indices(known_layers),
        operations=tuple(operations),
        leftovers_expression=leftovers_expression(available, known_layers),
    )


def apply_grade(rgb: tuple[float, float, float], settings: GradeSettings) -> tuple[float, float, float]:
    """Apply gain, multiply, offset, and gamma to an RGB value.

    Args:
        rgb: Input RGB values.
        settings: Grading controls to apply.

    Returns:
        The graded RGB value.
    """
    if len(rgb) != 3:
        raise ConfigurationError("rgb must contain three values")
    if settings.muted:
        return (0.0, 0.0, 0.0)
    graded = []
    for value, gain, multiply, offset, gamma in zip(
        rgb,
        settings.gain,
        settings.multiply,
        settings.offset,
        settings.gamma,
        strict=True,
    ):
        adjusted = value * gain * multiply + offset
        graded.append(math.copysign(abs(adjusted) ** (1.0 / gamma), adjusted))
    return tuple(graded)  # type: ignore[return-value]
