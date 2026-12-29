"""Open the nmix control panel outside of Nuke on a fake node.

Usage:
    uv run python tools/preview_table.py [light count] [image path]

With an image path the panel is saved to that file instead of staying open.
"""

import faulthandler
import sys
from pathlib import Path

from Qt import QtWidgets

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tests"))

import fake_nuke  # noqa: E402


def main(argv: list[str]) -> int:
    """Build a node with the real builder and show its panel.

    Args:
        argv: Command-line arguments.

    Returns:
        Process exit status.
    """
    faulthandler.enable()
    nuke = fake_nuke.install()
    # nmix binds the nuke module when it is imported, so the fake goes first
    from nmix.builder import NmixGroupBuilder
    from nmix.prebuilt import light_layers
    from nmix.qt_widgets.tabs import LightMixTabWidget

    app = QtWidgets.QApplication(argv)
    layers = light_layers(int(argv[1]) if len(argv) > 1 else 4)
    group = NmixGroupBuilder(layers).build_all()
    group[f"{layers[1]}_gain"].setValue(1.5)
    group[f"{layers[0]}_mute"].setValue(True)
    nuke.context = (group, group["nmix_table"])
    widget = group["nmix_table"].widget = LightMixTabWidget()
    widget.setWindowTitle("nmix preview")
    widget.resize(700, 200)
    widget.show()
    if len(argv) > 2:
        return 0 if widget.grab().save(argv[2]) else 1
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
