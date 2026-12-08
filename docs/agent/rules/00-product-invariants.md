# 00 — Product invariants

These are the invariants a reviewer should defend. They are intentionally few.
If a change weakens one, it needs an ADR and an explicit human decision.

## P1. The player brings the disc

The repository never contains retail data. `game/` is ignored, immutable and
never uploaded. No `*.bin`, `*.cue`, `*.iso`, `*.chd`, `*.pbp`, `SLUS_014.11`,
memory cards, save states, or keys.

Enforced by: `.gitignore`, `.githooks/pre-commit`, `tools/agent/rules_check.py`,
`agent-rules.yml`, `.opencode/opencode.json`.

## P2. An update never loses the player's data

`user/` holds saves, save states and settings. Unpacking a new release over the
old install must keep it. A change that touches paths, rename behavior, save
format, or the settings file must be tested as an upgrade, not only as a fresh
install.

Enforced by: release checklist, console acceptance.

## P3. Save states are build-bound

A state records the exact `.nro` build ID. Loading a state from another build is
refused. This is a safety feature, not a bug. Do not weaken it to make a test or
a user request pass.

Enforced by: review, `tests/host/state_*`, console acceptance.

## P4. Switch code mods are link-time

Horizon gives homebrew no executable memory. Code mods are linked into the
`.nro` at build time; only the repository's built-in set runs. Data mods
(textures, cards, text, drops, fusions) load from the SD card.

Enforced by: `-DMEMORIES_BUILTIN_CODE_MODS`, `src/pc/mods/builtin_mods.*`,
review.

## P5. The console is the acceptance authority

A build is not a release. A CI green check is not a console pass. A release note
must say what ran on hardware, with firmware and Atmosphère versions.

Enforced by: `evidence-verify`, `switch-release`, draft-not-published rule.

## P6. Published history is not rewritten

`master` advances by ordinary commits. No rebase, no amend, no force-push, no
rewritten tags. Published releases are immutable.

Enforced by: `.githooks/pre-push`, `.opencode` permissions, `rules_check.py`,
review.

## P7. The build is reproducible from a tag

A tag names the exact source that produced the artifacts. The workflow builds
the tag, not a moving branch. Version strings in the `.nro` and the ZIP match the
tag.

The tag is `vX.Y.Z.N` (or `-beta` / `-dev`) and `X.Y.Z` equals `VERSION`;
`tools/agent/versioning.py` owns that grammar and the shared `N`.

Enforced by: `switch-release.yml`, `rules_check.py`, release checklist.

## P8. No hidden network or telemetry

The Switch build has no update check, telemetry, analytics, or phone-home. A new
network call in the runtime needs an ADR.

Enforced by: review, `rules_check.py` (workflow-level), ADR requirement.

## P9. Matching is byte-exact

For `src/game/` and `config/`, the target is the retail executable's SHA-256,
not "it behaves the same". Preserve instruction bytes, relocations, object
order, section placement and size. This repository has no matching workflow;
verify a matching change with a local private-disc match or in the original
project's tree.

Enforced by: local private-disc match, review.

## P10. One authority per topic

| Topic | Authority |
| --- | --- |
| Matching, decomp, metadata, C conventions | `.github/copilot-instructions.md` |
| Switch platform, memory, toolchain, packaging | `notes/switch.md` |
| Agent workflow and evidence | `AGENTS.md` + `docs/agent/` |
| Expensive decisions | `docs/adr/` |
| Release quality | `docs/product/quality-bar.md` |

When two documents disagree, the more specific authority wins, and the
disagreement is fixed in the same change.
