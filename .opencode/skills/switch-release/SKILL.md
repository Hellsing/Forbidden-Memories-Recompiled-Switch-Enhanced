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
vX.Y.Z-switch.N      a Switch build of upstream vX.Y.Z (full release)
vX.Y.Z-dev.N         a fork milestone (GitHub pre-release; never /releases/latest)
```

- `X.Y.Z` is the upstream release the fork is based on; a `-dev.N` release
  names that base in its notes.
- `N` starts at `1` for that upstream release or milestone, then increments
  for Switch-only fixes.
- Never reuse or move a tag. A dev build is published as a **pre-release**, not
  as a full release.

Check drift:

```sh
python tools/agent/upstream_status.py
git tag --list "v*" --sort=-version:refname
```

## 1. Preflight

```sh
python tools/agent/preflight.py
python tools/agent/rules_check.py
python -m unittest discover -s tools/agent/tests
git status --short --branch
```

Requirements:

- `master` is the intended commit and includes the upstream merge;
- `merge.ours.driver` is `true`;
- no retail data, secrets, `tmp/` or `dist/` is staged;
- the working tree is clean before tagging.

## 2. Build

On `ubuntu-24.04` (the tag workflow; macOS Apple Silicon works too) with devkitPro:

```sh
export MEMORIES_VERSION=vX.Y.Z-switch.N
python3 tools/pc/build.py --target switch
python3 tools/pc/package_switch.py --version "$MEMORIES_VERSION"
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
git tag -a vX.Y.Z-switch.N -m "vX.Y.Z-switch.N: the Switch homebrew on upstream vX.Y.Z"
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
- the release notes name the upstream base and the Switch changes.

## 7. Fix forward

- Switch-only fix: commit on `master`, tag `vX.Y.Z-switch.(N+1)`.
- Fork milestone: commit on `master`, tag `vX.Y.Z-dev.N` as a pre-release.
- Upstream fix: merge the upstream release, tag `vX.Y.Z-switch.1`.
- Published tag is immutable. If the wrong artifact shipped, publish a new `N`
  and mark the old release notes as superseded.
