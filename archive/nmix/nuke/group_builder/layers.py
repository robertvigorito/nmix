"""Assembly of a single light-layer branch."""

from typing import Any, NamedTuple

from nmix.nuke.group_builder.layout import (
    DOT_X_OFFSET,
    LAYER_X_STEP,
    LAYER_Y_STEP,
    MERGE_Y,
    STEP_Y,
    TRUNK_Y,
)
from nmix.nuke.group_builder.nodes import (
    STEP_FACTORIES,
    create_node,
    create_step,
    node_name,
)


class GraphEnds(NamedTuple):
    """Nodes that the next part of the graph connects to.

    Attributes:
        trunk: Dot carrying the unmodified input.
        stream: Last node of the recombined result.
    """

    trunk: Any
    stream: Any


def build_layer(layer: str, index: int, ends: GraphEnds) -> GraphEnds:
    """Build one layer's correction branch and merge it into the stream.

    Args:
        layer: Light layer name.
        index: Zero-based position of the layer.
        ends: Nodes to connect the branch to.

    Returns:
        The nodes the next branch connects to.
    """
    xpos = LAYER_X_STEP * (index + 1)
    merge_y = MERGE_Y + LAYER_Y_STEP * index
    dot_x = xpos + DOT_X_OFFSET

    trunk = create_node("Dot", inputs=[ends.trunk], xpos=dot_x, ypos=TRUNK_Y)
    branch = trunk
    for row, step in enumerate(STEP_FACTORIES, start=1):
        branch = create_step(
            step, layer, branch, xpos=xpos, ypos=TRUNK_Y + STEP_Y * row
        )

    merge_dot = create_node("Dot", inputs=[branch], xpos=dot_x, ypos=merge_y)
    shuffle_dot = create_node(
        "Dot", inputs=[merge_dot], xpos=dot_x, ypos=merge_y + STEP_Y
    )
    merge = create_node(
        "Merge2",
        name=node_name("Merge2", layer),
        inputs=[ends.stream, merge_dot],
        xpos=0,
        ypos=merge_y,
        operation="plus",
    )
    stream = create_node(
        "Shuffle2",
        name=node_name("ShuffleBack", layer),
        inputs=[merge, shuffle_dot],
        xpos=0,
        ypos=merge_y + STEP_Y,
        in1="rgba",
        out1=layer,
        fromInput1="{1} B A",
    )
    return GraphEnds(trunk=trunk, stream=stream)
