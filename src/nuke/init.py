"""Nuke startup hook for nmix. Nuke runs this file automatically from the plugin path."""

import nmix.nuke.widgets  # noqa: F401  # Load widgets so gizmo knob scripts can resolve them.
