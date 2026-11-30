"""Nuke adapters for nmix widgets.

This is the only nmix module that imports ``nuke``. Every import is lazy so the
package can be imported and tested outside Nuke.
"""

from typing import Any


def active_node() -> Any:
    """Return the node owning the active custom knob.

    Returns:
        The active Nuke node.

    Raises:
        RuntimeError: If called outside a Nuke knob callback.
    """
    try:
        import nuke
    except ImportError as error:
        raise RuntimeError("nmix widgets require a Nuke Python environment") from error
    node = nuke.thisNode()
    if node is None:
        raise RuntimeError("nmix widget has no active Nuke node")
    return node


def active_knob() -> Any:
    """Return the knob owning the active custom widget.

    Returns:
        The active Nuke knob.

    Raises:
        RuntimeError: If called outside a Nuke knob callback.
    """
    try:
        import nuke
    except ImportError as error:
        raise RuntimeError("nmix widgets require a Nuke Python environment") from error
    knob = nuke.thisKnob()
    if knob is None:
        raise RuntimeError("nmix widget has no active Nuke knob")
    return knob


class NukeUndo:
    """Undo scope backed by ``nuke.Undo``."""

    def begin(self, name: str) -> bool:
        """Open a named Nuke undo group.

        Args:
            name: Human-readable undo operation name.

        Returns:
            True after the group is opened.
        """
        import nuke

        nuke.Undo.begin()
        nuke.Undo.name(name)
        return True

    def end(self) -> bool:
        """Close the current Nuke undo group.

        Returns:
            True after the group is closed.
        """
        import nuke

        nuke.Undo.end()
        return True


def frame_nodes(group: Any, nodes: list[Any]) -> bool:
    """Show a group's node graph and frame the given nodes.

    Args:
        group: Group node whose node graph is shown.
        nodes: Nodes to select and frame; selection is restored afterwards.

    Returns:
        True after the nodes are framed.
    """
    import nuke

    nuke.showDag(group)
    with group:
        selected = nuke.selectedNodes()
        for node in selected:
            node.setSelected(False)
        for node in nodes:
            node.setSelected(True)
        nuke.zoomToFitSelected()
        for node in nodes:
            node.setSelected(False)
        for node in selected:
            node.setSelected(True)
    return True
