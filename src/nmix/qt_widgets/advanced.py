"""Advanced controls for the nmix widget."""

from typing import Any

from Qt import QtCore, QtWidgets

from nmix.qt_widgets.knobs import knob_names, set_knob_value
from nmix.qt_widgets.table import SHADING_LAYERS


class LightMixAdvancedWidget(QtWidgets.QWidget):
    """Show node and stream counts with visibility actions."""

    refresh_requested = QtCore.Signal()

    def __init__(self, node: Any, parent: Any = None) -> None:
        """Create the advanced control panel.

        Args:
            node: Node whose visibility knobs are controlled.
            parent: Optional Qt parent.

        Returns:
            None after initialization.
        """
        super().__init__(parent)
        self.node = node
        self.node_count_label = QtWidgets.QLabel()
        self.stream_count_label = QtWidgets.QLabel()
        self.build_button = QtWidgets.QPushButton("Show available lights")
        self.default_button = QtWidgets.QPushButton("Reset visible controls")
        self._build_layout()
        self.build_button.clicked.connect(self._show_available_lights)
        self.default_button.clicked.connect(self._reset_visibility)
        self.refresh()

    def _build_layout(self) -> bool:
        """Build the advanced panel layout.

        Returns:
            True after the layout is built.
        """
        layout = QtWidgets.QFormLayout(self)
        layout.addRow("Lights in node", self.node_count_label)
        layout.addRow("Lights in stream", self.stream_count_label)
        layout.addRow(self.build_button)
        layout.addRow(self.default_button)
        return True

    @property
    def num_node_lights(self) -> int:
        """Return the number of light grades in the node.

        Returns:
            Number of configured light grades.
        """
        names = knob_names(self.node)
        return sum(f"diffMulti{index}_group_visible" in names for index in range(20))

    @property
    def num_stream_lights(self) -> int:
        """Return the number of light pairs available on the input stream.

        Returns:
            Number of detected diffuse light layers.
        """
        input_node = self.node.input(0)
        if input_node is None:
            return 0
        channels = input_node.channels()
        return sum(f"diffMulti{index}" in channels for index in range(20))

    def refresh(self) -> bool:
        """Refresh displayed counts and action availability.

        Returns:
            True after the panel is refreshed.
        """
        self.node_count_label.setText(str(self.num_node_lights))
        self.stream_count_label.setText(str(self.num_stream_lights))
        self.build_button.setEnabled(self.num_stream_lights > self.num_node_lights)
        return True

    def _show_available_lights(self) -> bool:
        """Show every light control available in the input stream.

        Returns:
            True after visibility knobs are updated, or False without an input.
        """
        input_node = self.node.input(0)
        if input_node is None:
            return False
        channels = set(input_node.channels())
        for index in range(20):
            layer = f"diffMulti{index}"
            if layer in channels:
                set_knob_value(self.node, f"{layer}_group_visible", True)
                set_knob_value(self.node, f"specMulti{index}_group_visible", True)
        self.refresh_requested.emit()
        self.refresh()
        return True

    def _reset_visibility(self) -> bool:
        """Show all existing component controls.

        Returns:
            True after visibility knobs are updated.
        """
        for index in range(20):
            for prefix in ("multi", "diffMulti", "specMulti"):
                set_knob_value(self.node, f"{prefix}{index}_group_visible", True)
        for layer in SHADING_LAYERS:
            set_knob_value(self.node, f"{layer}_group_visible", True)
        self.refresh_requested.emit()
        self.refresh()
        return True
