"""Advanced controls for the nmix widget."""

from collections.abc import Callable
from pathlib import Path
from typing import Any

from Qt import QtWidgets

from nmix.layers import LIGHT_PATTERN, color_layers, get_layers
from nmix.presets import load_preset, save_preset
from nmix.qt_widgets.undo import NullUndo, UndoScope

UpdateLights = Callable[[Any], bool]
PRESET_FILTER = "nmix presets (*.json)"


class LightMixAdvancedWidget(QtWidgets.QWidget):
    """Compare the node's lights with its input, and manage lights and presets."""

    def __init__(
        self,
        node: Any,
        undo: UndoScope | None = None,
        update_lights: UpdateLights | None = None,
        parent: Any = None,
    ) -> None:
        """Create the advanced control panel.

        Args:
            node: The nmix group node.
            undo: Undo scope for loading presets; a no-op scope when omitted.
            update_lights: Callable ``(node) -> bool`` that changes the node's
                lights. The button is disabled when omitted.
            parent: Optional Qt parent.
        """
        super().__init__(parent)
        self.node = node
        self._undo: UndoScope = undo if undo is not None else NullUndo()
        self._update_lights = update_lights
        self.node_label = QtWidgets.QLabel()
        self.missing_label = QtWidgets.QLabel()
        self.unused_label = QtWidgets.QLabel()
        for label in (self.missing_label, self.unused_label):
            label.setWordWrap(True)
        self.update_button = QtWidgets.QPushButton("Update lights...")
        self.update_button.setEnabled(update_lights is not None)
        self.save_button = QtWidgets.QPushButton("Save preset...")
        self.load_button = QtWidgets.QPushButton("Load preset...")

        preset_layout = QtWidgets.QHBoxLayout()
        preset_layout.addWidget(self.save_button)
        preset_layout.addWidget(self.load_button)
        layout = QtWidgets.QFormLayout(self)
        layout.addRow("Lights in node", self.node_label)
        layout.addRow("Not on input", self.missing_label)
        layout.addRow("Unused on input", self.unused_label)
        layout.addRow(self.update_button)
        layout.addRow(preset_layout)

        self.update_button.clicked.connect(self._update_clicked)
        self.save_button.clicked.connect(self._save_clicked)
        self.load_button.clicked.connect(self._load_clicked)
        self.refresh()

    def refresh(self) -> bool:
        """Refresh the light counts.

        Returns:
            True after the panel is refreshed.
        """
        layers = get_layers(self.node)
        available = color_layers(self.node.input(0))
        missing = [layer for layer in layers if layer not in available]
        unused = [
            layer
            for layer in available
            if layer not in layers and LIGHT_PATTERN.fullmatch(layer)
        ]
        self.node_label.setText(str(len(layers)))
        self.missing_label.setText(", ".join(missing) or "none")
        self.unused_label.setText(", ".join(unused) or "none")
        return True

    def _update_clicked(self) -> bool:
        """Start changing the node's lights.

        Returns:
            True when the update was started.
        """
        return self._update_lights is not None and self._update_lights(self.node)

    def _save_clicked(self) -> bool:
        """Choose a file and save the node's grades to it.

        Returns:
            True when a preset is saved.
        """
        path, _ = QtWidgets.QFileDialog.getSaveFileName(
            self, "Save nmix preset", "nmix_preset.json", PRESET_FILTER
        )
        if not path:
            return False
        try:
            return save_preset(node=self.node, path=Path(path))
        except OSError as error:
            QtWidgets.QMessageBox.warning(self, "Save nmix preset", str(error))
            return False

    def _load_clicked(self) -> bool:
        """Choose a preset and apply it in one undo step.

        Returns:
            True when a preset is loaded.
        """
        path, _ = QtWidgets.QFileDialog.getOpenFileName(
            self, "Load nmix preset", "", PRESET_FILTER
        )
        if not path:
            return False
        self._undo.begin("Load nmix preset")
        try:
            skipped = load_preset(node=self.node, path=Path(path))
        except (OSError, ValueError) as error:
            QtWidgets.QMessageBox.warning(self, "Load nmix preset", str(error))
            return False
        finally:
            self._undo.end()
        if skipped:
            QtWidgets.QMessageBox.information(
                self,
                "Load nmix preset",
                f"Lights in the preset but not on this node: {', '.join(skipped)}",
            )
        return True
