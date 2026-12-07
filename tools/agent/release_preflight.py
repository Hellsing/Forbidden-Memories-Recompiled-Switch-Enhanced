#!/usr/bin/env python3
"""One report for every release gate, on this machine, now.

    python tools/agent/release_preflight.py --version v0.3.0-switch.3
    python tools/agent/release_preflight.py --version v0.3.0-switch.2 --audit
    python tools/agent/release_preflight.py --version v0.3.0-switch.3 \\
        --notes tmp/notes.md --console-record tmp/console.json

Every gate is PASS, FAIL or NOT PERFORMED. A gate this machine cannot
evaluate is NOT PERFORMED and says what it needs; it never becomes a pass.
The exit code says which happened:

    0  every gate passed
    1  at least one gate failed
    2  nothing failed, but evidence is missing

The tool is read-only: it runs verify.py and test_package.py, reads dist/
and git metadata, and writes one report under .ecc/reports/. It never
builds, tags, pushes or publishes. A console pass is only ever a record
supplied by a human; this tool cannot and does not perform one.
"""

from __future__ import annotations

import argparse
import json
import sys
import zipfile
from dataclasses import asdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable, Dict, List, Optional, Sequence, Tuple

sys.path.insert(0, str(Path(__file__).resolve().parent))
import release_gates as gates  # noqa: E402
from rules_check import is_forbidden_path  # noqa: E402
from verify import run as run_command  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
REPORT_DIR = ROOT / ".ecc" / "reports"
NAME = "yfm-redecomp"

PackageRunner = Callable[[str, Path], Tuple[str, str]]


# --------------------------------------------------------------------------
# Artifacts
# --------------------------------------------------------------------------


def artifact_paths(version: str, dist: Path) -> Tuple[Path, Path]:
    """The names package_switch.py writes, confirmed against published assets."""
    base = "%s-%s-switch" % (NAME, version)
    return dist / ("%s.nro" % base), dist / ("%s.zip" % base)


def nro_embeds_version(blob: bytes, version: str) -> bool:
    """True when Memories_Version is the tag, not just Memories_BuildIdentity.

    build_switch.py emits both as C strings: the version is `"<tag>"` and the
    identity is `"<tag> (<revision>)"`. Requiring a NUL after the tag reads the
    version only; matching the identity alone would pass a build whose
    version string is empty.
    """
    if not version:
        return False
    return version.encode("utf-8") + b"\x00" in blob


def inspect_archive(path: Path) -> List[str]:
    with zipfile.ZipFile(path) as bundle:
        return gates.zip_name_problems(bundle.namelist())


def package_status_from_output(output: str, returncode: int) -> Tuple[str, str]:
    if returncode == 0:
        return gates.PASS, "package smoke test passed"
    lines = [line.strip() for line in output.splitlines() if line.strip()]
    failures = [line for line in lines if line.startswith("FAIL")]
    if failures:
        return gates.FAIL, "; ".join(failures[:4])
    tail = " / ".join(lines[-3:])
    return gates.FAIL, "test_package.py exited %d%s" % (returncode, ": " + tail if tail else "")


def run_test_package(version: str, dist: Path) -> Tuple[str, str]:
    completed = run_command(
        [
            sys.executable,
            "tools/switch/test_package.py",
            "--version",
            version,
            "--dist",
            str(dist),
        ]
    )
    output = (completed.stdout or "") + (completed.stderr or "")
    return package_status_from_output(output, completed.returncode)


def collect_package(
    version: str,
    dist: Path,
    runner: Optional[PackageRunner] = None,
) -> Tuple[str, str]:
    nro, archive = artifact_paths(version, dist)
    missing = [path.name for path in (nro, archive) if not path.is_file()]
    if missing:
        return (
            gates.NOT_PERFORMED,
            "dist/ has no %s" % ", ".join(missing),
        )
    return (runner or run_test_package)(version, dist)


# --------------------------------------------------------------------------
# Inputs
# --------------------------------------------------------------------------


def read_console_record(path: Optional[Path]) -> Tuple[Optional[Dict[str, str]], str]:
    if path is None:
        return None, ""
    if not path.is_file():
        return None, "%s not found" % path
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as error:
        return None, "%s is not valid JSON (%s)" % (path.name, error)
    if not isinstance(data, dict):
        return None, "%s must be a JSON object" % path.name
    return {str(key): str(value) for key, value in data.items()}, ""


def read_notes(path: Optional[Path]) -> str:
    if path is None or not path.is_file():
        return ""
    return path.read_text(encoding="utf-8", errors="replace")


def verify_steps_from_report(payload: Dict) -> List[Tuple[str, str, str]]:
    steps = payload.get("steps")
    if not isinstance(steps, list):
        raise ValueError("verify report has no step list")
    return [
        (str(step.get("name", "")), str(step.get("status", "")), str(step.get("detail", "")))
        for step in steps
        if isinstance(step, dict)
    ]


def forbidden_staged(paths: Sequence[str]) -> List[str]:
    return [path for path in paths if is_forbidden_path(path)]


# --------------------------------------------------------------------------
# Collectors
# --------------------------------------------------------------------------


def git(*args: str) -> str:
    completed = run_command(["git", *args])
    return completed.stdout.strip() if completed.returncode == 0 else ""


def collect_git() -> Dict[str, object]:
    status = git("status", "--porcelain")
    staged = [line for line in git("diff", "--cached", "--name-only").splitlines() if line]
    return {
        "branch": git("rev-parse", "--abbrev-ref", "HEAD"),
        "head": git("rev-parse", "HEAD"),
        "tree_clean": status == "",
        "staged_forbidden": forbidden_staged(staged),
    }


def collect_verify(enabled: bool) -> Tuple[str, List[Tuple[str, str, str]]]:
    if not enabled:
        return "skipped by --no-verify", []
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    path = REPORT_DIR / ("release-verify-%s.json" % stamp)
    REPORT_DIR.mkdir(parents=True, exist_ok=True)
    completed = run_command(
        [sys.executable, "tools/agent/verify.py", "--report-json", str(path)]
    )
    if completed.returncode not in (0, 1):
        return "verify.py exited %d" % completed.returncode, []
    if not path.is_file():
        return "verify.py wrote no report", []
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
        return "", verify_steps_from_report(payload)
    except (OSError, ValueError) as error:
        return "verify report is unreadable (%s)" % error, []


def build_facts(args: argparse.Namespace) -> gates.Facts:
    version = args.version
    tag_commit = git("rev-list", "-n", "1", version) if version else ""
    tag_exists = bool(tag_commit)
    expected = args.at or (tag_commit if args.audit else git("rev-parse", "HEAD"))

    verify_error, verify_steps = collect_verify(not args.no_verify)

    nro, archive = artifact_paths(version, args.dist)
    nro_detail = ""
    matches = False
    if nro.is_file():
        matches = nro_embeds_version(nro.read_bytes(), version)
        nro_detail = (
            "Memories_Version is %s" % version
            if matches
            else "Memories_Version is not %s" % version
        )

    package_status, package_detail = collect_package(version, args.dist)

    archive_problems: List[str] = []
    if archive.is_file():
        try:
            archive_problems = inspect_archive(archive)
        except (OSError, zipfile.BadZipFile) as error:
            archive_problems = ["archive is unreadable (%s)" % error]
    if archive_problems:
        package_status = gates.FAIL
        package_detail = "; ".join(archive_problems[:4])

    console, console_error = read_console_record(args.console_record)
    repository = collect_git()

    return gates.Facts(
        tag=version,
        branch=str(repository["branch"]),
        head=str(repository["head"]),
        expected_commit=expected,
        tree_clean=bool(repository["tree_clean"]),
        staged_forbidden=repository["staged_forbidden"],  # type: ignore[arg-type]
        existing_tags=tuple(git("tag", "-l").splitlines()),
        tag_exists=tag_exists,
        tag_commit=tag_commit,
        audit=args.audit,
        verify_error=verify_error,
        verify_steps=tuple(verify_steps),
        package_status=package_status,
        package_detail=package_detail,
        nro_path=str(nro) if nro.is_file() else "",
        nro_version_matches=matches,
        nro_detail=nro_detail,
        console=console,
        console_error=console_error,
        notes_text=read_notes(args.notes),
    )


# --------------------------------------------------------------------------
# Report
# --------------------------------------------------------------------------


def write_report(
    result: Sequence[gates.Gate],
    facts: gates.Facts,
    overall: str,
    code: int,
    path: Optional[Path],
) -> Path:
    REPORT_DIR.mkdir(parents=True, exist_ok=True)
    if path is None:
        stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
        path = REPORT_DIR / ("release-preflight-%s-%s.json" % (facts.tag, stamp))
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "tool": "release_preflight",
        "version": facts.tag,
        "audit": facts.audit,
        "commit": facts.expected_commit,
        "branch": facts.branch,
        "timestamp": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "overall": overall,
        "exit_code": code,
        "gates": [asdict(gate) for gate in result],
        "blocking": [gate.id for gate in gates.blocking(result)],
    }
    path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    return path


def print_report(result: Sequence[gates.Gate], overall: str, code: int, path: Path) -> None:
    print("RELEASE PREFLIGHT")
    print("=================")
    for gate in result:
        line = "%-13s %s %-10s" % (gate.status, gate.id, gate.title)
        detail = gate.detail or gate.needs
        if detail:
            line += " — " + detail
        print(line)
    print()

    blocked = gates.blocking(result)
    if blocked:
        print("Overall: %s (exit %d) — %d gate(s) not passing" % (overall, code, len(blocked)))
        for gate in blocked:
            print("  %s %s: %s" % (gate.id, gate.title, gate.needs or gate.detail))
    else:
        print("Overall: PASS — every gate passed on this machine.")
    try:
        shown = path.relative_to(ROOT).as_posix()
    except ValueError:
        shown = str(path)
    print("Report:  %s" % shown)


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        description="One PASS / FAIL / NOT PERFORMED report for a release.",
    )
    parser.add_argument("--version", required=True, help="the release tag, as in v0.3.0-switch.3")
    parser.add_argument("--audit", action="store_true", help="the tag already exists; check it")
    parser.add_argument("--at", default="", help="the commit the tag should point at")
    parser.add_argument("--dist", type=Path, default=ROOT / "dist", help="where the artifacts are")
    parser.add_argument("--notes", type=Path, help="release notes for this version")
    parser.add_argument("--console-record", type=Path, help="console-acceptance JSON")
    parser.add_argument("--json", type=Path, help="write the report here")
    parser.add_argument("--no-verify", action="store_true", help="do not run verify.py")
    args = parser.parse_args(argv)

    facts = build_facts(args)
    result = gates.evaluate_all(facts)
    overall, code = gates.evaluate(result)
    path = write_report(result, facts, overall, code, args.json)
    print_report(result, overall, code, path)
    return code


if __name__ == "__main__":
    sys.exit(main())
