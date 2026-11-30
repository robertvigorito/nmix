"""Main tab widget composing the nmix control views."""

from typing import Any

from Qt import QtCore, QtWidgets

from nmix.qt_widgets.advanced import LightMixAdvancedWidget
from nmix.qt_widgets.table import JumpIn, LightMixTableWidget
from nmix.qt_widgets.undo import UndoScope


class LightMixTabWidget(QtWidgets.QTabWidget):
    """Tab widget for light, component, shading, and advanced controls."""

    def __init__(
        self,
        node: Any,
        undo: UndoScope | None = None,
        jump_in: JumpIn | None = None,
        parent: Any = None,
    ) -> None:
        """Create all nmix control tabs for a node.

        Args:
            node: Node whose knobs are controlled.
            undo: Undo scope passed to each table; a no-op scope when omitted.
            jump_in: Optional ``(node, nodes) -> bool`` callable for table
                "Jump in" actions.
            parent: Optional Qt parent.

        Returns:
            None after initialization.
        """
        super().__init__(parent)
        self.node = node
        self._undo = undo
        self._jump_in = jump_in
        self._tables: list[LightMixTableWidget] = []
        self._build_tabs()
        self.filter_edit = QtWidgets.QLineEdit(self)
        self.filter_edit.setPlaceholderText("Filter lights")
        self.filter_edit.setClearButtonEnabled(True)
        self.filter_edit.textChanged.connect(self._apply_filter)
        self.setCornerWidget(self.filter_edit, QtCore.Qt.TopRightCorner)
        self.currentChanged.connect(self._tab_changed)
        self.setCurrentIndex(0)
        return None

    def _build_tabs(self) -> bool:
        """Build category and advanced tabs.

        Returns:
            True after all tabs are created.
        """
        for title, category in (
            ("Lights", "multi"),
            ("Diffuse", "diffuse"),
            ("Specular", "specular"),
            ("Shading", "shading"),
        ):
            table = LightMixTableWidget(
                category,
                node=self.node,
                undo=self._undo,
                jump_in=self._jump_in,
                parent=self,
            )
            self._tables.append(table)
            self.addTab(table, title)
        self.advanced = LightMixAdvancedWidget(node=self.node, parent=self)
        self.advanced.refresh_requested.connect(self.refresh)
        self.addTab(self.advanced, "Advanced")
        return True

    def refresh(self) -> bool:
        """Refresh every table and the advanced panel.

        Returns:
            True after all child views are refreshed.
        """
        for table in self._tables:
            table.refresh()
        self.advanced.refresh()
        return True

    def _apply_filter(self, text: str) -> bool:
        """Apply the light-name filter to every category table.

        Args:
            text: Filter text typed by the user.

        Returns:
            True after all tables are filtered.
        """
        for table in self._tables:
            table.set_filter(text)
        return True

    def _tab_changed(self, index: int) -> bool:
        """Refresh the selected tab after navigation.

        Args:
            index: Newly selected tab index.

        Returns:
            True after the selected view is refreshed.
        """
        widget = self.widget(index)
        if hasattr(widget, "refresh"):
            widget.refresh()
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
