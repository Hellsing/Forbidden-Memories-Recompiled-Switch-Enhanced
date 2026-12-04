#!/usr/bin/env python3
"""Smoke-test the packaged Switch release.

    python tools/switch/test_package.py --version v0.3.0-switch.1

Checks the .nro header, the SD-card ZIP's structure, the shipped languages
and mods, the SHA-256 files, and that no retail disc image, save, state or
build intermediate was packaged. It reads only dist/; it never builds.
"""

import argparse
import hashlib
import json
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
NAME = "yfm-redecomp"
FOLDER = f"switch/{NAME}"
FORBIDDEN_SUFFIXES = {
    ".bin",
    ".cue",
    ".iso",
    ".chd",
    ".pbp",
    ".mcr",
    ".mcd",
    ".srm",
    ".gme",
    ".mcs",
    ".psv",
    ".log",
    ".state",
}
FORBIDDEN_NAMES = {"SLUS_014.11", "log.txt"}
REQUIRED = {
    f"switch/{NAME}.nro",
    f"{FOLDER}/README.txt",
    f"{FOLDER}/LICENSE",
    f"{FOLDER}/game/README.txt",
    f"{FOLDER}/mods/",
}


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


class Report:
    def __init__(self):
        self.failures = []

    def check(self, condition, message):
        print(("PASS " if condition else "FAIL ") + message)
        if not condition:
            self.failures.append(message)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--version", required=True, help="the release label, as in v0.3.0-switch.1")
    parser.add_argument("--dist", type=Path, default=ROOT / "dist")
    args = parser.parse_args()

    base = f"{NAME}-{args.version}-switch"
    nro = args.dist / f"{base}.nro"
    archive = args.dist / f"{base}.zip"
    report = Report()

    report.check(nro.is_file(), f"{nro} exists")
    report.check(archive.is_file(), f"{archive} exists")
    if report.failures:
        return 1

    nro_data = nro.read_bytes()
    report.check(len(nro_data) >= 0x80 and nro_data[0x10:0x14] == b"NRO0",
                 f"{nro.name} has an NRO0 header")

    # dist.py writes the size report beside the package. Older packages have
    # none, so this is a consistency check when it is present, not a requirement.
    size_file = args.dist / f"{base}.size.json"
    if size_file.is_file():
        try:
            size_data = json.loads(size_file.read_text())
            report.check(size_data.get("file_size") == len(nro_data),
                         f"{size_file.name} matches {nro.name}")
        except (OSError, ValueError) as error:
            report.check(False, f"{size_file.name} is readable: {error}")

    for path in (nro, archive):
        sidecar = path.with_name(path.name + ".sha256")
        report.check(sidecar.is_file(), f"{sidecar.name} exists")
        if sidecar.is_file():
            expected = digest(path)
            report.check(sidecar.read_text().split()[0] == expected,
                         f"{sidecar.name} matches {path.name}")

    with zipfile.ZipFile(archive) as bundle:
        names = set(bundle.namelist())
        report.check(REQUIRED <= names,
                     f"ZIP has the required {len(REQUIRED)} entries")
        report.check(f"{FOLDER}/languages/" in names
                     or any(name.startswith(f"{FOLDER}/languages/") for name in names),
                     "ZIP ships the European language packs")
        languages = {path.name for path in (ROOT / "languages").glob("*.txt")}
        shipped = {Path(name).name for name in names if name.startswith(f"{FOLDER}/languages/")}
        report.check(languages <= shipped, "every language pack is present")
        report.check(bundle.read(f"switch/{NAME}.nro") == nro_data,
                     "the ZIP's .nro is the standalone .nro")
        bad = sorted(
            name
            for name in names
            if Path(name).suffix.lower() in FORBIDDEN_SUFFIXES
            or Path(name).name in FORBIDDEN_NAMES
            or "/user/" in name
        )
        report.check(not bad, "no retail image, save, state or log is packaged"
                     + (f": {bad[:5]}" if bad else ""))
        report.check(any(name.startswith(f"{FOLDER}/mods/") and name != f"{FOLDER}/mods/"
                         for name in names),
                     "ZIP ships at least one mod")

    print()
    if report.failures:
        print(f"{len(report.failures)} check(s) failed")
        return 1
    print("package smoke test passed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
