"""Factories for the layer controls exposed on the nmix light group."""

from collections.abc import Callable
from functools import partial
from typing import Any, Final, TypeAlias

import nuke
from nmix.nuke.group_builder.nodes import node_name

ControlFactory: TypeAlias = Callable[[str, str], Any]


def _create_link(
    node_class: str, target: str, label: str, layer: str, name: str
) -> Any:
    """Create a knob linked to a knob on one of the layer's nodes.

    Args:
        node_class: Class of the linked node.
        target: Name of the linked knob.
        label: Label shown to the artist.
        layer: Light layer name.
        name: Name of the new knob.

    Returns:
        The created link knob.
    """
    knob = nuke.Link_Knob(name, label)
    knob.setLink(f"{node_name(node_class, layer)}.{target}")
    return knob


def _create_mute(layer: str, name: str) -> Any:
    """Create the mute control on the same line as the previous knob.

    Args:
        layer: Light layer name.
        name: Name of the new knob.

    Returns:
        The created link knob.
    """
    knob = _create_link("Merge2", "disable", "Mute", layer, name)
    knob.clearFlag(nuke.STARTLINE)
    return knob


def _create_solo(_layer: str, name: str) -> Any:
    """Create the solo checkbox, which does not drive any node yet.

    Args:
        _layer: Light layer name, unused.
        name: Name of the new knob.

    Returns:
        The created checkbox knob.
    """
    return nuke.Boolean_Knob(name, "Solo")


CONTROL_FACTORIES: Final[dict[str, ControlFactory]] = {
    "gain": partial(_create_link, "Grade", "white", "gain"),
    "multiply": partial(_create_link, "Grade", "multiply", "multiply"),
    "offset": partial(_create_link, "Grade", "add", "offset"),
    "gamma": partial(_create_link, "Grade", "gamma", "gamma"),
    "saturation": partial(_create_link, "Saturation", "saturation", "saturation"),
    "cc_disable": partial(_create_link, "Grade", "disable", "Disable CC"),
    "mute": _create_mute,
    "solo": _create_solo,
}


def add_layer_controls(group: Any, layer: str) -> bool:
    """Add a collapsible section with every registered control for a layer.

    Args:
        group: Group node that receives the knobs.
        layer: Light layer name.

    Returns:
        True after the controls are added.
    """
    group.addKnob(nuke.Tab_Knob(f"{layer}_group", layer, nuke.TABBEGINGROUP))
    for control, factory in CONTROL_FACTORIES.items():
        group.addKnob(factory(layer, f"{layer}_{control}"))
    group.addKnob(nuke.Tab_Knob(f"{layer}_group_end", "", nuke.TABENDGROUP))
    return True
