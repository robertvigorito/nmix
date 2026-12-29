"""Small in-memory stand-in for the parts of the Nuke API that nmix uses."""

import copy
import re
import sys
from pathlib import Path
from types import ModuleType
from typing import Any

SHARED_NODE_KNOBS: dict[str, Any] = {"disable": False, "knobChanged": ""}
CLASS_KNOBS: dict[str, dict[str, Any]] = {
    "Grade": {
        "white": [1.0] * 4,
        "multiply": [1.0] * 4,
        "add": [0.0] * 4,
        "gamma": [1.0] * 4,
    },
    "Saturation": {"saturation": 1.0},
    "Group": {"show_group_view": False},
}


class FakeKnob:
    """Knob holding a scalar, a list of channels, or an expression."""

    def __init__(self, name: str, label: str = "", value: Any = None) -> None:
        """Create a knob."""
        self._name = name
        self.label = label
        self._value = value
        self.node: FakeNode | None = None
        self.expression_text = ""
        self.channel_expressions: dict[int, str] = {}
        self.link = ""
        self.single_value = True
        self.visible = True
        self.flags: set[str] = set()
        self.widget: Any = None

    def name(self) -> str:
        """Return the knob name."""
        return self._name

    def value(self, index: int | None = None) -> Any:
        """Return the value, evaluating an expression when there is one."""
        if self.expression_text:
            return self._evaluate(self.expression_text)
        if index in self.channel_expressions:
            return self._evaluate(self.channel_expressions[index])
        if isinstance(self._value, list) and index is not None:
            return self._value[index]
        return self._value

    def setValue(self, value: Any, index: int | None = None) -> bool:  # noqa: N802
        """Set one or every channel and run the node's knobChanged script."""
        changed = [value] * 4 if isinstance(self._value, list) else value
        if index is not None:
            changed = [*self._value]
            changed[index] = value
        if changed == self._value:
            return True
        self._value = changed
        self._notify()
        return True

    def arraySize(self) -> int:  # noqa: N802
        """Return the number of channels."""
        return len(self._value) if isinstance(self._value, list) else 1

    def setExpression(self, expression: str, index: int = -1) -> bool:  # noqa: N802
        """Drive the knob, or one channel of it, with an expression."""
        if index < 0:
            self.expression_text = expression
        elif not self.single_value:
            self.channel_expressions[index] = expression
        elif index == 0:
            # A knob shown as one slider only keeps the first channel's expression
            self.channel_expressions = dict.fromkeys(range(4), expression)
        return True

    def hasExpression(self) -> bool:  # noqa: N802
        """Return whether an expression drives the knob."""
        return bool(self.expression_text)

    def isAnimated(self) -> bool:  # noqa: N802
        """Return whether the knob is animated; the fake never is."""
        return False

    def clearAnimated(self) -> bool:  # noqa: N802
        """Remove any expression."""
        self.expression_text = ""
        return True

    def toScript(self) -> str:  # noqa: N802
        """Serialize the value."""
        values = self._value if isinstance(self._value, list) else [self._value]
        return " ".join(str(value) for value in values)

    def fromScript(self, script: str) -> bool:  # noqa: N802
        """Restore a serialized value."""
        values = [float(value) for value in script.split()]
        self._value = values if isinstance(self._value, list) else values[0]
        self._notify()
        return True

    def setSingleValue(self, single_value: bool) -> None:  # noqa: N802
        """Choose between one slider and one value per channel."""
        self.single_value = single_value

    def setLink(self, link: str) -> None:  # noqa: N802
        """Record the linked knob."""
        self.link = link

    def setVisible(self, visible: bool) -> None:  # noqa: N802
        """Show or hide the knob."""
        self.visible = visible

    def setLabel(self, label: str) -> None:  # noqa: N802
        """Rename the knob in the panel."""
        self.label = label

    def setRange(self, low: float, high: float) -> None:  # noqa: N802
        """Accept a slider range."""

    def setFlag(self, flag: str) -> None:  # noqa: N802
        """Set a flag."""
        self.flags.add(flag)

    def clearFlag(self, flag: str) -> None:  # noqa: N802
        """Clear a flag."""
        self.flags.discard(flag)

    def setTooltip(self, tooltip: str) -> None:  # noqa: N802
        """Accept a tooltip."""

    def evaluate(self) -> Any:
        """Return the resolved file name."""
        return self._value

    def execute(self) -> None:
        """Press a script button."""
        nuke = sys.modules["nuke"]
        nuke.context = (self.node, self)
        exec(self._value, {})

    def getObject(self) -> Any:  # noqa: N802
        """Return the custom widget."""
        return self.widget

    def _evaluate(self, expression: str) -> Any:
        """Evaluate a Nuke expression against the owning node."""
        text = expression.replace("||", " or ").replace("&&", " and ")
        text = text.replace("!", " not ")
        text = re.sub(r"^(.+?) \? (.+) : (.+)$", r"(\2) if (\1) else (\3)", text)

        def replace(match: re.Match[str]) -> str:
            """Replace a knob reference with its current value."""
            name = match.group(0)
            if name in ("or", "and", "not", "if", "else", "pow"):
                return name
            owner = self.node.group if name.startswith("parent.") else self.node
            knob_name, _, channel = name.removeprefix("parent.").partition(".")
            index = "rgba".index(channel) if channel else None
            return repr(owner[knob_name].value(index))

        return eval(re.sub(r"[A-Za-z_][\w.]*", replace, text))

    def _notify(self) -> bool:
        """Run the owning node's knobChanged script."""
        if self.node is None or not self.node["knobChanged"].value():
            return False
        nuke = sys.modules["nuke"]
        previous = nuke.context
        nuke.context = (self.node, self)
        try:
            exec(self.node["knobChanged"].value(), {})
        finally:
            nuke.context = previous
        return True


class FakeNode:
    """Node with knobs, inputs and a position."""

    def __init__(self, class_name: str, group: Any, **kwargs: Any) -> None:
        """Create a node, applying creation keywords as Nuke does."""
        self.class_name = class_name
        self.group = group
        self._name = kwargs.pop("name", class_name)
        self._inputs: list[Any] = list(kwargs.pop("inputs", []))
        self._position = [kwargs.pop("xpos", 0), kwargs.pop("ypos", 0)]
        self.panel_open = False
        self.channel_names: list[str] = []
        self._knobs: dict[str, FakeKnob] = {}
        defaults = {**SHARED_NODE_KNOBS, **CLASS_KNOBS.get(class_name, {}), **kwargs}
        for name, value in defaults.items():
            self.addKnob(FakeKnob(name, value=value))

    def Class(self) -> str:  # noqa: N802
        """Return the node class."""
        return self.class_name

    def name(self) -> str:
        """Return the node name."""
        return self._name

    def setSelected(self, selected: bool) -> None:  # noqa: N802
        """Select or deselect the node."""
        selection = sys.modules["nuke"].selection
        if selected and self not in selection:
            selection.append(self)
        elif not selected and self in selection:
            selection.remove(self)

    def knob(self, name: str) -> FakeKnob | None:
        """Return a knob or what it links to, like Nuke; ``knobs`` keeps links."""
        knob = self._knobs.get(name)
        if knob is not None and knob.link:
            node_name, knob_name = knob.link.split(".")
            return self.node(node_name).knob(knob_name)
        return knob

    def knobs(self) -> dict[str, FakeKnob]:
        """Return every knob."""
        return self._knobs

    def __getitem__(self, name: str) -> FakeKnob:
        """Return a knob, or fail."""
        return self._knobs[name]

    def addKnob(self, knob: FakeKnob) -> None:  # noqa: N802
        """Add a knob, rejecting duplicate names."""
        assert knob.name() not in self._knobs, knob.name()
        knob.node = self
        self._knobs[knob.name()] = knob

    def removeKnob(self, knob: FakeKnob) -> None:  # noqa: N802
        """Remove a knob, failing for one that belongs to another node."""
        if self._knobs.get(knob.name()) is not knob:
            raise ValueError("not found.")
        del self._knobs[knob.name()]

    def input(self, index: int) -> Any:
        """Return an input node, or None."""
        return self._inputs[index] if index < len(self._inputs) else None

    def inputs(self) -> int:
        """Return the number of inputs."""
        return len(self._inputs)

    def setInput(self, index: int, node: Any) -> bool:  # noqa: N802
        """Connect an input."""
        self._inputs += [None] * (index + 1 - len(self._inputs))
        self._inputs[index] = node
        self.send_event("inputChange")
        return True

    def send_event(self, name: str) -> None:
        """Run the knobChanged script for something that is not a real knob."""
        event = FakeKnob(name, "", None)
        event.node = self
        event._notify()

    def shown(self) -> bool:
        """Return whether the properties are open."""
        return self.panel_open

    def channels(self) -> list[str]:
        """Return the node's channels."""
        return self.channel_names

    def xpos(self) -> int:
        """Return the horizontal position."""
        return self._position[0]

    def ypos(self) -> int:
        """Return the vertical position."""
        return self._position[1]

    def setXYpos(self, xpos: int, ypos: int) -> None:  # noqa: N802
        """Move the node."""
        self._position = [xpos, ypos]

    def screenHeight(self) -> int:  # noqa: N802
        """Return a fixed height."""
        return 20


class FakeGroup(FakeNode):
    """Group node that can be entered as a context."""

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        """Create an empty group."""
        super().__init__(*args, **kwargs)
        self.children: list[FakeNode] = []

    def nodes(self) -> list[FakeNode]:
        """Return the nodes inside the group."""
        return list(self.children)

    def node(self, name: str) -> FakeNode | None:
        """Return an internal node by name, or None."""
        return next((node for node in self.children if node.name() == name), None)

    def __enter__(self) -> "FakeGroup":
        """Create following nodes inside this group."""
        sys.modules["nuke"].groups.append(self)
        return self

    def __exit__(self, *_: Any) -> None:
        """Return to the previous group."""
        sys.modules["nuke"].groups.pop()


class FakeNodes:
    """Stand-in for ``nuke.nodes``."""

    def __getattr__(self, class_name: str) -> Any:
        """Return a function creating a node of the class in the current group."""

        def create(**kwargs: Any) -> FakeNode:
            """Create the node, rejecting names Nuke would silently change."""
            parent = sys.modules["nuke"].groups[-1]
            node_type = FakeGroup if class_name == "Group" else FakeNode
            node = node_type(class_name, parent, **kwargs)
            if "name" in kwargs:
                assert parent.node(node.name()) is None, node.name()
            parent.children.append(node)
            return node

        return create


class FakeUndo:
    """Undo recorder."""

    names: list[str] = []
    depth: int = 0

    @classmethod
    def begin(cls) -> None:
        """Open an undo group."""
        cls.depth += 1

    @classmethod
    def name(cls, name: str) -> None:
        """Name the undo group."""
        cls.names.append(name)

    @classmethod
    def end(cls) -> None:
        """Close the undo group."""
        cls.depth -= 1


def install() -> ModuleType:
    """Install a fresh fake as the ``nuke`` module, keeping its identity."""
    nuke = sys.modules.get("nuke")
    if not hasattr(nuke, "groups"):
        nuke = sys.modules["nuke"] = ModuleType("nuke")
    root = FakeGroup("Root", None)
    nuke.root_node = root
    nuke.groups = [root]
    nuke.context = (None, None)
    nuke.nodes = FakeNodes()
    nuke.selection = []
    nuke.messages = []
    nuke.registered_layers = ["rgba"]
    nuke.Undo = FakeUndo
    FakeUndo.names = []
    FakeUndo.depth = 0
    for flag in (
        "INVISIBLE",
        "STARTLINE",
        "TABBEGINCLOSEDGROUP",
        "TABENDGROUP",
    ):
        setattr(nuke, flag, flag)
    nuke.Boolean_Knob = lambda name, label="", value=False: FakeKnob(name, label, value)
    nuke.String_Knob = lambda name, label="", value="": FakeKnob(name, label, value)
    nuke.File_Knob = lambda name, label="": FakeKnob(name, label, "")
    nuke.AColor_Knob = lambda name, label="": FakeKnob(name, label, [0.0] * 4)
    nuke.PyScript_Knob = FakeKnob
    nuke.Text_Knob = FakeKnob
    nuke.Link_Knob = FakeKnob
    # Sections start closed
    nuke.Tab_Knob = lambda name, label="", flag="": FakeKnob(name, label, False)
    nuke.PyCustom_Knob = FakeKnob
    nuke.layers = lambda: list(nuke.registered_layers)
    nuke.Layer = lambda name, channels: nuke.registered_layers.append(name)
    nuke.thisNode = lambda: nuke.context[0]
    nuke.thisKnob = lambda: nuke.context[1]
    nuke.thisGroup = lambda: nuke.context[0].group
    # Like Nuke, only look inside the group that is active
    nuke.selectedNodes = lambda: [
        node for node in nuke.selection if node.group is nuke.groups[-1]
    ]
    nuke.shown_groups = []
    nuke.framed = []
    nuke.showDag = nuke.shown_groups.append
    nuke.zoomToFitSelected = lambda: nuke.framed.append(
        [node.name() for node in nuke.selectedNodes()]
    )
    nuke.message = nuke.messages.append
    nuke.ask = lambda text: True
    nuke.getInput = lambda title, default: None
    nuke.getFilename = lambda title, pattern, type: None

    def show(node: FakeNode) -> None:
        """Open a node's properties."""
        node.panel_open = True
        node.send_event("showPanel")

    nuke.show = show

    def delete(node: FakeNode) -> None:
        """Delete a node, failing if a remaining node still uses it."""
        node.group.children.remove(node)
        node.setSelected(False)

    nuke.delete = delete
    clipboard: dict[str, FakeNode] = {}

    def node_copy(path: str) -> None:
        """Save the one selected node, leaving a file as a marker."""
        (node,) = nuke.selection
        clipboard[path] = copy.deepcopy(node, {id(root): root})
        Path(path).write_text(node.name(), encoding="utf-8")

    def node_paste(path: str) -> FakeNode:
        """Add a copy of a saved node to the script."""
        assert not nuke.selection
        node = copy.deepcopy(clipboard[path], {id(root): root})
        root.children.append(node)
        return node

    nuke.nodeCopy = node_copy
    nuke.nodePaste = node_paste
    return nuke
