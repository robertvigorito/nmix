# nmix

`nmix` is a self-contained Nuke tool for rebuilding a beauty image from
light-render channels and regrading those channels independently.

## Development with uv

The pure-Python portion supports Python 3.10 and newer. Install the locked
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

The supported runtime node is a Nuke `Group` named `nmix`. It reads the
channels from a selected rendered input and builds a reconstruction graph
inside the Group.

1. Make sure the rendered input contains the current lightMix channel schema. The default preset expects `diffMulti0` through `diffMulti19`, `specMulti0` through `specMulti19`, and the supporting layers `diffCol`, `diffDir`, `diffInd`, `emission`, `subsurface`, `specDir`, `specInd`, and `leftovers`.
2. Select the rendered input node in Nuke.
3. Run the following from Nuke's Script Editor:

```python
from nmix.nuke.builder import create_from_selection

create_from_selection()
```

4. Connect the resulting `nmix` Group to the downstream comp, then open the Group to inspect the generated reconstruction nodes.

The same operation can be registered on Nuke's Nodes menu during startup:

```python
import nuke

from nmix.nuke.adapter import install_menu

install_menu(nuke)
```

Then select the rendered input and choose `nmix` from the Nodes menu.

## Gizmo artifact

The checked-in 20-light artifact is `src/gizmos/nmix_light20.gizmo`. Add its
directory to Nuke's plugin path when installing the artifact manually:

```python
nuke.pluginAddPath("/path/to/nmix/src/gizmos")
```

The runtime Group workflow above is the reference implementation. The gizmo
uses the self-contained `nmix` widget module and requires the repository's
`src` directory to be available on Nuke's Python path.

## Current implementation status

The typed channel model, reconstruction plan, current schema, and initial Nuke
Group construction are implemented. The old MPC/Tessa publishing workflow is
not part of the replacement tool. Nuke itself is required to exercise the
runtime node; the pure model and reconstruction tests can run without Nuke.
