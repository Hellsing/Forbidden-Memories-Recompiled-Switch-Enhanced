# 50 — Release

A release is a tag, a CI build, a console pass and published artifacts. A draft
is not a release. A CI green check is not a console pass.

## Version

```text
vX.Y.Z.N        a Switch release (full release)
vX.Y.Z.N-beta   a beta pre-release
vX.Y.Z.N-dev    a development milestone (GitHub pre-release; never /releases/latest)
```

- `X.Y.Z` is the upstream base in `VERSION` (e.g. `0.3.1`). A new upstream
  base resets `N` to 1.
- `N` is one counter shared by all three kinds: every published tag takes the
  next number, so a beta and the release that follows never share one.
- `tools/agent/versioning.py` owns the grammar and `next`; the validators and
  CI call it. Legacy `vX.Y.Z-switch.N` / `vX.Y.Z-dev.N` tags are grandfathered
  and do not feed the counter.
- No reuse and no moved tags. A published release is immutable; fix forward.

## Preflight

```sh
python tools/agent/versioning.py next        # the tag this release takes
python tools/agent/release_preflight.py --version vX.Y.Z.N
```

Every gate is reported as `PASS`, `FAIL` or `NOT PERFORMED`, and a gate this
machine cannot evaluate says what it needs instead of passing. Exit `0` means
every gate passed, `1` means a failure, `2` means evidence is missing, `3`
means the tool itself could not run.

| Gate | Passes when |
| --- | --- |
| G0 Tree | clean `master` (or a detached tag checkout in `--audit`), nothing forbidden staged |
| G1 Verification | preflight, rules, agent unit tests and the diff check pass |
| G2 Tag | `vX.Y.Z.N`, `vX.Y.Z.N-beta` or `vX.Y.Z.N-dev`, built on `VERSION`, next free `N`, absent before the release |
| G3 Package | `tools/switch/test_package.py` passes on `dist/` |
| G4 Build label | the `.nro` embeds this tag and the artifact commit |
| G5 Console | a complete record for this version records a pass |
| G6 Notes | the notes name this tag (and, for a `-dev` tag, its base version) |

Add `--notes <file>` and `--console-record <file>` when you have them. In
`--audit` mode the tag already exists and G2 checks where it points instead of
whether it is free.

The manual checks it composes:

- `master` contains the intended change.
- The tree is clean; no `tmp/`, `dist/`, retail data or secret is staged.
- The tag does not already exist. The tool checks locally; `git push` refuses a
  duplicate on the remote.

## Build

```sh
export MEMORIES_VERSION=vX.Y.Z.N
python3 tools/switch/build.py
python3 tools/switch/package_switch.py --version "$MEMORIES_VERSION"
python3 tools/switch/test_package.py --version "$MEMORIES_VERSION"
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

`release_preflight.py --console-record` reads that record as JSON with
`version`, `firmware`, `atmosphere`, `install_method`, `resolution`, `build_id`
and `result` (set to `pass` only when every blocking item above passed). The
`version` must be the tag being released. The tool checks the record is
complete and for this version; it cannot perform the console run.

## Publish

Only after the console pass, unless the owner records an explicit override in
the release notes and the release commit (AGENTS.md §7); the gate then reports
G5 `NOT PERFORMED`, and publishing with that gap is the owner's decision:

1. Confirm the draft has the right release kind and its notes describe the
   change.
2. Publish.
3. Download the public assets and verify checksums.
4. Verify the README install steps still match the ZIP.
5. Verify upgrade from the previous release keeps `user/`.
6. Update the roadmap or quality bar if the release proved a gap.

## Fix forward

- Switch-only fix: new commit on `master`, next `N`.
- An imported original-project change: an ordinary reviewed port commit, next
  `N`.
- Wrong artifact shipped: publish a new `N`; mark the old release notes as
  superseded. Never move the tag.

## Post-release

- Watch issues for the first 72 hours; triage with build ID and firmware.
- Attach `log.txt` and `log-previous.txt` to the investigation, not the release.
- If a regression is confirmed, open a tracking issue with the first bad tag,
  the last good tag, and a minimal reproduction.
