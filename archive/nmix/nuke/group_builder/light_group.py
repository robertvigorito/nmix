"""Assembly of the complete nmix light group."""

from collections.abc import Sequence
from typing import Any, Final

import nuke
from nmix.nuke.group_builder.controls import add_layer_controls
from nmix.nuke.group_builder.layers import GraphEnds, build_layer
from nmix.nuke.group_builder.layout import (
    DOT_X_OFFSET,
    GROUP_TILE_COLOR,
    LAYER_Y_STEP,
    MERGE_Y,
    OUTPUT_Y_GAP,
    PREMULT_Y,
    TRUNK_Y,
)
from nmix.nuke.group_builder.nodes import create_node

DEFAULT_LAYERS: Final[tuple[str, ...]] = ("C_LS0", "C_LS1", "C_LS2", "C_LS3")


def _build_input() -> GraphEnds:
    """Build the nodes that feed the layer branches.

    Returns:
        The nodes the first branch connects to.
    """
    source = create_node("Input", xpos=0, ypos=0)
    premult = create_node(
        "Premult", inputs=[source], xpos=0, ypos=PREMULT_Y, channels="all"
    )
    trunk = create_node("Dot", inputs=[premult], xpos=DOT_X_OFFSET, ypos=TRUNK_Y)
    stream = create_node(
        "Remove", inputs=[trunk], xpos=0, ypos=MERGE_Y - LAYER_Y_STEP, channels="rgba"
    )
    return GraphEnds(trunk=trunk, stream=stream)


def _build_output(stream: Any, ypos: int) -> Any:
    """Build the final premult and output.

    Args:
        stream: Last node of the recombined result.
        ypos: Vertical position of the premult.

    Returns:
        The created Output node.
    """
    premult = create_node("Premult", inputs=[stream], xpos=0, ypos=ypos, channels="all")
    return create_node("Output", inputs=[premult], xpos=0, ypos=ypos + LAYER_Y_STEP)


def build_nmix_group(
    layers: Sequence[str] = DEFAULT_LAYERS, name: str = "Nmix1"
) -> Any:
    """Create a group that grades each light layer and recombines them.

    Args:
        layers: Light layer names, in merge order.
        name: Group name; Nuke adjusts it when it is already in use.

    Returns:
        The created Group node.

    Raises:
        ValueError: If ``layers`` is empty or contains duplicates.
    """
    if not layers:
        raise ValueError("at least one layer is required")
    if len(set(layers)) != len(layers):
        raise ValueError("layer names must be unique")

    group = nuke.createNode("Group")
    group.setName(name)
    group["tile_color"].setValue(GROUP_TILE_COLOR)
    with group:
        ends = _build_input()
        for index, layer in enumerate(layers):
            ends = build_layer(layer, index, ends)
            add_layer_controls(group, layer)
        _build_output(ends.stream, MERGE_Y + LAYER_Y_STEP * len(layers) + OUTPUT_Y_GAP)
    group["show_group_view"].setValue(True)
    return group
