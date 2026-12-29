"""Tests for the helpers around Nuke's undo, node graph and event loop."""

from typing import Any

import pytest
from Qt import QtWidgets

from nmix.builder import NmixGroupBuilder
from nmix.context import run_deferred, undo_group
from nmix.qt_widgets.table import LightMixTableWidget


@pytest.fixture
def table() -> LightMixTableWidget:
    """Open the table of a node with two lights.

    Returns:
        The table widget.
    """
    app = QtWidgets.QApplication.instance() or QtWidgets.QApplication([])
    widget = LightMixTableWidget(node=NmixGroupBuilder(["key", "rim"]).build_all())
    widget.app = app
    return widget


def jump_in(table: LightMixTableWidget, layer: str) -> None:
    """Choose Jump in from a light's right-click menu.

    Args:
        table: The table widget.
        layer: Light layer name.
    """
    menu = table._build_context_menu(layer, table)
    (action,) = [item for item in menu.actions() if item.text() == "Jump in"]
    action.trigger()


@pytest.mark.parametrize("selected", ["Premult_nmix_output", "Grade_rim"])
def test_jump_in_frames_the_light_and_keeps_the_selection(
    nuke: Any, table: LightMixTableWidget, selected: str
) -> None:
    """Frame only the light's grades, then select what was selected before."""
    group = table.node
    outside = nuke.nodes.Read(name="Read1")
    inside = group.node(selected)
    nuke.selection = [outside, inside]

    jump_in(table, "rim")

    assert nuke.shown_groups == [group]
    assert [sorted(names) for names in nuke.framed] == [["Grade_rim", "Saturation_rim"]]
    assert nuke.selection == [outside, inside]


def test_jump_in_copes_with_deleted_nodes(
    nuke: Any, table: LightMixTableWidget
) -> None:
    """Frame the grade that is left, and do nothing when none are."""
    nuke.delete(table.node.node("Grade_rim"))
    jump_in(table, "rim")
    assert nuke.framed == [["Saturation_rim"]]

    nuke.delete(table.node.node("Saturation_rim"))
    jump_in(table, "rim")
    assert len(nuke.framed) == len(nuke.shown_groups) == 1


def test_undo_group_closes_after_an_error(nuke: Any) -> None:
    """Never leave an undo step open, and let the error through."""
    with pytest.raises(ValueError, match="broken"), undo_group("Change"):
        assert nuke.Undo.depth == 1
        raise ValueError("broken")

    assert nuke.Undo.depth == 0
    assert nuke.Undo.names == ["Change"]


def test_run_deferred_waits_for_the_click_to_finish(table: LightMixTableWidget) -> None:
    """Run the command on the node later, not straight away."""
    received: list[Any] = []

    run_deferred(received.append, table.node)
    assert received == []

    table.app.processEvents()
    assert received == [table.node]
