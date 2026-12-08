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
    3  the tool itself could not run (not a release verdict)

The tool is read-only: it runs verify.py and test_package.py, reads dist/
and git metadata, and writes one report under .ecc/reports/. It never
builds, tags, pushes or publishes. A console pass is only ever a record
supplied by a human; this tool cannot and does not perform one.
"""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
import zipfile
from dataclasses import asdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable, Dict, List, Optional, Sequence, Tuple

sys.path.insert(0, str(Path(__file__).resolve().parent))
import release_gates as gates  # noqa: E402
import versioning  # noqa: E402
from rules_check import is_forbidden_path  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
from verify import run as run_command  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
REPORT_DIR = ROOT / ".ecc" / "reports"
NAME = "yfm-redecomp"

PackageRunner = Callable[[str, Path], Tuple[str, str]]


# --------------------------------------------------------------------------
# Process and git
# --------------------------------------------------------------------------


def execute(cmd: Sequence[str]) -> subprocess.CompletedProcess:
    """Run a command; a missing executable is a result, not a crash."""
    try:
        return run_command(cmd)
    except OSError as error:
        return subprocess.CompletedProcess(
            list(cmd), 127, "", "cannot run %s: %s" % (cmd[0], error)
        )


def git(*args: str) -> Optional[str]:
    """stdout on success, None on failure. Never "" for both."""
    completed = execute(["git", *args])
    if completed.returncode != 0:
        return None
    return completed.stdout.strip()


def tail(text: str, lines: int = 3) -> str:
    return " / ".join(line.strip() for line in (text or "").strip().splitlines()[-lines:])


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


def nro_embeds_identity(blob: bytes, version: str, commit: str) -> bool:
    """The .nro was built from this commit, not merely labelled with this tag."""
    if not version or not commit:
        return False
    identity = "%s (%s)" % (version, commit)
    return (
        nro_embeds_version(blob, version)
        and identity.encode("utf-8") + b"\x00" in blob
    )


def inspect_archive(path: Path) -> List[str]:
    problems: List[str] = []
    with zipfile.ZipFile(path) as bundle:
        infos = bundle.infolist()
        problems.extend(gates.zip_name_problems([info.filename for info in infos]))
        for info in infos:
            if (info.external_attr >> 16) & 0o170000 == 0o120000:
                problems.append("symbolic link entry: %s" % info.filename)
    return problems


def package_status_from_output(output: str, returncode: int) -> Tuple[str, str]:
    if returncode == 0:
        return gates.PASS, "package smoke test passed"
    lines = [line.strip() for line in output.splitlines() if line.strip()]
    failures = [line for line in lines if line.startswith("FAIL")]
    if failures:
        return gates.FAIL, "; ".join(failures[:4])
    detail = tail(output)
    return gates.FAIL, "test_package.py exited %d%s" % (returncode, ": " + detail if detail else "")


def run_test_package(version: str, dist: Path) -> Tuple[str, str]:
    completed = execute(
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
        data = json.loads(path.read_text(encoding="utf-8-sig"))
    except (OSError, ValueError) as error:
        return None, "%s is not valid JSON (%s)" % (path.name, error)
    if not isinstance(data, dict):
        return None, "%s must be a JSON object" % path.name
    # A null or nested value is not a recorded field; blank it so the gate
    # reports the field as missing instead of printing "None" as evidence.
    return {
        str(key): value if isinstance(value, str) else ""
        for key, value in data.items()
    }, ""


def read_notes(path: Optional[Path]) -> Tuple[str, str]:
    if path is None:
        return "", ""
    if not path.is_file():
        return "", "%s not found" % path
    try:
        return path.read_text(encoding="utf-8-sig"), ""
    except UnicodeDecodeError as error:
        return "", "%s is not UTF-8 (%s)" % (path.name, error)
    except OSError as error:
        return "", "%s could not be read (%s)" % (path.name, error)


def verify_steps_from_report(payload: Dict) -> List[Tuple[str, str, str]]:
    if not isinstance(payload, dict):
        raise ValueError("verify report is not a JSON object")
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


def collect_git() -> Dict[str, object]:
    status = git("status", "--porcelain")
    staged = git("diff", "--cached", "--name-only")
    branch = git("rev-parse", "--abbrev-ref", "HEAD")
    head = git("rev-parse", "HEAD")

    errors = [
        "git %s failed" % command
        for command, value in (
            ("status --porcelain", status),
            ("diff --cached --name-only", staged),
            ("rev-parse --abbrev-ref HEAD", branch),
            ("rev-parse HEAD", head),
        )
        if value is None
    ]
    return {
        "branch": branch or "",
        "head": head or "",
        # A failed status is not a clean tree.
        "tree_clean": status == "",
        "staged_forbidden": forbidden_staged(staged.splitlines()) if staged else [],
        "error": "; ".join(errors),
    }


def collect_verify(enabled: bool) -> Tuple[str, List[Tuple[str, str, str]]]:
    if not enabled:
        return "skipped by --no-verify", []
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    path = REPORT_DIR / ("release-verify-%s.json" % stamp)
    REPORT_DIR.mkdir(parents=True, exist_ok=True)
    if path.exists():
        path.unlink()
    completed = execute([sys.executable, "tools/agent/verify.py", "--report-json", str(path)])
    if completed.returncode not in (0, 1):
        return "verify.py exited %d: %s" % (completed.returncode, tail(completed.stderr)), []
    if not path.is_file():
        return "verify.py wrote no report", []
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as error:
        return "verify report is unreadable (%s)" % error, []
    if not isinstance(payload, dict):
        return "verify report is not a JSON object", []
    try:
        return "", verify_steps_from_report(payload)
    except ValueError as error:
        return "verify report is unreadable (%s)" % error, []


def build_facts(args: argparse.Namespace) -> gates.Facts:
    version = args.version
    repository = collect_git()
    head = str(repository["head"])
    errors = [str(repository["error"])] if repository["error"] else []

    tags_text = git("tag", "-l")
    if tags_text is None:
        errors.append("git tag -l failed")
        tags_text = ""
    existing_tags = tuple(tags_text.splitlines())

    listed = git("tag", "--list", version) if version else ""
    if listed is None:
        errors.append("git tag --list failed")
        listed = ""
    tag_exists = bool(listed.strip())

    tag_commit = ""
    tag_is_ancestor = False
    if tag_exists:
        resolved = git("rev-list", "-n", "1", version)
        if resolved is None:
            errors.append("git rev-list %s failed" % version)
        else:
            tag_commit = resolved
        ancestor = execute(["git", "merge-base", "--is-ancestor", version, "HEAD"])
        if ancestor.returncode == 0:
            tag_is_ancestor = True
        elif ancestor.returncode != 1:
            errors.append("git merge-base %s failed: %s" % (version, tail(ancestor.stderr)))

    # The tag gate compares against --at, or against HEAD for a new release.
    # Auditing without --at falls back to "the tag is on this history".
    expected = args.at or ("" if args.audit else head)
    # The build identity must name the commit the artifact came from.
    artifact_commit = args.at or (tag_commit if args.audit else head)

    verify_error, verify_steps = collect_verify(not args.no_verify)

    nro, archive = artifact_paths(version, args.dist)
    nro_detail = ""
    matches = False
    if nro.is_file() and artifact_commit:
        try:
            blob = nro.read_bytes()
        except OSError as error:
            nro_detail = "%s could not be read (%s)" % (nro.name, error)
        else:
            matches = nro_embeds_identity(blob, version, artifact_commit)
            nro_detail = (
                "Memories_Version and Memories_BuildIdentity match %s at %s"
                % (version, artifact_commit[:12])
                if matches
                else "the .nro does not embed %s at %s"
                % (version, artifact_commit[:12])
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
    notes_text, notes_error = read_notes(args.notes)

    return gates.Facts(
        tag=version,
        base=versioning.read_base(ROOT) or "",
        branch=str(repository["branch"]),
        head=head,
        expected_commit=expected,
        tree_clean=bool(repository["tree_clean"]),
        staged_forbidden=repository["staged_forbidden"],  # type: ignore[arg-type]
        existing_tags=existing_tags,
        tag_exists=tag_exists,
        tag_commit=tag_commit,
        tag_is_ancestor=tag_is_ancestor,
        audit=args.audit,
        git_error="; ".join(errors),
        verify_error=verify_error,
        verify_steps=tuple(verify_steps),
        package_status=package_status,
        package_detail=package_detail,
        nro_path=str(nro) if nro.is_file() else "",
        artifact_commit=artifact_commit,
        nro_version_matches=matches,
        nro_detail=nro_detail,
        console=console,
        console_error=console_error,
        notes_text=notes_text,
        notes_error=notes_error,
    )


# --------------------------------------------------------------------------
# Report
# --------------------------------------------------------------------------


def safe_name(text: str) -> str:
    """A version string is user input; it must not choose the report path."""
    return re.sub(r"[^A-Za-z0-9._-]", "_", text) or "unvalidated"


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
        path = REPORT_DIR / ("release-preflight-%s-%s.json" % (safe_name(facts.tag), stamp))
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "tool": "release_preflight",
        "version": facts.tag,
        "audit": facts.audit,
        "commit": facts.expected_commit,
        "artifact_commit": facts.artifact_commit,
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


# --------------------------------------------------------------------------
# CLI
# --------------------------------------------------------------------------


def resolve(path: Optional[Path]) -> Optional[Path]:
    if path is None:
        return None
    return path if path.is_absolute() else ROOT / path


def parse_args(argv: Optional[Sequence[str]]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="One PASS / FAIL / NOT PERFORMED report for a release.",
    )
    parser.add_argument("--version", required=True, help="the release tag, as in v0.3.0-switch.3")
    parser.add_argument("--audit", action="store_true", help="the tag already exists; check it")
    parser.add_argument("--at", default="", help="the commit the tag and artifact should match")
    parser.add_argument("--dist", type=Path, default=ROOT / "dist", help="where the artifacts are")
    parser.add_argument("--notes", type=Path, help="release notes for this version")
    parser.add_argument("--console-record", type=Path, help="console-acceptance JSON")
    parser.add_argument("--json", type=Path, help="write the report here")
    parser.add_argument("--no-verify", action="store_true", help="do not run verify.py")
    args = parser.parse_args(argv)
    args.dist = resolve(args.dist)
    args.notes = resolve(args.notes)
    args.console_record = resolve(args.console_record)
    args.json = resolve(args.json)
    return args


def run(args: argparse.Namespace) -> int:
    facts = build_facts(args)
    result = gates.evaluate_all(facts)
    overall, code = gates.evaluate(result)
    path = write_report(result, facts, overall, code, args.json)
    print_report(result, overall, code, path)
    return code


def main(argv: Optional[Sequence[str]] = None) -> int:
    args = parse_args(argv)
    try:
        return run(args)
    except Exception as error:  # the tool failed, not the release
        print("release preflight could not run: %s" % error, file=sys.stderr)
        return 3


if __name__ == "__main__":
    sys.exit(main())
