"""Table view for visibility, solo, mute, and grade controls."""

from collections.abc import Callable
from typing import Any

from Qt import QtWidgets

from nmix.qt_widgets.knobs import knob_value, set_knob_value
from nmix.qt_widgets.table_button import LightMixTablePushButton
from nmix.qt_widgets.undo import NullUndo, UndoScope

SHADING_LAYERS = (
    "diffCol",
    "diffDir",
    "diffInd",
    "emission",
    "subsurface",
    "specDir",
    "specInd",
    "leftovers",
)
ROWS = ("edit", "solo", "mute", "graded")
ROW_SUFFIXES = {
    "edit": "group_visible",
    "solo": "solo",
    "mute": "mute",
    "graded": "cc_disable",
}
GRADE_SUFFIXES = ("gain", "multiply", "offset", "gamma", "saturation")

JumpIn = Callable[[Any, list[Any]], bool]


class LightMixTableWidget(QtWidgets.QTableWidget):
    """Table that controls one category of nmix layers."""

    def __init__(
        self,
        category: str,
        node: Any,
        undo: UndoScope | None = None,
        jump_in: JumpIn | None = None,
        parent: Any = None,
    ) -> None:
        """Create a category table.

        Args:
            category: ``multi``, ``diffuse``, ``specular``, or ``shading``.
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
        self.category = category
        self._undo: UndoScope = undo if undo is not None else NullUndo()
        self._frame_nodes = jump_in
        self._columns = self._column_names()
        self.setSelectionMode(QtWidgets.QAbstractItemView.NoSelection)
        self.setShowGrid(True)
        self.horizontalHeader().setVisible(True)
        self.verticalHeader().setDefaultSectionSize(24)
        self.verticalHeader().sectionClicked.connect(self._header_clicked)
        self._build_table()
        self.refresh()

    def _column_names(self) -> tuple[str, ...]:
        """Return the layer columns represented by this table.

        Returns:
            Immutable layer-name collection.
        """
        if self.category == "shading":
            return SHADING_LAYERS
        prefix = {"multi": "multi", "diffuse": "diffMulti", "specular": "specMulti"}[self.category]
        return tuple(f"{prefix}{index}" for index in range(20))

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
                    lambda value, name=layer, operation=row_name: self._set_operation(name, operation, value)
                )
                button.context_requested.connect(
                    lambda point, name=layer, widget=button: self._show_context_menu(name, widget, point)
                )
                self.setCellWidget(row, column, button)
        self.resizeColumnsToContents()
        self.setFixedHeight(self.horizontalHeader().sizeHint().height() + self.verticalHeader().length() + 8)
        return True

    def refresh(self) -> bool:
        """Refresh button states from the node.

        Returns:
            True after all cells reflect node values.
        """
        for column, layer in enumerate(self._columns):
            for row, operation in enumerate(ROWS):
                button = self.cellWidget(row, column)
                if button is None:
                    continue
                value = knob_value(self.node, self._knob_name(layer, operation))
                if operation == "graded":
                    value = not bool(value)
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
        return True

    def _knob_name(self, layer: str, operation: str) -> str:
        """Build the knob name for a table operation.

        Args:
            layer: Layer or light name.
            operation: Table row operation.

        Returns:
            Knob name.
        """
        return f"{layer}_{ROW_SUFFIXES[operation]}"

    def _set_operation(self, layer: str, operation: str, value: bool) -> bool:
        """Write one table operation to the node.

        Args:
            layer: Layer or light name.
            operation: Table row operation.
            value: Logical operation state.

        Returns:
            True when the target knob exists and is updated.
        """
        actual_value = not value if operation == "graded" else value
        result = set_knob_value(self.node, self._knob_name(layer, operation), actual_value)
        if operation == "solo" and value:
            self._clear_other_solos(layer)
        self.refresh()
        return result

    def _clear_other_solos(self, selected_layer: str) -> bool:
        """Clear solo controls for every other table layer.

        Args:
            selected_layer: Layer that should remain soloed.

        Returns:
            True after other solo knobs are cleared.
        """
        for layer in self._all_layers():
            if layer != selected_layer:
                set_knob_value(self.node, f"{layer}_solo", False)
        return True

    def _all_layers(self) -> tuple[str, ...]:
        """Return all solo-capable layer names.

        Returns:
            Immutable layer-name collection.
        """
        return (
            tuple(f"multi{index}" for index in range(20))
            + tuple(f"diffMulti{index}" for index in range(20))
            + tuple(f"specMulti{index}" for index in range(20))
            + SHADING_LAYERS
        )

    def _show_context_menu(self, layer: str, widget: Any, point: Any) -> bool:
        """Show the right-click menu for a table control.

        Args:
            layer: Layer or light name under the clicked control.
            widget: Button that was right-clicked.
            point: Click position relative to the button.

        Returns:
            True after the menu closes, or False when no actions are available.
        """
        if self._frame_nodes is None:
            return False
        menu = QtWidgets.QMenu(widget)
        jump_action = menu.addAction("Jump in")
        jump_action.triggered.connect(lambda: self._jump_in(layer))
        global_point = widget.mapToGlobal(point)
        exec_menu = getattr(menu, "exec", None) or menu.exec_
        exec_menu(global_point)
        return True

    def _internal_nodes(self, layer: str) -> list[Any]:
        """Find the grading nodes inside the group that drive one layer.

        Grading knobs are linked by expression to nodes inside the group
        (for example ``Grade49.white``); those nodes are the layer's internal
        node stream.

        Args:
            layer: Layer or light name.

        Returns:
            Unique list of internal nodes.
        """
        nodes: list[Any] = []
        for suffix in GRADE_SUFFIXES:
            knob = self.node.knob(f"{layer}_{suffix}")
            if knob is None or not knob.hasExpression():
                continue
            node_name = knob.expression().split(".")[0]
            node = self.node.node(node_name)
            if node is not None and node not in nodes:
                nodes.append(node)
        return nodes

    def _jump_in(self, layer: str) -> bool:
        """Show and frame a layer's internal nodes through the injected callable.

        Args:
            layer: Layer or light name.

        Returns:
            True when nodes were framed, otherwise False.
        """
        nodes = self._internal_nodes(layer)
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
        values = [bool(knob_value(self.node, self._knob_name(layer, operation))) for layer in self._columns]
        target = not all(values) if operation != "solo" else False
        self._undo.begin(f"set all {operation} controls")
        for layer in self._columns:
            self._set_operation(layer, operation, target)
        self._undo.end()
        return True

    def _tooltip(self, operation: str, layer: str) -> str:
        """Build a concise tooltip for one table cell.

        Args:
            operation: Table row operation.
            layer: Layer or light name.

        Returns:
            Tooltip text.
        """
        descriptions = {
            "edit": "show or hide grading knobs",
            "solo": "show only this layer",
            "mute": "remove this layer from the result",
            "graded": "enable or disable grading",
        }
        return f"{layer}: {descriptions[operation]}"
