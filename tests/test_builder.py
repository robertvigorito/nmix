"""Tests for the nmix group graph and its controls."""

import importlib
from typing import Any

import pytest

import nmix.builder
from nmix.builder import NmixGroupBuilder
from nmix.layers import get_layers

LAYERS = ["C_LS0", "C_LS1", "C_LS2"]


def spine(group: Any) -> list[str]:
    """Walk from the output up the B side.

    Args:
        group: The nmix group node.

    Returns:
        Node names from the output to the input.
    """
    node, names = group.node("Output_nmix_output"), []
    while node is not None:
        names.append(node.name())
        node = node.input(0)
    return names


def summed_layers(group: Any) -> list[str]:
    """List the lights whose merge is active.

    Args:
        group: The nmix group node.

    Returns:
        Layers contributing to the beauty.
    """
    return [
        layer
        for layer in get_layers(group)
        if not group.node(f"Merge2_{layer}")["disable"].value()
    ]


def test_importing_builder_creates_nothing(nuke: Any) -> None:
    """Leave the artist's script alone on import."""
    importlib.reload(nmix.builder)

    assert nuke.root_node.nodes() == []


def test_graph_recombines_every_layer(nuke: Any) -> None:
    """Chain the merges between one Unpremult and one Premult."""
    group = NmixGroupBuilder(LAYERS).build_all()

    assert spine(group) == [
        "Output_nmix_output",
        "Premult_nmix_output",
        "Shuffle2_nmix_alpha",
        "ShuffleBack_C_LS2",
        "Merge2_C_LS2",
        "ShuffleBack_C_LS1",
        "Merge2_C_LS1",
        "ShuffleBack_C_LS0",
        "Merge2_C_LS0",
        "Remove",
        "Trunk_nmix_input",
        "Unpremult",
        "Input",
    ]
    classes = [node.Class() for node in group.nodes()]
    assert classes.count("Unpremult") == classes.count("Premult") == 1
    alpha_node = group.node("Shuffle2_nmix_alpha")
    assert alpha_node.input(1).name() == "Trunk_nmix_input"
    assert alpha_node["in1"].value() == alpha_node["out1"].value() == "alpha"
    assert "Copy" not in classes
    assert nuke.layers() == ["rgba", *LAYERS]


def test_branch_is_graded_before_the_merge() -> None:
    """Feed the merge and the shuffle back from the graded layer."""
    group = NmixGroupBuilder(LAYERS).build_all()

    node, names = group.node("Merge2_C_LS1").input(1), []
    while node is not None:
        names.append(node.name())
        node = node.input(0)
    assert names[:6] == [
        "MergeDot_C_LS1",
        "Saturation_C_LS1",
        "Grade_C_LS1",
        "Shuffle2_C_LS1",
        "Trunk_C_LS1",
        "Trunk_C_LS0",
    ]
    assert group.node("Shuffle2_C_LS1")["in1"].value() == "C_LS1"
    assert group.node("ShuffleBack_C_LS1")["out1"].value() == "C_LS1"
    assert group.node("ShuffleBack_C_LS1").input(1).input(0).name() == "MergeDot_C_LS1"


def test_each_light_has_its_own_backdrop() -> None:
    """Surround the light's whole branch and nothing else, in one shared color."""
    group = NmixGroupBuilder(LAYERS).build_all()

    backdrops = [group.node(f"Backdrop_{layer}") for layer in LAYERS]
    assert [backdrop["label"].value() for backdrop in backdrops] == LAYERS
    assert len({backdrop["tile_color"].value() for backdrop in backdrops}) == 1
    for layer, backdrop in zip(LAYERS, backdrops, strict=True):
        left, top = backdrop.xpos(), backdrop.ypos()
        inside = {
            node.name()
            for node in group.nodes()
            if node is not backdrop
            and left < node.xpos() < left + backdrop["bdwidth"].value()
            and top < node.ypos() < top + backdrop["bdheight"].value()
        }
        prefixes = (
            "Trunk",
            "Shuffle2",
            "Grade",
            "Saturation",
            "MergeDot",
            "ShuffleDot",
        )
        assert inside == {f"{prefix}_{layer}" for prefix in prefixes}


@pytest.mark.parametrize("layers", [[], ["key", "key"], ["key light"]])
def test_rejects_invalid_layers(nuke: Any, layers: list[str]) -> None:
    """Reject bad layer lists before creating a group."""
    with pytest.raises(ValueError):
        NmixGroupBuilder(layers)

    assert nuke.root_node.nodes() == []


def test_links_point_at_existing_knobs() -> None:
    """Connect every grading control to a knob inside the group."""
    group = NmixGroupBuilder(LAYERS).build_all()

    links = {name: knob.link for name, knob in group.knobs().items() if knob.link}
    assert len(links) == 5 * len(LAYERS)
    assert links["C_LS1_gain"] == "Grade_C_LS1.white"
    for link in links.values():
        node_name, knob_name = link.split(".")
        assert group.node(node_name).knob(knob_name) is not None


def test_mute_and_solo_choose_the_summed_layers() -> None:
    """Combine mute with a solo that only one light can hold."""
    group = NmixGroupBuilder(LAYERS).build_all()
    assert summed_layers(group) == LAYERS

    group["C_LS1_mute"].setValue(True)
    assert summed_layers(group) == ["C_LS0", "C_LS2"]

    group["C_LS0_solo"].setValue(True)
    assert summed_layers(group) == ["C_LS0"]

    group["C_LS2_solo"].setValue(True)
    assert group["C_LS0_solo"].value() is False
    assert summed_layers(group) == ["C_LS2"]


def test_disable_cc_covers_grade_and_saturation() -> None:
    """Turn off both correction nodes of one light only."""
    group = NmixGroupBuilder(LAYERS).build_all()

    group["C_LS1_cc_disable"].setValue(True)

    for prefix in ("Grade", "Saturation"):
        assert group.node(f"{prefix}_C_LS1")["disable"].value() is True
        assert group.node(f"{prefix}_C_LS0")["disable"].value() is False


def test_solo_matches_the_longest_layer_name() -> None:
    """Solo the right light when one layer name starts another."""
    group = NmixGroupBuilder(["key", "key_rim"]).build_all()

    group["key_solo"].setValue(True)
    group["key_rim_solo"].setValue(True)

    assert summed_layers(group) == ["key_rim"]


@pytest.mark.parametrize("removed", LAYERS)
def test_remove_layer_reconnects_neighbours(nuke: Any, removed: str) -> None:
    """Remove a branch with an artist's node in it and keep the rest connected."""
    group = NmixGroupBuilder(LAYERS).build_all()
    with group:
        extra = nuke.nodes.Blur(
            name="ArtistBlur", inputs=[group.node("Grade_" + removed)]
        )
    group.node(f"Saturation_{removed}").setInput(0, extra)

    NmixGroupBuilder(group_node=group).remove_layer(removed)

    kept = [layer for layer in LAYERS if layer != removed]
    assert get_layers(group) == summed_layers(group) == kept
    assert not [name for name in group.knobs() if name.startswith(removed)]
    remaining = group.nodes()
    names = [node.name() for node in remaining]
    assert "ArtistBlur" not in names
    assert f"Backdrop_{removed}" not in names
    for node in remaining:
        for index in range(node.inputs()):
            assert node.input(index) in remaining
    assert spine(group)[-1] == "Input"


def test_added_layer_keeps_existing_grades() -> None:
    """Append a light after removing one, without overlapping a column."""
    group = NmixGroupBuilder(LAYERS).build_all()
    group.node("Grade_C_LS2")["white"].setValue(2.0)
    builder = NmixGroupBuilder(group_node=group)

    builder.remove_layer("C_LS0")
    builder.add_layer("C_LS5")

    assert get_layers(group) == ["C_LS1", "C_LS2", "C_LS5"]
    assert group.node("Grade_C_LS2")["white"].value(0) == 2.0
    assert spine(group)[3] == "ShuffleBack_C_LS5"
    assert group.node("Trunk_C_LS5").xpos() > group.node("Trunk_C_LS2").xpos()
    group["C_LS5_solo"].setValue(True)
    assert summed_layers(group) == ["C_LS5"]


def test_last_layer_cannot_be_removed() -> None:
    """Keep at least one light in a node."""
    group = NmixGroupBuilder(["key"]).build_all()

    with pytest.raises(ValueError, match="last layer"):
        NmixGroupBuilder(group_node=group).remove_layer("key")
