# 0013 — Upstream syncs are explicit, and releases follow vX.Y.Z.N

- **Status:** Accepted; supersedes the tag families of
  [0005](0005-fork-versioning.md) (its build-host decision stands) and amends
  [0008](0008-switch-only-repository.md) §"Releases"
- **Date:** 2026-12-08
- **Deciders:** project maintainer
- **Related:** `VERSION`, `tools/agent/versioning.py`,
  `tools/agent/rules_check.py`, `tools/agent/release_gates.py`,
  `.github/workflows/switch-release.yml`, `src/pc/platform/update.c`,
  `notes/switch.md` → "Releases"

## Context

Two things no longer fit the written rule.

1. **The fork fell behind.** The repository said it "does not merge from
   upstream", but upstream is the source of the shared runtime, the state
   backend and the bug fixes this port needs. By 2026-12-08 it was 86 commits
   behind (`a3c2fcaff..16837437e`). A rule that forbids the sync does not
   remove the need; it only makes the need undefined.
2. **The tag families encode two counters.** `vX.Y.Z-switch.N` and
   `vX.Y.Z-dev.N` both carry `X.Y.Z`, but nothing ties `X.Y.Z` to the upstream
   release line, and `N` counts per family. A beta and the release after it can
   take the same `N`, and the firmware's parser rejected a fourth numeric
   component outright, so a `v0.3.1.1` tag would have shown "Development
   build" in Help > Version.

The repository also needs a durable place to say which upstream base a release
builds on, and one shared definition of the tag grammar instead of three
copies (`rules_check.py`, the workflow, `build_switch.py`).

## Decision

### Upstream syncs

A sync is explicit and reviewed:

- the `upstream` remote points at krystalgamer and is fetch-only (`no_push`);
- work happens on a `merge/...` branch, with a reviewed merge commit on
  `master`;
- conflict resolution keeps the Switch-only surface: no PC backends,
  `tests/pc`, `tools/pc` or PC workflows return;
- there is no sync workflow, no merge driver, and no automatic import.

### Tag law

`VERSION` holds the upstream base (`0.3.1`). Tags, one immutable family set:

| Tag | Meaning | GitHub release |
| --- | --- | --- |
| `vX.Y.Z.N` | a full release | full release, `/releases/latest` |
| `vX.Y.Z.N-beta` | a beta | **pre-release** |
| `vX.Y.Z.N-dev` | a development milestone | **pre-release**, never `/releases/latest` |

Rules:

1. `X.Y.Z` must equal `VERSION`; a new base resets `N` to 1.
2. `N` is one counter shared by all three kinds. Every published tag takes the
   next number; a beta, its release and a dev build never share one.
3. Legacy `vX.Y.Z-switch.N` and `vX.Y.Z-dev.N` tags are grandfathered: never
   reused, never rewritten, and they do not feed the counter.
4. `tools/agent/versioning.py` owns the grammar, the next number and the
   `VERSION` check. `rules_check.py`, `release_gates.py`,
   `release_preflight.py` and both workflows call it; none restates it.
5. The build embeds the four-component tag (`build_switch.py`) and the
   firmware parser reads it (`update.c`), so Help > Version names the build.
6. A release body is curated in `docs/releases/<tag>.md`; the workflow uses it
   when present and falls back to the minimal install note otherwise.

## Consequences

- The port can take upstream fixes without pretending to be a different
  project; each sync costs review time and is capped by the Switch surface.
- One counter removes tag collisions; moving the base is one edit to `VERSION`
  plus `N = 1`.
- The firmware now accepts `vX.Y.Z.N`, and a fourth component no longer makes
  a build look like a development build.
- The legacy tags remain valid history, but `rules_check.py` refuses to mint
  a new one.
- The versioning grammar is tested once (`tests/test_versioning.py`) and used
  everywhere; a change to the law is a change to that file.

## Out of scope

- An automated sync workflow, merge drivers, or upstream release tracking.
- Reintroducing the PC, macOS or Android surfaces.
- Rewriting or re-tagging published releases.
