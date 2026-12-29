"""Names, defaults and layout values shared by the nmix modules.

Colors and styles are kept with the widgets in ``nmix.qt_widgets``.
"""

import re
from pathlib import Path
from typing import Final

# --- Layer names ---

LAYERS_KNOB: Final[str] = "nmix_layers"
# Light layers are this followed by a number. Run `make groups` after changing it.
LIGHT_PREFIX: Final[str] = "LS"
LIGHT_PATTERN: Final[re.Pattern[str]] = re.compile(rf"{re.escape(LIGHT_PREFIX)}[0-9]+")
# Knob names and expressions are built from layer names, so they must be identifiers.
VALID_LAYER_PATTERN: Final[re.Pattern[str]] = re.compile(r"[A-Za-z_][A-Za-z0-9_]*")
WORKING_LAYERS: Final[frozenset[str]] = frozenset({"rgb", "rgba", "alpha"})

# --- Grading controls ---

# Exposure cannot express zero, so a zero gain becomes this many stops: black in effect
MIN_STOPS: Final[float] = -20.0
# Controls linked to an internal node: (node prefix, knob on it, default value).
GRADE_KNOBS: Final[dict[str, tuple[str, str, float]]] = {
    "multiply": ("Grade", "multiply", 1.0),
    "offset": ("Grade", "add", 0.0),
    "gamma": ("Grade", "gamma", 1.0),
    "saturation": ("Saturation", "saturation", 1.0),
}
GRADES: Final[dict[str, float]] = {"gain": 1.0} | {
    control: default for control, (_, _, default) in GRADE_KNOBS.items()
}
SWITCHES: Final[tuple[str, ...]] = ("use_exposure", "cc_disable", "mute", "solo")

# --- Knobs and the scripts stored on nodes ---

TABLE_KNOB: Final[str] = "nmix_table"
SOLO_ACTIVE_KNOB: Final[str] = "nmix_solo_active"
GRADE_FILE_KNOB: Final[str] = "nmix_grade_file"
NEW_LIGHTS_KNOB: Final[str] = "nmix_add_new_lights"
# Both scripts are saved with the nodes, so moving what they import breaks old scenes
TABLE_COMMAND: Final[str] = (
    "__import__('nmix.qt_widgets.tabs', fromlist=['tabs']).LightMixTabWidget()"
)
# This one must also stay silent where nmix is not installed
KNOB_CHANGED_SCRIPT: Final[str] = """\
try:
    from nmix.callbacks import knob_changed
except ImportError:
    pass
else:
    knob_changed()
"""

# --- Node graph layout and names ---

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

# --- Ready-made nodes ---

LIGHT_COUNTS: Final[tuple[int, ...]] = tuple(range(2, 21, 2))
# Beside menu.py: one level above the package in a checkout, two in the Rez package
_GROUP_DIRS = [parent / "nuke" / "groups" for parent in Path(__file__).parents[1:3]]
PREBUILT_DIR: Final[Path] = next(filter(Path.is_dir, _GROUP_DIRS), _GROUP_DIRS[0])

# --- Exported grade files ---

PRESET_FORMAT: Final[str] = "nmix"
PRESET_VERSION: Final[int] = 1
