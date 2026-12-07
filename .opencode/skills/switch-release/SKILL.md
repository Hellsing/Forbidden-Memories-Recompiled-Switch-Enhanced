---
name: Switch release
description: Cut a vX.Y.Z-switch.N release of the Switch homebrew: verify, build, package, tag, let CI draft, run console acceptance, publish, and verify the published artifacts. Use when preparing, publishing or auditing a release.
---

# Switch release

A release is a tag plus a console pass plus published artifacts. A draft release
is not a release.

Read `docs/agent/rules/50-release.md`, `notes/switch.md` → "Packaging and
releases", and `.github/workflows/switch-release.yml`.

## 0. Pick the version

```text
vX.Y.Z-switch.N      a Switch release (full release)
vX.Y.Z-dev.N         a development milestone (GitHub pre-release; never /releases/latest)
```

- `X.Y.Z` is the release line's base version; a `-dev.N` release says what it is
  based on in its notes.
- `N` starts at `1` for that line or milestone, then increments for Switch-only
  fixes.
- Never reuse or move a tag. A dev build is published as a **pre-release**, not
  as a full release.

Check existing tags:

```sh
git tag --list "v*" --sort=-version:refname
```

## 1. Preflight

```sh
python tools/agent/release_preflight.py --version vX.Y.Z-switch.N
```

That runs the checks below and reports every gate as `PASS`, `FAIL` or
`NOT PERFORMED`. Exit `0` is releasable, `1` is a failure, `2` means evidence
is missing. Pass `--notes` and `--console-record` once you have them.

What it runs, and what you can still run by hand:

```sh
python tools/agent/preflight.py
python tools/agent/rules_check.py
python -m unittest discover -s tools/agent/tests
git status --short --branch
```

Requirements:

- `master` is the intended commit;
- no retail data, secrets, `tmp/` or `dist/` is staged;
- the working tree is clean before tagging.

## 2. Build

On `ubuntu-24.04` (the tag workflow; Linux and macOS Apple Silicon work too)
with devkitPro:

```sh
export MEMORIES_VERSION=vX.Y.Z-switch.N
python3 tools/switch/build.py
python3 tools/switch/package_switch.py --version "$MEMORIES_VERSION"
python3 tools/switch/test_package.py --version "$MEMORIES_VERSION"
```

Record:

- GNU build ID from the `.nro`/ELF;
- SHA-256 of the `.nro` and ZIP;
- build log and tool versions;
- the exact commit SHA.

## 3. Inspect the package

The ZIP is unpacked at the SD card root:

```text
switch/yfm-redecomp.nro
switch/yfm-redecomp/README, LICENSE
switch/yfm-redecomp/languages/
switch/yfm-redecomp/game/        (empty, for the player's disc)
switch/yfm-redecomp/mods/        (shipped data + built-in mod folders)
```

Checks:

- no disc, save, or user file inside;
- the ZIP opens cleanly and paths are relative;
- the `.nro` is the same file as the standalone one;
- `.sha256` matches a fresh `sha256sum`/`Get-FileHash`;
- the version string in the build matches the tag.

## 4. Tag and draft

```sh
git tag -a vX.Y.Z-switch.N -m "vX.Y.Z-switch.N"
git push origin vX.Y.Z-switch.N
```

`switch-release.yml` builds the tag and creates a **draft** with the `.nro`, ZIP
and checksums. If the run fails, fix forward with a new `N`; do not move the tag.

## 5. Console acceptance

Use the `switch-port` skill checklist. A release is blocked by any of:

- start fails, or only works from the album;
- an existing save does not load, or a new save does not survive restart;
- the menu bar or fast forward is broken;
- a built-in mod cannot be toggled, or a foreign code mod is accepted;
- a crash, hang, or log with an unexplained fatal error;
- the upgrade-over-old-install path loses `user/`.

Record firmware, Atmosphère, install method, resolution and what was tested.

## 6. Publish

Publish the draft only after the console pass. Then verify from the public side:

- the release is not a draft or pre-release;
- assets download and checksums match;
- the README install steps still describe the ZIP correctly;
- `user/` survives an upgrade from the previous release;
- the release notes describe the source commit and the Switch changes.

## 7. Fix forward

- Switch-only fix: commit on `master`, tag `vX.Y.Z-switch.(N+1)`.
- Development milestone: commit on `master`, tag `vX.Y.Z-dev.N` as a pre-release.
- An imported original-project change: an ordinary reviewed port commit, tag the
  next `N`.
- Published tag is immutable. If the wrong artifact shipped, publish a new `N`
  and mark the old release notes as superseded.
