"""Build the group nodes based off the layers provided."""

from collections.abc import Sequence
from typing import Any

import nuke as _nuke
from nmix.controls import (
    add_group_controls,
    add_layer_controls,
    remove_layer_controls,
    set_layers,
)
from nmix.layers import VALID_LAYER_PATTERN, get_layers

INTERNAL_NODE_TILE_COLOR = 255
GROUP_NODE_TILE_COLOR = 65535

DOT_X_OFFSET = 34
DOT_Y_OFFSET = 3

BRANCH_Y_OFFSET_START = 1500
BRANCH_X_PADDING = 550
BRANCH_UNPREMULT_Y_OFFSET = 100
BRANCH_TRUNK_Y_OFFSET = 200
BRANCH_NODE_Y_PADDING = 25
BRANCH_MERGE_Y_PADDING = 50
BRANCH_OUTPUT_Y_OFFSET = 300

# Around a whole branch, with space at the top for the label
BACKDROP_TILE_COLOR = 0x262E36FF
BACKDROP_X_PADDING = 200
BACKDROP_TOP_PADDING = 70
BACKDROP_BOTTOM_PADDING = 60
NODE_WIDTH = 80

BRANCH_TEMPLATE = {
    "Shuffle2": {"in1": "{layer_name}"},
    "Grade": {},
    "Saturation": {},
}

# Names of the nodes shared by every light, as created by make_internal_node.
INPUT_TRUNK_NAME = "Trunk_nmix_input"
OUTPUT_NODE_NAMES = (
    "Shuffle2_nmix_alpha",
    "Premult_nmix_output",
    "Output_nmix_output",
)


def make_internal_node(
    class_name: str, prefix: str | None = None, **kwargs: Any
) -> Any:
    """Create an internal node with the defined tile color for looks and appeal.

    Args:
        class_name: The class name of the internal node to create.
        prefix: Start of the node name; the class name when omitted.
        **kwargs: Additional keyword arguments to pass to the node creation.

    Returns:
        The created internal node.
    """
    kwargs.setdefault("xpos", 0)
    kwargs.setdefault("ypos", 0)
    kwargs.setdefault("tile_color", INTERNAL_NODE_TILE_COLOR)
    # Dots are smaller than other nodes, so offset them to line up
    if class_name == "Dot":
        kwargs["xpos"] += DOT_X_OFFSET
        kwargs["ypos"] += DOT_Y_OFFSET
    if kwargs.get("name") is not None:
        kwargs["name"] = f"{prefix or class_name}_{kwargs['name']}"

    return getattr(_nuke.nodes, class_name)(**kwargs)


def populate_kwargs(node_kwargs: dict, local_kwargs: dict) -> dict:
    """Populate the node keyword arguments with local values.

    Args:
        node_kwargs: The template keyword arguments for the node.
        local_kwargs: The local keyword arguments to fill in the template.

    Returns:
        The populated keyword arguments.
    """
    populated_kwargs = {}
    for key, value in node_kwargs.items():
        if isinstance(value, str) and value.startswith("{") and value.endswith("}"):
            local_key = value[1:-1]
            populated_kwargs[key] = local_kwargs.get(local_key, value)
        else:
            populated_kwargs[key] = value
    return populated_kwargs


class NmixGroupBuilder:
    """Build the nmix group nodes inside Nuke, or edit the lights of an existing one."""

    def __init__(
        self, layers: Sequence[str] = (), group_node: Any | None = None, **kwargs: Any
    ) -> None:
        """Initialize the builder.

        Args:
            layers: The layers ``build_all`` creates branches for.
            group_node: Existing nmix group to edit; a new group when omitted.
            **kwargs: Knob values for the new group node.

        Raises:
            ValueError: If a new group is given no layers, or unusable or
                duplicate ones.
        """
        self.layers = list(layers)
        if group_node is None:
            if not self.layers:
                raise ValueError("at least one layer is required")
            if len(set(self.layers)) != len(self.layers):
                raise ValueError("layer names must be unique")
            for layer_name in self.layers:
                if not VALID_LAYER_PATTERN.fullmatch(layer_name):
                    raise ValueError(f"unsupported layer name: {layer_name!r}")
            kwargs.setdefault("tile_color", GROUP_NODE_TILE_COLOR)
            kwargs.setdefault("name", "Nmix1")
            group_node = _nuke.nodes.Group(**kwargs)
        self.group_node = group_node

    def build_input_graph(self) -> Any:
        """Build the nodes that feed every branch.

        Returns:
            The Remove node that starts the recombined stream.
        """
        input_node = make_internal_node("Input")
        # Every channel is unpremultiplied once here, never per branch
        unpremult_node = make_internal_node(
            "Unpremult",
            inputs=[input_node],
            channels="all",
            ypos=BRANCH_UNPREMULT_Y_OFFSET,
        )
        trunk_node = make_internal_node(
            "Dot",
            prefix="Trunk",
            name="nmix_input",
            inputs=[unpremult_node],
            ypos=BRANCH_TRUNK_Y_OFFSET,
        )
        return make_internal_node(
            "Remove",
            inputs=[trunk_node],
            ypos=BRANCH_Y_OFFSET_START,
            channels="rgba",
        )

    def build_output_graph(self, stream_node: Any) -> Any:
        """Build the nodes after the last branch.

        Args:
            stream_node: The node that ends the recombined stream.

        Returns:
            The output node of the group.
        """
        # The branches replace alpha, so restore the input's before premultiplying
        alpha_node = make_internal_node(
            "Shuffle2",
            name="nmix_alpha",
            inputs=[stream_node, self.group_node.node(INPUT_TRUNK_NAME)],
            in1="alpha",
            out1="alpha",
            fromInput1="{1} B A",
        )
        premult_node = make_internal_node(
            "Premult", name="nmix_output", channels="all", inputs=[alpha_node]
        )
        return make_internal_node("Output", name="nmix_output", inputs=[premult_node])

    def add_layer(self, layer_name: str) -> bool:
        """Add a graded branch and its controls after the existing ones.

        Args:
            layer_name: The name of the layer.

        Returns:
            True after the branch is connected.
        """
        group = self.group_node
        layers = get_layers(group)
        if layers:
            last_trunk = group.node(f"Trunk_{layers[-1]}")
            merge_ypos = (
                group.node(f"Merge2_{layers[-1]}").ypos() + BRANCH_MERGE_Y_PADDING
            )
        else:
            last_trunk = group.node(INPUT_TRUNK_NAME)
            merge_ypos = BRANCH_Y_OFFSET_START + BRANCH_MERGE_Y_PADDING
        xpos = last_trunk.xpos() - DOT_X_OFFSET + BRANCH_X_PADDING

        # The layer is unknown to the script until a render containing it is read
        if layer_name not in _nuke.layers():
            _nuke.Layer(
                layer_name,
                [f"{layer_name}.{channel}" for channel in ("red", "green", "blue")],
            )

        with group:
            self._add_backdrop(layer_name=layer_name, xpos=xpos, merge_ypos=merge_ypos)
            branch_node = make_internal_node(
                "Dot",
                prefix="Trunk",
                name=layer_name,
                inputs=[last_trunk],
                xpos=xpos,
                ypos=BRANCH_TRUNK_Y_OFFSET,
            )
            for node_index, (class_name, node_kwargs) in enumerate(
                BRANCH_TEMPLATE.items(), start=1
            ):
                branch_node = make_internal_node(
                    class_name,
                    **populate_kwargs(node_kwargs, {"layer_name": layer_name}),
                    name=layer_name,
                    inputs=[branch_node],
                    xpos=xpos,
                    ypos=BRANCH_TRUNK_Y_OFFSET + BRANCH_NODE_Y_PADDING * node_index,
                )
            self._merge_branch(
                layer_name=layer_name,
                branch_node=branch_node,
                xpos=xpos,
                ypos=merge_ypos,
            )

        output_ypos = merge_ypos + BRANCH_OUTPUT_Y_OFFSET
        for index, node_name in enumerate(OUTPUT_NODE_NAMES):
            group.node(node_name).setXYpos(0, output_ypos + 50 * index)
        add_layer_controls(group=group, layer=layer_name)
        set_layers(group=group, layers=[*layers, layer_name])
        return True

    def _add_backdrop(self, layer_name: str, xpos: int, merge_ypos: int) -> Any:
        """Add a labelled backdrop from a branch's first dot down to its last.

        Args:
            layer_name: The name of the layer.
            xpos: Horizontal position of the branch.
            merge_ypos: Vertical position of the branch's merge.

        Returns:
            The created backdrop.
        """
        top = BRANCH_TRUNK_Y_OFFSET - BACKDROP_TOP_PADDING
        bottom = merge_ypos + BRANCH_NODE_Y_PADDING + BACKDROP_BOTTOM_PADDING
        return make_internal_node(
            "BackdropNode",
            prefix="Backdrop",
            name=layer_name,
            label=layer_name,
            note_font_size=24,
            tile_color=BACKDROP_TILE_COLOR,
            xpos=xpos - BACKDROP_X_PADDING,
            ypos=top,
            bdwidth=NODE_WIDTH + 2 * BACKDROP_X_PADDING,
            bdheight=bottom - top,
        )

    def _merge_branch(
        self, layer_name: str, branch_node: Any, xpos: int, ypos: int
    ) -> bool:
        """Add a branch to the stream and shuffle the graded layer back in.

        Args:
            layer_name: The name of the layer.
            branch_node: The last node of the branch.
            xpos: Horizontal position of the branch.
            ypos: Vertical position of the merge.

        Returns:
            True after the stream is reconnected.
        """
        alpha_node = self.group_node.node(OUTPUT_NODE_NAMES[0])
        merge_dot_node = make_internal_node(
            "Dot",
            prefix="MergeDot",
            name=layer_name,
            inputs=[branch_node],
            xpos=xpos,
            ypos=ypos,
        )
        shuffle_dot_node = make_internal_node(
            "Dot",
            prefix="ShuffleDot",
            name=layer_name,
            inputs=[merge_dot_node],
            xpos=xpos,
            ypos=ypos + BRANCH_NODE_Y_PADDING,
        )
        merge_node = make_internal_node(
            "Merge2",
            name=layer_name,
            operation="plus",
            inputs=[alpha_node.input(0), merge_dot_node],
            ypos=ypos,
        )
        shuffle_back_node = make_internal_node(
            "Shuffle2",
            prefix="ShuffleBack",
            name=layer_name,
            out1=layer_name,
            fromInput1="{1} B A",
            inputs=[merge_node, shuffle_dot_node],
            ypos=ypos + BRANCH_NODE_Y_PADDING,
        )
        alpha_node.setInput(0, shuffle_back_node)
        return True

    def remove_layer(self, layer_name: str) -> bool:
        """Remove a branch and its controls, reconnecting the nodes around it.

        Args:
            layer_name: The name of the layer.

        Returns:
            True after the branch is removed.

        Raises:
            ValueError: If it is the only layer, or its nodes were renamed or deleted.
        """
        group = self.group_node
        layers = get_layers(group)
        if layers == [layer_name]:
            raise ValueError("the last layer cannot be removed")
        nodes = {
            prefix: group.node(f"{prefix}_{layer_name}")
            for prefix in ("Trunk", "MergeDot", "ShuffleDot", "Merge2", "ShuffleBack")
        }
        missing = [prefix for prefix, node in nodes.items() if node is None]
        if missing:
            raise ValueError(f"{layer_name} is missing nodes: {', '.join(missing)}")

        # Walk the branch so nodes the artist added to it are removed as well
        removed = {node.name(): node for node in nodes.values()}
        branch_node = nodes["MergeDot"].input(0)
        while branch_node is not None and branch_node.name() not in removed:
            removed[branch_node.name()] = branch_node
            branch_node = branch_node.input(0)
        if branch_node is None:
            raise ValueError(f"the {layer_name} branch is disconnected")

        # Nodes built before backdrops were added do not have one
        backdrop_node = group.node(f"Backdrop_{layer_name}")
        if backdrop_node is not None:
            removed[backdrop_node.name()] = backdrop_node

        replacements = {
            nodes["Trunk"].name(): nodes["Trunk"].input(0),
            nodes["ShuffleBack"].name(): nodes["Merge2"].input(0),
        }
        for node in group.nodes():
            if node.name() in removed:
                continue
            for index in range(node.inputs()):
                source = node.input(index)
                if source is not None and source.name() in replacements:
                    node.setInput(index, replacements[source.name()])

        set_layers(group=group, layers=[name for name in layers if name != layer_name])
        remove_layer_controls(group=group, layer=layer_name)
        for node in removed.values():
            _nuke.delete(node)
        return True

    def build_all(self) -> Any:
        """Build all the graphs for the nmix group nodes.

        Returns:
            The finished group node.
        """
        add_group_controls(self.group_node)
        with self.group_node:
            self.build_output_graph(stream_node=self.build_input_graph())
        for layer_name in self.layers:
            self.add_layer(layer_name)
        self.group_node["show_group_view"].setValue(True)
        return self.group_node
