#!/usr/bin/env python3
"""Build the Nintendo Switch homebrew.

This is the repository's only game build. It forwards its arguments to
build_switch.py; there is no --target, because the Switch is the only target.

    MEMORIES_VERSION=v0.3.0-switch.1 python3 tools/switch/build.py
    python3 tools/switch/package_switch.py --version v0.3.0-switch.1

The result is tmp/switch/memories.nro. Linux and macOS Apple Silicon are the
supported build hosts; on Windows use WSL2 or the ubuntu-24.04 CI workflow.
"""

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def main():
    command = [sys.executable, str(Path(__file__).with_name("build_switch.py")), *sys.argv[1:]]
    return subprocess.run(command, cwd=ROOT).returncode


if __name__ == "__main__":
    raise SystemExit(main())
