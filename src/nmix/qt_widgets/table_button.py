"""Painted toggle buttons used by the nmix control table."""

from typing import Any, Final

from Qt import QtCore, QtGui, QtWidgets

ROW_COLORS: Final[dict[str, str]] = {
    # The node's blue, GROUP_NODE_TILE_COLOR in nmix.builder, toned down
    "edit": "#3131C4",
    "solo": "#4DB88A",
    "mute": "#D9605B",
    "graded": "#9A9A9A",
}
EDITED_COLOR: Final[str] = "#F2B233"
CORNER_RADIUS: Final[float] = 4.0
CLICK_GLOW_MS: Final[int] = 350


class LightMixTablePushButton(QtWidgets.QPushButton):
    """Button that toggles one nmix table operation."""

    clicked_value = QtCore.Signal(bool)
    context_requested = QtCore.Signal(QtCore.QPoint)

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
            row: Operation row name, which decides the color.
            column: Component column name.
            parent: Optional Qt parent.
        """
        super().__init__(text, parent)
        self.row = row
        self.column = column
        self.value = False
        self.edited = False
        self.selected = False
        self.setFocusPolicy(QtCore.Qt.NoFocus)
        self.setCursor(QtCore.Qt.PointingHandCursor)
        self.setAttribute(QtCore.Qt.WA_Hover)
        self.setContextMenuPolicy(QtCore.Qt.CustomContextMenu)
        self.clicked.connect(self._clicked)
        self.customContextMenuRequested.connect(self.context_requested)
        # Fades from 1 to 0 after a click
        self._glow = QtCore.QVariantAnimation(self)
        self._glow.setStartValue(1.0)
        self._glow.setEndValue(0.0)
        self._glow.setDuration(CLICK_GLOW_MS)
        self._glow.valueChanged.connect(self._glow_changed)

    def set_value(self, value: bool) -> bool:
        """Set the button state.

        Args:
            value: New logical button state.

        Returns:
            True after the state is updated.
        """
        self.value = value
        self.update()
        return True

    def set_edited(self, edited: bool) -> bool:
        """Mark whether the light's grades differ from their defaults.

        Args:
            edited: Whether to use the edited color.

        Returns:
            True after the state is updated.
        """
        self.edited = edited
        self.update()
        return True

    def set_selected(self, selected: bool) -> bool:
        """Mark whether the button is part of the current drag selection.

        Args:
            selected: Whether to outline the button.

        Returns:
            True after the state is updated.
        """
        self.selected = selected
        self.update()
        return True

    def _clicked(self) -> bool:
        """Toggle the state, announce it and start the click glow.

        Returns:
            True after the signal is emitted.
        """
        self.set_value(not self.value)
        self._glow.stop()
        self._glow.start()
        self.clicked_value.emit(self.value)
        return True

    def _glow_changed(self, _value: float) -> bool:
        """Repaint for the next step of the click glow.

        Args:
            _value: Glow strength supplied by Qt, read again when painting.

        Returns:
            True after a repaint is requested.
        """
        self.update()
        return True

    def paintEvent(self, _event: Any) -> None:  # noqa: N802
        """Draw a shaded button when on and a faint outline when off.

        Grading is on by default, so its button is only filled once the light has
        been changed, and is crossed out when grading is disabled.

        Args:
            _event: Qt paint event, unused.
        """
        color = QtGui.QColor(EDITED_COLOR if self.edited else ROW_COLORS[self.row])
        hovered = self.underMouse()
        glowing = self._glow.state() == QtCore.QAbstractAnimation.Running
        rect = QtCore.QRectF(self.rect()).adjusted(3.5, 2.5, -3.5, -2.5)

        filled = self.value and (self.row != "graded" or self.edited)
        if filled:
            base = color.lighter(115) if hovered else color
            top, bottom = base.lighter(118), base.darker(118)
            if self.isDown():
                top, bottom = bottom, top
            border = base.lighter(150) if hovered else base.darker(150)
            is_dark = QtGui.qGray(color.rgb()) < 100
            text_color = QtGui.QColor("#FFFFFF" if is_dark else "#1A1A1A")
        else:
            top, bottom = QtGui.QColor(color), QtGui.QColor(color)
            top.setAlpha(110 if self.isDown() else 55 if hovered else 0)
            bottom.setAlpha(80 if self.isDown() else 30 if hovered else 0)
            border = QtGui.QColor(color) if hovered else QtGui.QColor(128, 128, 128, 90)
            text_color = self.palette().color(QtGui.QPalette.ButtonText)
            text_color.setAlpha(255 if hovered else 130)

        gradient = QtGui.QLinearGradient(rect.topLeft(), rect.bottomLeft())
        gradient.setColorAt(0.0, top)
        gradient.setColorAt(1.0, bottom)

        painter = QtGui.QPainter(self)
        painter.setRenderHint(QtGui.QPainter.Antialiasing, True)
        if glowing:
            strength = self._glow.currentValue()
            halo = color.lighter(140)
            halo.setAlphaF(0.8 * strength)
            painter.setPen(QtGui.QPen(halo, 3.0))
            painter.setBrush(QtCore.Qt.NoBrush)
            painter.drawRoundedRect(rect, CORNER_RADIUS, CORNER_RADIUS)
        if self.selected:
            painter.setPen(QtGui.QPen(QtGui.QColor("#FFFFFF"), 2.0))
        else:
            painter.setPen(QtGui.QPen(border, 1.0))
        painter.setBrush(gradient)
        painter.drawRoundedRect(rect, CORNER_RADIUS, CORNER_RADIUS)
        font = self.font()
        font.setBold(filled)
        painter.setFont(font)
        painter.setPen(text_color)
        painter.drawText(rect, QtCore.Qt.AlignCenter, self.text())
        if self.row == "graded" and not self.value:
            painter.setPen(QtGui.QPen(color.lighter(130), 2.0))
            inset = CORNER_RADIUS / 2
            painter.drawLine(
                rect.bottomLeft() + QtCore.QPointF(inset, -inset),
                rect.topRight() + QtCore.QPointF(-inset, inset),
            )
        painter.end()
