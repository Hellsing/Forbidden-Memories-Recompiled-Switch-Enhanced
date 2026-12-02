#!/usr/bin/env python3
"""Preflight for the Switch fork.

Reports what this machine can verify, what it cannot, and the next action.
Stdlib only. Exit code 1 only when a required check fails.

    python tools/agent/preflight.py
    python tools/agent/preflight.py --ci
"""

from __future__ import annotations

import argparse
import os
import platform
import shutil
import subprocess
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import List, Optional, Sequence, Tuple

ROOT = Path(__file__).resolve().parents[2]


@dataclass
class Report:
    checks: List[Tuple[str, str, str]] = field(default_factory=list)

    def add(self, status: str, name: str, detail: str = "") -> None:
        self.checks.append((status, name, detail))

    def failures(self) -> int:
        return sum(1 for status, _, _ in self.checks if status == "FAIL")

    def warnings(self) -> int:
        return sum(1 for status, _, _ in self.checks if status == "WARN")


def git(*args: str) -> Optional[str]:
    completed = subprocess.run(
        ["git", *args],
        cwd=str(ROOT),
        check=False,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    if completed.returncode != 0:
        return None
    value = completed.stdout.strip()
    return value or None


def check_python(report: Report) -> None:
    version = ".".join(str(part) for part in sys.version_info[:3])
    if sys.version_info >= (3, 9):
        report.add("PASS", "python", version)
    else:
        report.add("FAIL", "python", "%s is older than 3.9" % version)


def check_repository(report: Report) -> None:
    if not (ROOT / ".git").exists():
        report.add("FAIL", "git repository", "run from a clone, not an archive")
        return
    root = git("rev-parse", "--show-toplevel")
    if not root:
        report.add("FAIL", "git repository", "git rev-parse failed")
        return
    if Path(root).resolve() != ROOT.resolve():
        report.add("FAIL", "git repository", "unexpected top level %s" % root)
        return
    branch = git("rev-parse", "--abbrev-ref", "HEAD") or "(detached)"
    report.add("PASS", "git repository", "branch %s" % branch)


def check_remote(report: Report, name: str, expected: str) -> None:
    url = git("remote", "get-url", name)
    if not url:
        report.add("FAIL", "remote %s" % name, "missing; expected %s" % expected)
        return
    normalized = url.replace(".git", "").rstrip("/")
    if expected.replace(".git", "").rstrip("/") in normalized:
        report.add("PASS", "remote %s" % name, url)
    else:
        report.add("WARN", "remote %s" % name, "%s (expected %s)" % (url, expected))


def check_config(report: Report) -> None:
    driver = git("config", "--get", "merge.ours.driver")
    if driver:
        report.add("PASS", "merge driver", driver)
    else:
        report.add("WARN", "merge driver", "unset; run python tools/agent/setup_repo.py")

    hooks = git("config", "--get", "core.hooksPath")
    if hooks and hooks.replace("\\", "/").rstrip("/") == ".githooks":
        report.add("PASS", "git hooks", hooks)
    else:
        report.add("WARN", "git hooks", "%r; run python tools/agent/setup_repo.py" % hooks)

    pull = git("config", "--get", "pull.rebase")
    if pull == "false":
        report.add("PASS", "pull strategy", "merge")
    else:
        report.add("WARN", "pull strategy", "%r; the fork is merge-only" % pull)


def check_files(report: Report) -> None:
    required = [
        "AGENTS.md",
        "tools/agent/rules_check.py",
        "tools/agent/verify.py",
        ".github/workflows/switch-release.yml",
        ".github/workflows/switch-sync-upstream.yml",
    ]
    missing = [path for path in required if not (ROOT / path).is_file()]
    if missing:
        report.add("FAIL", "required tooling", ", ".join(missing))
    else:
        report.add("PASS", "required tooling", "%d files" % len(required))


def check_platform(report: Report) -> Tuple[bool, str]:
    system = platform.system()
    machine = platform.machine()
    report.add("PASS", "platform", "%s %s" % (system, machine))

    if system == "Darwin" and machine in ("arm64", "aarch64"):
        devkit = os.environ.get("DEVKITPRO", "/opt/devkitpro")
        tools = {
            "devkitPro": Path(devkit).is_dir(),
            "pkg-config": shutil.which("pkg-config") is not None,
            "cmake": shutil.which("cmake") is not None,
            "make": shutil.which("make") is not None,
            "python3": shutil.which("python3") is not None,
        }
        missing = [name for name, ok in tools.items() if not ok]
        if missing:
            report.add("WARN", "local Switch build", "missing %s" % ", ".join(missing))
            return False, "%s missing" % ", ".join(missing)
        report.add("PASS", "local Switch build", "devkitPro + toolchain present")
        return True, "ready"

    report.add(
        "WARN",
        "local Switch build",
        "requires macOS Apple Silicon; use the macos-15 workflow",
    )
    return False, "requires macOS Apple Silicon"


def run(args: argparse.Namespace) -> int:
    report = Report()
    check_python(report)
    check_repository(report)
    check_files(report)

    if args.ci:
        report.add("PASS", "remotes", "skipped in CI")
        report.add("PASS", "clone config", "skipped in CI")
        build_ready, build_detail = False, "CI checkout is not a macOS build host"
    else:
        # GitHub resolves the fork's and the upstream's old names, but the
        # clone is configured with the current ones (74ea457fb, 4b3c50a43).
        check_remote(
            report,
            "origin",
            "Hellsing/Yu-Gi-Oh-Forbidden-Memories-Recompiled",
        )
        check_remote(
            report,
            "upstream",
            "krystalgamer/Yu-Gi-Oh-Forbidden-Memories-Recompiled",
        )
        check_config(report)
        build_ready, build_detail = check_platform(report)

    print("Preflight")
    print("=" * 9)
    for status, name, detail in report.checks:
        line = "%-4s %s" % (status, name)
        if detail:
            line += ": " + detail
        print(line)
    print()
    print("Local Switch build: %s" % ("YES" if build_ready else "NO (%s)" % build_detail))
    print("Authoritative build: GitHub Actions macos-15")
    print("Console acceptance: manual on a Switch 1 with Atmosphère")
    print()

    if report.failures():
        print("Next: fix the failures above.")
        return 1

    needs_setup = any(
        status == "WARN" and name in ("merge driver", "git hooks", "pull strategy")
        for status, name, _ in report.checks
    )
    if needs_setup and not args.ci:
        print("Next: python tools/agent/setup_repo.py")
    elif build_ready:
        print("Next: python tools/agent/rules_check.py, then build for Switch.")
    else:
        print("Next: python tools/agent/rules_check.py; use CI for the Switch build.")
    return 0


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--ci", action="store_true", help="skip clone-local checks")
    args = parser.parse_args(argv)
    return run(args)


if __name__ == "__main__":
    sys.exit(main())
