# 0004 — ECC-based agent operating system

- **Status:** Accepted; amended by [0008](0008-switch-only-repository.md)
- **Date:** 2026-12-02
- **Deciders:** project maintainer
- **Related:** `AGENTS.md`, `.opencode/`, `tools/agent/`, `.githooks/`,
  `.github/workflows/agent-rules.yml`

## Context

The repository is a long-lived project with a platform-specific build,
retail-data boundaries, and releases that need hardware acceptance. Agents working here can produce plausible but wrong changes:
rebase `master`, commit a disc image, claim a Windows build, weaken a save-state
check, or "clean up" intentionally odd matching code.

A prose-only `AGENTS.md` is easy to skip. Generic coding-agent defaults do not
know this project's authorities or evidence rules.

## Decision

Adopt an ECC-based operating system with five layers:

1. **Contract** — `AGENTS.md`, loaded every session. Product, invariants,
   authority per environment, workflow, stop conditions.
2. **Rules** — `docs/agent/rules/`, loaded on demand. Detail without context
   bloat.
3. **Procedures** — `.opencode/skills/` with four project skills:
   `switch-port`, `switch-release`, `c-review`, `evidence-verify`.
4. **Executable checks** — `tools/agent/`:
   `preflight.py`, `rules_check.py`, `verify.py`, `setup_repo.py`, with unit
   tests.
5. **Guards** — `.githooks/` locally, `agent-rules.yml` in CI, and
   `.opencode/opencode.json` permissions for destructive operations.

Design rules:

- A mechanical invariant must be checked by code, not only described.
- A claim of verification must name the environment.
- Automation reports and blocks; it does not merge, tag, or publish.
- Project-owned surface is ordinary repository content; no merge attributes or
  upstream remote convention is required.

## Consequences

Good:

- Invariants are enforced before commit and in CI.
- Agents get a small always-on contract and load detail only when needed.
- Review and release procedures are repeatable across sessions.
- The project can evolve the system without external coupling.

Costs:

- Another surface to maintain; stale rules are worse than none.
- Hooks require a one-time `setup_repo.py` per clone.
- CI has a new required check to keep green.
- The rules must be updated when the build, release, or memory model changes.

## Alternatives considered

- **Prose-only `AGENTS.md`.** Low effort, low enforcement. Rejected.
- **Vendor the full ECC skill set into the repo.** Hundreds of irrelevant
  skills, large merge surface, context bloat. Rejected; use the local install
  and add only project skills.
- **A custom agent framework.** Duplicates ECC, loses the existing reviewer and
  verification skills. Rejected.
- **Rely on CI alone.** Catches repository invariants, misses local history
  rewrites and console claims. Rejected.

## Maintenance

Update the system in the same change that invalidates it. See
`docs/agent/README.md` → "Changing the system".
