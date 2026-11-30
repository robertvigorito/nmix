"""Reusable Qt views used by nmix widgets."""

import re
from typing import Any

from Qt import QtCore, QtWidgets


class NoFocusDrawnDelegate(QtWidgets.QItemDelegate):
    """Item delegate that suppresses the default focus rectangle."""

    def drawFocus(
        self,
        painter: Any,
        option: Any,
        rect: Any,
    ) -> bool:
        """Leave item focus drawing to the table style.

        Args:
            painter: Qt painter supplied by the view.
            option: Qt style option supplied by the view.
            rect: Item rectangle supplied by the view.

        Returns:
            False because no custom drawing is performed.
        """
        return False


class SearchableCompleter(QtWidgets.QCompleter):
    """Completer that filters entries by the characters typed."""

    def __init__(self, completions: list[str], parent: Any = None) -> None:
        """Create a searchable completer.

        Args:
            completions: Candidate completion strings.
            parent: Optional Qt parent.

        Returns:
            None after initialization.
        """
        super().__init__(completions, parent=parent)
        self._completions = list(completions)

    def filter_completions(self, text: str) -> bool:
        """Filter completion entries using an order-preserving fuzzy match.

        Args:
            text: Text fragment to search for.

        Returns:
            True after the model has been updated.
        """
        pattern = re.compile(".*".join(re.escape(part) for part in text.lower()))
        matches = [item for item in self._completions if pattern.search(item.lower())]
        self.model().setStringList(matches)
        return True


class QLineEditWithCompleter(QtWidgets.QLineEdit):
    """Line edit with constrained completion and width management."""

    text_updated = QtCore.Signal(str)

    def __init__(self, parent: Any = None) -> None:
        """Create a completion-enabled line edit.

        Args:
            parent: Optional Qt parent.

        Returns:
            None after initialization.
        """
        super().__init__(parent)
        self._value = ""
        self._completions: list[str] = []
        self._constrain = True
        self._resize = True
        self._completer = SearchableCompleter([], self)
        self._completer.setCaseSensitivity(QtCore.Qt.CaseInsensitive)
        self._completer.setCompletionMode(QtWidgets.QCompleter.PopupCompletion)
        self._completer.activated.connect(self._completion_activated)
        self.setCompleter(self._completer)
        self.textEdited.connect(self._popup_completer)
        self.editingFinished.connect(self._handle_focus_loss)

    @property
    def value(self) -> str:
        """Return the committed text value.

        Returns:
            Current committed value.
        """
        return self._value

    @value.setter
    def value(self, value: str) -> None:
        self._value = value
        super().setText(value)
        self.text_updated.emit(value)

    @property
    def completions(self) -> list[str]:
        """Return available completion strings.

        Returns:
            Mutable copy of completion strings.
        """
        return list(self._completions)

    @completions.setter
    def completions(self, values: list[str]) -> None:
        self._completions = list(values)
        self._completer = SearchableCompleter(self._completions, self)
        self._completer.setCaseSensitivity(QtCore.Qt.CaseInsensitive)
        self._completer.setCompletionMode(QtWidgets.QCompleter.PopupCompletion)
        self._completer.activated.connect(self._completion_activated)
        self.setCompleter(self._completer)
        self._update_width()

    @property
    def constrain(self) -> bool:
        """Return whether values are constrained to completions.

        Returns:
            True when completion constraint is active.
        """
        return self._constrain

    @constrain.setter
    def constrain(self, value: bool) -> None:
        self._constrain = value

    @property
    def first_completion(self) -> str | None:
        """Return the first completion, if any.

        Returns:
            First completion or None.
        """
        return self._completions[0] if self._completions else None

    def set_value(self, value: str) -> bool:
        """Set the committed value without emitting a change signal.

        Args:
            value: Text to commit.

        Returns:
            True after the value is updated.
        """
        self._value = value
        super().setText(value)
        return True

    def _completion_activated(self, value: str) -> bool:
        """Commit a selected completion.

        Args:
            value: Completion selected by the user.

        Returns:
            True after the completion is committed.
        """
        self.value = value
        return True

    def _handle_focus_loss(self) -> bool:
        """Commit or restore text when editing finishes.

        Returns:
            True after the edit is committed or restored.
        """
        text = self.text()
        if self._constrain and self._completions and text not in self._completions:
            if self._value:
                self.set_value(self._value)
            else:
                self.set_value(self._completions[0])
        else:
            self.value = text
        return True

    def _popup_completer(self, text: str = "") -> bool:
        """Filter and show the completion popup.

        Args:
            text: Current text fragment.

        Returns:
            True after the popup is requested.
        """
        self._completer.filter_completions(text)
        self._completer.complete()
        return True

    def _update_width(self) -> bool:
        """Resize the line edit to fit its longest completion.

        Returns:
            True after the width is updated.
        """
        if not self._resize:
            return False
        values = self._completions or [self.text()]
        width = (
            max(self.fontMetrics().horizontalAdvance(value) for value in values) + 16
        )
        self.setMinimumWidth(max(36, width))
        return True
