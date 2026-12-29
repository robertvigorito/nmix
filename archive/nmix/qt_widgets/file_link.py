"""File-link controls for nmix grading knobs."""

import math
from pathlib import Path
from typing import Any

from Qt import QtCore, QtWidgets

from nmix.qt_widgets.undo import NullUndo, UndoScope


class LightMixFileLinkPushButton(QtWidgets.QPushButton):
    """Button that manages a linked grading knob and its file value."""

    def __init__(
        self,
        knob: Any,
        node: Any,
        undo: UndoScope | None = None,
        parent: Any = None,
    ) -> None:
        """Create a file-link button for a custom knob.

        Args:
            knob: Custom knob that owns this button.
            node: Node containing the file and linked knobs.
            undo: Undo scope for menu actions; a no-op scope when omitted.
            parent: Optional Qt parent.

        Returns:
            None after initialization.
        """
        super().__init__(parent)
        self._knob = knob
        self._node = node
        self._undo: UndoScope = undo if undo is not None else NullUndo()
        self._file_name = self._knob.name().replace("_link", "")
        self._linked_name = self._knob.name().replace("_file_link", "")
        self.setText("Load")
        self.setFocusPolicy(QtCore.Qt.ClickFocus)
        self.setToolTip("Right-click to use the file value or restore the default")
        self.setContextMenuPolicy(QtCore.Qt.CustomContextMenu)
        self.customContextMenuRequested.connect(self._context_menu)
        self.clicked.connect(self._choose_file)
        self.refresh()

    def makeUI(self) -> QtWidgets.QPushButton:  # noqa: N802  # Nuke custom knob protocol name.
        """Return the widget Nuke should display for this custom knob.

        Returns:
            This button.
        """
        return self

    def knob(self) -> Any:
        """Return the linked custom knob.

        Returns:
            Custom knob that owns this button.
        """
        return self._knob

    def node(self) -> Any:
        """Return the node containing this button's knobs.

        Returns:
            Owning node.
        """
        return self._node

    def file_knob(self) -> Any:
        """Return the hidden file-value knob.

        Returns:
            File-value knob or None.
        """
        return self._node.knob(self._file_name)

    def linked_knob(self) -> Any:
        """Return the visible linked-value knob.

        Returns:
            Linked-value knob or None.
        """
        return self._node.knob(self._linked_name)

    def state(self) -> str:
        """Return the current default, file, or local state.

        Returns:
            ``default``, ``file``, or ``local``.
        """
        file_knob = self.file_knob()
        linked_knob = self.linked_knob()
        if file_knob is None or linked_knob is None:
            return "default"
        if linked_knob.hasExpression() and _is_default(linked_knob):
            return "default"
        if not _knob_equal(file_knob, linked_knob):
            return "local"
        return "file" if not _is_default(file_knob) else "default"

    def set_to_file(self) -> bool:
        """Copy the hidden file value to the visible linked knob.

        Returns:
            True when both knobs exist and the copy succeeds.
        """
        return _copy_knob(self.file_knob(), self.linked_knob())

    def set_to_default(self) -> bool:
        """Restore the visible linked knob's default value.

        Returns:
            True when the linked knob exists and was restored.
        """
        linked_knob = self.linked_knob()
        if linked_knob is None:
            return False
        linked_knob.clearAnimated()
        linked_knob.setValue(linked_knob.defaultValue())
        return True

    def refresh(self) -> bool:
        """Update the button text and tooltip for the current state.

        Returns:
            True after the button state is refreshed.
        """
        labels = {"default": "Load", "file": "File", "local": "Local"}
        self.setText(labels[self.state()])
        self.setToolTip(f"Grade source: {self.state()}")
        return True

    def _choose_file(self) -> bool:
        """Choose a file and store its path on the hidden file knob.

        Returns:
            True when a path is stored, otherwise False.
        """
        path, _ = QtWidgets.QFileDialog.getOpenFileName(self, "Choose grading file")
        if not path:
            return False
        file_knob = self.file_knob()
        if file_knob is None:
            return False
        file_knob.setValue(str(Path(path)))
        self.set_to_file()
        self.refresh()
        return True

    def _context_menu(self, point: Any) -> bool:
        """Show file/default actions for the linked knob.

        Args:
            point: Context-menu position in widget coordinates.

        Returns:
            True after the menu is displayed.
        """
        menu = QtWidgets.QMenu(self)
        set_file_action = menu.addAction("Set to file")
        set_default_action = menu.addAction("Set to default")
        set_file_action.setEnabled(self.file_knob() is not None)
        set_default_action.setEnabled(self.linked_knob() is not None)
        set_file_action.triggered.connect(self._set_to_file_with_undo)
        set_default_action.triggered.connect(self._set_to_default_with_undo)
        menu.exec(self.mapToGlobal(point))
        return True

    def _set_to_file_with_undo(self) -> bool:
        """Copy the file value inside a named undo operation.

        Returns:
            True when the copy succeeds.
        """
        self._undo.begin(f"set {self._linked_name} to file")
        result = self.set_to_file()
        self._undo.end()
        self.refresh()
        return result

    def _set_to_default_with_undo(self) -> bool:
        """Restore the default inside a named undo operation.

        Returns:
            True when the restore succeeds.
        """
        self._undo.begin(f"set {self._linked_name} to default")
        result = self.set_to_default()
        self._undo.end()
        self.refresh()
        return result


def _values(knob: Any) -> list:
    """Return every channel value of a knob as a list.

    Args:
        knob: Knob to read.

    Returns:
        Channel values, with one item for single-value knobs.
    """
    try:
        return list(knob.values())
    except AttributeError:
        return [knob.value()]


def _as_list(value: Any) -> list:
    """Wrap a scalar value in a list, leaving lists and tuples as lists.

    Args:
        value: Scalar or sequence value.

    Returns:
        The value as a list.
    """
    return list(value) if isinstance(value, (list, tuple)) else [value]


def _same(a: Any, b: Any) -> bool:
    """Compare two values, using a tolerance for floats.

    Args:
        a: First value.
        b: Second value.

    Returns:
        True when the values match.
    """
    if isinstance(a, float) or isinstance(b, float):
        try:
            return math.isclose(float(a), float(b), abs_tol=1e-6)
        except (TypeError, ValueError):
            return False
    return a == b


def _is_default(knob: Any) -> bool:
    """Return True when a knob's current values equal its default values.

    Args:
        knob: Knob to check.

    Returns:
        True when every channel matches the default.
    """
    current = _values(knob)
    default = _as_list(knob.defaultValue())
    return len(current) == len(default) and all(_same(c, d) for c, d in zip(current, default, strict=True))


def _knob_equal(left: Any, right: Any) -> bool:
    """Compare two knob values.

    Args:
        left: First knob.
        right: Second knob.

    Returns:
        True when all knob components have equal values.
    """
    if left is None or right is None:
        return False
    return all(left.value(index) == right.value(index) for index in range(left.arraySize()))


def _copy_knob(source: Any, target: Any) -> bool:
    """Copy all components from one knob to another.

    Args:
        source: Source knob.
        target: Destination knob.

    Returns:
        True when both knobs exist and are copied.
    """
    if source is None or target is None:
        return False
    target.clearAnimated()
    for index in range(min(source.arraySize(), target.arraySize())):
        target.setValue(source.value(index), index)
    return True
