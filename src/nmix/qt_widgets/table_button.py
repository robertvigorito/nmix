"""Stateful table buttons used by the nmix control table."""

from typing import Any

from Qt import QtCore, QtGui, QtWidgets


class LightMixTablePushButton(QtWidgets.QPushButton):
    """Button that toggles one nmix table operation."""

    clicked_value = QtCore.Signal(bool)
    context_requested = QtCore.Signal(object)

    def __init__(
        self,
        text: str,
        row: str,
        column: str,
        parent: Any = None,
    ) -> None:
        """Create a table control button.

        Args:
            text: Button label.
            row: Operation row name.
            column: Component column name.
            parent: Optional Qt parent.

        Returns:
            None after initialization.
        """
        super().__init__(text, parent)
        self.row = row
        self.column = column
        self.value = False
        self._editable = True
        self.clicked.connect(self._clicked)
        self.setContextMenuPolicy(QtCore.Qt.CustomContextMenu)
        self.customContextMenuRequested.connect(self._context_menu)
        self.setFlat(True)
        self._set_style("clear", "clearDisabled", "#8A8A8A")

    def set_value(self, value: bool) -> bool:
        """Set the button state and refresh its visual style.

        Args:
            value: New logical button state.

        Returns:
            True after the state is updated.
        """
        self.value = bool(value)
        self._refresh_style()
        return True

    def toggle(self) -> bool:
        """Toggle the button when the row is editable.

        Returns:
            True when the value changes, otherwise False.
        """
        if not self._editable:
            return False
        self.value = not self.value
        self._refresh_style()
        return True

    def set_clear(self) -> bool:
        """Set the neutral visual state.

        Returns:
            True after the style is updated.
        """
        return self._set_style("clear", "clearDisabled", "#8A8A8A")

    def set_green(self) -> bool:
        """Set the file-sourced visual state.

        Returns:
            True after the style is updated.
        """
        return self._set_style("green", "greenDisabled", "#26C800")

    def set_yellow_orange(self) -> bool:
        """Set the locally overridden visual state.

        Returns:
            True after the style is updated.
        """
        return self._set_style("yellowOrange", "yellowOrangeDisabled", "#FFC800")

    def set_purple(self) -> bool:
        """Set the internally graded visual state.

        Returns:
            True after the style is updated.
        """
        return self._set_style("purple", "purpleDisabled", "#A855F7")

    def _clicked(self) -> bool:
        """Emit the new logical value after a click.

        Returns:
            True after the signal is emitted.
        """
        self.toggle()
        self.clicked_value.emit(self.value)
        return True

    def _context_menu(self, point: Any) -> bool:
        """Emit a request for the table context menu.

        Args:
            point: Context-menu position supplied by Qt.

        Returns:
            True after the context request is emitted.
        """
        self.context_requested.emit(point)
        return True

    def paintEvent(self, event: Any) -> None:
        """Draw an indicator circle behind the label when the button is enabled.

        Args:
            event: Qt paint event supplied by Qt.
        """
        if self.value:
            painter = QtGui.QPainter(self)
            painter.setRenderHint(QtGui.QPainter.Antialiasing, True)
            painter.setPen(QtCore.Qt.NoPen)
            painter.setBrush(self._indicator)
            size = min(self.width(), self.height()) - 8
            x = (self.width() - size) / 2
            y = (self.height() - size) / 2
            painter.drawEllipse(QtCore.QRectF(x, y, size, size))
            painter.end()
        super().paintEvent(event)

    def _set_style(self, enabled: str, disabled: str, color: str) -> bool:
        """Set the active and inactive dynamic properties and indicator color.

        Args:
            enabled: Property used when the button is active.
            disabled: Property used when the button is inactive.
            color: Indicator circle color used when the button is active.

        Returns:
            True after the style properties are updated.
        """
        for name in (
            "clear",
            "green",
            "yellowOrange",
            "purple",
            "clearDisabled",
            "greenDisabled",
            "yellowOrangeDisabled",
            "purpleDisabled",
        ):
            self.setProperty(name, False)
        self._enabled_property = enabled
        self._disabled_property = disabled
        self._indicator = QtGui.QColor(color)
        self._refresh_style()
        return True

    def _refresh_style(self) -> bool:
        """Refresh the Qt style after a state change.

        Returns:
            True after the style is repolished.
        """
        self.setProperty(self._enabled_property, self.value)
        self.setProperty(self._disabled_property, not self.value)
        self.style().unpolish(self)
        self.style().polish(self)
        self.update()
        return True
