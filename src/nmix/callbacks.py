"""Callbacks stored on the nmix group and on its internal grade nodes."""

from typing import Any

import nuke as _nuke
from nmix.constants import GRADE_KNOBS, NEW_LIGHTS_KNOB, TABLE_KNOB
from nmix.grades import sync_exposure
from nmix.layers import get_layers, new_lights

INTERNAL_KNOBS = {knob_name for _, knob_name, _ in GRADE_KNOBS.values()}


def refresh_table(group: Any) -> bool:
    """Refresh the table widget when the node's properties are open.

    Args:
        group: The nmix group node.

    Returns:
        True when a widget was refreshed.
    """
    widget = group[TABLE_KNOB].getObject()
    if widget is None:
        return False
    try:
        return widget.refresh()
    except RuntimeError:
        # Nuke can keep the Python object after Qt deleted the closed panel's widget
        return False


def refresh_new_lights(group: Any) -> bool:
    """Show the button that adds lights only while the input has new ones.

    Args:
        group: The nmix group node.

    Returns:
        True when the input has lights that the node does not.
    """
    count = len(new_lights(group))
    button = group.knob(NEW_LIGHTS_KNOB)
    # Nodes saved before this button was added do not have it
    if button is not None:
        if count:
            button.setLabel(f"Add {count} new light{'s' if count > 1 else ''}")
        button.setVisible(count > 0)
    return count > 0


def knob_changed() -> bool:
    """Keep the switches, the table and the new lights button up to date.

    Returns:
        True when the change concerned an nmix control.
    """
    node = _nuke.thisNode()
    knob_name = _nuke.thisKnob().name()
    layers = get_layers(node)
    if not layers:
        # The callback came from a grade inside the group
        group = _nuke.thisGroup()
        if knob_name not in INTERNAL_KNOBS or not get_layers(group):
            return False
        refresh_table(group)
        return True

    if knob_name in ("inputChange", "showPanel"):
        # Reading the input's layers can be slow, so wait until the panel is open
        if knob_name == "showPanel" or node.shown():
            refresh_new_lights(node)
    else:
        # One layer's name can be the start of another's, so prefer the longest match
        layer = max(
            (name for name in layers if knob_name.startswith(f"{name}_")),
            key=len,
            default="",
        )
        control = knob_name[len(layer) + 1 :]
        if not layer:
            return False
        if control == "solo" and node[knob_name].value():
            for other in layers:
                if other != layer and node[f"{other}_solo"].value():
                    node[f"{other}_solo"].setValue(False)
        elif control == "use_exposure":
            sync_exposure(node=node, layer=layer)
        elif control == "group_visible":
            node[f"{layer}_group"].setVisible(node[knob_name].value())
    refresh_table(node)
    return True
