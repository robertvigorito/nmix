"""Nuke menu registration for nmix."""

import nuke


def add_menu_command() -> bool:
    """Register the command that creates an nmix Group from the selection.

    Args:
        menu_name: Name of the menu command to create under the Nodes menu.

    Returns:
        True after the command has been registered.
    """
    menu = nuke.menu("Nodes")
    menu.addCommand("wgid/nmix/LightMix", "import nmix.nuke.builder; nmix.nuke.builder.create_from_selection()")
    menu.addCommand("wgid/nmix/nmix_light20", "import nmix.nuke.builder; nmix.nuke.builder.create_gizmo()")
    return True


add_menu_command()
