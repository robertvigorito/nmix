"""Read, write and reset the grade of one light on an nmix node.

Grades are read from the nodes inside the group, because the value of a Nuke
``Link_Knob`` is the link itself. This module does not import ``nuke``.
"""

import math
from typing import Any, Final

# Control name: (internal node prefix, knob on that node, default value).
GRADE_KNOBS: Final[dict[str, tuple[str, str, float]]] = {
    "gain": ("Grade", "white", 1.0),
    "multiply": ("Grade", "multiply", 1.0),
    "offset": ("Grade", "add", 0.0),
    "gamma": ("Grade", "gamma", 1.0),
    "saturation": ("Saturation", "saturation", 1.0),
}
SWITCHES: Final[tuple[str, ...]] = ("cc_disable", "mute", "solo")


def grade_knob(node: Any, layer: str, control: str) -> Any | None:
    """Return the internal knob behind a grading control.

    Args:
        node: The nmix group node.
        layer: Light layer name.
        control: Key in ``GRADE_KNOBS``.

    Returns:
        The knob, or None when the internal node was deleted or renamed.
    """
    prefix, knob_name, _ = GRADE_KNOBS[control]
    internal_node = node.node(f"{prefix}_{layer}")
    return internal_node.knob(knob_name) if internal_node is not None else None


def get_grades(node: Any, layer: str) -> dict[str, str | bool]:
    """Collect a light's grades and switches in a form JSON can store.

    Args:
        node: The nmix group node.
        layer: Light layer name.

    Returns:
        Grades as Nuke knob scripts, which keep animation, and switches as booleans.
    """
    values: dict[str, str | bool] = {}
    for control in GRADE_KNOBS:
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
    for control in GRADE_KNOBS:
        knob = grade_knob(node=node, layer=layer, control=control)
        if control in values and knob is not None:
            knob.fromScript(values[control])
    for switch in SWITCHES:
        if switch in values:
            node.knob(f"{layer}_{switch}").setValue(values[switch])
    return True


def reset_layer(node: Any, layer: str) -> bool:
    """Restore a light's grades to their defaults, leaving its switches alone.

    Args:
        node: The nmix group node.
        layer: Light layer name.

    Returns:
        True after the grades are reset.
    """
    for control, (_, _, default) in GRADE_KNOBS.items():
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
    for control, (_, _, default) in GRADE_KNOBS.items():
        knob = grade_knob(node=node, layer=layer, control=control)
        if knob is None:
            continue
        if knob.isAnimated() or knob.hasExpression():
            return True
        if any(
            not math.isclose(knob.value(index), default, abs_tol=1e-6)
            for index in range(knob.arraySize())
        ):
            return True
    return False
