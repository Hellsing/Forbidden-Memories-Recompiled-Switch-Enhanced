# 0001 — The upstream of record is krystalgamer

Date: 2026-12-02
Status: Superseded by [ADR 0008](0008-switch-only-repository.md)

## Context

This fork's `master` is upstream plus the Switch port. Until now the sync
workflow, `README.md` and `notes/switch.md` named
`Unchiga/Yu-Gi-Oh-Forbidden-Memories-Recompiled` as the upstream.

That repository was renamed. GitHub's API resolves `Unchiga/...` to
`full_name: krystalgamer/Yu-Gi-Oh-Forbidden-Memories-Recompiled`, and both
names serve the same `v0.3.0` tag object
(`d62e4d4610552ca0f87201fea9369131f17a57f6`). So the old name was stale, not a
different project; the redirect worked, but depending on it is fragile.

The upstream publishes stable releases (`v0.3.0`) and pre-releases
(`v0.3.1-preview.1`, `.2`). `releases/latest` therefore still resolves to
`v0.3.0`, and the sync workflow keeps working.

## Decision

1. The upstream of record is
   `krystalgamer/Yu-Gi-Oh-Forbidden-Memories-Recompiled`.
   `switch-sync-upstream.yml`, `switch-release.yml`, the README links and
   `notes/switch.md` name it directly.
2. `master` tracks the upstream's `master` by real merge commits, never a
   rebase.
3. The sync workflow follows stable `vX.Y.Z` releases only. Pre-release tags
   are not merged automatically; a manual run may name one.
4. A merge of upstream `master` with no stable release behind it ships as a
   CI artifact for console testing. It gets no `-switch.N` tag until either the
   upstream publishes a stable release or the operator asks for a dev release
   after a console pass.

## Consequences

- The sync no longer relies on GitHub's repository redirect.
- After this merge, fork `master` is ahead of every upstream stable release
  and behind upstream `master` only by commits made after `a3c2fcaff`.
- Historical `Unchiga` mentions in `notes/` (research provenance, the pure-C
  audit, contributor credits) are left as they are: they record who did that
  work, not where the repository lives.
