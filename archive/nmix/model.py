"""Typed configuration models for light-render channel reconstruction."""

import re
from dataclasses import dataclass, field
from typing import Final

RGB_CHANNELS: Final[tuple[str, ...]] = ("red", "green", "blue")
_LAYER_NAME_PATTERN: Final[re.Pattern[str]] = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")


class ConfigurationError(ValueError):
    """Raised when a channel or grading configuration is invalid."""


@dataclass(frozen=True, slots=True)
class ChannelLayer:
    """Describe one RGB layer in a rendered image.

    Args:
        name: The Nuke layer name.
        role: The semantic role of the layer, such as ``diffuse`` or ``light``.
        light_index: The zero-based light index for a per-light layer.

    Returns:
        A validated immutable channel-layer description.
    """

    name: str
    role: str
    light_index: int | None = None

    def __post_init__(self) -> None:
        """Validate the layer description.

        Returns:
            None after validation succeeds.
        """
        if not _LAYER_NAME_PATTERN.fullmatch(self.name):
            raise ConfigurationError(f"invalid layer name: {self.name!r}")
        if not _LAYER_NAME_PATTERN.fullmatch(self.role):
            raise ConfigurationError(f"invalid layer role: {self.role!r}")
        if self.light_index is not None and self.light_index < 0:
            raise ConfigurationError("light_index must be non-negative")


@dataclass(frozen=True, slots=True)
class GradeSettings:
    """Describe the controls applied to one reconstructed layer.

    Args:
        gain: Per-channel gain values.
        multiply: Per-channel multiplication values.
        offset: Per-channel additive offsets.
        gamma: Per-channel gamma values.
        saturation: Saturation amount.
        muted: Whether the layer contributes zero to the result.
        solo: Whether the layer is the only visible layer.

    Returns:
        A validated immutable grading configuration.
    """

    gain: tuple[float, float, float] = (1.0, 1.0, 1.0)
    multiply: tuple[float, float, float] = (1.0, 1.0, 1.0)
    offset: tuple[float, float, float] = (0.0, 0.0, 0.0)
    gamma: tuple[float, float, float] = (1.0, 1.0, 1.0)
    saturation: float = 1.0
    muted: bool = False
    solo: bool = False

    def __post_init__(self) -> None:
        """Validate grading values.

        Returns:
            None after validation succeeds.
        """
        for name in ("gain", "multiply", "offset", "gamma"):
            values = getattr(self, name)
            if len(values) != len(RGB_CHANNELS):
                raise ConfigurationError(f"{name} must contain three values")
        if any(value <= 0 for value in self.gamma):
            raise ConfigurationError("gamma values must be greater than zero")
        if self.saturation < 0:
            raise ConfigurationError("saturation must be non-negative")


@dataclass(frozen=True, slots=True)
class ChannelPreset:
    """Group channel layers into a reconstruction preset.

    Args:
        name: Stable preset name.
        layers: Immutable layer descriptions.

    Returns:
        A validated immutable channel preset.
    """

    name: str
    layers: tuple[ChannelLayer, ...] = field(default_factory=tuple)

    def __post_init__(self) -> None:
        """Validate preset identity and duplicate layers.

        Returns:
            None after validation succeeds.
        """
        if not _LAYER_NAME_PATTERN.fullmatch(self.name):
            raise ConfigurationError(f"invalid preset name: {self.name!r}")
        layer_names = [layer.name for layer in self.layers]
        if len(layer_names) != len(set(layer_names)):
            raise ConfigurationError("preset contains duplicate layer names")
