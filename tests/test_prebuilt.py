"""Tests for writing ready-made nodes and creating nodes from them."""

from pathlib import Path
from typing import Any

import pytest

from nmix import constants, create, prebuilt
from nmix.layers import get_layers


@pytest.fixture
def files(monkeypatch: Any, tmp_path: Path) -> list[Path]:
    """Write the ready-made nodes to a temporary folder.

    Args:
        monkeypatch: Pytest patching helper.
        tmp_path: Temporary folder.

    Returns:
        The files written.
    """
    monkeypatch.setattr(prebuilt, "PREBUILT_DIR", tmp_path)
    return prebuilt.write_prebuilt()


def select_render(nuke: Any, layers: list[str]) -> Any:
    """Select a node carrying the given layers.

    Args:
        nuke: The fake Nuke module.
        layers: RGB layer names.

    Returns:
        The selected node.
    """
    node = nuke.nodes.Read(name="Read1")
    node.channel_names = [f"{layer}.red" for layer in ["rgba", *layers]]
    nuke.selection = [node]
    return node


def test_writes_every_even_count_and_cleans_up(nuke: Any, files: list[Path]) -> None:
    """Save 2 to 20 lights in steps of two without leaving nodes behind."""
    expected = [f"nmix_{count:02}_lights.nk" for count in range(2, 21, 2)]

    assert [path.name for path in files] == expected
    assert nuke.root_node.nodes() == []
    assert [len(get_layers(nuke.nodePaste(str(path)))) for path in files] == list(
        range(2, 21, 2)
    )


@pytest.mark.parametrize(
    ("numbers", "loaded"),
    [
        ([0], 2),
        ([0, 1, 2, 3], 4),
        ([0, 1, 2, 3, 4], 6),
        ([1, 3, 7], 4),
        ([0, 1, 2, 3, 4, 5, 30], 6),
        ([30, 31], None),
        (list(range(23)), 20),
    ],
)
def test_auto_loads_the_closest_file_and_matches_the_aovs(
    nuke: Any,
    files: list[Path],
    monkeypatch: Any,
    numbers: list[int],
    loaded: int | None,
) -> None:
    """Give the node exactly the lights on the input, whatever their numbers."""
    layers = [f"LS{number}" for number in numbers]
    render = select_render(nuke, [*layers, "albedo"])
    pasted: list[str] = []
    paste = nuke.nodePaste
    monkeypatch.setattr(
        nuke, "nodePaste", lambda path: pasted.append(Path(path).name) or paste(path)
    )

    group = create.create_auto(use_exposure=True)

    assert pasted == ([f"nmix_{loaded:02}_lights.nk"] if loaded else [])
    assert sorted(get_layers(group)) == sorted(layers)
    assert group.input(0) is render
    assert all(group[f"{layer}_use_exposure"].value() for layer in layers)
    assert list(group.knobs())[-1] == "nmix_import_grades"
    assert nuke.Undo.depth == 0


def test_picked_layers_also_use_a_file(
    nuke: Any, files: list[Path], monkeypatch: Any
) -> None:
    """Load a file for hand-picked lights, and add the one it does not have."""
    layers = ["LS0", "LS1", "LS2", "LS3", "albedo"]
    select_render(nuke, layers)
    monkeypatch.setattr(create, "pick_layers", lambda **_: layers)
    pasted: list[str] = []
    paste = nuke.nodePaste
    monkeypatch.setattr(
        nuke, "nodePaste", lambda path: pasted.append(Path(path).name) or paste(path)
    )

    assert get_layers(create.create_from_aovs()) == layers
    assert pasted == ["nmix_04_lights.nk"]


def test_files_are_kept_beside_the_menu() -> None:
    """Look in the folder that Nuke's menu file is in."""
    menu = Path(__file__).parents[1] / "src" / "nuke" / "menu.py"

    assert constants.PREBUILT_DIR == menu.parent / "groups"


def test_auto_builds_when_no_files_exist(nuke: Any) -> None:
    """Fall back to the builder."""
    select_render(nuke, ["LS0", "LS1", "LS2"])

    assert get_layers(create.create_auto()) == ["LS0", "LS1", "LS2"]


def test_auto_explains_when_there_are_no_lights(nuke: Any) -> None:
    """Point to the picker for other layer names."""
    select_render(nuke, ["albedo"])

    assert create.create_auto() is None
    assert "Select AOVs" in nuke.messages[-1]
