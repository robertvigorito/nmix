"""Small adapter from pure reconstruction plans to Nuke nodes."""

from typing import Any

import nuke
from nmix.reconstruction import ReconstructionPlan


def _rgb_expressions(layer_names: tuple[str, ...]) -> tuple[str, str, str]:
    """Build RGB expressions for a collection of Nuke layers.

    Args:
        layer_names: Layer names to sum.

    Returns:
        Three expressions for red, green, and blue.
    """
    return tuple(" + ".join(f"{layer}.{channel}" for layer in layer_names) for channel in ("red", "green", "blue"))  # type: ignore[return-value]


def create_group(plan: ReconstructionPlan, name: str = "nmix") -> Any:
    """Create a Nuke Group that executes a reconstruction plan.

    Args:
        plan: Pure reconstruction plan to execute.
        name: Name assigned to the created Group node.

    Returns:
        The created Nuke Group node.
    """
    group = nuke.nodes.Group(name=name, label="NMIX")
    with group:
        previous = nuke.nodes.Input(name="nmix_input")
        for operation in plan.operations:
            if operation.name == "copy_input":
                continue
            expressions = _rgb_expressions(operation.inputs)
            nuke.Layer(
                operation.output,
                [f"{operation.output}.{channel}" for channel in ("red", "green", "blue")],
            )
            previous = nuke.nodes.Expression(
                channel0=f"{operation.output}.red",
                channel1=f"{operation.output}.green",
                channel2=f"{operation.output}.blue",
                expr0=expressions[0],
                expr1=expressions[1],
                expr2=expressions[2],
                inputs=[previous],
                label=operation.output.upper(),
            )
        nuke.nodes.Output(inputs=[previous])
    return group


def build_group(plan: ReconstructionPlan, name: str = "nmix") -> Any:
    """Load Nuke and create a Group from a reconstruction plan.

    Args:
        plan: Pure reconstruction plan to execute.
        name: Name assigned to the created Group node.

    Returns:
        The created Nuke Group node.
    """
    return create_group(plan, name=name)


def install_menu(menu_name: str = "nmix") -> bool:
    """Register the nmix menu in a Nuke runtime.

    Args:
        menu_name: Name of the menu to create or reuse.

    Returns:
        True after the menu command has been registered.
    """
    menu = nuke.menu("Nodes")
    menu.addCommand(menu_name, "import nmix.nuke.builder; nmix.nuke.builder.create_from_selection()")
    return True
