#!/usr/bin/env python3
"""Repository invariants for the Switch-only Yu-Gi-Oh! Forbidden Memories port.

Stdlib only. Run from anywhere inside the repository.

    python tools/agent/rules_check.py
    python tools/agent/rules_check.py --staged
    python tools/agent/rules_check.py --ci --json

Exit codes: 0 = no failures, 1 = at least one failure.
Warnings do not fail unless --strict is passed.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Iterable, List, Optional, Sequence, Tuple

ROOT = Path(__file__).resolve().parents[2]

sys.path.insert(0, str(ROOT / "tools" / "agent"))
from versioning import (  # noqa: E402
    LEGACY_TAG_RE,
    TAG_RE,
    parse as parse_version_tag,
    problems as version_problems,
    read_base as read_version_base,
)

FORBIDDEN_PREFIXES = ("game/", "tmp/", "dist/", ".ecc/")
FORBIDDEN_SUFFIXES = {
    "bin",
    "cue",
    "iso",
    "chd",
    "pbp",
    "mcr",
    "mcd",
    "srm",
    "gme",
    "mcs",
    "psv",
    "ecm",
}
BINARY_SUFFIXES = {
    "png",
    "jpg",
    "jpeg",
    "gif",
    "webp",
    "ico",
    "zip",
    "gz",
    "xz",
    "7z",
    "pdf",
    "o",
    "a",
    "so",
    "dll",
    "exe",
    "nro",
    "nso",
    "elf",
    "bin",
    "pak",
    "woff",
    "woff2",
    "ttf",
    "otf",
}
MAX_SCAN_BYTES = 1024 * 1024
LARGE_WARN_BYTES = 5 * 1024 * 1024
LARGE_FAIL_BYTES = 20 * 1024 * 1024

REQUIRED_FILES = [
    "AGENTS.md",
    "CLAUDE.md",
    "CONTRIBUTING.md",
    "SECURITY.md",
    ".gitattributes",
    ".gitignore",
    ".opencode/opencode.json",
    ".opencode/skills/switch-port/SKILL.md",
    ".opencode/skills/switch-release/SKILL.md",
    ".opencode/skills/c-review/SKILL.md",
    ".opencode/skills/evidence-verify/SKILL.md",
    "docs/agent/README.md",
    "docs/agent/ECC-SKILL-MAP.md",
    "docs/agent/commit-template.txt",
    "docs/agent/rules/00-product-invariants.md",
    "docs/agent/rules/10-verification.md",
    "docs/agent/rules/30-c-and-memory.md",
    "docs/agent/rules/40-security-legal.md",
    "docs/agent/rules/50-release.md",
    "docs/adr/README.md",
    "docs/adr/0008-switch-only-repository.md",
    "docs/product/quality-bar.md",
    "docs/product/roadmap.md",
    "tools/agent/rules_check.py",
    "tools/agent/preflight.py",
    "tools/agent/verify.py",
    "tools/agent/release_gates.py",
    "tools/agent/release_preflight.py",
    "tools/agent/tests/test_release_gates.py",
    "tools/agent/tests/test_release_preflight.py",
    "tools/agent/setup_repo.py",
    "tools/switch/build.py",
    "tools/switch/build_switch.py",
    "tools/switch/package_switch.py",
    "tools/switch/test_package.py",
    ".githooks/pre-commit",
    ".githooks/commit-msg",
    ".githooks/pre-push",
    ".github/workflows/switch-release.yml",
    ".github/workflows/agent-rules.yml",
]

# The repository is Switch-only: these PC/upstream surfaces must not return.
REMOVED_SURFACES = [
    "tests/pc",
    "tools/pc",
    "tools/project",
    "tools/ida",
    "tools/trace",
    "tools/bootstrap",
    "tools/maspsx_bugs",
    "examples",
    "Makefile",
    "build-pc.sh",
    "play.sh",
    "play.bat",
    ".github/workflows/pc-build.yml",
    ".github/workflows/pc-release.yml",
    ".github/workflows/matching-build.yml",
    ".github/workflows/metadata.yml",
    ".github/workflows/overlay-build.yml",
    ".github/workflows/switch-sync-upstream.yml",
]

SECRET_PATTERNS: Sequence[Tuple[str, re.Pattern]] = (
    ("github-token", re.compile(r"\bgh[pousr]_[A-Za-z0-9]{36,}\b")),
    ("github-fine-grained-token", re.compile(r"\bgithub_pat_[A-Za-z0-9_]{20,}\b")),
    (
        "private-key",
        re.compile(r"-----BEGIN (?:RSA |EC |OPENSSH |DSA )?PRIVATE KEY-----"),
    ),
)

# --------------------------------------------------------------------------
# Pure helpers (unit-tested)
# --------------------------------------------------------------------------


def normalize_path(path: str) -> str:
    normalized = path.replace("\\", "/")
    while normalized.startswith("./"):
        normalized = normalized[2:]
    return normalized.lstrip("/")


def is_forbidden_path(path: str) -> Optional[str]:
    """Return a human-readable reason when a tracked path must not exist."""
    normalized = normalize_path(path)
    for prefix in FORBIDDEN_PREFIXES:
        if normalized == prefix.rstrip("/") or normalized.startswith(prefix):
            return "must not be tracked: %s" % prefix
    suffix = normalized.rsplit(".", 1)[-1].lower() if "." in normalized else ""
    if suffix in FORBIDDEN_SUFFIXES:
        return "retail-game file type .%s must not be tracked" % suffix
    return None


def scan_text_for_secrets(text: str) -> List[Tuple[int, str]]:
    """Return (line_number, kind) for high-confidence secret shapes."""
    findings: List[Tuple[int, str]] = []
    for number, line in enumerate(text.splitlines(), start=1):
        for kind, pattern in SECRET_PATTERNS:
            if pattern.search(line):
                findings.append((number, kind))
    return findings


def release_kind(tag: str) -> Optional[str]:
    """The tag's kind: "release", "beta" or "dev", or None when it is not a
    current release tag (legacy vX.Y.Z-switch.N tags included)."""
    parsed = parse_version_tag(tag)
    return parsed.kind if parsed else None


def valid_release_tag(tag: str) -> bool:
    return parse_version_tag(tag) is not None


def parse_attributes(text: str) -> List[Tuple[str, List[str]]]:
    """Parse .gitattributes into (pattern, attributes) pairs."""
    entries: List[Tuple[str, List[str]]] = []
    for raw in text.splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        parts = line.split()
        if len(parts) >= 2:
            entries.append((parts[0], parts[1:]))
    return entries


def has_attribute(entries: Iterable[Tuple[str, List[str]]], pattern: str, attr: str) -> bool:
    for entry_pattern, attributes in entries:
        if entry_pattern == pattern and attr in attributes:
            return True
    return False


def mod_manifest_has_code(manifest: dict) -> bool:
    return "library" in manifest or "libraries" in manifest


# --------------------------------------------------------------------------
# Git access
# --------------------------------------------------------------------------


def git(*args: str) -> str:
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
        raise RuntimeError(
            "git %s failed: %s" % (" ".join(args), completed.stderr.strip())
        )
    return completed.stdout


def tracked_files() -> List[str]:
    output = git("ls-files", "-z")
    return [item for item in output.split("\0") if item]


def staged_files() -> List[str]:
    output = git("diff", "--cached", "--name-only", "-z", "--diff-filter=ACMR")
    return [item for item in output.split("\0") if item]


def git_config(key: str) -> Optional[str]:
    completed = subprocess.run(
        ["git", "config", "--get", key],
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


# --------------------------------------------------------------------------
# Report
# --------------------------------------------------------------------------


@dataclass
class Report:
    checks: List[Tuple[str, str, str]] = field(default_factory=list)

    def add(self, status: str, name: str, detail: str = "") -> None:
        self.checks.append((status, name, detail))

    def passed(self) -> int:
        return sum(1 for status, _, _ in self.checks if status == "PASS")

    def warnings(self) -> int:
        return sum(1 for status, _, _ in self.checks if status == "WARN")

    def failures(self) -> int:
        return sum(1 for status, _, _ in self.checks if status == "FAIL")

    def as_dict(self) -> dict:
        return {
            "ok": self.failures() == 0,
            "passed": self.passed(),
            "warnings": self.warnings(),
            "failures": self.failures(),
            "checks": [
                {"status": status, "name": name, "detail": detail}
                for status, name, detail in self.checks
            ],
        }


# --------------------------------------------------------------------------
# Checks
# --------------------------------------------------------------------------


def check_paths(report: Report, files: Sequence[str]) -> None:
    bad: List[Tuple[str, str]] = []
    for path in files:
        reason = is_forbidden_path(path)
        if reason:
            bad.append((path, reason))
    if bad:
        for path, reason in bad:
            report.add("FAIL", "forbidden path", "%s: %s" % (path, reason))
    else:
        report.add("PASS", "forbidden paths", "%d files checked" % len(files))


def check_large_files(report: Report, files: Sequence[str]) -> None:
    warnings: List[str] = []
    failures: List[str] = []
    for path in files:
        full = ROOT / path
        if not full.is_file():
            continue
        size = full.stat().st_size
        if size > LARGE_FAIL_BYTES:
            failures.append("%s (%.1f MB)" % (path, size / 1024 / 1024))
        elif size > LARGE_WARN_BYTES:
            warnings.append("%s (%.1f MB)" % (path, size / 1024 / 1024))
    if failures:
        report.add("FAIL", "large tracked files", "; ".join(failures[:5]))
    elif warnings:
        report.add("WARN", "large tracked files", "; ".join(warnings[:5]))
    else:
        report.add("PASS", "large tracked files", "none over 5 MB")


def check_secrets(report: Report, files: Sequence[str]) -> None:
    findings: List[str] = []
    for path in files:
        full = ROOT / path
        if not full.is_file():
            continue
        if full.stat().st_size > MAX_SCAN_BYTES:
            continue
        suffix = path.rsplit(".", 1)[-1].lower() if "." in path else ""
        if suffix in BINARY_SUFFIXES:
            continue
        try:
            text = full.read_text(encoding="utf-8", errors="ignore")
        except OSError:
            continue
        for line_number, kind in scan_text_for_secrets(text):
            findings.append("%s:%d (%s)" % (path, line_number, kind))
    if findings:
        report.add("FAIL", "secret scan", "; ".join(findings[:8]))
    else:
        report.add("PASS", "secret scan", "%d text files checked" % len(files))


def check_required(report: Report) -> None:
    missing = [path for path in REQUIRED_FILES if not (ROOT / path).is_file()]
    if missing:
        report.add("FAIL", "required files", ", ".join(missing[:8]))
    else:
        report.add("PASS", "required files", "%d present" % len(REQUIRED_FILES))


def check_gitignore(report: Report) -> None:
    path = ROOT / ".gitignore"
    text = path.read_text(encoding="utf-8", errors="ignore") if path.is_file() else ""
    required = ["/game/", "/tmp/", "/dist/"]
    missing = [entry for entry in required if entry not in text]
    if missing:
        report.add("FAIL", ".gitignore", "missing %s" % ", ".join(missing))
    else:
        report.add("PASS", ".gitignore", "retail and build output ignored")


def check_attributes(report: Report) -> None:
    path = ROOT / ".gitattributes"
    if not path.is_file():
        report.add("FAIL", ".gitattributes", "missing")
        return
    entries = parse_attributes(path.read_text(encoding="utf-8", errors="ignore"))
    inherited = [
        pattern
        for pattern, attributes in entries
        if any(attribute.startswith("merge=") for attribute in attributes)
    ]
    if inherited:
        report.add(
            "FAIL",
            ".gitattributes",
            "fork merge attributes must not return: %s" % ", ".join(inherited),
        )
    else:
        report.add("PASS", ".gitattributes", "no fork merge attributes")


def check_switch_only_surface(report: Report) -> None:
    present = [path for path in REMOVED_SURFACES if (ROOT / path).exists()]
    if present:
        report.add("FAIL", "Switch-only surface", "PC/upstream paths returned: %s" % ", ".join(present))
    else:
        report.add("PASS", "Switch-only surface", "%d PC/upstream paths absent" % len(REMOVED_SURFACES))


def check_hooks_path(report: Report, ci: bool) -> None:
    if ci:
        report.add("PASS", "hooks path", "skipped in CI")
        return
    value = git_config("core.hooksPath")
    if value and normalize_path(value).rstrip("/") == ".githooks":
        report.add("PASS", "hooks path", ".githooks")
    else:
        report.add(
            "WARN",
            "hooks path",
            "core.hooksPath is %r; run python tools/agent/setup_repo.py" % value,
        )


def check_mods(report: Report) -> None:
    mods_dir = ROOT / "mods"
    if not mods_dir.is_dir():
        report.add("FAIL", "built-in mods", "mods/ missing")
        return
    problems: List[str] = []
    code_mods = 0
    for directory in sorted(mods_dir.iterdir()):
        if not directory.is_dir():
            continue
        sources = list(directory.rglob("*.c")) + list(directory.rglob("*.cpp"))
        if not sources:
            continue
        code_mods += 1
        manifest = directory / "mod.json"
        if not manifest.is_file():
            problems.append("%s: code without mod.json" % directory.name)
            continue
        try:
            data = json.loads(manifest.read_text(encoding="utf-8"))
        except (OSError, ValueError) as error:
            problems.append("%s: invalid mod.json (%s)" % (directory.name, error))
            continue
        if not mod_manifest_has_code(data):
            problems.append("%s: code mod without library/libraries" % directory.name)
    if problems:
        report.add("FAIL", "built-in mods", "; ".join(problems))
    else:
        report.add("PASS", "built-in mods", "%d code mods have manifests" % code_mods)


def check_workflows(report: Report) -> None:
    workflow_dir = ROOT / ".github" / "workflows"
    if not workflow_dir.is_dir():
        report.add("FAIL", "workflows", ".github/workflows missing")
        return

    problems: List[str] = []
    for path in sorted(workflow_dir.glob("*.yml")):
        text = path.read_text(encoding="utf-8", errors="ignore")
        if "pull_request_target" in text:
            problems.append("%s uses pull_request_target" % path.name)
        if "write-all" in text:
            problems.append("%s uses write-all" % path.name)

    release = workflow_dir / "switch-release.yml"
    if release.is_file():
        text = release.read_text(encoding="utf-8", errors="ignore")
        # ADR 0005: releases are built on the pinned ubuntu-24.04 toolchain.
        if "runs-on: ubuntu-24.04" not in text:
            problems.append("switch-release.yml does not build releases on ubuntu-24.04")
        if "tools/switch/build.py" not in text:
            problems.append("switch-release.yml does not use tools/switch/build.py")
        if "tools/switch/package_switch.py" not in text:
            problems.append("switch-release.yml does not package the Switch build")
        if "tools/switch/test_package.py" not in text:
            problems.append("switch-release.yml does not smoke-test the package")

    if problems:
        report.add("FAIL", "workflows", "; ".join(problems))
    else:
        report.add("PASS", "workflows", "permissions and Switch build look sane")


def check_tag(report: Report, explicit: Optional[str]) -> None:
    tag = explicit
    if not tag:
        if os.environ.get("GITHUB_REF_TYPE") == "tag":
            tag = os.environ.get("GITHUB_REF_NAME")
    if not tag:
        report.add("PASS", "release tag", "no tag context")
        return
    base = read_version_base(ROOT)
    found = version_problems(tag, base)
    if found:
        report.add("FAIL", "release tag", "; ".join(found))
    else:
        report.add("PASS", "release tag", "%s (base %s)" % (tag, base))


# --------------------------------------------------------------------------
# CLI
# --------------------------------------------------------------------------


def run(args: argparse.Namespace) -> int:
    report = Report()
    files = staged_files() if args.staged else tracked_files()

    if not files:
        report.add("PASS", "file list", "no files to check")
    else:
        check_paths(report, files)
        check_large_files(report, files)
        check_secrets(report, files)

    if args.staged:
        check_hooks_path(report, ci=args.ci)
    else:
        check_required(report)
        check_gitignore(report)
        check_attributes(report)
        check_switch_only_surface(report)
        check_mods(report)
        check_workflows(report)
        check_hooks_path(report, ci=args.ci)
        check_tag(report, args.tag)

    payload = report.as_dict()
    if args.json:
        print(json.dumps(payload, indent=2))
    elif not args.quiet:
        print("Repository rules")
        print("=" * 16)
        for status, name, detail in report.checks:
            line = "%-4s %s" % (status, name)
            if detail:
                line += ": " + detail
            print(line)
        print()
        print(
            "%d passed, %d warnings, %d failures"
            % (report.passed(), report.warnings(), report.failures())
        )

    failures = report.failures()
    if args.strict:
        failures += report.warnings()
    return 1 if failures else 0


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--staged", action="store_true", help="check staged files only")
    parser.add_argument("--ci", action="store_true", help="skip local clone configuration checks")
    parser.add_argument("--json", action="store_true", help="machine-readable output")
    parser.add_argument("--quiet", action="store_true", help="print nothing unless --json")
    parser.add_argument("--strict", action="store_true", help="treat warnings as failures")
    parser.add_argument("--tag", help="validate this release tag")
    args = parser.parse_args(argv)

    try:
        return run(args)
    except RuntimeError as error:
        print("rules_check: %s" % error, file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
