#!/usr/bin/env python3
"""Run the verification phases that this machine supports.

Never turns an unrun phase into a pass. Writes a JSON report under
.ecc/reports/ and prints an evidence-style summary.

The native step is platform-aware: on Windows it runs the repository's own
gate (tools/pc/check_pc_windows.py), so it configures with llvm-mingw instead
of whatever `cmake` happens to be on PATH. The push step is read-only: it
reports unpushed commits and never pushes.

    python tools/agent/verify.py
    python tools/agent/verify.py --cmake
    python tools/agent/verify.py --switch-build   # macOS Apple Silicon only
"""

from __future__ import annotations

import argparse
import json
import os
import platform
import shutil
import subprocess
import sys
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import List, Optional, Sequence

ROOT = Path(__file__).resolve().parents[2]
REPORT_DIR = ROOT / ".ecc" / "reports"


@dataclass
class Step:
    name: str
    status: str
    detail: str = ""
    output: str = ""


@dataclass
class Report:
    steps: List[Step] = field(default_factory=list)
    target: str = "NOT PERFORMED"
    build: str = "NOT PERFORMED"
    commit: str = ""
    branch: str = ""

    def add(self, name: str, status: str, detail: str = "", output: str = "") -> None:
        self.steps.append(Step(name=name, status=status, detail=detail, output=output))

    def failed(self) -> int:
        return sum(1 for step in self.steps if step.status == "FAIL")


def run(cmd: Sequence[str], env: Optional[dict] = None) -> subprocess.CompletedProcess:
    completed = subprocess.run(
        list(cmd),
        cwd=str(ROOT),
        check=False,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        env=env,
    )
    return completed


def tail(text: str, lines: int = 12) -> str:
    return "\n".join(text.strip().splitlines()[-lines:])


def git_value(*args: str) -> str:
    completed = run(["git", *args])
    return completed.stdout.strip() if completed.returncode == 0 else ""


def add_command_step(report: Report, name: str, cmd: Sequence[str], env: Optional[dict] = None) -> None:
    completed = run(cmd, env=env)
    combined = (completed.stdout or "") + (completed.stderr or "")
    if completed.returncode == 0:
        report.add(name, "PASS", "exit 0", tail(combined, 3))
    else:
        report.add(name, "FAIL", "exit %d" % completed.returncode, tail(combined))


def phase_preflight(report: Report) -> None:
    add_command_step(report, "preflight", [sys.executable, "tools/agent/preflight.py"])


def phase_rules(report: Report) -> None:
    add_command_step(report, "rules", [sys.executable, "tools/agent/rules_check.py"])


def phase_unit(report: Report) -> None:
    add_command_step(
        report,
        "agent unit tests",
        [sys.executable, "-m", "unittest", "discover", "-s", "tools/agent/tests"],
    )


def phase_diff(report: Report) -> None:
    completed = run(["git", "diff", "--check"])
    staged = run(["git", "diff", "--cached", "--check"])
    combined = (completed.stdout or "") + (completed.stderr or "") + (staged.stdout or "") + (staged.stderr or "")
    if completed.returncode == 0 and staged.returncode == 0:
        report.add("diff check", "PASS", "no whitespace errors")
    else:
        report.add("diff check", "FAIL", "whitespace errors", tail(combined))


def phase_cmake(report: Report, enabled: bool) -> None:
    if not enabled:
        report.add("native tests", "SKIP", "pass --cmake to enable")
        return
    if platform.system() == "Windows":
        # The repository's own gate: pinned CMake, Ninja, llvm-mingw and the
        # static libraries, so an MSVC `cmake` on PATH cannot be picked.
        completed = run([sys.executable, "tools/pc/check_pc_windows.py"])
        combined = (completed.stdout or "") + (completed.stderr or "")
        skipped = [
            line for line in combined.splitlines() if line.startswith("NOT PERFORMED")
        ]
        if completed.returncode == 0:
            detail = "check_pc_windows exit 0"
            if skipped:
                detail += "; " + "; ".join(skipped)
            report.add("native tests", "PASS", detail, tail(combined, 6))
        else:
            report.add(
                "native tests",
                "FAIL",
                "check_pc_windows exit %d" % completed.returncode,
                tail(combined),
            )
        return
    if not shutil.which("cmake"):
        report.add("native tests", "SKIP", "cmake not found")
        return
    build_dir = "tmp/pc/cmake-test"
    configure = run(["cmake", "-S", ".", "-B", build_dir, "-DBUILD_TESTING=ON"])
    if configure.returncode != 0:
        report.add(
            "native tests",
            "FAIL",
            "configure failed",
            tail((configure.stdout or "") + (configure.stderr or "")),
        )
        return
    build = run(["cmake", "--build", build_dir])
    if build.returncode != 0:
        report.add(
            "native tests",
            "FAIL",
            "build failed",
            tail((build.stdout or "") + (build.stderr or "")),
        )
        return
    test = run(["ctest", "--test-dir", build_dir, "--output-on-failure"])
    if test.returncode == 0:
        report.add("native tests", "PASS", "ctest exit 0", tail(test.stdout, 6))
    else:
        report.add(
            "native tests",
            "FAIL",
            "ctest exit %d" % test.returncode,
            tail((test.stdout or "") + (test.stderr or "")),
        )


def phase_switch_build(report: Report, enabled: bool) -> None:
    if not enabled:
        report.build = "NOT PERFORMED"
        report.add("switch build", "SKIP", "pass --switch-build on macOS Apple Silicon")
        return
    if platform.system() != "Darwin" or platform.machine() not in ("arm64", "aarch64"):
        report.build = "NOT PERFORMED"
        report.add("switch build", "SKIP", "requires macOS Apple Silicon")
        return

    env = dict(os.environ)
    env.setdefault("MEMORIES_VERSION", "dev-local")
    add_command_step(
        report,
        "switch build",
        [sys.executable, "tools/pc/build.py", "--target", "switch"],
        env=env,
    )
    report.build = "PASS" if report.steps[-1].status == "PASS" else "FAIL"


def phase_target(report: Report) -> None:
    report.target = "NOT PERFORMED"
    report.add(
        "console acceptance",
        "SKIP",
        "manual on a Switch 1 with Atmosphère; see the switch-port skill",
    )


def push_state(ahead: int, behind: int, upstream: str) -> tuple:
    """(status, detail) for a branch/upstream comparison.

    Unpushed commits are a WARN, never a FAIL: verify runs before the commit
    as often as after it. The handover rule lives in AGENTS.md 5.5.
    """
    if not upstream:
        return "WARN", "no upstream branch; push -u to set one"
    if ahead and behind:
        return "WARN", "%d unpushed, %d behind %s" % (ahead, behind, upstream)
    if ahead:
        return "WARN", "%d unpushed commit(s) on %s" % (ahead, upstream)
    if behind:
        return "WARN", "%d commit(s) behind %s" % (behind, upstream)
    return "PASS", "up to date with %s" % upstream


def git_count(*args: str) -> int:
    text = git_value(*args)
    return int(text) if text.isdigit() else 0


def phase_push(report: Report) -> None:
    """Read-only: how the working branch compares with its upstream."""
    upstream = git_value("rev-parse", "--abbrev-ref", "--symbolic-full-name", "@{u}")
    if upstream:
        status, detail = push_state(
            git_count("rev-list", "--count", "@{u}..HEAD"),
            git_count("rev-list", "--count", "HEAD..@{u}"),
            upstream,
        )
    else:
        status, detail = push_state(0, 0, "")
    report.add("push", status, detail)


def write_report(report: Report) -> Path:
    REPORT_DIR.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    path = REPORT_DIR / ("verify-%s.json" % stamp)
    payload = {
        "timestamp": stamp,
        "commit": report.commit,
        "branch": report.branch,
        "steps": [asdict(step) for step in report.steps],
        "build": report.build,
        "target": report.target,
    }
    path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    return path


def print_report(report: Report, path: Path) -> None:
    print("VERIFICATION REPORT")
    print("===================")
    print("Commit: %s (%s)" % (report.commit[:12] or "unknown", report.branch or "unknown"))
    print()
    for step in report.steps:
        line = "%-5s %s" % (step.status, step.name)
        if step.detail:
            line += " — " + step.detail
        print(line)
        if step.status == "FAIL" and step.output:
            for output_line in step.output.splitlines():
                print("      " + output_line)
    print()
    print("Build:   %s" % report.build)
    print("Target:  %s" % report.target)
    print("Report:  %s" % path.relative_to(ROOT).as_posix())
    print()
    if report.failed():
        print("Overall: FAIL — fix the failing phases above.")
    elif report.target == "NOT PERFORMED":
        print("Overall: LOCAL PASS / TARGET NOT VERIFIED")
    else:
        print("Overall: PASS")


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cmake", action="store_true", help="configure, build and run CTest")
    parser.add_argument("--switch-build", action="store_true", help="run the Switch build on macOS")
    args = parser.parse_args(argv)

    report = Report(
        commit=git_value("rev-parse", "HEAD"),
        branch=git_value("rev-parse", "--abbrev-ref", "HEAD"),
    )

    phase_preflight(report)
    phase_rules(report)
    phase_unit(report)
    phase_diff(report)
    phase_cmake(report, args.cmake)
    phase_switch_build(report, args.switch_build)
    phase_target(report)
    phase_push(report)

    path = write_report(report)
    print_report(report, path)
    return 1 if report.failed() else 0


if __name__ == "__main__":
    sys.exit(main())
