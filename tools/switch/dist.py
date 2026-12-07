#!/usr/bin/env python3
"""Build, package and verify the Switch homebrew into dist/.

    python3 tools/switch/dist.py --jobs 8

For a local artifact use this, not build.py or build_switch.py: run it in the
ext4 WSL clone and copy only dist/ back (notes/wsl2.md). build_switch.py
refuses a /mnt/c checkout (9p) unless MEMORIES_ALLOW_9P_BUILD=1.
A local build gets the stable label ``dev-local``; a release passes its own
label (``--version v0.3.0-switch.1``). The documented flow in one command:

  tmp/switch/              build_switch.py: the ELF, the .nro, the objects,
                           the logs and the build provenance
  dist/                    package_switch.py: the versioned .nro and the
                           SD-card .zip, a .sha256 beside each
  dist/*.size.json         this script: the .nro segments and, from the ELF,
                           the code size by build module
  dist/*.build-info.json   this script: version, commit, sizes and hashes

The version is resolved once and passed to the build (MEMORIES_VERSION) and
to the packager, so the label inside the .nro cannot drift from the file
names. test_package.py then checks the package.

dist/ holds only the latest build: after a successful build this script
removes the other ``yfm-redecomp-*-switch.*`` files and the other
``debug/<version>/`` bundles, then writes the current one. The current
version's files are overwritten in place; ``debug/<version>/`` is replaced
rather than merged. --dry-run prints what would be removed.

--debug keeps the ELF, the build provenance and the logs under
dist/debug/<version>/ for local inspection. That folder is never part of the
ZIP, the CI artifact or a release. dist/ and tmp/ are ignored by git.
"""

import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

import size_report

ROOT = Path(__file__).resolve().parents[2]
TOOLS = ROOT / "tools/switch"
NAME = "yfm-redecomp"
VERSION_RE = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]*")
DEFAULT_VERSION = "dev-local"
# Everything dist.py or package_switch.py writes for one version.
BUILD_FILE_RE = re.compile(
    rf"{re.escape(NAME)}-.+-switch\.(?:nro|zip|size\.json|build-info\.json)(?:\.sha256)?"
)
DEBUG_FILES = (
    "memories.elf",
    "build-fingerprint.txt",
    "build-identity.json",
    "summary.json",
    "link-command.json",
)
DEBUG_DIRS = ("logs",)


def validate_version(version):
    """A version becomes a file name, so keep it to one safe path segment."""
    if not VERSION_RE.fullmatch(version) or len(version) > 64:
        raise SystemExit(
            f"invalid --version {version!r}: use letters, digits, '.', '_' and '-', "
            "starting with a letter or digit (at most 64 characters)"
        )


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def stale_builds(out, version):
    """The older build files and debug bundles a previous run left in dist/."""
    current = f"{NAME}-{version}-switch."
    artifacts = []
    if out.is_dir():
        artifacts = [
            path for path in sorted(out.iterdir())
            if path.is_file()
            and BUILD_FILE_RE.fullmatch(path.name)
            and not path.name.startswith(current)
        ]
    bundles = []
    debug = out / "debug"
    if debug.is_dir():
        bundles = [
            path for path in sorted(debug.iterdir())
            if path.is_dir() and path.name != version
        ]
    current_debug = debug / version
    if current_debug.is_dir():
        bundles.append(current_debug)
    return artifacts, bundles


def clean_dist(out, version, dry_run=False):
    """Leave only the current build (and no debug bundle for it) in dist/."""
    artifacts, bundles = stale_builds(out, version)
    if not artifacts and not bundles:
        return
    print("== dist cleanup ==", flush=True)
    for path in (*artifacts, *bundles):
        print(f"+ remove {path}")
        if not dry_run:
            if path.is_dir():
                shutil.rmtree(path)
            else:
                path.unlink()
    debug = out / "debug"
    if not dry_run and debug.is_dir() and not any(debug.iterdir()):
        debug.rmdir()


def git(*arguments):
    """A git value, or None outside a checkout."""
    try:
        result = subprocess.run(
            ["git", *arguments], cwd=ROOT, text=True,
            capture_output=True, check=True,
        )
    except (OSError, subprocess.CalledProcessError):
        return None
    return result.stdout.strip()


def run(command, env, stage):
    print(f"== {stage} ==", flush=True)
    result = subprocess.run(command, cwd=ROOT, env=env)
    if result.returncode:
        raise SystemExit(f"{stage} failed with exit code {result.returncode}")


def build_info(version, plain, archive, build_dir, extra=()):
    identity = {}
    identity_file = build_dir / "build-identity.json"
    if identity_file.is_file():
        identity = json.loads(identity_file.read_text())

    artifacts = []
    for path in (plain, archive, *extra):
        sidecar = path.with_name(path.name + ".sha256")
        artifacts.append({
            "file": path.name,
            "sha256": digest(path),
            "size": path.stat().st_size,
        })
        if sidecar.is_file():
            artifacts.append({
                "file": sidecar.name,
                "sha256": digest(sidecar),
                "size": sidecar.stat().st_size,
            })

    return {
        "schema": 1,
        "name": NAME,
        "version": version,
        "built_at": datetime.now(timezone.utc).replace(microsecond=0)
        .isoformat().replace("+00:00", "Z"),
        "commit": git("rev-parse", "HEAD"),
        "dirty": bool(git("status", "--porcelain")),
        "build": {
            "revision": identity.get("revision"),
            "fingerprint": identity.get("fingerprint"),
            "nro_sha256": identity.get("binary_sha256"),
        },
        "artifacts": artifacts,
    }


def copy_debug(build_dir, out, version):
    """Copy the allowlisted provenance into dist/debug/<version>/."""
    target = out / "debug" / version
    target.mkdir(parents=True, exist_ok=True)
    copied = []
    for name in DEBUG_FILES:
        source = build_dir / name
        if source.is_file():
            shutil.copy2(source, target / name)
            copied.append(name)
    for name in DEBUG_DIRS:
        source = build_dir / name
        if source.is_dir():
            shutil.copytree(source, target / name, dirs_exist_ok=True)
            copied.append(name + "/")
    return target, copied


def main():
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument("--version", default=DEFAULT_VERSION,
                        help="the build label, as in v0.3.0-switch.1 "
                             f"(default: {DEFAULT_VERSION})")
    parser.add_argument("--jobs", type=int, default=8, help="parallel compiles (default 8)")
    parser.add_argument("--build-dir", type=Path, default=ROOT / "tmp/switch")
    parser.add_argument("--out", type=Path, default=ROOT / "dist")
    parser.add_argument("--debug", action="store_true",
                        help="copy the ELF, provenance and logs into dist/debug/<version>/")
    parser.add_argument("--no-build", action="store_true", help="package an existing build")
    parser.add_argument("--no-test", action="store_true", help="skip test_package.py")
    parser.add_argument("--dry-run", action="store_true", help="print the commands and stop")
    args = parser.parse_args()

    validate_version(args.version)
    build_dir = args.build_dir.resolve()
    out = args.out.resolve()
    version = args.version

    env = dict(os.environ, MEMORIES_VERSION=version)
    # The devkitA64 GCC wrapper reads DEVKITPRO itself; switch_deps.py only
    # defaults the path for its own lookups. Keep one command working from a
    # non-login shell that never sourced /etc/profile.d/devkitpro.sh.
    env.setdefault("DEVKITPRO", "/opt/devkitpro")
    build_command = [
        sys.executable, str(TOOLS / "build.py"),
        "--build", str(build_dir), "--jobs", str(args.jobs),
    ]
    package_command = [
        sys.executable, str(TOOLS / "package_switch.py"),
        "--version", version,
        "--nro", str(build_dir / "memories.nro"),
        "--out", str(out),
    ]
    test_command = [
        sys.executable, str(TOOLS / "test_package.py"),
        "--version", version, "--dist", str(out),
    ]

    if args.dry_run:
        print(f"version: {version}")
        print(f"build:   {build_dir}")
        print(f"dist:    {out}")
        if not args.no_build:
            print("+ " + " ".join(build_command))
        print("+ " + " ".join(package_command))
        if not args.no_test:
            print("+ " + " ".join(test_command))
        if args.debug:
            print(f"+ debug bundle -> {out / 'debug' / version}")
        clean_dist(out, version, dry_run=True)
        return 0

    if not args.no_build:
        run(build_command, env, "build")
    # A local build keeps one stable name; drop the older versions before
    # package_switch.py writes the current one.
    clean_dist(out, version)
    run(package_command, env, "package")

    plain = out / f"{NAME}-{version}-switch.nro"
    archive = out / f"{NAME}-{version}-switch.zip"
    size_file = out / f"{NAME}-{version}-switch.size.json"

    # The size report is evidence, not a gate: a missing ELF still leaves the
    # segment table, and a read failure is recorded instead of hiding it.
    try:
        size_data = size_report.build_report(plain, build_dir / "memories.elf")
        size_summary = {
            "report": size_file.name,
            "file_size": size_data["file_size"],
            "header": size_data["header"],
            "code_groups": size_data.get("code", {}).get("groups", []),
        }
    except (OSError, ValueError) as error:
        print(f"size report failed: {error}", flush=True)
        size_data = {"error": str(error)}
        size_summary = {"report": size_file.name, "error": str(error)}
    size_file.write_text(json.dumps(size_data, indent=2) + "\n")

    # test_package.py checks the report against the NRO when it is present.
    if not args.no_test:
        run(test_command, env, "test")

    for path in (plain, archive):
        sidecar = path.with_name(path.name + ".sha256")
        expected = sidecar.read_text().split()[0]
        actual = digest(path)
        if expected != actual:
            raise SystemExit(f"hash mismatch for {path}: {expected} != {actual}")

    info = build_info(version, plain, archive, build_dir, extra=(size_file,))
    info["size"] = size_summary
    info_file = out / f"{NAME}-{version}-switch.build-info.json"
    info_file.write_text(json.dumps(info, indent=2) + "\n")

    if args.debug:
        target, copied = copy_debug(build_dir, out, version)
        print(f"debug bundle: {target} ({', '.join(copied) or 'nothing found'})")

    print("\n== artifacts ==")
    for path in (plain, archive, size_file, info_file):
        print(f"{path}  {path.stat().st_size} bytes  {digest(path)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
