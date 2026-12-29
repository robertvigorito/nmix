"""Files holding ready-made nmix nodes, so that creating one is a quick paste.

The files are snapshots of what the builder makes. After changing the builder or its
controls, write them again in Nuke, in an empty script::

    from nmix.prebuilt import write_prebuilt
    write_prebuilt()
"""

from collections.abc import Sequence
from pathlib import Path

import nuke as _nuke
from nmix.builder import NmixGroupBuilder
from nmix.constants import LIGHT_COUNTS, LIGHT_PREFIX, PREBUILT_DIR


def light_layers(light_count: int) -> list[str]:
    """Name the layers of a ready-made node.

    Args:
        light_count: Number of lights.

    Returns:
        Layer names, starting at number 0.
    """
    return [f"{LIGHT_PREFIX}{index}" for index in range(light_count)]


def find_prebuilt(layers: Sequence[str]) -> Path | None:
    """Find the ready-made node that needs the fewest changes to match some layers.

    Args:
        layers: Light layers the node should have.

    Returns:
        The file, or None when there is none or building a new node is less work.
    """
    best_path, fewest_changes = None, len(layers)
    for light_count in LIGHT_COUNTS:
        path = PREBUILT_DIR / f"nmix_{light_count:02}_lights.nk"
        changes = len(set(layers).symmetric_difference(light_layers(light_count)))
        # On a tie take the larger node, because removing a light beats building one
        if changes <= fewest_changes and path.exists():
            best_path, fewest_changes = path, changes
    return best_path


def write_prebuilt() -> list[Path]:
    """Build a node for every light count and save each one to a file.

    The nodes are deleted again, but their layers stay registered in the script.

    Returns:
        The files written.
    """
    PREBUILT_DIR.mkdir(parents=True, exist_ok=True)
    selected_nodes = _nuke.selectedNodes()
    for node in selected_nodes:
        node.setSelected(False)
    paths = []
    for light_count in LIGHT_COUNTS:
        group = NmixGroupBuilder(light_layers(light_count)).build_all()
        path = PREBUILT_DIR / f"nmix_{light_count:02}_lights.nk"
        try:
            group.setSelected(True)
            _nuke.nodeCopy(path.as_posix())
        finally:
            _nuke.delete(group)
        paths.append(path)
    for node in selected_nodes:
        node.setSelected(True)
    print(f"Wrote {len(paths)} nmix nodes to {PREBUILT_DIR}")
    return paths
