"""Duck-typed knob helpers shared by nmix widgets.

These helpers only call the ``node.knob(name)`` protocol, so they work with a
Nuke node or any stand-in that implements the same methods.
"""

from typing import Any


def knob_value(node: Any, name: str, index: int = 0) -> Any:
    """Read a knob value, returning None when the knob is unavailable.

    Args:
        node: Node containing the knob.
        name: Knob name.
        index: Component index for multivalue knobs.

    Returns:
        The knob value or None when the knob does not exist.
    """
    knob = node.knob(name)
    if knob is None:
        return None
    return knob.value(index) if knob.arraySize() > 1 else knob.value()


def set_knob_value(node: Any, name: str, value: Any, index: int = 0) -> bool:
    """Set a knob value when the knob exists.

    Args:
        node: Node containing the knob.
        name: Knob name.
        value: Value to assign.
        index: Component index for multivalue knobs.

    Returns:
        True when the knob exists and was updated.
    """
    knob = node.knob(name)
    if knob is None:
        return False
    if knob.arraySize() > 1:
        knob.setValue(value, index)
    else:
        knob.setValue(value)
    return True


def knob_names(node: Any) -> tuple[str, ...]:
    """Return the names of all knobs on a node.

    Args:
        node: Node to inspect.

    Returns:
        Immutable knob-name collection.
    """
    return tuple(node.knobs().keys())
