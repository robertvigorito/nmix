"""Duck-typed knob helpers shared by nmix widgets.

These helpers only call the ``node.knob(name)`` protocol, so they work with a
Nuke node or any stand-in that implements the same methods.
"""

from typing import Any


def knob_value(node: Any, name: str) -> Any:
    """Read a single-value knob, returning None when it is unavailable.

    Args:
        node: Node containing the knob.
        name: Knob name.

    Returns:
        The knob value or None when the knob does not exist.
    """
    knob = node.knob(name)
    return knob.value() if knob is not None else None


def set_knob_value(node: Any, name: str, value: Any) -> bool:
    """Set a single-value knob when it exists.

    Args:
        node: Node containing the knob.
        name: Knob name.
        value: Value to assign.

    Returns:
        True when the knob exists and was updated.
    """
    knob = node.knob(name)
    if knob is None:
        return False
    knob.setValue(value)
    return True
