#!/usr/bin/env python3
"""Pure release-gate logic for tools/agent/release_preflight.py.

No git, no network, no filesystem. Everything here is a function of `Facts`,
so the "a missing check never becomes a pass" rule is testable without a
release build, a console or a network.

The tag grammar is shared with rules_check rather than redefined: one
definition of what a release tag is, used by both tools.
"""

from __future__ import annotations

import sys
from dataclasses import dataclass
from pathlib import Path, PurePosixPath
from typing import Dict, Iterable, List, Optional, Sequence, Tuple

sys.path.insert(0, str(Path(__file__).resolve().parent))
from rules_check import TAG_RE  # noqa: E402

PASS = "PASS"
FAIL = "FAIL"
NOT_PERFORMED = "NOT PERFORMED"
STATUSES = (PASS, FAIL, NOT_PERFORMED)

# The phases verify.py must actually run for a release. The optional phases
# (native tests, switch build, console) are reported separately.
CORE_STEPS = ("preflight", "rules", "agent unit tests", "diff check")

# What a console-acceptance record must say. See 50-release.md.
CONSOLE_FIELDS = (
    "firmware",
    "atmosphere",
    "install_method",
    "resolution",
    "build_id",
    "result",
)


@dataclass(frozen=True)
class Gate:
    """One release gate.

    A gate is never silently skipped: a non-pass either explains its failure
    in `detail` or names what is missing in `needs`.
    """

    id: str
    title: str
    status: str
    detail: str = ""
    evidence: str = ""
    needs: str = ""

    def __post_init__(self) -> None:
        if self.status not in STATUSES:
            raise ValueError("%s: unknown gate status %r" % (self.id, self.status))
        if self.status == FAIL and not self.detail:
            raise ValueError("%s: a failing gate must say why" % self.id)
        if self.status == NOT_PERFORMED and not self.needs:
            raise ValueError("%s: a not-performed gate must name what is needed" % self.id)


@dataclass(frozen=True)
class Tag:
    text: str
    base: str
    family: str
    number: int


@dataclass
class Facts:
    """Everything the gates are allowed to know, collected by the caller."""

    tag: str = ""
    branch: str = ""
    head: str = ""
    expected_commit: str = ""
    tree_clean: bool = False
    staged_forbidden: Sequence[str] = ()
    existing_tags: Sequence[str] = ()
    tag_exists: bool = False
    tag_commit: str = ""
    audit: bool = False
    verify_error: str = ""
    verify_steps: Sequence[Tuple[str, str, str]] = ()
    package_status: str = NOT_PERFORMED
    package_detail: str = ""
    nro_path: str = ""
    nro_version_matches: bool = False
    nro_detail: str = ""
    console: Optional[Dict[str, str]] = None
    console_error: str = ""
    notes_text: str = ""


# --------------------------------------------------------------------------
# Tags
# --------------------------------------------------------------------------


def parse_tag(text: str) -> Optional[Tag]:
    match = TAG_RE.match(text or "")
    if not match:
        return None
    number = int(match.group(5))
    if number < 1:
        return None
    return Tag(
        text=text,
        base="v%s.%s.%s" % (match.group(1), match.group(2), match.group(3)),
        family=match.group(4),
        number=number,
    )


def next_number(tags: Iterable[str], family: str, base: str) -> int:
    """The next free N for this family and base, starting at 1."""
    highest = 0
    for text in tags:
        parsed = parse_tag(text)
        if parsed and parsed.family == family and parsed.base == base:
            highest = max(highest, parsed.number)
    return highest + 1


def next_tag(tags: Iterable[str], family: str, base: str) -> str:
    return "%s-%s.%d" % (base, family, next_number(tags, family, base))


# --------------------------------------------------------------------------
# ZIP names
# --------------------------------------------------------------------------


def zip_name_problems(names: Iterable[str]) -> List[str]:
    """Names that would escape the SD-card root or confuse Windows.

    test_package.py checks what is inside the archive; this checks that the
    archive cannot write outside the directory it is unpacked into.
    """
    problems: List[str] = []
    for name in names:
        if "\\" in name:
            problems.append("backslash path: %s" % name)
            continue
        path = PurePosixPath(name)
        if name.startswith("/") or path.is_absolute():
            problems.append("absolute path: %s" % name)
        elif ".." in path.parts:
            problems.append("parent-directory escape: %s" % name)
        elif len(name) > 1 and name[1] == ":":
            problems.append("drive-letter path: %s" % name)
    return problems


# --------------------------------------------------------------------------
# Console record
# --------------------------------------------------------------------------


def console_record_problems(record: Dict[str, str]) -> List[str]:
    return [
        field
        for field in CONSOLE_FIELDS
        if not str(record.get(field, "")).strip()
    ]


# --------------------------------------------------------------------------
# Gates
# --------------------------------------------------------------------------


def gate_tree(facts: Facts) -> Gate:
    problems: List[str] = []
    if not facts.tree_clean:
        problems.append("working tree is not clean")
    if facts.branch != "master":
        problems.append("branch is %s, not master" % (facts.branch or "unknown"))
    if facts.staged_forbidden:
        problems.append("forbidden path staged: %s" % ", ".join(facts.staged_forbidden))
    if problems:
        return Gate("G0", "Tree", FAIL, detail="; ".join(problems))
    return Gate(
        "G0",
        "Tree",
        PASS,
        detail="clean master at %s" % (facts.expected_commit[:12] or "unknown"),
    )


def gate_verification(facts: Facts) -> Gate:
    if facts.verify_error:
        return Gate(
            "G1",
            "Verification",
            NOT_PERFORMED,
            detail=facts.verify_error,
            needs="a successful python tools/agent/verify.py --report-json run",
        )

    lookup = {name: (status, detail) for name, status, detail in facts.verify_steps}
    missing = [name for name in CORE_STEPS if name not in lookup]
    if missing:
        return Gate(
            "G1",
            "Verification",
            NOT_PERFORMED,
            detail="verify.py did not report every core phase",
            needs="a verify run covering: %s" % ", ".join(missing),
        )

    failed = [name for name in CORE_STEPS if lookup[name][0] == FAIL]
    if failed:
        return Gate(
            "G1",
            "Verification",
            FAIL,
            detail="%s failed: %s"
            % (", ".join(failed), "; ".join(lookup[name][1] for name in failed)),
        )

    not_run = [
        "%s (%s)" % (name, lookup[name][0])
        for name in CORE_STEPS
        if lookup[name][0] not in (PASS, "WARN")
    ]
    if not_run:
        return Gate(
            "G1",
            "Verification",
            NOT_PERFORMED,
            detail="some core phases did not pass",
            needs="a passing run of: %s" % ", ".join(not_run),
        )

    return Gate("G1", "Verification", PASS, detail="%d core phases passed" % len(CORE_STEPS))


def gate_tag(facts: Facts) -> Gate:
    tag = parse_tag(facts.tag)
    if tag is None:
        return Gate(
            "G2",
            "Tag",
            FAIL,
            detail="%s is not vX.Y.Z-switch.N or vX.Y.Z-dev.N"
            % (facts.tag or "<empty>"),
        )

    if facts.audit:
        if not facts.tag_exists:
            return Gate("G2", "Tag", FAIL, detail="tag %s does not exist locally" % tag.text)
        if facts.tag_commit != facts.expected_commit:
            return Gate(
                "G2",
                "Tag",
                FAIL,
                detail="tag %s points at %s, expected %s"
                % (tag.text, facts.tag_commit[:12], facts.expected_commit[:12]),
            )
        return Gate(
            "G2",
            "Tag",
            PASS,
            detail="%s exists at %s" % (tag.text, facts.tag_commit[:12]),
            evidence=tag.text,
        )

    if facts.tag_exists:
        return Gate(
            "G2",
            "Tag",
            FAIL,
            detail="tag %s already exists; pick the next N" % tag.text,
        )

    expected = next_tag(facts.existing_tags, tag.family, tag.base)
    if tag.number != next_number(facts.existing_tags, tag.family, tag.base):
        return Gate(
            "G2",
            "Tag",
            FAIL,
            detail="next %s tag for %s is %s, not %s"
            % (tag.family, tag.base, expected, tag.text),
        )
    return Gate(
        "G2",
        "Tag",
        PASS,
        detail="%s is the next %s tag for %s" % (tag.text, tag.family, tag.base),
    )


def gate_package(facts: Facts) -> Gate:
    if facts.package_status == NOT_PERFORMED:
        return Gate(
            "G3",
            "Package",
            NOT_PERFORMED,
            detail=facts.package_detail or "no package artifacts to inspect",
            needs="dist/ built by tools/switch/package_switch.py for this version",
        )
    if facts.package_status == FAIL:
        return Gate("G3", "Package", FAIL, detail=facts.package_detail or "package check failed")
    return Gate(
        "G3",
        "Package",
        PASS,
        detail=facts.package_detail or "package smoke test passed",
    )


def gate_build_label(facts: Facts) -> Gate:
    if not facts.nro_path:
        return Gate(
            "G4",
            "Build label",
            NOT_PERFORMED,
            detail="no .nro to read",
            needs="the .nro from the tag build (dist/)",
        )
    if not facts.nro_version_matches:
        return Gate(
            "G4",
            "Build label",
            FAIL,
            detail=facts.nro_detail or "Memories_Version does not match the tag",
        )
    return Gate(
        "G4",
        "Build label",
        PASS,
        detail=facts.nro_detail or "Memories_Version matches the tag",
        evidence=facts.nro_path,
    )


def gate_console(facts: Facts) -> Gate:
    if facts.console_error:
        return Gate(
            "G5",
            "Console",
            NOT_PERFORMED,
            detail="console record could not be read",
            needs="a readable console-acceptance record (%s)" % facts.console_error,
        )
    if facts.console is None:
        return Gate(
            "G5",
            "Console",
            NOT_PERFORMED,
            detail="no console-acceptance record supplied",
            needs="a console-acceptance record from a Switch 1 with Atmosphere",
        )

    problems = console_record_problems(facts.console)
    if problems:
        return Gate(
            "G5",
            "Console",
            FAIL,
            detail="console record is missing: %s" % ", ".join(problems),
        )
    if str(facts.console.get("result", "")).strip().lower() != "pass":
        return Gate(
            "G5",
            "Console",
            FAIL,
            detail="console run recorded %r, not a pass" % facts.console.get("result"),
        )
    return Gate(
        "G5",
        "Console",
        PASS,
        detail="recorded pass on firmware %s, Atmosphere %s"
        % (facts.console.get("firmware"), facts.console.get("atmosphere")),
    )


def gate_notes(facts: Facts) -> Gate:
    text = facts.notes_text or ""
    if not text.strip():
        return Gate(
            "G6",
            "Notes",
            NOT_PERFORMED,
            detail="no release notes supplied",
            needs="a release-notes file for this version",
        )
    if facts.tag and facts.tag not in text:
        return Gate(
            "G6",
            "Notes",
            FAIL,
            detail="release notes do not name %s" % facts.tag,
        )

    tag = parse_tag(facts.tag)
    if tag and tag.family == "dev":
        base_version = tag.base.lstrip("v")
        without_tag = text.replace(facts.tag, "")
        if base_version not in without_tag:
            return Gate(
                "G6",
                "Notes",
                FAIL,
                detail="a -dev milestone must name its base version (%s) outside the tag"
                % base_version,
            )
    return Gate("G6", "Notes", PASS, detail="notes name %s" % facts.tag)


def evaluate_all(facts: Facts) -> List[Gate]:
    return [
        gate_tree(facts),
        gate_verification(facts),
        gate_tag(facts),
        gate_package(facts),
        gate_build_label(facts),
        gate_console(facts),
        gate_notes(facts),
    ]


def evaluate(gates: Sequence[Gate]) -> Tuple[str, int]:
    """(overall label, exit code). A gap is never a pass."""
    if any(gate.status == FAIL for gate in gates):
        return "FAIL", 1
    if any(gate.status == NOT_PERFORMED for gate in gates):
        return "NOT VERIFIED", 2
    return "PASS", 0


def blocking(gates: Sequence[Gate]) -> List[Gate]:
    return [gate for gate in gates if gate.status != PASS]
