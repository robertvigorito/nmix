"""Open the nmix control table outside of Nuke with a stub node.

Usage:
    python tools/preview_table.py [multi|diffuse|specular|shading]

Set QT_QPA_PLATFORM=offscreen to run without a display (checks only).
"""

import faulthandler
import sys
import traceback
from pathlib import Path

SRC = Path(__file__).resolve().parents[1] / "src"
sys.path.insert(0, str(SRC))

from Qt import QtWidgets

from nmix.qt_widgets.table import LightMixTableWidget  # noqa: E402

# Dump the native stack on hard crashes (segfaults, aborts) instead of exiting silently.
faulthandler.enable()


def _report_exception(exc_type, exc_value, exc_tb) -> None:
    """Print unhandled Python exceptions instead of letting Qt abort.

    Args:
        exc_type: Exception class.
        exc_value: Exception instance.
        exc_tb: Traceback object.

    Returns:
        None after the traceback is printed.
    """
    traceback.print_exception(exc_type, exc_value, exc_tb)


sys.excepthook = _report_exception
_WINDOW = None


class StubKnob:
    """Minimal knob stand-in that reports a default value."""

    def __init__(self, value: bool = False) -> None:
        self._value = value

    def value(self) -> bool:
        return self._value

    def arraySize(self) -> int:
        return 1

    def setValue(self, value: bool) -> None:
        self._value = value


class StubNode:
    """Minimal Nuke node stand-in: knobs are created on first access."""

    def __init__(self) -> None:
        self._knobs: dict[str, StubKnob] = {}

    def knob(self, name: str) -> StubKnob:
        return self._knobs.setdefault(name, StubKnob())

    def knobs(self) -> dict[str, StubKnob]:
        return self._knobs


def main(argv: list[str]) -> int:
    category = argv[1] if len(argv) > 1 else "multi"
    app = QtWidgets.QApplication.instance() or QtWidgets.QApplication(sys.argv)
    # Keep a module-level reference so the window is never garbage-collected while shown.
    global _WINDOW
    _WINDOW = LightMixTableWidget(category, node=StubNode())
    _WINDOW.setWindowTitle(f"nmix table: {category}")
    _WINDOW.resize(900, 200)
    _WINDOW.show()
    if "offscreen" in app.platformName():
        print(f"built {category} table: {_WINDOW.columnCount()} columns")
        return 0
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
