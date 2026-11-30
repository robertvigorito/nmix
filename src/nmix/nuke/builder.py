"""Public Nuke entry points for creating nmix Groups."""

from typing import Any

import nuke
from nmix.nuke.adapter import create_group
from nmix.presets import current_schema_preset
from nmix.reconstruction import build_reconstruction_plan


def create_from_selection() -> Any:
    """Create an nmix Group from the selected Nuke node.

    Returns:
        The newly created nmix Group node.

    Raises:
        RuntimeError: If no input node is selected.
    """
    selected_nodes = nuke.selectedNodes()
    if not selected_nodes:
        raise RuntimeError("select a rendered input node before creating nmix")
    input_node = selected_nodes[0]
    plan = build_reconstruction_plan(nuke.layers(input_node), current_schema_preset())
    group = create_group(plan)
    group.setInput(0, input_node)
    group.setXYpos(input_node.xpos(), input_node.ypos() + input_node.screenHeight() + 20)
    return group


def create_gizmo(gizmo_name: str = "nmix_light20") -> Any:
    """Create the nmix light gizmo node, connected to the selected node if any.

    The gizmo must be available on the Nuke plugin path, for example under
    the ``gizmos`` directory of the nmix package.

    Args:
        gizmo_name: Name of the gizmo file, without the extension.

    Returns:
        The newly created gizmo node.
    """
    selected_nodes = nuke.selectedNodes()
    gizmo = nuke.createNode(gizmo_name, inpanel=False)
    if selected_nodes:
        gizmo.setInput(0, selected_nodes[0])
        gizmo.setXYpos(
            selected_nodes[0].xpos(),
            selected_nodes[0].ypos() + selected_nodes[0].screenHeight() + 20,
        )
    return gizmo
