"""Local preset load/save controls replacing the legacy publishing widget."""

import json
from pathlib import Path
from typing import Any

from Qt import QtWidgets

from nmix.qt_widgets.knobs import knob_names


class LightMixLoadPublishWidget(QtWidgets.QWidget):
    """Save and load nmix knob presets as local JSON files."""

    def __init__(self, node: Any, parent: Any = None) -> None:
        """Create the local preset controls.

        Args:
            node: Node whose knobs are saved or loaded.
            parent: Optional Qt parent.

        Returns:
            None after initialization.
        """
        super().__init__(parent)
        self.node = node
        self.save_button = QtWidgets.QPushButton("Save preset")
        self.load_button = QtWidgets.QPushButton("Load preset")
        layout = QtWidgets.QHBoxLayout(self)
        layout.addWidget(self.save_button)
        layout.addWidget(self.load_button)
        self.save_button.clicked.connect(self.publishNode)
        self.load_button.clicked.connect(self.loadLightMixVersion)

    def publishNode(self) -> bool:
        """Save the current nmix controls to a JSON preset.

        Returns:
            True when a preset is saved, otherwise False.
        """
        path, _ = QtWidgets.QFileDialog.getSaveFileName(
            self,
            "Save nmix preset",
            "nmix_preset.json",
            "JSON files (*.json)",
        )
        if not path:
            return False
        values = {name: self.node.knob(name).value() for name in knob_names(self.node)}
        Path(path).write_text(json.dumps(values, indent=2), encoding="utf-8")
        return True

    def loadLightMixVersion(self) -> bool:
        """Load a JSON preset into the node.

        Returns:
            True when a preset is loaded, otherwise False.
        """
        path, _ = QtWidgets.QFileDialog.getOpenFileName(
            self,
            "Load nmix preset",
            "",
            "JSON files (*.json)",
        )
        if not path:
            return False
        values = json.loads(Path(path).read_text(encoding="utf-8"))
        for name, value in values.items():
            knob = self.node.knob(name)
            if knob is not None:
                knob.setValue(value)
        return True

    def refresh(self) -> bool:
        """Refresh the local preset controls.

        Returns:
            True because preset buttons require no additional state.
        """
        return True
