"""Undo scope protocol so widgets can group edits without importing Nuke."""

from typing import Protocol


class UndoScope(Protocol):
    """Named undo group that widgets open around multi-knob edits."""

    def begin(self, name: str) -> bool:
        """Open an undo group.

        Args:
            name: Human-readable operation name.

        Returns:
            True when the group is opened.
        """
        ...

    def end(self) -> bool:
        """Close the current undo group.

        Returns:
            True when the group is closed.
        """
        ...


class NullUndo:
    """Undo scope that records nothing; used outside Nuke and in tests."""

    def begin(self, name: str) -> bool:
        """Accept an undo group name and do nothing.

        Args:
            name: Operation name, ignored.

        Returns:
            True always.
        """
        return True

    def end(self) -> bool:
        """Accept a group close and do nothing.

        Returns:
            True always.
        """
        return True
