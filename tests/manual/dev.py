"""FOR TESTING ONLY: reload nmix and rebuild a test node without restarting Nuke.

This is not part of nmix and is never installed with it. Run the whole file in Nuke
after every change, for example from the Script Editor::

    import runpy
    runpy.run_path("/path/to/nmix/tests/manual/dev.py")

The node is always built from the current code, never loaded from ``src/nuke/groups``.
Change ``LIGHT_COUNT`` for more or fewer lights.
"""

import importlib
import sys
from typing import Any, Final

import nuke as _nuke

LIGHT_COUNT: Final[int] = 4
NODE_NAME: Final[str] = "NmixDev"


def reload_nmix() -> list[str]:
    """Forget every loaded nmix module so the next import reads it from disk.

    Returns:
        Names of the modules that were dropped.
    """
    names = [name for name in sys.modules if name.split(".")[0] == "nmix"]
    for name in names:
        del sys.modules[name]
    importlib.invalidate_caches()
    return names


def run(light_count: int = LIGHT_COUNT) -> Any:
    """Reload nmix, then replace the test node with a new one.

    The new node takes over the old one's connections and position. The first
    time, it is connected to the selected node. Other nmix nodes are left alone.

    Args:
        light_count: Number of lights to build.

    Returns:
        The new group node.
    """
    names = reload_nmix()
    # Importing before the old node is deleted keeps it if the new code is broken
    builder = importlib.import_module("nmix.builder")
    prebuilt = importlib.import_module("nmix.prebuilt")

    old_node = _nuke.toNode(NODE_NAME)
    selected_nodes = _nuke.selectedNodes()
    layers = prebuilt.light_layers(light_count)
    group = builder.NmixGroupBuilder(layers).build_all()
    if old_node is None:
        if selected_nodes:
            group.setInput(0, selected_nodes[0])
    else:
        group.setInput(0, old_node.input(0))
        group.setXYpos(old_node.xpos(), old_node.ypos())
        for node in old_node.dependent(_nuke.INPUTS, forceEvaluate=False):
            for index in range(node.inputs()):
                source = node.input(index)
                if source is not None and source.name() == NODE_NAME:
                    node.setInput(index, group)
        _nuke.delete(old_node)
    group.setName(NODE_NAME)
    _nuke.show(group)
    print(f"Reloaded {len(names)} nmix modules and built {NODE_NAME}")
    return group


run()
