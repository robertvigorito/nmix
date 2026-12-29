"""Table view for visibility, solo, mute, and grade controls."""

from collections.abc import Callable
from typing import Any

from Qt import QtCore, QtWidgets

from nmix.grades import GRADE_KNOBS, is_edited, reset_layer
from nmix.layers import get_layers
from nmix.qt_widgets.knobs import knob_value, set_knob_value
from nmix.qt_widgets.table_button import LightMixTablePushButton
from nmix.qt_widgets.undo import NullUndo, UndoScope

ROWS = ("edit", "solo", "mute", "graded")
ROW_SUFFIXES = {
    "edit": "group_visible",
    "solo": "solo",
    "mute": "mute",
    "graded": "cc_disable",
}

ROW_HEIGHT = 26
MIN_COLUMN_WIDTH = 64
# Translucent greys sit on whatever background Nuke's preferences use
TABLE_STYLE = """
QTableWidget, QHeaderView, QTableCornerButton::section {
    background: transparent;
    border: none;
}
QHeaderView::section {
    background: transparent;
    border: none;
    padding: 2px 8px;
}
QHeaderView::section:horizontal {
    border-bottom: 1px solid rgba(128, 128, 128, 90);
}
QHeaderView::section, QTableWidget::item {
    border-right: 1px solid rgba(128, 128, 128, 90);
}
QHeaderView::section:vertical:hover {
    background: rgba(128, 128, 128, 60);
}
"""

JumpIn = Callable[[Any, list[Any]], bool]


class LightMixTableWidget(QtWidgets.QTableWidget):
    """Table with one column of controls per light on an nmix node."""

    height_changed = QtCore.Signal()

    def __init__(
        self,
        node: Any,
        undo: UndoScope | None = None,
        jump_in: JumpIn | None = None,
        parent: Any = None,
    ) -> None:
        """Create the light table.

        Args:
            node: Node whose knobs are controlled.
            undo: Undo scope for header toggles; a no-op scope when omitted.
            jump_in: Callable ``(node, nodes) -> bool`` that frames internal
                nodes. The "Jump in" menu action is only shown when provided.
            parent: Optional Qt parent.

        Returns:
            None after initialization.
        """
        super().__init__(parent)
        self.node = node
        self._undo: UndoScope = undo if undo is not None else NullUndo()
        self._frame_nodes = jump_in
        self._columns: list[str] = []
        # Table cells, as (row, column), where the current drag began and is now
        self._drag_start: tuple[int, int] | None = None
        self._drag_end: tuple[int, int] | None = None
        self.setSelectionMode(QtWidgets.QAbstractItemView.NoSelection)
        self.setShowGrid(False)
        self.setFrameShape(QtWidgets.QFrame.NoFrame)
        self.setStyleSheet(TABLE_STYLE)
        self.setVerticalScrollBarPolicy(QtCore.Qt.ScrollBarAlwaysOff)
        self.setHorizontalScrollMode(QtWidgets.QAbstractItemView.ScrollPerPixel)
        self.horizontalHeader().setMinimumSectionSize(MIN_COLUMN_WIDTH)
        self.horizontalHeader().setSectionsClickable(False)
        self.verticalHeader().setDefaultSectionSize(ROW_HEIGHT)
        self.verticalHeader().setSectionResizeMode(QtWidgets.QHeaderView.Fixed)
        self.verticalHeader().setDefaultAlignment(
            QtCore.Qt.AlignRight | QtCore.Qt.AlignVCenter
        )
        self.verticalHeader().sectionClicked.connect(self._header_clicked)
        self.refresh()

    def _build_table(self) -> bool:
        """Build table rows and stateful control buttons.

        Returns:
            True after the table is populated.
        """
        self.setRowCount(len(ROWS))
        self.setColumnCount(len(self._columns))
        self.setHorizontalHeaderLabels(list(self._columns))
        self.setVerticalHeaderLabels(list(ROWS))
        for column, layer in enumerate(self._columns):
            for row, row_name in enumerate(ROWS):
                button = LightMixTablePushButton(
                    text=row_name[:1].upper(),
                    row=row_name,
                    column=layer,
                    parent=self,
                )
                button.setToolTip(self._tooltip(row_name, layer))
                button.clicked_value.connect(
                    lambda value, name=layer, operation=row_name: self._set_operation(
                        name, operation, value
                    )
                )
                button.context_requested.connect(
                    lambda point, name=layer, widget=button: self._show_context_menu(
                        name, widget, point
                    )
                )
                button.installEventFilter(self)
                self.setCellWidget(row, column, button)
        self.resizeColumnsToContents()
        self._fit_height()
        return True

    def _fit_height(self) -> bool:
        """Make the table exactly as tall as its rows.

        Space for the horizontal scroll bar is added only while it is needed.

        Returns:
            True when the height changed.
        """
        height = (
            self.horizontalHeader().sizeHint().height() + self.verticalHeader().length()
        )
        row_header_width = self.verticalHeader().sizeHint().width()
        if row_header_width + self.horizontalHeader().length() > self.width():
            height += self.horizontalScrollBar().sizeHint().height()
        if self.minimumHeight() == self.maximumHeight() == height:
            return False
        self.setFixedHeight(height)
        self.height_changed.emit()
        return True

    def resizeEvent(self, event: Any) -> None:  # noqa: N802
        """Refit the height, because the width decides if a scroll bar is needed.

        Args:
            event: Qt resize event.
        """
        super().resizeEvent(event)
        self._fit_height()

    def refresh(self) -> bool:
        """Refresh button states from the node.

        Returns:
            True after all cells reflect node values.
        """
        layers = get_layers(self.node)
        if layers != self._columns:
            self._columns = layers
            self._build_table()
        for column, layer in enumerate(self._columns):
            for row, operation in enumerate(ROWS):
                button = self.cellWidget(row, column)
                if button is None:
                    continue
                value = knob_value(self.node, self._knob_name(layer, operation))
                if operation == "graded":
                    value = not bool(value)
                    button.set_edited(is_edited(self.node, layer))
                button.set_value(bool(value))
        return True

    def set_filter(self, text: str) -> bool:
        """Show only layer columns whose name contains the filter text.

        Args:
            text: Case-insensitive substring; empty text shows every column.

        Returns:
            True after column visibility is updated.
        """
        needle = text.strip().lower()
        for column, layer in enumerate(self._columns):
            self.setColumnHidden(column, bool(needle) and needle not in layer.lower())
        self._fit_height()
        return True

    def _knob_name(self, layer: str, operation: str) -> str:
        """Build the knob name for a table operation.

        Args:
            layer: Light layer name.
            operation: Table row operation.

        Returns:
            Knob name.
        """
        return f"{layer}_{ROW_SUFFIXES[operation]}"

    def _set_operation(self, layer: str, operation: str, value: bool) -> bool:
        """Write one table operation to the node.

        Args:
            layer: Light layer name.
            operation: Table row operation.
            value: Logical operation state.

        Returns:
            True when the target knob exists and is updated.
        """
        actual_value = not value if operation == "graded" else value
        result = set_knob_value(
            self.node, self._knob_name(layer, operation), actual_value
        )
        self.refresh()
        return result

    def eventFilter(self, watched: Any, event: Any) -> bool:  # noqa: N802
        """Follow drags that start on a button, which receives all their events.

        Args:
            watched: Object the event is for.
            event: Qt event.

        Returns:
            False for buttons, so that a plain click still works.
        """
        if not isinstance(watched, LightMixTablePushButton):
            return super().eventFilter(watched, event)
        if event.type() == QtCore.QEvent.MouseButtonPress:
            if event.button() == QtCore.Qt.LeftButton:
                index = self.indexAt(watched.pos())
                self._drag_start = self._drag_end = (index.row(), index.column())
        elif self._drag_start is None:
            return False
        elif event.type() == QtCore.QEvent.MouseMove:
            # PySide2 has no position(), and PySide6 deprecates pos()
            has_position = hasattr(event, "position")
            point = event.position().toPoint() if has_position else event.pos()
            index = self.indexAt(watched.mapTo(self.viewport(), point))
            if index.isValid():
                self._drag_end = (index.row(), index.column())
                self._highlight_selection()
        elif event.type() == QtCore.QEvent.MouseButtonRelease:
            if event.button() == QtCore.Qt.LeftButton:
                self._finish_drag()
        return False

    def _selected_cells(self) -> list[tuple[int, int]]:
        """List the visible cells in the rectangle covered by the drag.

        Returns:
            Cells as (row, column), empty unless the drag covers several.
        """
        if self._drag_start is None or self._drag_start == self._drag_end:
            return []
        rows, columns = (
            range(min(pair), max(pair) + 1)
            for pair in zip(self._drag_start, self._drag_end, strict=True)
        )
        return [
            (row, column)
            for row in rows
            for column in columns
            if not self.isColumnHidden(column)
        ]

    def _highlight_selection(self) -> bool:
        """Outline the buttons covered by the drag.

        Returns:
            True after every button is updated.
        """
        selected = self._selected_cells()
        for row in range(self.rowCount()):
            for column in range(self.columnCount()):
                self.cellWidget(row, column).set_selected((row, column) in selected)
        return True

    def _finish_drag(self) -> bool:
        """Switch every selected button in one undo step.

        In each row, the light where the drag began is toggled and the other
        lights are set to match it. Only that light is soloed, because a node has
        one solo at a time.

        Returns:
            True when several buttons were switched.
        """
        cells = self._selected_cells()
        start_column = self._drag_start[1]
        self._drag_start = self._drag_end = None
        self._highlight_selection()
        if not cells:
            return False
        targets = {
            row: not self.cellWidget(row, start_column).value for row, _ in cells
        }
        self._undo.begin("set selected light controls")
        try:
            for row, column in cells:
                if ROWS[row] == "solo" and targets[row] and column != start_column:
                    continue
                self._set_operation(self._columns[column], ROWS[row], targets[row])
        finally:
            self._undo.end()
        return True

    def _show_context_menu(self, layer: str, widget: Any, point: Any) -> bool:
        """Show the right-click menu for a table control.

        Args:
            layer: Light layer name under the clicked control.
            widget: Button that was right-clicked.
            point: Click position relative to the button.

        Returns:
            True after the menu closes.
        """
        menu = self._build_context_menu(layer, widget)
        exec_menu = getattr(menu, "exec", None) or menu.exec_
        exec_menu(widget.mapToGlobal(point))
        return True

    def _build_context_menu(self, layer: str, widget: Any) -> Any:
        """Build the right-click menu for a light.

        Args:
            layer: Light layer name.
            widget: Parent of the menu.

        Returns:
            The menu, ready to be shown.
        """
        menu = QtWidgets.QMenu(widget)
        if self._frame_nodes is not None:
            jump_action = menu.addAction("Jump in")
            jump_action.triggered.connect(lambda: self._jump_in(layer))
        reset_action = menu.addAction("Reset to default")
        reset_action.triggered.connect(lambda: self._reset(layer))
        for suffix, layers in (("", [layer]), (" all", self._columns)):
            menu.addSeparator()
            for text, expanded in (("Expand", True), ("Collapse", False)):
                action = menu.addAction(f"{text}{suffix}")
                action.triggered.connect(
                    lambda *_, names=layers, state=expanded: self._set_expanded(
                        names, state
                    )
                )
        return menu

    def _set_expanded(self, layers: list[str], expanded: bool) -> bool:
        """Open or close the grading sections of some lights.

        Args:
            layers: Light layer names.
            expanded: Whether the sections should be open.

        Returns:
            True after the sections are changed.
        """
        for layer in layers:
            set_knob_value(self.node, f"{layer}_group", expanded)
        return True

    def _reset(self, layer: str) -> bool:
        """Restore a light's grades to default in one undo step.

        Args:
            layer: Light layer name.

        Returns:
            True after the grades are reset.
        """
        self._undo.begin(f"Reset {layer} grades")
        try:
            reset_layer(self.node, layer)
        finally:
            self._undo.end()
        self.refresh()
        return True

    def _jump_in(self, layer: str) -> bool:
        """Show and frame a light's grade nodes through the injected callable.

        Args:
            layer: Light layer name.

        Returns:
            True when nodes were framed, otherwise False.
        """
        prefixes = dict.fromkeys(prefix for prefix, _, _ in GRADE_KNOBS.values())
        nodes = [self.node.node(f"{prefix}_{layer}") for prefix in prefixes]
        nodes = [node for node in nodes if node is not None]
        if not nodes or self._frame_nodes is None:
            return False
        return self._frame_nodes(self.node, nodes)

    def _header_clicked(self, row: int) -> bool:
        """Toggle every operation in a clicked row.

        Args:
            row: Row index clicked by the user.

        Returns:
            True after the row is updated.
        """
        if row < 0 or row >= len(ROWS):
            return False
        operation = ROWS[row]
        # Buttons hold the logical state, where "graded" is the inverse of its knob
        states = [
            self.cellWidget(row, column).value for column in range(self.columnCount())
        ]
        target = operation != "solo" and not all(states)
        self._undo.begin(f"set all {operation} controls")
        try:
            for layer in list(self._columns):
                self._set_operation(layer, operation, target)
        finally:
            self._undo.end()
        return True

    def _tooltip(self, operation: str, layer: str) -> str:
        """Build a concise tooltip for one table cell.

        Args:
            operation: Table row operation.
            layer: Light layer name.

        Returns:
            Tooltip text.
        """
        descriptions = {
            "edit": "show or hide the grading knobs",
            "solo": "show only this layer",
            "mute": "remove this layer from the result",
            "graded": "enable or disable grading",
        }
        return f"{layer}: {descriptions[operation]}"
