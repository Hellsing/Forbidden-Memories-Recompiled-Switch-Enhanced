# 20 — Fork and upstream

## Remote model

`notes/switch.md` describes the maintainer's clone as `origin` = upstream and
`fork` = the fork. This clone uses the conventional names:

| Remote | URL | Role |
| --- | --- | --- |
| `origin` | `Hellsing/Yu-Gi-Oh-Forbidden-Memories-Recompiled` | This fork; push here |
| `upstream` | `krystalgamer/Yu-Gi-Oh-Forbidden-Memories-Recompiled` | Read-only; fetch tags |

Translate the notes' commands accordingly:

```text
notes/switch.md          this clone
git fetch origin tag X   git fetch upstream tag X
git push fork master     git push origin master
```

Never push to `upstream`. The local hook and OpenCode permissions block it.

## Branch model

- `master` — upstream plus the Switch port. Merge-only.
- `feat/*`, `fix/*`, `chore/*` — short-lived work branches.
- `origin/feat/switch-port` and `origin/feat/starchip-multiplier-mod` are
  historical; do not resurrect them as the base.

Do not rebase `master`. A feature branch may be rebased before review if it has
never been shared, but the final integration is a merge.

## Merge protocol

1. `python tools/agent/upstream_status.py` — identify the stable tag.
2. `python tools/agent/setup_repo.py` — ensure `merge.ours.driver` is `true`.
3. Clean tree, on `master`.
4. `git fetch upstream tag vX.Y.Z`.
5. `git merge vX.Y.Z`.
6. Resolve by ownership (below).
7. Verify: rules, unit tests, `macos-15` build, console smoke.
8. Tag `vX.Y.Z-switch.1`; push `master` then the tag.

The automated sync (`switch-sync-upstream.yml`) does 1–5 and tags `.1` when the
merge is clean. A conflicting merge is aborted and an issue is opened. Manual
resolution follows the same protocol.

## Conflict ownership

| Path | Default |
| --- | --- |
| `src/game/`, `config/`, `tools/project/`, `notes/` | Upstream |
| `languages/` | Upstream |
| `README.md` | Ours (`merge=ours`) |
| `AGENTS.md`, `.opencode/`, `tools/agent/`, `.githooks/`, `docs/agent/` | Ours (`merge=ours`) |
| `docs/adr/`, `docs/product/` | Fork-owned; merge manually if upstream adds files |
| `.github/workflows/switch-*` | Ours |
| `.github/workflows/agent-rules.yml` | Ours |
| Upstream workflows | Keep the files, keep them disabled |
| `src/pc/`, `tools/pc/`, `tests/pc/`, `mods/` | Preserve both intents |

Stop and abort if a conflict touches matching bytes, the guest token map, the
save format, or the mod linkage table and you cannot explain both sides.

## Workflow policy

Active on this fork:

- `switch-release.yml` — build every push/PR; draft on `v*-switch.*` and `v*-dev.*` tags.
- `switch-sync-upstream.yml` — every six hours; merges a stable upstream tag.
- `agent-rules.yml` — repository invariants on PR and `master`.

Disabled on this fork (upstream files stay in the tree):

`matching-build.yml`, `overlay-build.yml`, `metadata.yml`, `pc-build.yml`,
`pc-release.yml`.

When upstream adds a workflow, the sync job disables it. Verify with
`gh workflow list` after a merge. Never enable one to "see if it works"; run the
equivalent locally or in a throwaway fork.

## Tags

```text
vX.Y.Z-switch.N      a full release, built on the stable upstream release vX.Y.Z
vX.Y.Z-dev.N         a fork milestone, published as a GitHub pre-release
```

- `X.Y.Z` must be a stable upstream release, no hyphen; a `-dev.N` tag names
  that base in its notes even when it is not a rebuild of a newer tag.
- `N` starts at 1; increments for Switch-only fixes or the next milestone.
- Annotated tags only. Never move or delete a published tag.
- The tag message names the upstream base.
- A `-dev.N` release is a pre-release: never `/releases/latest`, never published
  before a console pass.

## Rollback

Before pushing:

```sh
git reset --hard ORIG_HEAD   # only with explicit confirmation
```

After pushing: revert the commit or fix forward with a new tag. Never rewrite
`master` or a published tag to hide a bad merge.
