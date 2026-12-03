# 50 — Release

A release is a tag, a CI build, a console pass and published artifacts. A draft
is not a release. A CI green check is not a console pass.

## Version

```text
vX.Y.Z-switch.N      a Switch build of the upstream release vX.Y.Z (full release)
vX.Y.Z-dev.N         a fork milestone (GitHub pre-release; never /releases/latest)
```

- `X.Y.Z` is the stable upstream release this fork is based on. A `-dev.N`
  release names that base in its notes even when the milestone is not a
  rebuild of a newer upstream tag.
- `N` starts at 1 and increments for Switch-only fixes or the next milestone.
- No reuse and no moved tags. A published release is immutable; fix forward.

## Preflight

```sh
python tools/agent/upstream_status.py
python tools/agent/preflight.py
python tools/agent/rules_check.py
python -m unittest discover -s tools/agent/tests
git status --short --branch
```

- `master` contains the intended upstream merge.
- `merge.ours.driver` is `true`.
- The tree is clean; no `tmp/`, `dist/`, retail data or secret is staged.
- The tag does not already exist locally or remotely.

## Build

```sh
export MEMORIES_VERSION=vX.Y.Z-switch.N
python3 tools/pc/build.py --target switch
python3 tools/pc/package_switch.py --version "$MEMORIES_VERSION"
```

Record:

- commit SHA and tag;
- GNU build ID;
- SHA-256 of `.nro` and ZIP;
- compiler/tool versions and the `switch-release.yml` run URL;
- the exact package contents.

## Package inspection

- ZIP paths relative, no absolute paths, no `..`.
- Contains the `.nro`, README, LICENSE, `languages/`, empty `game/`, shipped
  mods and `user/` only as an empty directory if at all.
- Contains no disc, save, state, log, `tmp/` or build intermediate.
- The standalone `.nro` is byte-identical to the one in the ZIP.
- `.sha256` matches a fresh hash.
- The version string in the build matches the tag.

## Console acceptance

Run the `switch-port` checklist. Block on:

- start failure, or only working from the album;
- existing save not loading, or new save not surviving restart;
- broken menu bar, fast forward, or built-in mod toggles;
- a foreign code mod being accepted;
- crash, hang, or unexplained fatal log;
- upgrade-over-old losing `user/`.

Record firmware, Atmosphère, install method, resolution, HD pack and mods.

## Publish

Only after the console pass:

1. Confirm the draft is not a pre-release and its notes name the upstream base.
2. Publish.
3. Download the public assets and verify checksums.
4. Verify the README install steps still match the ZIP.
5. Verify upgrade from the previous release keeps `user/`.
6. Update the roadmap or quality bar if the release proved a gap.

## Fix forward

- Switch-only fix: new commit on `master`, next `N`.
- Upstream fix: merge the upstream release, `-switch.1`.
- Wrong artifact shipped: publish a new `N`; mark the old release notes as
  superseded. Never move the tag.

## Post-release

- Watch issues for the first 72 hours; triage with build ID and firmware.
- Attach `log.txt` and `log-previous.txt` to the investigation, not the release.
- If a regression is confirmed, open a tracking issue with the first bad tag,
  the last good tag, and a minimal reproduction.
