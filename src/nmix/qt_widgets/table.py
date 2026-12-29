"""Table view for visibility, solo, mute, and grade controls."""

from typing import Any, Final

from Qt import QtCore, QtWidgets

from nmix.constants import GRADE_KNOBS
from nmix.context import frame_nodes, undo_group
from nmix.grades import is_edited, reset_layer
from nmix.layers import get_layers
from nmix.qt_widgets.table_button import LightMixTablePushButton

# Row name: end of the name of the knob it controls
ROW_SUFFIXES: Final[dict[str, str]] = {
    "edit": "group_visible",
    "solo": "solo",
    "mute": "mute",
    "graded": "cc_disable",
}
ROWS: Final[tuple[str, ...]] = tuple(ROW_SUFFIXES)
ROW_TOOLTIPS: Final[dict[str, str]] = {
    "edit": "show or hide the grading knobs (Alt-click to expand or collapse)",
    "solo": "show only this layer",
    "mute": "remove this layer from the result",
    "graded": "enable or disable grading",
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


class LightMixTableWidget(QtWidgets.QTableWidget):
    """Table with one column of controls per light on an nmix node."""

    height_changed = QtCore.Signal()

    def __init__(self, node: Any, parent: Any = None) -> None:
        """Create the light table.

        Args:
            node: Node whose knobs are controlled.
            parent: Optional Qt parent.
        """
        super().__init__(parent)
        self.node = node
        self._columns: list[str] = []
        # Table cells, as (row, column), where the current drag began and is now
        self._drag_start: tuple[int, int] | None = None
        self._drag_end: tuple[int, int] | None = None
        # Whether the drag began with Alt on an edit button
        self._drag_expands = False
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
        self.setHorizontalHeaderLabels(self._columns)
        self.setVerticalHeaderLabels(list(ROWS))
        for column, layer in enumerate(self._columns):
            for row, row_name in enumerate(ROWS):
                button = LightMixTablePushButton(row=row_name, parent=self)
                button.setToolTip(f"{layer}: {ROW_TOOLTIPS[row_name]}")
                button.clicked_value.connect(
                    lambda value, name=layer, operation=row_name: self._set_operation(
                        name, operation, value
                    )
                )
                button.customContextMenuRequested.connect(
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
        content_width = row_header_width + self.horizontalHeader().length()
        # The width means nothing until the panel is shown
        if self.isVisible() and content_width > self.width():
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

    def showEvent(self, event: Any) -> None:  # noqa: N802
        """Refit the height once the real width is known.

        Args:
            event: Qt show event.
        """
        super().showEvent(event)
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
                value = bool(self.node[f"{layer}_{ROW_SUFFIXES[operation]}"].value())
                if operation == "graded":
                    value = not value
                    button.set_edited(is_edited(self.node, layer))
                button.set_value(value)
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

    def _set_operation(self, layer: str, operation: str, value: bool) -> bool:
        """Write one table operation to the node.

        Args:
            layer: Light layer name.
            operation: Table row operation.
            value: Logical operation state.

        Returns:
            True after the knob is updated.
        """
        knob = self.node[f"{layer}_{ROW_SUFFIXES[operation]}"]
        knob.setValue(not value if operation == "graded" else value)
        self.refresh()
        return True

    def eventFilter(self, watched: Any, event: Any) -> bool:  # noqa: N802
        """Follow drags that start on a button, which receives all their events.

        Args:
            watched: Object the event is for.
            event: Qt event.

        Returns:
            True to stop an Alt press on edit from also clicking the button.
        """
        if not isinstance(watched, LightMixTablePushButton):
            return super().eventFilter(watched, event)
        # The second of two quick clicks arrives as a double click, not a press
        if event.type() in (
            QtCore.QEvent.MouseButtonPress,
            QtCore.QEvent.MouseButtonDblClick,
        ):
            if event.button() == QtCore.Qt.LeftButton:
                index = self.indexAt(watched.pos())
                self._drag_start = self._drag_end = (index.row(), index.column())
                alt_held = bool(event.modifiers() & QtCore.Qt.AltModifier)
                self._drag_expands = alt_held and watched.row == "edit"
                return self._drag_expands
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
                if self._drag_expands:
                    self._finish_expand()
                else:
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
        with undo_group("set selected light controls"):
            for row, column in cells:
                if ROWS[row] == "solo" and targets[row] and column != start_column:
                    continue
                self._set_operation(self._columns[column], ROWS[row], targets[row])
        return True

    def _finish_expand(self) -> bool:
        """Expand or collapse the sections of the lights covered by an Alt drag.

        The light where the drag began is toggled and the others are set to match.
        Whether edit shows or hides the lights is not changed.

        Returns:
            True after the sections are changed.
        """
        cells = self._selected_cells() or [self._drag_start]
        start_layer = self._columns[self._drag_start[1]]
        layers = [self._columns[column] for column in sorted({c for _, c in cells})]
        self._drag_start = self._drag_end = None
        self._highlight_selection()

        expanded = not self.node[f"{start_layer}_group"].value()
        with undo_group("expand or collapse lights"):
            self._set_expanded(layers, expanded)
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
            self.node[f"{layer}_group"].setValue(expanded)
        return True

    def _reset(self, layer: str) -> bool:
        """Restore a light's grades to default in one undo step.

        Args:
            layer: Light layer name.

        Returns:
            True after the grades are reset.
        """
        with undo_group(f"Reset {layer} grades"):
            reset_layer(self.node, layer)
        self.refresh()
        return True

    def _jump_in(self, layer: str) -> bool:
        """Show and frame a light's grade nodes.

        Args:
            layer: Light layer name.

        Returns:
            True when nodes were framed, otherwise False.
        """
        prefixes = {prefix for prefix, _, _ in GRADE_KNOBS.values()}
        nodes = [self.node.node(f"{prefix}_{layer}") for prefix in prefixes]
        nodes = [node for node in nodes if node is not None]
        return bool(nodes) and frame_nodes(group=self.node, nodes=nodes)

    def _header_clicked(self, row: int) -> bool:
        """Toggle every operation in a clicked row.

        Args:
            row: Row index clicked by the user.

        Returns:
            True after the row is updated.
        """
        operation = ROWS[row]
        # Buttons hold the logical state, where "graded" is the inverse of its knob
        states = [
            self.cellWidget(row, column).value for column in range(self.columnCount())
        ]
        target = operation != "solo" and not all(states)
        with undo_group(f"set all {operation} controls"):
            for layer in self._columns:
                self._set_operation(layer, operation, target)
        return True
