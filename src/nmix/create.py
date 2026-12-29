"""Artist commands that create nmix nodes and change their lights."""

from collections.abc import Sequence
from typing import Any, Final

import nuke as _nuke
from nmix.builder import NmixGroupBuilder
from nmix.layers import LIGHT_PATTERN, color_layers, get_layers, sort_layers
from nmix.nuke.callbacks import refresh_table
from nmix.nuke.context import NukeUndo
from nmix.qt_widgets.layer_picker import pick_layers

PREBUILT_LIGHT_COUNTS: Final[tuple[int, ...]] = tuple(range(2, 21, 2))


def create_node(layers: Sequence[str]) -> Any:
    """Create an nmix node below the selected node and open its properties.

    Args:
        layers: Light layers to build, in merge order.

    Returns:
        The created group node.
    """
    selected_nodes = _nuke.selectedNodes()
    undo = NukeUndo()
    undo.begin("Create nmix")
    try:
        group = NmixGroupBuilder(layers).build_all()
        if selected_nodes:
            source = selected_nodes[0]
            group.setInput(0, source)
            group.setXYpos(source.xpos(), source.ypos() + source.screenHeight() + 20)
    finally:
        undo.end()
    _nuke.show(group)
    return group


def create_prebuilt(light_count: int) -> Any:
    """Create an nmix node for the first lights of the ``C_LS<number>`` layers.

    Args:
        light_count: Number of lights, counted from ``C_LS0``.

    Returns:
        The created group node.
    """
    return create_node([f"C_LS{index}" for index in range(light_count)])


def create_from_aovs() -> Any | None:
    """Let the artist choose layers of the selected node, then create an nmix node.

    Returns:
        The created group node, or None when nothing was chosen.
    """
    selected_nodes = _nuke.selectedNodes()
    layers = color_layers(selected_nodes[0]) if selected_nodes else []
    if not layers:
        _nuke.message("Select a node that contains light AOVs first.")
        return None
    chosen = pick_layers(
        layers=layers,
        checked=[layer for layer in layers if LIGHT_PATTERN.fullmatch(layer)],
    )
    return create_node(chosen) if chosen else None


def update_lights(group: Any) -> bool:
    """Let the artist add or remove lights, leaving the other lights' grades alone.

    Args:
        group: The nmix group node.

    Returns:
        True when the lights changed.
    """
    current = get_layers(group)
    available = color_layers(group.input(0))
    chosen = pick_layers(
        layers=sort_layers({*current, *available}),
        checked=current,
        missing=[layer for layer in current if layer not in available],
    )
    if not chosen or set(chosen) == set(current):
        return False

    builder = NmixGroupBuilder(group_node=group)
    undo = NukeUndo()
    undo.begin("Update nmix lights")
    try:
        # Add first, because a node always keeps at least one light
        for layer in chosen:
            if layer not in current:
                builder.add_layer(layer)
        for layer in current:
            if layer not in chosen:
                builder.remove_layer(layer)
    except ValueError as error:
        _nuke.message(f"Could not update the lights: {error}")
    finally:
        undo.end()
    refresh_table(group)
    return True
