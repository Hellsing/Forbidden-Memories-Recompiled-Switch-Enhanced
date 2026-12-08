# Roadmap

The goal is not more features. It is a Switch homebrew that a player can trust
to install, play, update, and keep their save. Items are ordered by risk
reduction, not novelty.

## Now

### 1. Agent operating system and executable rules

- **Why:** the project has hard invariants that a generic agent can violate.
- **Done when:** `AGENTS.md`, four project skills, `tools/agent/` checks, hooks
  and `agent-rules.yml` are in place; a deliberate rule violation fails locally
  and in CI.
- **Evidence:** `rules_check.py`, unit tests, one red/green hook demo.

### 2. Switch bug intake that is actually diagnosable

- **Why:** "it crashes" without firmware, build ID, resolution and `log.txt`
  cannot be triaged.
- **Done when:** the issue form requires build, install method, firmware,
  Atmosphère, resolution, mods and a log; a triage note maps symptoms to the
  first file to inspect.
- **Evidence:** a filled example issue and a triage walkthrough.

### 3. Release preflight automation

- **Why:** a release depends on tag format, build ID, hashes and a console
  pass; manual checks drift.
- **Done when:** `release_preflight.py` composes `verify.py`,
  `tools/switch/test_package.py` and the release checklist into one report
  with every gate marked PASS / FAIL / NOT PERFORMED.
- **Evidence:** 2026-12-07 dry runs — `v0.3.1-switch.1` reports G0–G2 PASS and
  G3–G6 NOT PERFORMED (exit 2); `v0.3.0-switch.2 --audit` pins the tag at
  `cc0233b`. On 2026-12-08 the real `v0.3.1.1` audit reported G0–G4 and G6
  PASS with G5 NOT PERFORMED (the owner's recorded publish override); the
  release is
  [v0.3.1.1](https://github.com/Hellsing/Forbidden-Memories-Recompiled-Switch-Enhanced/releases/tag/v0.3.1.1).
  The all-pass branch is still proven on a synthetic fixture only: it needs a
  release whose console record passed.

### 4. Save-integrity smoke

- **Why:** save loss is the worst possible regression and is hard to notice in a
  short test.
- **Done when:** a repeatable console script covers save → restart → load →
  upgrade-over-old; the result is recorded per release.
- **Evidence:** a checklist run on two consecutive releases.

## Next

### 5. Frame-time budget from traces

- **Why:** 4x and the HD pack are heavy; "feels slow" is not actionable.
- **Done when:** a parser turns `MEMORIES_TRACE=frames` logs into a small
  scene-level report (p50/p95 frame time), and two releases can be compared on
  the same hardware and scene.
- **Evidence:** baseline report for 1x/2x/4x.

### 6. Crash triage runbook

- **Why:** a `.nro` crash needs the build ID, log, route and symbol map, not a
  guess.
- **Done when:** a runbook maps log signatures to likely subsystems and says
  which artifact to collect; a real issue is closed using it.
- **Evidence:** one triaged issue with a confirmed cause.

### 7. Mod manifest validator

- **Why:** data mods are untrusted input; a malformed manifest or path escape
  should fail cleanly.
- **Done when:** the loader validates paths, sizes, types and required fields,
  and the behavior is covered by a `tests/host/` case.
- **Evidence:** malformed-mod fixtures and a passing test.

### 8. Reproducible package manifest

- **Why:** players and maintainers should be able to verify what shipped.
- **Done when:** a release records the commit, build ID, file list and SHA-256
  for every asset, and a script can verify a downloaded release against it.
- **Evidence:** verification of the latest release from the public assets.

## Later

### 9. Console automation research

- **Why:** manual acceptance is the bottleneck and the least repeatable gate.
- **Question:** can `nxlink`, a scripted controller, or a test harness exercise
  boot, menu and save paths without a human?
- **Done when:** a bounded experiment answers yes/no with evidence; no runtime
  telemetry is added.

### 10. Localization QA matrix

- **Why:** five European text packs ship; a layout regression can break one
  language only.
- **Done when:** a per-language smoke (title, duel text, menu, card text) is
  scripted or checklist-driven and run before a release.

### 11. HD pack one-step install

- **Why:** the current flow requires finding the original project's release,
  unpacking `assets-hd`, and choosing a higher internal resolution.
- **Done when:** the README and in-app guidance make the path unambiguous, or a
  verified installer copies it safely without touching `user/`.

### 12. Original-project contribution pipeline

- **Why:** Switch fixes that benefit every platform should not live only here.
- **Done when:** a Switch fix is prepared as a minimal PR to the original
  project, and at least one fix lands there.

## Explicit non-goals

- A new renderer, game balance changes, or content mods as core features.
- Telemetry, analytics, accounts, or an online service.
- Running arbitrary code mods from the SD card.
- Windows-hosted Switch builds without a reproducible toolchain ADR.
- Rewriting `master` history to make the graph pretty.

## How to choose the next item

Prefer the item that removes the largest untested failure mode for the next
release. A feature that cannot be verified on hardware waits behind a gate that
can.
