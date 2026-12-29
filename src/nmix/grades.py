"""Read, write and reset the grade of one light on an nmix node.

Most grades are read from the nodes inside the group, because the value of a Nuke
``Link_Knob`` is the link itself. Gain is a knob of the group, because an expression
turns it into stops when the light uses exposure. This module does not import
``nuke``.
"""

import math
from typing import Any

from nmix.constants import GRADE_KNOBS, GRADES, MIN_STOPS, SWITCHES


def grade_knob(node: Any, layer: str, control: str) -> Any | None:
    """Return the knob that holds a grading control's value.

    Args:
        node: The nmix group node.
        layer: Light layer name.
        control: Key in ``GRADES``.

    Returns:
        The knob, or None when the internal node was deleted or renamed.
    """
    if control == "gain":
        return node.knob(f"{layer}_gain")
    prefix, knob_name, _ = GRADE_KNOBS[control]
    internal_node = node.node(f"{prefix}_{layer}")
    return internal_node.knob(knob_name) if internal_node is not None else None


def sync_exposure(node: Any, layer: str) -> bool:
    """Turn a light's gain knob into an exposure knob, or back, to match its switch.

    The value is converted so the image does not change. Animation and expressions
    cannot be converted, so their values are left as they are.

    Args:
        node: The nmix group node.
        layer: Light layer name.

    Returns:
        True when the knob was switched.
    """
    use_exposure = bool(node.knob(f"{layer}_use_exposure").value())
    # Remembers what the value means, so undo or a repeated call cannot convert twice
    in_stops_knob = node.knob(f"{layer}_gain_in_stops")
    if use_exposure == bool(in_stops_knob.value()):
        return False
    knob = node.knob(f"{layer}_gain")
    if not knob.isAnimated() and not knob.hasExpression():
        values = [knob.value(index) for index in range(knob.arraySize())]
        if use_exposure:
            smallest = 2.0**MIN_STOPS
            values = [math.log2(max(value, smallest)) for value in values]
        else:
            values = [2.0**value for value in values]
        if len(set(values)) == 1:
            # Setting every channel at once keeps the knob as a single slider
            knob.setValue(values[0])
        else:
            for index, value in enumerate(values):
                knob.setValue(value, index)
    knob.setLabel("exposure" if use_exposure else "gain")
    knob.setRange(*((-4, 4) if use_exposure else (0, 4)))
    in_stops_knob.setValue(use_exposure)
    return True


def get_grades(node: Any, layer: str) -> dict[str, str | bool]:
    """Collect a light's grades and switches in a form JSON can store.

    Args:
        node: The nmix group node.
        layer: Light layer name.

    Returns:
        Grades as Nuke knob scripts, which keep animation, and switches as booleans.
    """
    values: dict[str, str | bool] = {}
    for control in GRADES:
        knob = grade_knob(node=node, layer=layer, control=control)
        if knob is not None:
            values[control] = knob.toScript()
    for switch in SWITCHES:
        values[switch] = bool(node.knob(f"{layer}_{switch}").value())
    return values


def set_grades(node: Any, layer: str, values: dict[str, str | bool]) -> bool:
    """Apply grades and switches collected by ``get_grades``.

    Args:
        node: The nmix group node.
        layer: Light layer name.
        values: Values to apply; controls that are absent are left alone.

    Returns:
        True after the values are applied.
    """
    if "gain" in values:
        # Switch first, so the gain is not converted after it is set. Files from
        # before exposure was added always hold a plain gain.
        use_exposure = values.get("use_exposure", False)
        node.knob(f"{layer}_use_exposure").setValue(use_exposure)
        sync_exposure(node=node, layer=layer)
    for control in GRADES:
        knob = grade_knob(node=node, layer=layer, control=control)
        if control in values and knob is not None:
            knob.fromScript(values[control])
    for switch in SWITCHES:
        if switch in values:
            node.knob(f"{layer}_{switch}").setValue(values[switch])
    return True


def reset_layer(node: Any, layer: str) -> bool:
    """Restore a light's grades to default, leaving mute, solo and disable cc alone.

    Args:
        node: The nmix group node.
        layer: Light layer name.

    Returns:
        True after the grades are reset.
    """
    node.knob(f"{layer}_use_exposure").setValue(False)
    sync_exposure(node=node, layer=layer)
    for control, default in GRADES.items():
        knob = grade_knob(node=node, layer=layer, control=control)
        if knob is not None:
            knob.clearAnimated()
            knob.setValue(default)
    return True


def is_edited(node: Any, layer: str) -> bool:
    """Check whether any grade of a light differs from its default.

    Args:
        node: The nmix group node.
        layer: Light layer name.

    Returns:
        True when a grade is changed, animated or driven by an expression.
    """
    use_exposure = node.knob(f"{layer}_use_exposure").value()
    for control, default in GRADES.items():
        knob = grade_knob(node=node, layer=layer, control=control)
        if knob is None:
            continue
        if control == "gain" and use_exposure:
            default = 0.0
        if knob.isAnimated() or knob.hasExpression():
            return True
        if any(
            not math.isclose(knob.value(index), default, abs_tol=1e-6)
            for index in range(knob.arraySize())
        ):
            return True
    return False
