"""Artist controls exposed on the nmix group node."""

from collections.abc import Sequence
from typing import Any

import nuke as _nuke
from nmix.constants import (
    GRADE_FILE_KNOB,
    GRADE_KNOBS,
    GRADES,
    KNOB_CHANGED_SCRIPT,
    LAYERS_KNOB,
    LIGHT_PREFIX,
    SOLO_ACTIVE_KNOB,
    SWITCHES,
    TABLE_COMMAND,
    TABLE_KNOB,
)


def add_group_controls(group: Any) -> bool:
    """Add the table widget and the hidden state shared by all lights.

    Args:
        group: The nmix group node.

    Returns:
        True after the knobs are added.
    """
    group.addKnob(_nuke.Tab_Knob("nmix", "nmix"))
    group.addKnob(_nuke.PyCustom_Knob(TABLE_KNOB, "", TABLE_COMMAND))
    # A text knob without a label or text is drawn as a separation line
    group.addKnob(_nuke.Text_Knob("nmix_table_divider", ""))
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

    gain_knob = _nuke.AColor_Knob(f"{layer}_gain", "gain")
    gain_knob.setRange(0, 4)
    in_stops_knob = _nuke.Boolean_Knob(f"{layer}_gain_in_stops", "")
    in_stops_knob.setFlag(_nuke.INVISIBLE)
    group.addKnob(gain_knob)
    group.addKnob(in_stops_knob)
    # Not a default value, because Nuke does not save those with the script
    gain_knob.setValue(1.0)

    for control, (prefix, knob_name, _) in GRADE_KNOBS.items():
        link_knob = _nuke.Link_Knob(f"{layer}_{control}", control)
        link_knob.setLink(f"{prefix}_{layer}.{knob_name}")
        group.addKnob(link_knob)

    for switch, label, tooltip in (
        ("cc_disable", "disable cc", "Turn off this light's grades."),
        ("solo", "solo", "Show only this light. Turns off any other solo."),
        ("mute", "mute", "Remove this light from the result."),
        ("use_exposure", "use exposure", "Turn the gain knob into exposure, in stops."),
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
    white_knob = group.node(f"Grade_{layer}")["white"]
    # Otherwise Nuke keeps only the red expression and colored gains turn gray
    white_knob.setSingleValue(False)
    for index, channel in enumerate("rgba"):
        white_knob.setExpression(
            f"parent.{layer}_use_exposure ? pow(2, parent.{layer}_gain.{channel})"
            f" : parent.{layer}_gain.{channel}",
            index,
        )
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
    names = [*GRADES, *SWITCHES, "gain_in_stops", "group_visible"]
    # Nuke adds this one to color knobs when it loads a saved node
    names.append("gain_panelDropped")
    # knob() follows a link to the grade inside the group, but knobs() does not
    knobs = group.knobs()
    # The section's opening knob goes last so its contents are never left loose.
    for name in [*names, "group_end", "group"]:
        if f"{layer}_{name}" in knobs:
            group.removeKnob(knobs[f"{layer}_{name}"])
    return True


def add_advanced_controls(group: Any) -> bool:
    """Add the Advanced tab after every other knob, moving it if it exists.

    New knobs always go at the end of a node, so a light added later would
    otherwise end up inside this tab.

    Args:
        group: The nmix group node.

    Returns:
        True after the tab is in place.
    """
    old_file_knob = group.knob(GRADE_FILE_KNOB)
    grade_file = old_file_knob.value() if old_file_knob is not None else ""

    file_knob = _nuke.File_Knob(GRADE_FILE_KNOB, "export file")
    file_knob.setTooltip(
        "JSON file to export to or import from. Leave it empty to be asked."
    )
    buttons = []
    for command, label, tooltip in (
        (
            "add_new_lights",
            "Add new lights",
            "Add the lights this node is missing.",
        ),
        ("update_lights", "Update lights...", "Choose which input layers to use."),
        ("add_lights", "Add lights...", f"Add the next unused {LIGHT_PREFIX} numbers."),
        ("remove_lights", "Remove lights...", "Choose which lights to delete."),
        ("export_grades", "Export", "Save the grades and switches of every light."),
        ("import_grades", "Import", "Apply a file to the lights with the same name."),
    ):
        # Deferred, because changing the lights replaces the button being clicked
        button = _nuke.PyScript_Knob(
            f"nmix_{command}",
            label,
            "import nuke\nimport nmix.create\n"
            "from nmix.context import run_deferred\n"
            f"run_deferred(nmix.create.{command}, nuke.thisNode())",
        )
        button.setTooltip(tooltip)
        buttons.append(button)
    new_button, update_button, add_button, remove_button = buttons[:4]
    export_button, import_button = buttons[4:]
    # Shown by refresh_new_lights. The INVISIBLE flag would keep it hidden for good.
    new_button.setVisible(False)
    new_button.setFlag(_nuke.STARTLINE)
    update_button.setFlag(_nuke.STARTLINE)
    export_button.setFlag(_nuke.STARTLINE)
    knobs = [
        _nuke.Tab_Knob("nmix_advanced", "Advanced"),
        new_button,
        update_button,
        add_button,
        remove_button,
        _nuke.Text_Knob("nmix_divider", ""),
        file_knob,
        export_button,
        import_button,
    ]

    for knob in reversed(knobs):
        old_knob = group.knob(knob.name())
        if old_knob is not None:
            group.removeKnob(old_knob)
    for knob in knobs:
        group.addKnob(knob)
    file_knob.setValue(grade_file)
    return True
