# 0005 — Fork versioning: upstream releases and dev pre-releases

- **Status:** Accepted
- **Date:** 2026-12-03
- **Deciders:** fork maintainer
- **Related:** `.github/workflows/switch-release.yml`, `.github/workflows/agent-rules.yml`,
  `tools/agent/rules_check.py`, `docs/adr/0002-build-verification-topology.md`,
  `notes/switch.md` → "Fork releases"

## Context

The fork used one tag family, `vX.Y.Z-switch.N`, for a Switch build of the
upstream release `vX.Y.Z`. It has started to ship its own milestones (the
controller-driven panels, the fusion field badge), which are not a rebuild of a
new upstream release. Numbering those as another `-switch.N` would claim an
upstream base they do not have.

GitHub marks a release as a pre-release with a flag, and `/releases/latest`
ignores pre-releases. The tag itself carries no such meaning; the workflow must.

The release build host also changed: GitHub's hosted macOS pool returned no
runner on 2026-12-02 and 2026-12-03 (jobs cancelled with zero steps after the
acquisition timeout), while `ubuntu-24.04` built the same tree with the same
pinned LLVM 21 and devkitA64 and passed the portable suite. ADR 0002 named
macOS as the release authority; keeping that rule would mean no release can be
built while the pool is down.

## Decision

Two tag families, both immutable once pushed:

| Tag | Meaning | GitHub release |
| --- | --- | --- |
| `vX.Y.Z-switch.N` | a Switch build of upstream release `vX.Y.Z`; `N` counts Switch-only fixes | full release, `/releases/latest` |
| `vX.Y.Z-dev.N` | a fork milestone, not an upstream rebuild | **pre-release**, never `/releases/latest` |

Rules:

1. A `-dev.N` tag names the upstream base it builds on in its release notes
   (`UPSTREAM_BASE` in the workflow until a dev line follows a newer upstream
   release).
2. Both families are validated by `tools/agent/rules_check.py` and by the
   workflow's "Release tag" step; a tag that matches neither fails the run.
3. A tag run drafts a GitHub release; it is published only after a console
   pass. A published release is never edited to flip its pre-release flag.
4. Release builds run on `ubuntu-24.04` with the pinned LLVM 21 and devkitA64,
   the same sources a macOS build uses. macOS on Apple Silicon remains a
   supported build host and may be used locally; it is no longer required for
   a CI release. This amends the build-host rule of ADR 0002.
5. Artifact names keep the platform suffix:
   `yfm-redecomp-<tag>-switch.nro` / `.zip`.

## Consequences

Good:

- A milestone can ship without pretending to be an upstream release.
- Pre-release status is explicit and `/releases/latest` stays a stable build.
- Releases no longer depend on a single, currently unreliable runner pool.

Costs:

- Two tag patterns and their validation must stay in sync across the workflow,
  rules checker, tests and docs.
- A dev release is not the default download; users must find it under
  "Pre-releases" or a direct link.

## Alternatives considered

- **Reuse `-switch.N` for milestones.** Rejected: it claims an upstream base
  the build does not have.
- **Wait for macOS capacity.** Rejected as a release gate; the same tree and
  toolchain versions build on Linux and the output is verified by the portable
  suite.
- **Publish dev builds as full releases.** Rejected: they would become
  `/releases/latest` and displace the stable upstream-based build.
