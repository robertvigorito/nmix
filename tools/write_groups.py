"""Save a ready-made nmix node for every light count, using Nuke's terminal mode.

Usage:
    uv run python tools/write_groups.py [--nuke PATH] [-- EXTRA NUKE ARGUMENTS]

The nodes go to ``src/nuke/groups``. Nuke is started without plugins or user
settings, so only nmix can affect the result. This file runs twice: from the shell,
where it starts Nuke, and then inside that Nuke, where it writes the nodes.
"""

import argparse
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

SOURCE_DIR = Path(__file__).resolve().parents[1] / "src"
# Where the studio installs Nuke, for example Nuke17.1v3/Nuke17.1.exe
INSTALL_DIR = Path("/vfx/wgid/programs")
TIMEOUT_SECONDS = 600


def find_nuke() -> str | None:
    """Find the newest installed Nuke.

    Returns:
        ``NUKE_EXECUTABLE`` when it is set, else the newest studio install, else
        ``nuke`` from the PATH, or None when there is no Nuke.
    """
    if os.environ.get("NUKE_EXECUTABLE"):
        return os.environ["NUKE_EXECUTABLE"]
    installed = [
        path
        for path in INSTALL_DIR.glob("Nuke*/Nuke*")
        if re.fullmatch(r"Nuke[0-9.]+?(\.exe)?", path.name)
    ]
    if installed:
        newest = max(
            installed,
            key=lambda path: [int(n) for n in re.findall("[0-9]+", path.parent.name)],
        )
        return str(newest)
    return shutil.which("nuke")


def main(argv: list[str]) -> int:
    """Start Nuke on this file and check that it saved every node.

    Args:
        argv: Command-line arguments, without the program name.

    Returns:
        Process exit status.
    """
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--nuke", default=find_nuke(), help="Nuke program to run")
    parser.add_argument(
        "nuke_args", nargs="*", help="extra Nuke arguments, after --, such as -- --nc"
    )
    arguments = parser.parse_args(argv)
    if arguments.nuke is None:
        parser.error("Nuke was not found; pass its path with --nuke")

    from nmix.constants import LIGHT_COUNTS, PREBUILT_DIR

    script = str(Path(__file__).resolve())
    # A Windows Nuke started from WSL needs a Windows path
    if arguments.nuke.endswith(".exe") and shutil.which("wslpath"):
        script = subprocess.check_output(["wslpath", "-w", script], text=True).strip()
    command = [arguments.nuke, "--safe", *arguments.nuke_args, "-t", script]

    # Nuke can exit with 0 after a failure, so compare the files instead
    before = {path: path.stat().st_mtime_ns for path in PREBUILT_DIR.glob("*.nk")}
    print("Running", *command, flush=True)
    try:
        status = subprocess.run(command, timeout=TIMEOUT_SECONDS).returncode
    except (OSError, subprocess.TimeoutExpired) as error:
        print(f"Could not run Nuke: {error}", file=sys.stderr)
        return 1
    written = [
        path
        for path in sorted(PREBUILT_DIR.glob("*.nk"))
        if path.stat().st_size and path.stat().st_mtime_ns != before.get(path)
    ]
    for path in written:
        print(path)
    if status or len(written) != len(LIGHT_COUNTS):
        print(
            f"Failed: Nuke exited with {status} and saved {len(written)} of "
            f"{len(LIGHT_COUNTS)} nodes",
            file=sys.stderr,
        )
        return 1
    print(f"Saved {len(written)} nodes to {PREBUILT_DIR}")
    return 0


if __name__ == "__main__":
    # Nuke's Python always has this module loaded
    if "nuke" in sys.modules:
        sys.path.insert(0, str(SOURCE_DIR))
        from nmix.prebuilt import write_prebuilt

        write_prebuilt()
    else:
        raise SystemExit(main(sys.argv[1:]))
