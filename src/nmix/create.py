"""Artist commands that create nmix nodes and change their lights and grades."""

from collections.abc import Sequence
from itertools import count, islice
from pathlib import Path
from typing import Any

import nuke as _nuke
from nmix.builder import NmixGroupBuilder
from nmix.callbacks import refresh_new_lights, refresh_table
from nmix.constants import GRADE_FILE_KNOB, LIGHT_PATTERN, LIGHT_PREFIX
from nmix.context import undo_group
from nmix.controls import add_advanced_controls
from nmix.grades import sync_exposure
from nmix.layers import color_layers, get_layers, new_lights, sort_layers
from nmix.prebuilt import find_prebuilt, light_layers
from nmix.presets import load_preset, save_preset
from nmix.qt_widgets.layer_picker import pick_layers


def _enable_exposure(group: Any, layers: Sequence[str]) -> bool:
    """Switch lights from gain to exposure.

    Args:
        group: The nmix group node.
        layers: Light layer names.

    Returns:
        True after the lights are switched.
    """
    for layer in layers:
        group[f"{layer}_use_exposure"].setValue(True)
        sync_exposure(node=group, layer=layer)
    return True


def _load_prebuilt(layers: Sequence[str]) -> Any | None:
    """Paste the best matching ready-made node and match its lights to the layers.

    Args:
        layers: Light layers the node should have.

    Returns:
        The pasted group node, or None when there is no file to load.
    """
    path = find_prebuilt(layers)
    if path is None:
        return None
    # A paste connects itself to the selection, which create_node does afterwards
    for node in _nuke.selectedNodes():
        node.setSelected(False)
    group = _nuke.nodePaste(path.as_posix())
    if get_layers(group) != list(layers):
        _apply_lights(group=group, chosen=layers)
    return group


def create_node(layers: Sequence[str], use_exposure: bool = False) -> Any:
    """Create an nmix node below the selected node and open its properties.

    A ready-made node is loaded when one fits the layers, and built otherwise.

    Args:
        layers: Light layers to build, in merge order.
        use_exposure: Whether every light starts in stops instead of gain.

    Returns:
        The created group node.
    """
    selected_nodes = _nuke.selectedNodes()
    with undo_group("Create nmix"):
        group = _load_prebuilt(layers)
        if group is None:
            group = NmixGroupBuilder(layers).build_all()
        if use_exposure:
            _enable_exposure(group=group, layers=layers)
        if selected_nodes:
            source = selected_nodes[0]
            group.setInput(0, source)
            group.setXYpos(source.xpos(), source.ypos() + source.screenHeight() + 20)
    _nuke.show(group)
    return group


def create_prebuilt(light_count: int, use_exposure: bool = False) -> Any:
    """Create an nmix node for a number of lights, using the standard layer names.

    Args:
        light_count: Number of lights, counted from 0.
        use_exposure: Whether every light starts in stops instead of gain.

    Returns:
        The created group node.
    """
    return create_node(layers=light_layers(light_count), use_exposure=use_exposure)


def _selected_layers() -> list[str]:
    """List the RGB layers of the selected node.

    Returns:
        Sorted layer names, empty when nothing is selected.
    """
    selected_nodes = _nuke.selectedNodes()
    return color_layers(selected_nodes[0]) if selected_nodes else []


def create_auto(use_exposure: bool = False) -> Any | None:
    """Create an nmix node for exactly the light AOVs on the selected node.

    Args:
        use_exposure: Whether every light starts in stops instead of gain.

    Returns:
        The created group node, or None when no light layers were found.
    """
    layers = [layer for layer in _selected_layers() if LIGHT_PATTERN.fullmatch(layer)]
    if not layers:
        _nuke.message(
            f"Select a node with {LIGHT_PREFIX}<number> layers first. "
            "For other layer names, use Select AOVs."
        )
        return None
    return create_node(layers=layers, use_exposure=use_exposure)


def create_from_aovs(use_exposure: bool = False) -> Any | None:
    """Let the artist choose layers of the selected node, then create an nmix node.

    Args:
        use_exposure: Whether every light starts in stops instead of gain.

    Returns:
        The created group node, or None when nothing was chosen.
    """
    layers = _selected_layers()
    if not layers:
        _nuke.message("Select a node that contains light AOVs first.")
        return None
    chosen = pick_layers(
        layers=layers,
        checked=[layer for layer in layers if LIGHT_PATTERN.fullmatch(layer)],
    )
    if not chosen:
        return None
    return create_node(layers=chosen, use_exposure=use_exposure)


def update_lights(group: Any) -> bool:
    """Let the artist add or remove lights, leaving the other lights' grades alone.

    Args:
        group: The nmix group node.

    Returns:
        True when the lights changed.
    """
    current = get_layers(group)
    available = color_layers(group.input(0))
    chosen = pick_layers(
        layers=sort_layers({*current, *available}),
        checked=current,
        missing=[layer for layer in current if layer not in available],
    )
    if not chosen or set(chosen) == set(current):
        return False

    return _change_lights(group=group, chosen=chosen)


def add_new_lights(group: Any) -> bool:
    """Add every light on the input that the node does not have yet.

    Args:
        group: The nmix group node.

    Returns:
        True when lights were added.
    """
    added = new_lights(group)
    if not added:
        return False
    return _change_lights(group=group, chosen=[*get_layers(group), *added])


def add_lights(group: Any) -> bool:
    """Ask how many lights to add and use the lowest unused layer numbers.

    The layers do not have to be on the input; they stay black until they are.

    Args:
        group: The nmix group node.

    Returns:
        True when lights were added.
    """
    answer = _nuke.getInput("Number of lights to add", "1")
    if answer is None:
        return False
    if not answer.strip().isdecimal() or int(answer) < 1:
        _nuke.message("Enter a whole number of 1 or more.")
        return False
    current = get_layers(group)
    unused = (
        name for index in count() if (name := f"{LIGHT_PREFIX}{index}") not in current
    )
    return _change_lights(group=group, chosen=[*current, *islice(unused, int(answer))])


def remove_lights(group: Any) -> bool:
    """Let the artist choose lights to delete from a node.

    Args:
        group: The nmix group node.

    Returns:
        True when lights were removed.
    """
    current = get_layers(group)
    removed = pick_layers(layers=current, checked=[], title="Select lights to remove")
    if not removed:
        return False
    remaining = [layer for layer in current if layer not in removed]
    if not remaining:
        _nuke.message("An nmix node needs at least one light.")
        return False
    return _change_lights(group=group, chosen=remaining)


def _apply_lights(group: Any, chosen: Sequence[str]) -> bool:
    """Add and remove lights until a node has the chosen ones.

    Args:
        group: The nmix group node.
        chosen: Layers the node should have, at least one.

    Returns:
        True after the lights are changed.
    """
    current = get_layers(group)
    builder = NmixGroupBuilder(group_node=group)
    try:
        # Add first, because a node always keeps at least one light
        added = [layer for layer in chosen if layer not in current]
        for layer in added:
            builder.add_layer(layer)
        # New lights follow the node when all of its lights use exposure
        if all(group[f"{layer}_use_exposure"].value() for layer in current):
            _enable_exposure(group=group, layers=added)
        for layer in current:
            if layer not in chosen:
                builder.remove_layer(layer)
    finally:
        add_advanced_controls(group)
    return True


def _change_lights(group: Any, chosen: Sequence[str]) -> bool:
    """Change the lights of a node the artist is using, in one undo step.

    Args:
        group: The nmix group node.
        chosen: Layers the node should have, at least one.

    Returns:
        True when every change was made.
    """
    try:
        with undo_group("Change nmix lights"):
            return _apply_lights(group=group, chosen=chosen)
    except ValueError as error:
        _nuke.message(f"Could not change the lights: {error}")
        return False
    finally:
        refresh_table(group)
        refresh_new_lights(group)


def _choose_grade_file(group: Any, title: str, mode: str) -> Path | None:
    """Return the node's grade file, asking for one when the knob is empty.

    Args:
        group: The nmix group node.
        title: Title of the file browser.
        mode: ``save`` or ``open``.

    Returns:
        The file path, or None when the browser is cancelled.
    """
    knob = group[GRADE_FILE_KNOB]
    filename = knob.evaluate()
    if not filename:
        filename = _nuke.getFilename(title, "*.json", type=mode)
        if not filename:
            return None
        if mode == "save" and not Path(filename).suffix:
            filename += ".json"
        knob.setValue(filename)
    return Path(filename)


def export_grades(group: Any) -> bool:
    """Save the grades and switches of every light to the node's grade file.

    Args:
        group: The nmix group node.

    Returns:
        True when the file was written.
    """
    path = _choose_grade_file(group=group, title="Export nmix grades", mode="save")
    if path is None:
        return False
    if path.exists() and not _nuke.ask(f"{path} already exists. Overwrite it?"):
        return False
    try:
        save_preset(node=group, path=path)
    except OSError as error:
        _nuke.message(f"Could not export the grades: {error}")
        return False
    _nuke.message(f"Exported {len(get_layers(group))} lights to {path}")
    return True


def import_grades(group: Any) -> bool:
    """Apply the node's grade file to the lights with the same name.

    Args:
        group: The nmix group node.

    Returns:
        True when at least one light was changed.
    """
    path = _choose_grade_file(group=group, title="Import nmix grades", mode="open")
    if path is None:
        return False
    try:
        with undo_group("Import nmix grades"):
            applied, skipped = load_preset(node=group, path=path)
    except (OSError, ValueError) as error:
        _nuke.message(f"Could not import the grades: {error}")
        return False
    refresh_table(group)
    lines = [f"Imported: {', '.join(applied) or 'no matching lights'}"]
    if skipped:
        lines.append(f"In the file but not on this node: {', '.join(skipped)}")
    unchanged = [layer for layer in get_layers(group) if layer not in applied]
    if unchanged:
        lines.append(f"Not in the file, left as they were: {', '.join(unchanged)}")
    _nuke.message("\n".join(lines))
    return bool(applied)
