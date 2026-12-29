# nmix

`nmix` is a self-contained Nuke tool for rebuilding a beauty image from
light-render channels and regrading those channels independently.

## Development with uv

Install the locked
development environment and run the checks with:

```bash
uv sync
uv run ruff format --check .
uv run ruff check .
uv run pytest
```

Nuke is a studio runtime and is deliberately not installed from PyPI. Nuke
integration modules are imported only when executed inside Nuke.

## Development with Rez

Resolve the repository as a Rez package and expose its `src` directory. The
package requires the studio `qt-6` package and uses `uv` for builds:

```bash
rez-env nmix
```

Build through Rez from the repository root:

```bash
rez-build -i
```

The Rez build backend runs `uv build` and writes the Python distributions to
`dist/`. The build environment must be able to resolve the package's Rez
requirements, including `qt-6`, `nuke`, and the `uv` build requirement.

The Rez definition keeps Python package metadata and development dependencies
in `pyproject.toml`; Rez supplies Qt 6, the uv build tool, the studio runtime
environment, and Nuke command integration. The package does not require a Rez
`python` family because Nuke supplies the interpreter in production.

## Build and install

Build the Python distribution with uv:

```bash
uv build
```

The wheel and source archive are written to `dist/`. Install the wheel into
the Python environment used by Nuke, or expose the checkout through Rez:

```bash
rez-env nmix -- nuke
```

The Rez package sets `NMIX_ROOT` and adds `src` to `PYTHONPATH`. If you are
not using Rez, add the checkout's `src` directory to Nuke's Python path in
your `menu.py` or `init.py`:

```python
import sys

sys.path.insert(0, "/path/to/nmix/src")
```

## Create and use the node

nmix creates a Nuke `Group` that splits a render into its light AOVs, grades
each one, and adds them back together. The commands are under `wgid/nmix` in
the Nodes menu. Select the render first.

- **2 lights** to **20 lights**, in steps of two, use the layers `C_LS0`,
  `C_LS1` and so on.
- **Select AOVs...** lists the RGB layers of the selected node. Layers named
  `C_LS<number>` are ticked at the start.

The output is the sum of the chosen lights only. Anything in the beauty that is
not in those layers is not added back.

### Lights tab

Each light has one column. Click a row name to change every light, or drag
across buttons to change several rows or lights at once.

- **edit** shows or hides the light's grading knobs. It is on by default.
- **solo** shows only that light. One light can be soloed at a time.
- **mute** removes the light from the result.
- **graded** turns the grades on or off. It is amber when they were changed and
  crossed out when they are off.

Right-click a light to jump to its nodes inside the group, reset its grades, or
expand and collapse its grading knobs or those of every light.
Solo and mute change the beauty only; the graded light layers are still passed
downstream.

### Changing lights and presets

These have no buttons yet. Select the nmix node and use the Script Editor:

```python
from pathlib import Path

import nuke
from nmix.create import update_lights
from nmix.presets import load_preset, save_preset

node = nuke.selectedNode()
update_lights(node)                          # choose which lights the node has
save_preset(node, Path("/tmp/grades.json"))  # store the grades as JSON
load_preset(node, Path("/tmp/grades.json"))  # apply them to matching lights
```

Nodes you added inside a removed light's branch are deleted with it.

Grading, solo and mute use Nuke links and expressions, so rendering does not
need nmix to be installed.

## Preview without Nuke

```bash
uv run python tools/preview_table.py 4
```

## Archived code

`archive/` holds the earlier builders, widgets, tests and `nmix_light20.gizmo`
until testing in Nuke is complete. It is not packaged and nothing imports it.
