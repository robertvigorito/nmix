"""Light layer names on an nmix node and on its input."""

import re
from collections.abc import Iterable
from typing import Any, Final

LAYERS_KNOB: Final[str] = "nmix_layers"
LIGHT_PATTERN: Final[re.Pattern[str]] = re.compile(r"C_LS[0-9]+")
# Knob names and expressions are built from layer names, so they must be identifiers.
VALID_LAYER_PATTERN: Final[re.Pattern[str]] = re.compile(r"[A-Za-z_][A-Za-z0-9_]*")
WORKING_LAYERS: Final[frozenset[str]] = frozenset({"rgb", "rgba", "alpha"})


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
        Sorted names, for example ``C_LS2`` before ``C_LS10``.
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
