#!/usr/bin/env python3
"""Configure this clone for the fork's git workflow.

Idempotent. Changes only local git config and, if missing, the `upstream`
remote. Never touches tracked files, history, tags or remotes other than
upstream.

    python tools/agent/setup_repo.py
    python tools/agent/setup_repo.py --check
"""

from __future__ import annotations

import argparse
import os
import subprocess
import sys
from pathlib import Path
from typing import Dict, List, Optional, Sequence, Tuple

ROOT = Path(__file__).resolve().parents[2]
UPSTREAM_URL = "https://github.com/krystalgamer/Yu-Gi-Oh-Forbidden-Memories-Recompiled.git"

CONFIG: Dict[str, str] = {
    "core.hooksPath": ".githooks",
    "core.autocrlf": "false",
    "merge.ours.driver": "true",
    "rerere.enabled": "true",
    "pull.rebase": "false",
    "fetch.prune": "true",
    "commit.template": str(ROOT / "docs/agent/commit-template.txt"),
}

HOOKS = ("pre-commit", "commit-msg", "pre-push")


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


def get(key: str) -> Optional[str]:
    completed = git("config", "--local", "--get", key)
    if completed.returncode != 0:
        return None
    value = completed.stdout.strip()
    return value or None


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="report without changing anything")
    args = parser.parse_args(argv)

    if not (ROOT / ".git").exists():
        print("setup_repo: not a git clone", file=sys.stderr)
        return 2

    missing: List[Tuple[str, str]] = []
    print("Git configuration")
    print("=================")
    for key, expected in CONFIG.items():
        current = get(key)
        if current == expected:
            print("PASS  %s = %s" % (key, current))
            continue
        missing.append((key, expected))
        print("WARN  %s = %r (want %r)" % (key, current, expected))

    remote = git("remote", "get-url", "upstream")
    if remote.returncode == 0:
        print("PASS  remote upstream = %s" % remote.stdout.strip())
    else:
        missing.append(("remote.upstream", UPSTREAM_URL))
        print("WARN  remote upstream is missing")

    if args.check:
        print()
        if missing:
            print("Next: python tools/agent/setup_repo.py")
            return 1
        print("Clone is configured.")
        return 0

    for key, expected in missing:
        if key == "remote.upstream":
            added = git("remote", "add", "upstream", expected)
            if added.returncode != 0:
                print("FAIL  could not add upstream: %s" % added.stderr.strip(), file=sys.stderr)
                return 1
            print("SET   remote upstream = %s" % expected)
        else:
            changed = git("config", "--local", key, expected)
            if changed.returncode != 0:
                print("FAIL  could not set %s: %s" % (key, changed.stderr.strip()), file=sys.stderr)
                return 1
            print("SET   %s = %s" % (key, expected))

    if os.name != "nt":
        for hook in HOOKS:
            path = ROOT / ".githooks" / hook
            if path.is_file():
                path.chmod(path.stat().st_mode | 0o111)

    print()
    print("Next:")
    print("  python tools/agent/preflight.py")
    print("  python tools/agent/rules_check.py")
    print("  python -m unittest discover -s tools/agent/tests")
    return 0


if __name__ == "__main__":
    sys.exit(main())
