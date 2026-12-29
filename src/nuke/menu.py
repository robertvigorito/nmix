"""Nuke menu registration for nmix."""

import nuke
from nmix.constants import LIGHT_COUNTS


def add_menu_commands() -> bool:
    """Register the commands that create nmix nodes.

    Returns:
        True after the commands have been registered.
    """
    menu = nuke.menu("Nodes")
    for path, use_exposure in (
        ("wgid/nmix", False),
        ("wgid/nmix/With exposure", True),
    ):
        menu.addCommand(
            f"{path}/Auto from AOVs",
            f"import nmix.create; nmix.create.create_auto({use_exposure})",
        )
        menu.addCommand(
            f"{path}/Select AOVs...",
            f"import nmix.create; nmix.create.create_from_aovs({use_exposure})",
        )
        for count in LIGHT_COUNTS:
            menu.addCommand(
                f"{path}/{count} lights",
                f"import nmix.create; "
                f"nmix.create.create_prebuilt({count}, use_exposure={use_exposure})",
            )
    return True


add_menu_commands()
