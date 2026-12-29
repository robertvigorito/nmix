"""Nuke-bound widget created by the table knob of the nmix group.

The knob stores the name of this class, so renaming it breaks saved scripts.
"""

from typing import Any

from nmix.nuke.context import NukeUndo, active_node, frame_nodes
from nmix.qt_widgets.tabs import LightMixTabWidget as _TabWidget


class LightMixTabWidget(_TabWidget):
    """Tab widget bound to the active Nuke node."""

    def __init__(self, parent: Any = None) -> None:
        """Create the tabs for the active node.

        Args:
            parent: Optional Qt parent.
        """
        super().__init__(
            node=active_node(),
            undo=NukeUndo(),
            jump_in=frame_nodes,
            parent=parent,
        )


__all__ = ["LightMixTabWidget"]
