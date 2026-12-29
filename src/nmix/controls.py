"""Artist controls exposed on the nmix group node."""

from collections.abc import Sequence
from typing import Any, Final

import nuke as _nuke
from nmix.grades import GRADE_KNOBS
from nmix.layers import LAYERS_KNOB

TABLE_KNOB: Final[str] = "nmix_table"
SOLO_ACTIVE_KNOB: Final[str] = "nmix_solo_active"
TABLE_COMMAND: Final[str] = (
    "__import__('nmix.nuke.widgets', fromlist=['widgets']).LightMixTabWidget()"
)
# Stored on the nodes, so it must stay silent where nmix is not installed.
KNOB_CHANGED_SCRIPT: Final[str] = """\
try:
    from nmix.nuke.callbacks import knob_changed
except ImportError:
    pass
else:
    knob_changed()
"""


def add_group_controls(group: Any) -> bool:
    """Add the table widget and the hidden state shared by all lights.

    Args:
        group: The nmix group node.

    Returns:
        True after the knobs are added.
    """
    group.addKnob(_nuke.Tab_Knob("nmix", "nmix"))
    group.addKnob(_nuke.PyCustom_Knob(TABLE_KNOB, "", TABLE_COMMAND))
    for knob in (
        _nuke.String_Knob(LAYERS_KNOB, ""),
        _nuke.Boolean_Knob(SOLO_ACTIVE_KNOB, ""),
    ):
        knob.setFlag(_nuke.INVISIBLE)
        group.addKnob(knob)
    group["knobChanged"].setValue(KNOB_CHANGED_SCRIPT)
    return True


def set_layers(group: Any, layers: Sequence[str]) -> bool:
    """Record the node's layers and which solo switches to watch.

    Args:
        group: The nmix group node.
        layers: Layer names in merge order.

    Returns:
        True after the hidden knobs are updated.
    """
    group[LAYERS_KNOB].setValue(" ".join(layers))
    group[SOLO_ACTIVE_KNOB].setExpression(
        " || ".join(f"{layer}_solo" for layer in layers)
    )
    return True


def add_layer_controls(group: Any, layer: str) -> bool:
    """Add a light's collapsible section and connect it to its nodes.

    Args:
        group: The nmix group node, already containing the light's nodes.
        layer: Light layer name.

    Returns:
        True after the controls are added.
    """
    group.addKnob(_nuke.Tab_Knob(f"{layer}_group", layer, _nuke.TABBEGINCLOSEDGROUP))
    visible_knob = _nuke.Boolean_Knob(f"{layer}_group_visible", "", True)
    visible_knob.setFlag(_nuke.INVISIBLE)
    group.addKnob(visible_knob)

    for control, (prefix, knob_name, _) in GRADE_KNOBS.items():
        link_knob = _nuke.Link_Knob(f"{layer}_{control}", control)
        link_knob.setLink(f"{prefix}_{layer}.{knob_name}")
        group.addKnob(link_knob)

    for switch, label, tooltip in (
        ("cc_disable", "disable cc", "Turn off this light's grades."),
        ("solo", "solo", "Show only this light. Turns off any other solo."),
        ("mute", "mute", "Remove this light from the result."),
    ):
        switch_knob = _nuke.Boolean_Knob(f"{layer}_{switch}", label)
        switch_knob.setTooltip(tooltip)
        if switch == "cc_disable":
            switch_knob.setFlag(_nuke.STARTLINE)
        else:
            switch_knob.clearFlag(_nuke.STARTLINE)
        group.addKnob(switch_knob)
    group.addKnob(_nuke.Tab_Knob(f"{layer}_group_end", "", _nuke.TABENDGROUP))

    for prefix in ("Grade", "Saturation"):
        node = group.node(f"{prefix}_{layer}")
        node["disable"].setExpression(f"parent.{layer}_cc_disable")
        node["knobChanged"].setValue(KNOB_CHANGED_SCRIPT)
    group.node(f"Merge2_{layer}")["disable"].setExpression(
        f"parent.{layer}_mute || (parent.{SOLO_ACTIVE_KNOB} && !parent.{layer}_solo)"
    )
    return True


def remove_layer_controls(group: Any, layer: str) -> bool:
    """Remove a light's section from the group node.

    Args:
        group: The nmix group node.
        layer: Light layer name.

    Returns:
        True after the controls are removed.
    """
    names = [*GRADE_KNOBS, "cc_disable", "solo", "mute", "group_visible"]
    # The section's opening knob goes last so its contents are never left loose.
    for name in [*names, "group_end", "group"]:
        knob = group.knob(f"{layer}_{name}")
        if knob is not None:
            group.removeKnob(knob)
    return True
