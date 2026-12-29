"""Light layer names on an nmix node and on its input."""

import re
from collections.abc import Iterable
from typing import Any

from nmix.constants import (
    LAYERS_KNOB,
    LIGHT_PATTERN,
    VALID_LAYER_PATTERN,
    WORKING_LAYERS,
)


def get_layers(node: Any) -> list[str]:
    """Read the light layers an nmix node was built with.

    Args:
        node: The nmix group node.

    Returns:
        Layer names in merge order, empty when the node is not an nmix group.
    """
    knob = node.knob(LAYERS_KNOB)
    return knob.value().split() if knob is not None else []


def sort_layers(layers: Iterable[str]) -> list[str]:
    """Sort layer names so that numbers compare by value.

    Args:
        layers: Layer names.

    Returns:
        Sorted names, for example ``LS2`` before ``LS10``.
    """
    return sorted(
        layers,
        key=lambda name: [
            (part.isdigit(), int(part) if part.isdigit() else part)
            for part in re.split(r"([0-9]+)", name)
        ],
    )


def color_layers(node: Any | None) -> list[str]:
    """List the RGB layers of a node that nmix can build a branch for.

    Args:
        node: Node to inspect, or None.

    Returns:
        Sorted layer names, without the working RGBA layers.
    """
    if node is None:
        return []
    names = {
        channel.rpartition(".")[0]
        for channel in node.channels()
        if channel.endswith(".red")
    }
    return sort_layers(
        name for name in names - WORKING_LAYERS if VALID_LAYER_PATTERN.fullmatch(name)
    )


def new_lights(node: Any) -> list[str]:
    """List the lights on an nmix node's input that the node does not have.

    Args:
        node: The nmix group node.

    Returns:
        Sorted layer names, only those named like a light.
    """
    current = get_layers(node)
    return [
        layer
        for layer in color_layers(node.input(0))
        if LIGHT_PATTERN.fullmatch(layer) and layer not in current
    ]
