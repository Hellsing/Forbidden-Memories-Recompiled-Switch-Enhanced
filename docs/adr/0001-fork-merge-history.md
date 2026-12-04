# 0001 — Merge-only fork history

- **Status:** Superseded by [ADR 0008](0008-switch-only-repository.md)
- **Date:** 2026-12-02
- **Deciders:** fork maintainer
- **Related:** `notes/switch.md` → "Fork releases", `.gitattributes`,
  `switch-sync-upstream.yml`

## Context

This repository is a long-lived fork. Upstream ships stable releases; the fork
adds a Switch port and must keep following them without carrying a diverging
rewrite of the whole tree.

A rebase-based fork would rewrite `master` on every upstream release. That
breaks published tags, other clones, and the release provenance the `.nro`
builds rely on. It also makes conflicts harder to reason about, because every
local commit is replayed onto a new base.

## Decision

1. `master` is upstream plus the Switch port, advanced by **merge commits** from
   upstream stable tags. Never rebase, amend or force-push `master`.
2. Published tags are immutable. Fix forward with a new `-switch.N`.
3. Fork-owned files are protected with `merge=ours` in `.gitattributes`:
   `README.md`, `AGENTS.md`, `.opencode/**`, `.githooks/**`, `tools/agent/**`,
   `docs/agent/**`, `.github/workflows/agent-rules.yml`.
4. The merge driver is configured per clone by `tools/agent/setup_repo.py` and
   by the sync workflow. `rules_check.py` warns when it is missing.
5. Upstream workflows remain in the tree for clean merges but are disabled on
   this fork. Only `switch-*` and `agent-rules` run.
6. A conflicting automated merge is aborted and opened as an issue. Manual
   resolution follows `docs/agent/rules/20-fork-and-upstream.md`.

## Consequences

Good:

- History is append-only and auditable.
- Tags and releases stay valid.
- The fork can follow upstream without owning the decompilation.
- Fork-owned agent files never conflict silently.

Costs:

- `master` has merge commits; linear-history tools are less useful.
- Every clone must configure the merge driver, or merges touching protected
  files fail loudly.
- Upstream workflow files accumulate and must stay disabled.
- A bad merge is fixed forward, not erased.

## Alternatives considered

- **Rebase the Switch port onto each upstream tag.** Cleaner linear history, but
  rewrites `master`, invalidates tags, and makes every local clone recover by
  force. Rejected.
- **A separate downstream repository with patches.** Avoids merge conflicts but
  loses upstream history and makes `git blame` and release provenance worse.
  Rejected.
- **Submodule or vendored upstream.** Adds a second versioning problem and
  breaks the single-tree build. Rejected.
