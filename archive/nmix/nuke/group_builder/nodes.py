"""Factories for the nodes inside the nmix light group."""

from collections.abc import Callable
from functools import partial
from typing import Any, Final, TypeAlias

import nuke
from nmix.nuke.group_builder.layout import NODE_TILE_COLOR

StepFactory: TypeAlias = Callable[[str, Any, int, int], Any]


def node_name(node_class: str, layer: str) -> str:
    """Return the name of a layer's node.

    Args:
        node_class: Nuke node class.
        layer: Light layer name.

    Returns:
        The node name, for example ``Grade_C_LS0``.
    """
    return f"{node_class}_{layer}"


def create_node(node_class: str, **knobs: Any) -> Any:
    """Create a node in the current Nuke context.

    Args:
        node_class: Nuke node class.
        **knobs: Knob values, inputs, and position.

    Returns:
        The created node.
    """
    return getattr(nuke.nodes, node_class)(tile_color=NODE_TILE_COLOR, **knobs)


def _create_shuffle(layer: str, source: Any, xpos: int, ypos: int) -> Any:
    """Create the node that extracts a layer into RGBA.

    Args:
        layer: Light layer name.
        source: Upstream node.
        xpos: Horizontal position.
        ypos: Vertical position.

    Returns:
        The created Shuffle2 node.
    """
    return create_node(
        "Shuffle2",
        name=node_name("Shuffle2", layer),
        inputs=[source],
        xpos=xpos,
        ypos=ypos,
        in1=layer,
    )


def _create_correction(
    node_class: str, layer: str, source: Any, xpos: int, ypos: int
) -> Any:
    """Create a color-correction node with default values.

    Args:
        node_class: Nuke node class.
        layer: Light layer name.
        source: Upstream node.
        xpos: Horizontal position.
        ypos: Vertical position.

    Returns:
        The created node.
    """
    return create_node(
        node_class,
        name=node_name(node_class, layer),
        inputs=[source],
        xpos=xpos,
        ypos=ypos,
    )


STEP_FACTORIES: Final[dict[str, StepFactory]] = {
    "shuffle": _create_shuffle,
    "grade": partial(_create_correction, "Grade"),
    "saturation": partial(_create_correction, "Saturation"),
}


def create_step(step: str, layer: str, source: Any, *, xpos: int, ypos: int) -> Any:
    """Create one registered step of a layer branch.

    Args:
        step: Key in ``STEP_FACTORIES``.
        layer: Light layer name.
        source: Upstream node.
        xpos: Horizontal position.
        ypos: Vertical position.

    Returns:
        The created node.

    Raises:
        ValueError: If the step is not registered.
    """
    if step not in STEP_FACTORIES:
        raise ValueError(f"unknown branch step: {step!r}")
    return STEP_FACTORIES[step](layer, source, xpos, ypos)
