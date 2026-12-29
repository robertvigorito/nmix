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
