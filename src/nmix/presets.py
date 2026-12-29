"""Save and load nmix grades as local JSON files."""

import json
from pathlib import Path
from typing import Any

from nmix.constants import GRADES, PRESET_FORMAT, PRESET_VERSION, SWITCHES
from nmix.grades import get_grades, set_grades
from nmix.layers import get_layers


def save_preset(node: Any, path: Path) -> bool:
    """Write the grades of every light on a node to a JSON file.

    Args:
        node: The nmix group node.
        path: File to write.

    Returns:
        True after the file is written.
    """
    preset = {
        "format": PRESET_FORMAT,
        "version": PRESET_VERSION,
        "layers": {layer: get_grades(node, layer) for layer in get_layers(node)},
    }
    path.write_text(json.dumps(preset, indent=2), encoding="utf-8")
    return True


def load_preset(node: Any, path: Path) -> tuple[list[str], list[str]]:
    """Apply a JSON preset to the lights it shares with a node.

    Args:
        node: The nmix group node.
        path: File to read.

    Returns:
        Layers the preset was applied to, and layers the node does not have.

    Raises:
        ValueError: If the file is not a valid nmix preset. The node is not changed.
    """
    preset = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(preset, dict) or preset.get("format") != PRESET_FORMAT:
        raise ValueError("the file is not an nmix preset")
    if preset.get("version") != PRESET_VERSION:
        raise ValueError(f"unsupported preset version: {preset.get('version')}")
    layers = preset.get("layers")
    if not isinstance(layers, dict):
        raise ValueError("the preset has no layers")
    for layer, values in layers.items():
        if (
            not isinstance(values, dict)
            or any(not isinstance(values.get(name, ""), str) for name in GRADES)
            or any(not isinstance(values.get(name, False), bool) for name in SWITCHES)
        ):
            raise ValueError(f"the preset has invalid values for {layer}")

    node_layers = get_layers(node)
    applied = [layer for layer in node_layers if layer in layers]
    for layer in applied:
        set_grades(node=node, layer=layer, values=layers[layer])
    return applied, [layer for layer in layers if layer not in node_layers]
