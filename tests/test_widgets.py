"""Tests for node creation commands and the Qt widgets."""

import runpy
from pathlib import Path
from typing import Any

import pytest
from Qt import QtCore, QtGui, QtTest, QtWidgets

from nmix import create, prebuilt
from nmix.layers import get_layers
from nmix.qt_widgets.layer_picker import LayerPickerDialog
from nmix.qt_widgets.tabs import LightMixTabWidget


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
    names = ["rgba", *(f"LS{index}" for index in range(11)), "albedo"]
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

    assert get_layers(group) == ["LS0", "LS1", "LS2", "LS3"]
    assert group.input(0) is render


def test_create_with_exposure(render: Any, monkeypatch: Any) -> None:
    """Start every light in stops, unchanged in the image, and later lights too."""
    group = create.create_prebuilt(2, use_exposure=True)
    monkeypatch.setattr(create, "pick_layers", lambda **_: ["LS0", "LS1", "LS4"])
    create.update_lights(group)

    for layer in ("LS0", "LS1", "LS4"):
        assert group[f"{layer}_use_exposure"].value() is True
        assert group[f"{layer}_gain"].label == "exposure"
        assert group[f"{layer}_gain"].value(0) == 0.0
        assert group.node(f"Grade_{layer}")["white"].value(0) == 1.0


def test_added_lights_use_gain_unless_all_use_exposure(
    render: Any, monkeypatch: Any
) -> None:
    """Keep gain for new lights on a node that mixes both."""
    group = create.create_prebuilt(2)
    group["LS0_use_exposure"].setValue(True)
    monkeypatch.setattr(create, "pick_layers", lambda **_: ["LS0", "LS1", "LS4"])

    create.update_lights(group)

    assert group["LS4_use_exposure"].value() is False


def test_menu_commands_run(nuke: Any, render: Any, monkeypatch: Any) -> None:
    """Offer each count with and without exposure, using commands that work."""
    commands: dict[str, str] = {}
    menu = type("Menu", (), {"addCommand": lambda _, *args: commands.update([args])})
    monkeypatch.setattr(nuke, "menu", lambda _: menu(), raising=False)
    path = Path(__file__).parents[1] / "src" / "nuke" / "menu.py"
    runpy.run_path(str(path))

    assert len(commands) == 2 * (2 + len(prebuilt.LIGHT_COUNTS))
    for name, use_exposure in (("6 lights", False), ("With exposure/6 lights", True)):
        exec(commands[f"wgid/nmix/{name}"], {})
        group = nuke.root_node.nodes()[-1]
        assert len(get_layers(group)) == 6
        assert group["LS5_use_exposure"].value() is use_exposure
        group._name = name


def test_aov_picker_preticks_lights(render: Any, monkeypatch: Any) -> None:
    """Offer RGB layers in number order with only the lights ticked."""
    offered: dict[str, list[str]] = {}

    def pick(**kwargs: Any) -> list[str]:
        """Record the offer and choose two layers."""
        offered.update(kwargs)
        return ["LS3", "albedo"]

    monkeypatch.setattr(create, "pick_layers", pick)

    group = create.create_from_aovs()

    lights = [f"LS{index}" for index in range(11)]
    assert offered == {"layers": [*lights, "albedo"], "checked": lights}
    assert get_layers(group) == ["LS3", "albedo"]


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
    monkeypatch.setattr(create, "pick_layers", lambda **_: ["LS1", "LS7"])

    group["nmix_update_lights"].execute()
    QtWidgets.QApplication.processEvents()

    assert get_layers(group) == ["LS1", "LS7"]
    headers = [widget.table.horizontalHeaderItem(i).text() for i in range(2)]
    assert headers == ["LS1", "LS7"]
    assert list(group.knobs())[-9:] == [
        "nmix_advanced",
        "nmix_add_new_lights",
        "nmix_update_lights",
        "nmix_add_lights",
        "nmix_remove_lights",
        "nmix_divider",
        "nmix_grade_file",
        "nmix_export_grades",
        "nmix_import_grades",
    ]
    assert nuke.Undo.depth == 0


@pytest.mark.parametrize(
    ("answer", "added"),
    [("2", ["LS1", "LS3"]), ("0", []), ("two", []), (None, [])],
)
def test_add_lights_uses_the_lowest_unused_numbers(
    nuke: Any, monkeypatch: Any, answer: str | None, added: list[str]
) -> None:
    """Add lights that need not be on the input and keep the existing grades."""
    group = create.create_node(["LS0", "LS2"])
    group["LS2_gain"].setValue(2.0)
    group["nmix_grade_file"].setValue("/tmp/look.json")
    monkeypatch.setattr(nuke, "getInput", lambda *_: answer)

    group["nmix_add_lights"].execute()
    QtWidgets.QApplication.processEvents()

    assert get_layers(group) == ["LS0", "LS2", *added]
    assert group.node("Grade_LS2")["white"].value(0) == 2.0
    assert group["nmix_grade_file"].value() == "/tmp/look.json"
    assert list(group.knobs())[-1] == "nmix_import_grades"


def test_new_lights_button_follows_the_input(nuke: Any) -> None:
    """Offer lights that a newer render has, and add them with one click."""

    def read(count: int) -> Any:
        """Make a render with some lights and a layer that is not a light."""
        node = nuke.nodes.Read(name=f"Read{count}")
        names = [f"LS{index}" for index in range(count)] + ["albedo"]
        node.channel_names = [f"{name}.red" for name in names]
        return node

    nuke.selection = [read(6)]
    group = create.create_auto()
    group["LS1_gain"].setValue(2.0)
    assert not group["nmix_add_new_lights"].visible

    group.setInput(0, read(7))
    assert group["nmix_add_new_lights"].label == "Add 1 new light"
    group.setInput(0, read(11))
    assert group["nmix_add_new_lights"].visible
    assert group["nmix_add_new_lights"].label == "Add 5 new lights"

    group["nmix_add_new_lights"].execute()
    QtWidgets.QApplication.processEvents()
    assert get_layers(group) == [f"LS{index}" for index in range(11)]
    assert group.node("Grade_LS1")["white"].value(0) == 2.0
    assert not group["nmix_add_new_lights"].visible


def test_new_lights_are_checked_when_the_panel_opens(nuke: Any, render: Any) -> None:
    """Leave the input alone while the properties are closed."""
    group = create.create_prebuilt(4)
    group.panel_open = False
    group["nmix_add_new_lights"].setVisible(False)
    group.setInput(0, render)
    assert not group["nmix_add_new_lights"].visible

    nuke.show(group)
    assert group["nmix_add_new_lights"].label == "Add 7 new lights"
    assert group["nmix_add_new_lights"].visible


@pytest.mark.parametrize(
    ("chosen", "remaining"),
    [
        (["LS1"], ["LS0", "LS2"]),
        (["LS0", "LS1", "LS2"], ["LS0", "LS1", "LS2"]),
        (None, ["LS0", "LS1", "LS2"]),
    ],
)
def test_remove_lights_keeps_at_least_one(
    monkeypatch: Any, chosen: list[str] | None, remaining: list[str]
) -> None:
    """Remove the chosen lights, but never all of them."""
    group = create.create_node(["LS0", "LS1", "LS2"])
    group["LS2_gain"].setValue(2.0)
    monkeypatch.setattr(create, "pick_layers", lambda **_: chosen)

    group["nmix_remove_lights"].execute()
    QtWidgets.QApplication.processEvents()

    assert get_layers(group) == remaining
    assert group.node("Grade_LS2")["white"].value(0) == 2.0


def test_export_and_import_buttons(
    nuke: Any, render: Any, monkeypatch: Any, tmp_path: Path
) -> None:
    """Carry grades and switches to another node through the Advanced tab."""
    source = create.create_prebuilt(4)
    source["LS1_gain"].setValue(2.0)
    source["LS0_mute"].setValue(True)
    monkeypatch.setattr(nuke, "getFilename", lambda *_, **__: str(tmp_path / "look"))

    source["nmix_export_grades"].execute()
    QtWidgets.QApplication.processEvents()

    path = tmp_path / "look.json"
    assert path.exists()
    assert source["nmix_grade_file"].value() == str(path)

    source._name = "Source"
    target = create.create_node(["LS1", "LS9"])
    target["nmix_grade_file"].setValue(str(path))
    target["nmix_import_grades"].execute()
    QtWidgets.QApplication.processEvents()

    assert target.node("Grade_LS1")["white"].value(0) == 2.0
    assert "LS0, LS2, LS3" in nuke.messages[-1]
    assert "left as they were: LS9" in nuke.messages[-1]


def test_export_respects_existing_file_and_cancel(
    nuke: Any, render: Any, monkeypatch: Any, tmp_path: Path
) -> None:
    """Write nothing when the artist declines or cancels."""
    group = create.create_prebuilt(2)
    assert create.export_grades(group) is False

    path = tmp_path / "look.json"
    path.write_text("keep", encoding="utf-8")
    group["nmix_grade_file"].setValue(str(path))
    monkeypatch.setattr(nuke, "ask", lambda _: False)

    assert create.export_grades(group) is False
    assert path.read_text(encoding="utf-8") == "keep"

    assert create.import_grades(group) is False
    assert "Could not import" in nuke.messages[-1]
    assert nuke.Undo.depth == 0


def test_table_and_node_stay_in_step(nuke: Any, render: Any) -> None:
    """Follow changes made in the table, the panel and inside the group."""
    group = create.create_prebuilt(2)
    widget = open_panel(nuke, group)

    button(widget, 1, 0).click()
    assert group["LS0_solo"].value() is True
    button(widget, 1, 1).click()
    assert button(widget, 1, 0).value is False

    group["LS0_mute"].setValue(True)
    assert button(widget, 2, 0).value is True

    assert button(widget, 0, 0).value is True
    for shown in (False, True):
        button(widget, 0, 0).click()
        assert button(widget, 0, 0).value is shown
        assert group["LS0_group"].visible is shown
        assert group["LS1_group"].visible is True

    group.node("Grade_LS0")["gamma"].setValue(1.2)
    assert button(widget, 3, 0).edited is True
    widget.table._reset("LS0")
    assert button(widget, 3, 0).edited is False


def test_header_toggles_a_whole_row(nuke: Any, render: Any) -> None:
    """Disable every grade with one click and enable them with the next."""
    group = create.create_prebuilt(2)
    widget = open_panel(nuke, group)

    for expected in (True, False):
        widget.table._header_clicked(3)
        states = [group[f"LS{index}_cc_disable"].value() for index in range(2)]
        assert states == [expected, expected]


def test_context_menu_expands_and_collapses(nuke: Any, render: Any) -> None:
    """Open and close one section or all of them."""
    group = create.create_prebuilt(3)
    widget = open_panel(nuke, group)
    menu = widget.table._build_context_menu("LS1", widget)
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
        states = [group[f"LS{index}_group"].value() for index in range(3)]
        assert states == expected


def drag(
    widget: LightMixTabWidget,
    start: tuple[int, int],
    end: tuple[int, int],
    modifier: Any = QtCore.Qt.NoModifier,
) -> list[tuple[int, int]]:
    """Drag the left mouse button from one table button to another.

    Args:
        widget: The tab widget.
        start: Row and column to press on.
        end: Row and column to release on.
        modifier: Key held during the drag.

    Returns:
        Cells highlighted just before the release.
    """
    source, target = button(widget, *start), button(widget, *end)
    point = source.mapFromGlobal(target.mapToGlobal(target.rect().center()))
    left = QtCore.Qt.LeftButton
    QtTest.QTest.mousePress(source, left, modifier)
    QtTest.QTest.mouseMove(source, point)
    selected = [
        (row, column)
        for row in range(widget.table.rowCount())
        for column in range(widget.table.columnCount())
        if button(widget, row, column).selected
    ]
    QtTest.QTest.mouseRelease(source, left, modifier, point)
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
        return [group[f"LS{index}_{switch}"].value() for index in range(4)]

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


def test_alt_click_on_edit_expands_and_collapses(nuke: Any, render: Any) -> None:
    """Open and close sections with Alt and never change their visibility."""
    group = create.create_prebuilt(3)
    widget = open_panel(nuke, group)
    widget.resize(900, 200)
    widget.show()
    QtWidgets.QApplication.processEvents()
    alt = QtCore.Qt.AltModifier

    def states(control: str) -> list[bool]:
        """Read one control of every light."""
        return [group[f"LS{index}_{control}"].value() for index in range(3)]

    for expected in (True, False):
        QtTest.QTest.mouseClick(button(widget, 0, 1), QtCore.Qt.LeftButton, alt)
        assert states("group") == [False, expected, False]
        assert states("group_visible") == [True, True, True]

    group["LS2_group_visible"].setValue(False)
    drag(widget, (0, 0), (0, 2), alt)
    assert states("group") == [True, True, True]
    assert states("group_visible") == [True, True, False]
    group["LS2_group_visible"].setValue(True)

    # Qt sends the second of two quick clicks as a double click
    before = states("group")
    edit_button = button(widget, 0, 1)
    center = QtCore.QPointF(edit_button.rect().center())
    left = QtCore.Qt.LeftButton
    for event_type in (
        QtCore.QEvent.MouseButtonPress,
        QtCore.QEvent.MouseButtonRelease,
        QtCore.QEvent.MouseButtonDblClick,
        QtCore.QEvent.MouseButtonRelease,
    ):
        global_center = QtCore.QPointF(edit_button.mapToGlobal(center.toPoint()))
        event = QtGui.QMouseEvent(event_type, center, global_center, left, left, alt)
        QtWidgets.QApplication.sendEvent(edit_button, event)
    assert states("group_visible") == [True, True, True]
    assert states("group") == before

    QtTest.QTest.mouseClick(button(widget, 2, 0), QtCore.Qt.LeftButton, alt)
    assert states("mute") == [True, False, False]
    QtTest.QTest.mouseClick(button(widget, 0, 0), QtCore.Qt.LeftButton)
    assert states("group_visible") == [False, True, True]
    widget.close()


def test_panel_fits_its_rows(nuke: Any, render: Any) -> None:
    """Leave no empty space, and make room for a scroll bar only when needed."""
    widget = open_panel(nuke, create.create_prebuilt(10))
    table = widget.table
    rows_height = (
        table.horizontalHeader().sizeHint().height() + table.verticalHeader().length()
    )
    assert widget.sizeHint().height() == widget.maximumHeight()
    widget.resize(2000, 200)
    widget.show()
    QtWidgets.QApplication.processEvents()
    assert table.height() == rows_height

    widget.resize(300, 200)
    QtWidgets.QApplication.processEvents()
    assert table.height() > rows_height
    narrow_height = widget.height()

    widget.filter_edit.setText("LS1")
    QtWidgets.QApplication.processEvents()
    assert table.height() == rows_height
    assert widget.height() < narrow_height
    assert widget.sizeHint().height() == widget.height()
    table_bottom = table.mapTo(widget, QtCore.QPoint(0, table.height())).y()
    assert table_bottom == widget.height()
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
