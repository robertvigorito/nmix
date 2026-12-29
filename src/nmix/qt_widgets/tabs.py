"""Main widget of the nmix node: the light table and its filter.

The table knob stores the path of ``LightMixTabWidget``, so moving or renaming it
breaks saved scripts.
"""

from typing import Any

from Qt import QtCore, QtWidgets

import nuke as _nuke
from nmix.qt_widgets.table import LightMixTableWidget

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

    def __init__(self, parent: Any = None) -> None:
        """Create the controls for the node whose knob is being drawn.

        Args:
            parent: Optional Qt parent.
        """
        super().__init__(parent)
        self.table = LightMixTableWidget(node=_nuke.thisNode(), parent=self)
        self.addTab(self.table, "Lights")
        self.filter_edit = QtWidgets.QLineEdit(self)
        self.filter_edit.setPlaceholderText("Filter lights")
        self.filter_edit.setClearButtonEnabled(True)
        self.filter_edit.setStyleSheet(FILTER_STYLE)
        self.filter_edit.textChanged.connect(self.table.set_filter)
        self.setCornerWidget(self.filter_edit, QtCore.Qt.TopRightCorner)
        # Without the frame around the page there is no empty box below the table
        self.setDocumentMode(True)
        self.setSizePolicy(QtWidgets.QSizePolicy.Expanding, QtWidgets.QSizePolicy.Fixed)
        self.table.height_changed.connect(self._fit_height)
        self._fit_height()

    def sizeHint(self) -> Any:  # noqa: N802
        """Report the fitted height, so Nuke does not reserve empty space below.

        Returns:
            The preferred size.
        """
        return QtCore.QSize(super().sizeHint().width(), self.maximumHeight())

    def _fit_height(self) -> bool:
        """Make the panel exactly as tall as the table.

        Returns:
            True after the height is set.
        """
        bar_height = max(
            self.tabBar().sizeHint().height(), self.filter_edit.sizeHint().height()
        )
        self.setFixedHeight(bar_height + self.table.maximumHeight())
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
