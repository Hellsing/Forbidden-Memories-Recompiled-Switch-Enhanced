---
name: Upstream sync
description: Merge an upstream stable release into this Switch fork without rebasing, resolve conflicts by ownership, re-tag the Switch build, and verify the sync. Use when upstream publishes vX.Y.Z or a merge conflict needs a decision.
---

# Upstream sync

`master` is upstream plus the Switch port, kept up by **merges**. Never rebase,
amend or force-push it. Never rewrite a published tag.

Read `notes/switch.md` → "Fork releases" and
`docs/agent/rules/20-fork-and-upstream.md` before acting.

## 1. Inspect

```sh
python tools/agent/upstream_status.py
git status --short --branch
git config --get merge.ours.driver   # must print true
```

If the tree is dirty or the driver is missing, stop and fix that first:

```sh
python tools/agent/setup_repo.py
```

## 2. Merge

```sh
git fetch upstream tag vX.Y.Z
git switch master
git merge vX.Y.Z
```

The merge commit message is `Merge upstream vX.Y.Z` unless the project already
uses a different generated message.

## 3. Resolve by ownership

| Path | Decision |
| --- | --- |
| `src/game/`, `config/`, `tools/project/`, `notes/` | Upstream, unless the Switch port genuinely needs a change |
| `src/pc/`, `tools/pc/`, `tests/pc/`, `mods/` | Preserve both intents; test both |
| `README.md` | Ours (`merge=ours`) |
| `AGENTS.md`, `.opencode/`, `tools/agent/`, `.githooks/`, `docs/agent/` | Ours (`merge=ours`) |
| `.github/workflows/switch-*` | Ours |
| Upstream workflows | Keep the files; they stay disabled |
| `.gitignore` | Union is configured; keep both sets of entries |

Rules:

- Do not delete fork-owned files to "finish" a merge.
- Do not accept an upstream memory-layout change without reading the Switch
  memory notes; the token ranges are cut in two on Horizon.
- If a conflict touches matching bytes, memory layout or save format and you
  cannot explain both sides, abort.

```sh
git merge --abort
```

Then open an issue listing the conflicting files. A correct abort beats a
plausible guess.

## 4. Verify

```sh
python tools/agent/rules_check.py
python -m unittest discover -s tools/agent/tests
git diff --check
```

Then, on macOS/CI:

```sh
MEMORIES_VERSION=vX.Y.Z-switch.1 python3 tools/pc/build.py --target switch
python3 tools/pc/package_switch.py --version vX.Y.Z-switch.1
```

Console smoke: use the `switch-port` checklist. A merge is not accepted until
the built `.nro` starts and loads an existing save.

## 5. Tag and release

```sh
git tag -a vX.Y.Z-switch.1 -m "vX.Y.Z-switch.1: the Switch homebrew on upstream vX.Y.Z"
git push origin master
git push origin vX.Y.Z-switch.1
```

`switch-sync-upstream.yml` may already have done the merge and tag. Check before
duplicating:

```sh
git tag --list "vX.Y.Z-switch.*"
git log --oneline -5
```

The tag push starts `switch-release.yml`, which drafts the release. Test the
draft on hardware, then publish. A Switch-only fix after the merge gets
`vX.Y.Z-switch.2`, `.3`, and so on.

## 6. After the merge

- Confirm the only active workflows are `switch-release.yml`,
  `switch-sync-upstream.yml` and `agent-rules.yml`.
- If upstream added a workflow, the sync job should have disabled it. Verify;
  do not enable it.
- Update `notes/switch.md` if Switch behavior changed.
- Record anything a human must know in the PR body and the release notes.
