"""Callbacks stored on the nmix group and on its internal grade nodes."""

from typing import Any

import nuke as _nuke
from nmix.controls import TABLE_KNOB
from nmix.grades import GRADE_KNOBS
from nmix.layers import get_layers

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


def knob_changed() -> bool:
    """Keep solo exclusive, sections shown or hidden, and the table up to date.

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

    if knob_name != "inputChange":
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
        elif control == "group_visible":
            node[f"{layer}_group"].setVisible(node[knob_name].value())
    refresh_table(node)
    return True
