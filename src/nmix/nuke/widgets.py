"""Nuke-bound widget facade used by the nmix gizmo.

The gizmo references these names as a stable callback surface. Each class
binds a Nuke-free widget from ``nmix.qt_widgets`` to the active Nuke node or
knob, keeping the no-argument constructors the gizmo expects.
"""

from typing import Any

from nmix.nuke.context import NukeUndo, active_knob, active_node, frame_nodes
from nmix.qt_widgets.advanced import LightMixAdvancedWidget as _AdvancedWidget
from nmix.qt_widgets.file_link import (
    LightMixFileLinkPushButton as _FileLinkPushButton,
)
from nmix.qt_widgets.load_publish import (
    LightMixLoadPublishWidget as _LoadPublishWidget,
)
from nmix.qt_widgets.table import LightMixTableWidget as _TableWidget
from nmix.qt_widgets.table_button import LightMixTablePushButton
from nmix.qt_widgets.tabs import LightMixTabWidget as _TabWidget
from nmix.qt_widgets.utility_views import (
    NoFocusDrawnDelegate,
    QLineEditWithCompleter,
    SearchableCompleter,
)


class LightMixTabWidget(_TabWidget):
    """Tab widget bound to the active Nuke node."""

    def __init__(self, parent: Any = None) -> None:
        """Create the tabs for the active node.

        Args:
            parent: Optional Qt parent.

        Returns:
            None after initialization.
        """
        super().__init__(
            node=active_node(),
            undo=NukeUndo(),
            jump_in=frame_nodes,
            parent=parent,
        )


class LightMixTableWidget(_TableWidget):
    """Category table bound to a Nuke node, defaulting to the active node."""

    def __init__(self, category: str, node: Any = None, parent: Any = None) -> None:
        """Create a category table.

        Args:
            category: ``multi``, ``diffuse``, ``specular``, or ``shading``.
            node: Node to control; active node when omitted.
            parent: Optional Qt parent.

        Returns:
            None after initialization.
        """
        super().__init__(
            category,
            node=node if node is not None else active_node(),
            undo=NukeUndo(),
            jump_in=frame_nodes,
            parent=parent,
        )


class LightMixAdvancedWidget(_AdvancedWidget):
    """Advanced panel bound to a Nuke node, defaulting to the active node."""

    def __init__(self, node: Any = None, parent: Any = None) -> None:
        """Create the advanced panel.

        Args:
            node: Node to control; active node when omitted.
            parent: Optional Qt parent.

        Returns:
            None after initialization.
        """
        super().__init__(
            node=node if node is not None else active_node(),
            parent=parent,
        )


class LightMixLoadPublishWidget(_LoadPublishWidget):
    """Preset controls bound to a Nuke node, defaulting to the active node."""

    def __init__(self, node: Any = None, parent: Any = None) -> None:
        """Create the preset controls.

        Args:
            node: Node to save or load; active node when omitted.
            parent: Optional Qt parent.

        Returns:
            None after initialization.
        """
        super().__init__(
            node=node if node is not None else active_node(),
            parent=parent,
        )


class LightMixFileLinkPushButton(_FileLinkPushButton):
    """File-link button bound to the active Nuke knob."""

    def __init__(self, parent: Any = None) -> None:
        """Create a file-link button for the active knob.

        Args:
            parent: Optional Qt parent.

        Returns:
            None after initialization.
        """
        super().__init__(
            knob=active_knob(),
            node=active_node(),
            undo=NukeUndo(),
            parent=parent,
        )


__all__ = [
    "LightMixAdvancedWidget",
    "LightMixFileLinkPushButton",
    "LightMixLoadPublishWidget",
    "LightMixTablePushButton",
    "LightMixTableWidget",
    "LightMixTabWidget",
    "NoFocusDrawnDelegate",
    "QLineEditWithCompleter",
    "SearchableCompleter",
]
