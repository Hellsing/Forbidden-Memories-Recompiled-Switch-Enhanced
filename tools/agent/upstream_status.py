#!/usr/bin/env python3
"""Report upstream drift without changing anything.

    python tools/agent/upstream_status.py
    python tools/agent/upstream_status.py --no-fetch
    python tools/agent/upstream_status.py --exit-code

Exit code 1 with --exit-code when the latest stable upstream release has no
-switch.N tag in this clone.
"""

from __future__ import annotations

import argparse
import re
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List, Optional, Sequence, Tuple

ROOT = Path(__file__).resolve().parents[2]
UPSTREAM = "upstream"

STABLE_RE = re.compile(r"^v(\d+)\.(\d+)\.(\d+)$")
SWITCH_RE = re.compile(r"^v(\d+)\.(\d+)\.(\d+)-switch\.(\d+)$")


@dataclass(frozen=True)
class Stable:
    tag: str
    version: Tuple[int, int, int]


@dataclass(frozen=True)
class Switch:
    tag: str
    version: Tuple[int, int, int]
    build: int


def parse_stable(tag: str) -> Optional[Stable]:
    match = STABLE_RE.match(tag)
    if not match:
        return None
    return Stable(tag, tuple(int(part) for part in match.groups()))  # type: ignore[arg-type]


def parse_switch(tag: str) -> Optional[Switch]:
    match = SWITCH_RE.match(tag)
    if not match:
        return None
    major, minor, patch, build = (int(part) for part in match.groups())
    return Switch(tag, (major, minor, patch), build)


def git(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        ["git", *args],
        cwd=str(ROOT),
        check=False,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )


def tags() -> List[str]:
    completed = git("tag", "--list")
    if completed.returncode != 0:
        return []
    return [line.strip() for line in completed.stdout.splitlines() if line.strip()]


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--no-fetch", action="store_true", help="do not contact the upstream")
    parser.add_argument("--exit-code", action="store_true", help="fail when upstream is ahead")
    args = parser.parse_args(argv)

    remote = git("remote", "get-url", UPSTREAM)
    if remote.returncode != 0:
        print(
            "upstream_status: no '%s' remote. Run python tools/agent/setup_repo.py."
            % UPSTREAM,
            file=sys.stderr,
        )
        return 2

    if not args.no_fetch:
        fetched = git("fetch", "--tags", "--prune", UPSTREAM)
        if fetched.returncode != 0:
            print(
                "upstream_status: fetch failed: %s"
                % (fetched.stderr.strip() or "unknown error"),
                file=sys.stderr,
            )
            return 2

    stable_tags = [parsed for parsed in (parse_stable(tag) for tag in tags()) if parsed]
    switch_tags = [parsed for parsed in (parse_switch(tag) for tag in tags()) if parsed]

    if not stable_tags:
        print("No upstream stable tags found. Fetch with: git fetch --tags upstream")
        return 2

    latest = max(stable_tags, key=lambda item: item.version)
    by_base: Dict[Tuple[int, int, int], List[Switch]] = {}
    for switch in switch_tags:
        by_base.setdefault(switch.version, []).append(switch)

    released = sorted(by_base.get(latest.version, []), key=lambda item: item.build)
    print("Upstream (krystalgamer): latest stable %s" % latest.tag)
    if released:
        print("Fork: %s (base %s)" % (released[-1].tag, latest.tag))
        print("Status: UP TO DATE for the latest upstream release")
        next_tag = "v%d.%d.%d-switch.%d" % (*latest.version, released[-1].build + 1)
        print("Next Switch-only fix: %s" % next_tag)
        behind = False
    else:
        known = max(switch_tags, key=lambda item: (item.version, item.build), default=None)
        if known:
            print("Fork: %s (base v%d.%d.%d)" % (known.tag, *known.version))
        else:
            print("Fork: no -switch.* tags found")
        print("Status: BEHIND — %s has no -switch.N tag" % latest.tag)
        print("Next release: %s-switch.1" % latest.tag)
        behind = True

    newer = [item for item in stable_tags if item.version > latest.version]
    if newer:
        print("Note: %d newer stable tag(s) exist locally but were not selected." % len(newer))

    if args.exit_code and behind:
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
