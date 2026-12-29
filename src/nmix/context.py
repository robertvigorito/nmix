"""Helpers around Nuke's undo, node graph and event loop."""

from collections.abc import Callable, Iterator
from contextlib import contextmanager
from typing import Any

from Qt import QtCore

import nuke as _nuke


@contextmanager
def undo_group(name: str) -> Iterator[None]:
    """Collect the changes made inside a ``with`` block into one undo step.

    Args:
        name: Name shown in Nuke's undo history.

    Yields:
        Nothing.
    """
    _nuke.Undo.begin()
    _nuke.Undo.name(name)
    try:
        yield
    finally:
        _nuke.Undo.end()


def frame_nodes(group: Any, nodes: list[Any]) -> bool:
    """Show a group's node graph and frame the given nodes.

    Args:
        group: Group node whose node graph is shown.
        nodes: Nodes to select and frame; selection is restored afterwards.

    Returns:
        True after the nodes are framed.
    """
    _nuke.showDag(group)
    with group:
        selected = _nuke.selectedNodes()
        for node in selected:
            node.setSelected(False)
        for node in nodes:
            node.setSelected(True)
        _nuke.zoomToFitSelected()
        for node in nodes:
            node.setSelected(False)
        for node in selected:
            node.setSelected(True)
    return True


def run_deferred(command: Callable[[Any], Any], group: Any) -> bool:
    """Run a command on a node once the current click has been handled.

    Args:
        command: Function that takes the node.
        group: The nmix group node.

    Returns:
        True after the command is scheduled.
    """
    QtCore.QTimer.singleShot(0, lambda: command(group))
    return True
