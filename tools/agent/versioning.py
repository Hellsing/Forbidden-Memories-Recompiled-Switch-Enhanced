#!/usr/bin/env python3
"""The release tag grammar and the next release number.

Tag families, one counter per upstream base:

    vX.Y.Z.N        a full Switch release
    vX.Y.Z.N-beta   a beta pre-release
    vX.Y.Z.N-dev    a development milestone (a GitHub pre-release)

``X.Y.Z`` is the upstream base, read from the repository's ``VERSION`` file.
``N`` is one counter shared by all three families: every published tag takes
the next number, so a beta and the release that follows never share one. When
upstream moves the base, ``N`` starts again at 1.

Legacy tags (``vX.Y.Z-switch.N`` and ``vX.Y.Z-dev.N``) are grandfathered: they
stay as they were, are never reused, and do not feed the counter.

The firmware's own parser (src/pc/platform/update.c) accepts the same tags, so
the Help > Version label and the update check read them.
"""

from __future__ import annotations

import argparse
import re
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable, List, Optional

# major.minor.patch.N, then an optional beta/dev suffix. N is >= 1.
TAG_RE = re.compile(r"^v(\d+)\.(\d+)\.(\d+)\.(\d+)(?:-(dev|beta))?$")
# A tag from before this rule. Accepted only so audits can recognise it.
LEGACY_TAG_RE = re.compile(r"^v(\d+)\.(\d+)\.(\d+)-(?:switch|dev)\.(\d+)$")
# What VERSION holds: the upstream release line, without a leading v.
BASE_RE = re.compile(r"^(\d+)\.(\d+)\.(\d+)$")

KINDS = ("release", "beta", "dev")
FULL = "release"
# The firmware reads N into a long; a number that big is a typo, not a tag.
MAX_NUMBER = 2**31 - 1


@dataclass(frozen=True)
class Tag:
    """A parsed vX.Y.Z.N tag."""

    text: str
    base: str
    number: int
    kind: str

    @property
    def is_pre_release(self) -> bool:
        return self.kind != FULL


def parse(text: str) -> Optional[Tag]:
    """Return the tag, or None when it is not vX.Y.Z.N[-beta|-dev]."""
    match = TAG_RE.fullmatch(text or "")
    if not match:
        return None
    digits = match.group(4)
    number = int(digits)
    if number < 1 or number > MAX_NUMBER:
        return None
    if digits != str(number):  # leading zeros are a different, unseen tag
        return None
    return Tag(
        text=text,
        base="v%s.%s.%s" % (match.group(1), match.group(2), match.group(3)),
        number=number,
        kind=match.group(5) or FULL,
    )


def is_legacy(text: str) -> bool:
    """True for a vX.Y.Z-switch.N or vX.Y.Z-dev.N tag."""
    return bool(LEGACY_TAG_RE.fullmatch(text or ""))


def normalize_base(text: str) -> Optional[str]:
    """Return ``X.Y.Z`` for a VERSION line, or None when it is malformed."""
    match = BASE_RE.fullmatch((text or "").strip())
    if not match:
        return None
    return "%s.%s.%s" % match.groups()


def read_base(root: Path) -> Optional[str]:
    """The upstream base from ``<root>/VERSION``, or None when unreadable."""
    try:
        text = (root / "VERSION").read_text(encoding="utf-8")
    except OSError:
        return None
    return normalize_base(text)


def _base_with_v(base: str) -> str:
    return base if base.startswith("v") else "v" + base


def next_number(tags: Iterable[str], base: str) -> int:
    """The next free N for this base, shared by every kind."""
    wanted = _base_with_v(base)
    highest = 0
    for text in tags:
        parsed = parse(text)
        if parsed and parsed.base == wanted:
            highest = max(highest, parsed.number)
    return highest + 1


def next_tag(tags: Iterable[str], base: str, kind: str = FULL) -> str:
    """The next tag for this base and kind, taking the shared counter."""
    if kind not in KINDS:
        raise ValueError("unknown tag kind %r" % (kind,))
    suffix = "" if kind == FULL else "-" + kind
    return "%s.%d%s" % (_base_with_v(base), next_number(tags, base), suffix)


def problems(text: str, base: Optional[str]) -> List[str]:
    """Why ``text`` cannot be a new release tag under ``base``."""
    if is_legacy(text):
        return [
            "%s is a legacy tag; new releases use vX.Y.Z.N "
            "(vX.Y.Z.N-beta for a beta, vX.Y.Z.N-dev for a development build)" % text
        ]
    parsed = parse(text)
    if parsed is None:
        return ["%s is not vX.Y.Z.N, vX.Y.Z.N-beta or vX.Y.Z.N-dev" % (text or "<empty>")]
    if base is None:
        return ["VERSION is missing or is not X.Y.Z; the release base cannot be checked"]
    if parsed.base != _base_with_v(base):
        return [
            "%s is based on %s, but VERSION says %s" % (parsed.text, parsed.base, base)
        ]
    return []


def git_tags(root: Path) -> List[str]:
    """Every local tag, or an empty list when git cannot answer."""
    try:
        result = subprocess.run(
            ["git", "tag", "--list"],
            cwd=str(root),
            check=True,
            capture_output=True,
            text=True,
        )
    except (OSError, subprocess.CalledProcessError):
        return []
    return [line.strip() for line in result.stdout.splitlines() if line.strip()]


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = parser.add_subparsers(dest="command", required=True)

    nxt = sub.add_parser("next", help="print the next tag")
    nxt.add_argument("--kind", choices=KINDS, default=FULL)
    nxt.add_argument("--base", help="override VERSION (X.Y.Z)")

    check = sub.add_parser("check", help="check one tag against VERSION")
    check.add_argument("--tag", required=True)
    check.add_argument("--base", help="override VERSION (X.Y.Z)")

    show = sub.add_parser("show", help="print VERSION")
    show.set_defaults(command="show")

    args = parser.parse_args(argv)
    root = Path(__file__).resolve().parents[2]
    base = args.base if getattr(args, "base", None) else read_base(root)

    if args.command == "show":
        if base is None:
            print("VERSION is missing or is not X.Y.Z", file=sys.stderr)
            return 2
        print(base)
        return 0

    if args.command == "next":
        if base is None:
            print("VERSION is missing or is not X.Y.Z", file=sys.stderr)
            return 2
        print(next_tag(git_tags(root), base, args.kind))
        return 0

    found = problems(args.tag, base)
    if found:
        for problem in found:
            print("FAIL: %s" % problem, file=sys.stderr)
        return 1
    print("PASS %s (base %s)" % (args.tag, base))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
