"""Nuke menu registration for nmix."""

import nuke
from nmix.create import PREBUILT_LIGHT_COUNTS


def add_menu_commands() -> bool:
    """Register the commands that create nmix nodes.

    Returns:
        True after the commands have been registered.
    """
    menu = nuke.menu("Nodes")
    menu.addCommand(
        "wgid/nmix/Select AOVs...", "import nmix.create; nmix.create.create_from_aovs()"
    )
    for count in PREBUILT_LIGHT_COUNTS:
        menu.addCommand(
            f"wgid/nmix/{count} lights",
            f"import nmix.create; nmix.create.create_prebuilt({count})",
        )
    return True


add_menu_commands()
