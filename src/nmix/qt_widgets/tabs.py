"""Main widget of the nmix node: the light table and its filter."""

from typing import Any

from Qt import QtCore, QtWidgets

from nmix.qt_widgets.table import JumpIn, LightMixTableWidget
from nmix.qt_widgets.undo import UndoScope

FILTER_STYLE = """
QLineEdit {
    border: 1px solid rgba(128, 128, 128, 110);
    border-radius: 4px;
    padding: 2px 6px;
}
QLineEdit:hover {
    border-color: rgba(242, 178, 51, 150);
}
QLineEdit:focus {
    border-color: #F2B233;
    background: rgba(242, 178, 51, 30);
}
"""


class LightMixTabWidget(QtWidgets.QTabWidget):
    """Tab widget holding the light table, with a filter beside the tab."""

    def __init__(
        self,
        node: Any,
        undo: UndoScope | None = None,
        jump_in: JumpIn | None = None,
        parent: Any = None,
    ) -> None:
        """Create the nmix controls for a node.

        Args:
            node: Node whose knobs are controlled.
            undo: Undo scope passed to the table; a no-op scope when omitted.
            jump_in: Optional ``(node, nodes) -> bool`` callable for table
                "Jump in" actions.
            parent: Optional Qt parent.

        Returns:
            None after initialization.
        """
        super().__init__(parent)
        self.node = node
        self.table = LightMixTableWidget(
            node=node, undo=undo, jump_in=jump_in, parent=self
        )
        self.addTab(self.table, "Lights")
        self.filter_edit = QtWidgets.QLineEdit(self)
        self.filter_edit.setPlaceholderText("Filter lights")
        self.filter_edit.setClearButtonEnabled(True)
        self.filter_edit.setStyleSheet(FILTER_STYLE)
        self.filter_edit.textChanged.connect(self.table.set_filter)
        self.setCornerWidget(self.filter_edit, QtCore.Qt.TopRightCorner)
        # Without the frame around the page there is no empty box below the table
        self.setDocumentMode(True)
        self.table.height_changed.connect(self._fit_height)
        self._fit_height()

    def _fit_height(self) -> bool:
        """Make the panel exactly as tall as the table.

        Returns:
            True after the height is set.
        """
        bar_height = max(
            self.tabBar().sizeHint().height(), self.filter_edit.sizeHint().height()
        )
        self.setFixedHeight(bar_height + self.table.maximumHeight() + 4)
        return True

    def refresh(self) -> bool:
        """Refresh the table and reapply the filter.

        Returns:
            True after the table is refreshed.
        """
        self.table.refresh()
        self.table.set_filter(self.filter_edit.text())
        return True

    def makeUI(self) -> Any:
        """Return this widget for Nuke's custom-knob API.

        Returns:
            This Qt widget.
        """
        return self

    def updateValue(self) -> bool:
        """Refresh values after the owning node is updated.

        Returns:
            True after the widget is refreshed.
        """
        return self.refresh()
