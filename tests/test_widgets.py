"""Tests for node creation commands and the Qt widgets."""

from typing import Any

import pytest
from Qt import QtCore, QtTest, QtWidgets

from nmix import create
from nmix.layers import get_layers
from nmix.nuke.widgets import LightMixTabWidget
from nmix.qt_widgets.layer_picker import LayerPickerDialog


@pytest.fixture(autouse=True)
def app() -> QtWidgets.QApplication:
    """Provide the Qt application widgets need.

    Returns:
        The running application.
    """
    return QtWidgets.QApplication.instance() or QtWidgets.QApplication([])


@pytest.fixture
def render(nuke: Any) -> Any:
    """Select a node carrying eleven lights and some other channels.

    Args:
        nuke: The fake Nuke module.

    Returns:
        The selected node.
    """
    node = nuke.nodes.Read(name="Read1")
    names = ["rgba", *(f"C_LS{index}" for index in range(11)), "albedo"]
    node.channel_names = [f"{name}.red" for name in names] + ["depth.Z"]
    nuke.selection = [node]
    return node


def open_panel(nuke: Any, group: Any) -> LightMixTabWidget:
    """Build the table widget the way Nuke does for the custom knob.

    Args:
        nuke: The fake Nuke module.
        group: The nmix group node.

    Returns:
        The widget.
    """
    knob = group["nmix_table"]
    nuke.context = (group, knob)
    knob.widget = eval(knob._value)
    return knob.widget


def button(widget: LightMixTabWidget, row: int, column: int) -> Any:
    """Return a table button.

    Args:
        widget: The tab widget.
        row: Table row.
        column: Table column.

    Returns:
        The button.
    """
    return widget.table.cellWidget(row, column)


def test_prebuilt_connects_to_selection(render: Any) -> None:
    """Build the requested lights below the selected node."""
    group = create.create_prebuilt(4)

    assert get_layers(group) == ["C_LS0", "C_LS1", "C_LS2", "C_LS3"]
    assert group.input(0) is render
    assert create.PREBUILT_LIGHT_COUNTS == (2, 4, 6, 8, 10, 12, 14, 16, 18, 20)


def test_aov_picker_preticks_lights(render: Any, monkeypatch: Any) -> None:
    """Offer RGB layers in number order with only the lights ticked."""
    offered: dict[str, list[str]] = {}

    def pick(**kwargs: Any) -> list[str]:
        """Record the offer and choose two layers."""
        offered.update(kwargs)
        return ["C_LS3", "albedo"]

    monkeypatch.setattr(create, "pick_layers", pick)

    group = create.create_from_aovs()

    lights = [f"C_LS{index}" for index in range(11)]
    assert offered == {"layers": [*lights, "albedo"], "checked": lights}
    assert get_layers(group) == ["C_LS3", "albedo"]


def test_aov_picker_needs_a_selection(nuke: Any) -> None:
    """Explain what to select instead of failing."""
    assert create.create_from_aovs() is None
    assert len(nuke.messages) == 1


def test_update_lights_refreshes_open_table(
    nuke: Any, render: Any, monkeypatch: Any
) -> None:
    """Swap a light and rebuild the open table's columns."""
    group = create.create_prebuilt(2)
    widget = open_panel(nuke, group)
    monkeypatch.setattr(create, "pick_layers", lambda **_: ["C_LS1", "C_LS7"])

    assert create.update_lights(group)

    assert get_layers(group) == ["C_LS1", "C_LS7"]
    headers = [widget.table.horizontalHeaderItem(i).text() for i in range(2)]
    assert headers == ["C_LS1", "C_LS7"]
    assert nuke.Undo.depth == 0


def test_table_and_node_stay_in_step(nuke: Any, render: Any) -> None:
    """Follow changes made in the table, the panel and inside the group."""
    group = create.create_prebuilt(2)
    widget = open_panel(nuke, group)

    button(widget, 1, 0).click()
    assert group["C_LS0_solo"].value() is True
    button(widget, 1, 1).click()
    assert button(widget, 1, 0).value is False

    group["C_LS0_mute"].setValue(True)
    assert button(widget, 2, 0).value is True

    assert button(widget, 0, 0).value is True
    for shown in (False, True):
        button(widget, 0, 0).click()
        assert button(widget, 0, 0).value is shown
        assert group["C_LS0_group"].visible is shown
        assert group["C_LS1_group"].visible is True

    group.node("Grade_C_LS0")["gamma"].setValue(1.2)
    assert button(widget, 3, 0).edited is True
    widget.table._reset("C_LS0")
    assert button(widget, 3, 0).edited is False


def test_header_toggles_a_whole_row(nuke: Any, render: Any) -> None:
    """Disable every grade with one click and enable them with the next."""
    group = create.create_prebuilt(2)
    widget = open_panel(nuke, group)

    for expected in (True, False):
        widget.table._header_clicked(3)
        states = [group[f"C_LS{index}_cc_disable"].value() for index in range(2)]
        assert states == [expected, expected]


def test_context_menu_expands_and_collapses(nuke: Any, render: Any) -> None:
    """Open and close one section or all of them."""
    group = create.create_prebuilt(3)
    widget = open_panel(nuke, group)
    menu = widget.table._build_context_menu("C_LS1", widget)
    actions = {action.text(): action for action in menu.actions()}
    assert [action.text() for action in menu.actions()] == [
        "Jump in",
        "Reset to default",
        "",
        "Expand",
        "Collapse",
        "",
        "Expand all",
        "Collapse all",
    ]

    for text, expected in (
        ("Expand", [False, True, False]),
        ("Expand all", [True, True, True]),
        ("Collapse", [True, False, True]),
        ("Collapse all", [False, False, False]),
    ):
        actions[text].trigger()
        states = [group[f"C_LS{index}_group"].value() for index in range(3)]
        assert states == expected


def drag(
    widget: LightMixTabWidget, start: tuple[int, int], end: tuple[int, int]
) -> list[tuple[int, int]]:
    """Drag the left mouse button from one table button to another.

    Args:
        widget: The tab widget.
        start: Row and column to press on.
        end: Row and column to release on.

    Returns:
        Cells highlighted just before the release.
    """
    source, target = button(widget, *start), button(widget, *end)
    point = source.mapFromGlobal(target.mapToGlobal(target.rect().center()))
    left = QtCore.Qt.LeftButton
    QtTest.QTest.mousePress(source, left)
    QtTest.QTest.mouseMove(source, point)
    selected = [
        (row, column)
        for row in range(widget.table.rowCount())
        for column in range(widget.table.columnCount())
        if button(widget, row, column).selected
    ]
    QtTest.QTest.mouseRelease(source, left, QtCore.Qt.NoModifier, point)
    return selected


def test_drag_switches_several_buttons(nuke: Any, render: Any) -> None:
    """Change lights and rows together, once each, in one undo step."""
    group = create.create_prebuilt(4)
    widget = open_panel(nuke, group)
    widget.resize(900, 200)
    widget.show()
    QtWidgets.QApplication.processEvents()
    nuke.Undo.names.clear()

    def states(switch: str) -> list[bool]:
        """Read one switch of every light."""
        return [group[f"C_LS{index}_{switch}"].value() for index in range(4)]

    assert drag(widget, (2, 2), (2, 0)) == [(2, 0), (2, 1), (2, 2)]
    assert states("mute") == [True, True, True, False]
    assert len(nuke.Undo.names) == 1
    assert not button(widget, 2, 0).selected

    drag(widget, (2, 0), (3, 1))
    assert states("mute") == [False, False, True, False]
    assert states("cc_disable") == [True, True, False, False]

    drag(widget, (1, 1), (1, 3))
    assert states("solo") == [False, True, False, False]

    widget.table.setColumnHidden(1, True)
    QtWidgets.QApplication.processEvents()
    drag(widget, (0, 0), (0, 2))
    assert states("group_visible") == [False, True, False, True]

    QtTest.QTest.mouseClick(button(widget, 2, 3), QtCore.Qt.LeftButton)
    assert states("mute") == [False, False, True, True]
    widget.close()


def test_panel_fits_its_rows(nuke: Any, render: Any) -> None:
    """Leave no empty space, and make room for a scroll bar only when needed."""
    widget = open_panel(nuke, create.create_prebuilt(10))
    table = widget.table
    rows_height = (
        table.horizontalHeader().sizeHint().height() + table.verticalHeader().length()
    )
    widget.resize(2000, 200)
    widget.show()
    QtWidgets.QApplication.processEvents()
    assert table.height() == rows_height

    widget.resize(300, 200)
    QtWidgets.QApplication.processEvents()
    assert table.height() > rows_height
    narrow_height = widget.height()

    widget.filter_edit.setText("C_LS1")
    QtWidgets.QApplication.processEvents()
    assert table.height() == rows_height
    assert widget.height() < narrow_height
    widget.close()


def test_picker_keeps_filtered_ticks_and_requires_one() -> None:
    """Return hidden ticked layers and block an empty selection."""
    dialog = LayerPickerDialog(layers=["key", "fill"], checked=["key"])
    ok_button = dialog.buttons.button(QtWidgets.QDialogButtonBox.Ok)

    dialog.filter_edit.setText("fill")
    assert dialog.list_widget.item(0).isHidden()
    assert dialog.selected_layers() == ["key"]

    dialog.list_widget.item(0).setCheckState(QtCore.Qt.Unchecked)
    assert not ok_button.isEnabled()
