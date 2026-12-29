"""Dialog for choosing which light layers an nmix node uses."""

from collections.abc import Sequence
from typing import Any

from Qt import QtCore, QtWidgets

DEFAULT_TITLE = "Select light AOVs"


class LayerPickerDialog(QtWidgets.QDialog):
    """Checkable, filterable list of layers."""

    def __init__(
        self,
        layers: Sequence[str],
        checked: Sequence[str],
        missing: Sequence[str] = (),
        title: str = DEFAULT_TITLE,
        parent: Any = None,
    ) -> None:
        """Create the dialog.

        Args:
            layers: Layers to list, in display order.
            checked: Layers ticked at the start.
            missing: Layers to mark as absent from the input.
            title: Window title.
            parent: Optional Qt parent.
        """
        super().__init__(parent)
        self.setWindowTitle(title)
        self.filter_edit = QtWidgets.QLineEdit()
        self.filter_edit.setPlaceholderText("Filter layers")
        self.filter_edit.setClearButtonEnabled(True)
        self.list_widget = QtWidgets.QListWidget()
        for layer in layers:
            text = f"{layer} (not on input)" if layer in missing else layer
            item = QtWidgets.QListWidgetItem(text, self.list_widget)
            item.setData(QtCore.Qt.UserRole, layer)
            item.setFlags(item.flags() | QtCore.Qt.ItemIsUserCheckable)
            item.setCheckState(
                QtCore.Qt.Checked if layer in checked else QtCore.Qt.Unchecked
            )
        self.buttons = QtWidgets.QDialogButtonBox(
            QtWidgets.QDialogButtonBox.Ok | QtWidgets.QDialogButtonBox.Cancel
        )

        layout = QtWidgets.QVBoxLayout(self)
        layout.addWidget(self.filter_edit)
        layout.addWidget(self.list_widget)
        layout.addWidget(self.buttons)

        self.filter_edit.textChanged.connect(self._apply_filter)
        self.list_widget.itemChanged.connect(self._update_ok_button)
        self.buttons.accepted.connect(self.accept)
        self.buttons.rejected.connect(self.reject)
        self._update_ok_button()

    def selected_layers(self) -> list[str]:
        """Return the ticked layers, including any hidden by the filter.

        Returns:
            Layer names in display order.
        """
        items = [self.list_widget.item(i) for i in range(self.list_widget.count())]
        return [
            item.data(QtCore.Qt.UserRole)
            for item in items
            if item.checkState() == QtCore.Qt.Checked
        ]

    def _apply_filter(self, text: str) -> bool:
        """Show only layers whose name contains the filter text.

        Args:
            text: Case-insensitive substring; empty text shows every layer.

        Returns:
            True after the list is filtered.
        """
        needle = text.strip().lower()
        for index in range(self.list_widget.count()):
            item = self.list_widget.item(index)
            item.setHidden(needle not in item.data(QtCore.Qt.UserRole).lower())
        return True

    def _update_ok_button(self, _item: Any = None) -> bool:
        """Allow confirming only while at least one layer is ticked.

        Args:
            _item: Changed item supplied by Qt, unused.

        Returns:
            True when confirming is allowed.
        """
        enabled = bool(self.selected_layers())
        self.buttons.button(QtWidgets.QDialogButtonBox.Ok).setEnabled(enabled)
        return enabled


def pick_layers(
    layers: Sequence[str],
    checked: Sequence[str],
    missing: Sequence[str] = (),
    title: str = DEFAULT_TITLE,
) -> list[str] | None:
    """Ask the artist to choose layers.

    Args:
        layers: Layers to list, in display order.
        checked: Layers ticked at the start.
        missing: Layers to mark as absent from the input.
        title: Window title.

    Returns:
        The chosen layers, or None when the dialog is cancelled.
    """
    dialog = LayerPickerDialog(
        layers=layers,
        checked=checked,
        missing=missing,
        title=title,
        parent=QtWidgets.QApplication.activeWindow(),
    )
    # PySide2 only has exec_
    exec_dialog = getattr(dialog, "exec", None) or dialog.exec_
    return dialog.selected_layers() if exec_dialog() else None
