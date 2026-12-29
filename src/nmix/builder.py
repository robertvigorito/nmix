"""Build the group nodes based off the layers provided."""

import nuke as _nuke

INTERNAL_NODE_TILE_COLOR = 255
GROUP_NODE_TILE_COLOR = 65535


BRANCH_Y_OFFSET_START = 1500
BRANCH_Y_PADDING = 100
BRANCH_X_PADDING = 550
BRANCH_PREMULT_Y_OFFSET = 100
BRANCH_OUTPUT_Y_OFFSET = 300

BRANCH_TEMPLATE = {
    "Shuffle2": {"in1": "{layer_name}"},
    "Grade": {},
    "Saturation": {},
}


def make_internal_node(class_name: str, **kwargs):
    """Create an internal node of the given class name with the provided keyword arguments with the defined tile color
    for looks and appeal.

    Args:
        class_name (str): The class name of the internal node to create.
        **kwargs: Additional keyword arguments to pass to the node creation.

    Returns:
        nuke.Node: The created internal node.
    """
    kwargs.setdefault("xpos", 0)
    kwargs.setdefault("ypos", 0)
    # Handle the offset if the node is a dot
    if class_name == "Dot" and kwargs.get("xpos") is not None:
        kwargs["xpos"] += 34
    if class_name == "Dot" and kwargs.get("ypos") is not None:
        kwargs["ypos"] += 3
    if "name" in kwargs and kwargs["name"] is not None:
        kwargs["name"] = f"{class_name}_{kwargs['name']}"

    node = getattr(_nuke.nodes, class_name)(tile_color=INTERNAL_NODE_TILE_COLOR, **kwargs)
    return node


def populate_kwargs(node_kwargs: dict, local_kwargs: dict) -> dict:
    """Populate the node keyword arguments with local values.

    Args:
        node_kwargs (dict): The template keyword arguments for the node.
        local_kwargs (dict): The local keyword arguments to fill in the template.

    Returns:
        dict: The populated keyword arguments.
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
    """Build the nmix group nodes inside Nuke."""

    def __init__(self, layers: list[str], **kwargs) -> None:
        """Initialize the builder.

        Args:
            layers (list[str]): The list of layers to build the group nodes for.
        """
        kwargs.setdefault("tile_color", GROUP_NODE_TILE_COLOR)
        kwargs.setdefault("name", "Nmix1")
        self.group_node = _nuke.nodes.Group(**kwargs)
        self.layers = layers
        self.last_node = None
        self.input_history: list = []
        self.group_history: list = []
        self.output_history: list = []

    def build_input_graph(self):
        """Build the input graph for the nmix group nodes.

        Returns:
            list[nuke.Node]: The last node in the input graph (the input group dot).
        """
        input_node = make_internal_node("Input", xpos=0, ypos=0)
        premult_node = make_internal_node(
            "Premult",
            inputs=[input_node],
            channels="all",
            ypos=BRANCH_PREMULT_Y_OFFSET,
            xpos=0,
        )
        input_group_dot = make_internal_node("Dot", inputs=[premult_node], ypos=200, xpos=0)
        remove_node = make_internal_node(
            "Remove",
            inputs=[input_group_dot],
            ypos=BRANCH_Y_OFFSET_START,
            xpos=0,
            channels="rgba",
        )
        self.input_history.extend([input_node, premult_node, input_group_dot, remove_node])

        return self.input_history

    def build_output_graph(self):
        """Build the output graph for the nmix group nodes.

        Returns:
            list[nuke.Node]: The last node in the output graph (the output node of the group).
        """
        # Create the premult node for the group
        ypos = BRANCH_Y_OFFSET_START + (50 * len(self.layers)) + BRANCH_OUTPUT_Y_OFFSET
        last_node = self.group_history[-1] if self.group_history else None
        premult_node = make_internal_node("Premult", channels="all", inputs=[last_node], ypos=ypos)

        # Create the output node for the group
        output_node = make_internal_node("Output", inputs=[premult_node], ypos=ypos + 100)

        self.output_history = [premult_node, output_node]
        return self.output_history

    def _post_internal_graph(self, layer_name, layer_index, last_node=None):
        """
        Post-process the internal graph for a specific layer.

        Args:
            layer_name (str): The name of the layer.
            layer_index (int): The index of the layer.
        """
        xpos = BRANCH_X_PADDING * layer_index
        ypos = BRANCH_Y_OFFSET_START + (50 * layer_index)

        merge_dot_node = make_internal_node("Dot", inputs=[self.group_history[-1]], ypos=ypos, xpos=xpos)
        shuffle_dot_node = make_internal_node("Dot", inputs=[merge_dot_node], ypos=ypos + 25, xpos=xpos)

        # Create the shuffle node and merge it with the previous nodes.
        merge_inputs = [last_node, merge_dot_node]
        merge_node = make_internal_node("Merge2", operation="plus", ypos=ypos, inputs=merge_inputs, name=layer_name)

        shuffle_inputs = [merge_node, shuffle_dot_node]
        merge_node = make_internal_node(
            "Shuffle2", out1=layer_name, fromInput1="{1} B A", ypos=ypos + 25, inputs=shuffle_inputs, name=layer_name
        )
        self.group_history.extend([shuffle_dot_node, merge_node])
        return merge_node

    def build_internal_graph(self):
        """Build the internal graph for the nmix group nodes."""

        branch_dot_node = template_last_node = last_node = None

        for layer_index, layer_name in enumerate(self.layers, start=1):
            xpos = BRANCH_X_PADDING * layer_index
            inputs = [branch_dot_node or self.input_history[-2]]
            branch_dot_node = template_last_node = make_internal_node("Dot", inputs=inputs, ypos=200, xpos=xpos)

            # Loop over the nodes defined in the branch template for the current layer.
            for node_index, (node_name, node_kwargs) in enumerate(BRANCH_TEMPLATE.items(), start=1):
                # Reform kwargs
                node_class_name = node_name.split("_")[0]
                populated_kwargs = populate_kwargs(node_kwargs, {"layer_name": layer_name})
                xpos = BRANCH_X_PADDING * layer_index

                template_last_node = make_internal_node(
                    node_class_name,
                    **populated_kwargs,
                    xpos=xpos,
                    ypos=200 + (25 * node_index),
                    inputs=[template_last_node],
                    name=layer_name,
                )

                self.group_history.append(template_last_node)

            # Post-process the internal graph for the current layer - create merge and shuffle nodes
            last_node = self._post_internal_graph(layer_name, layer_index, last_node or self.input_history[-1])

        return True

    def build_all(self):
        """Build all the graphs for the nmix group nodes."""
        with self.group_node:
            self.build_input_graph()
            self.build_internal_graph()
            self.build_output_graph()

        self.group_node["show_group_view"].setValue(True)

    def build_as_group_node(self):
        """Build the nmix group node as a single node."""


layers = ["C_LS0", "C_LS1", "C_LS2", "C_LS3"]

for node in _nuke.allNodes("Group"):
    if node.name() == "NmixNew":
        _nuke.delete(node)

builder = NmixGroupBuilder(layers, name="NmixNew")
builder.build_all()

_nuke.show(builder.group_node)
