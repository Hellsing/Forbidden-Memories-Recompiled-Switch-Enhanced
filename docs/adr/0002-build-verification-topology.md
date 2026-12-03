# 0002 — Build and verification topology

- **Status:** Accepted
- **Amended by:** [0005](0005-fork-versioning.md) — a release may be built on
  `ubuntu-24.04` with the same pinned toolchain; macOS remains supported.
- **Date:** 2026-12-02
- **Deciders:** fork maintainer
- **Related:** `.github/workflows/switch-release.yml`, `notes/switch.md` →
  "Building", `docs/agent/rules/10-verification.md`

## Context

The Switch build needs macOS on Apple Silicon: the pinned LLVM 21 and the guest
IR pass come from the macOS toolchain, and devkitPro supplies devkitA64, libnx
and the portlibs for linking. Development often happens on Windows, where the
same build is not reproducible.

At the same time, a green CI build does not prove the `.nro` boots, lays out
memory correctly, accepts input, or preserves saves on a real console.

Treating these environments as interchangeable produces false "verified" claims.

## Decision

Four environments, four authorities:

| Environment | Authority |
| --- | --- |
| Windows workstation | Analysis, docs, Python tooling, static review, git |
| `macos-26` GitHub runner | Authoritative Switch release build and package |
| Switch 1 + Atmosphère | Acceptance: boot, memory, input, rendering, saves, performance |
| `ubuntu-24.04` runner | Rules, portable native tests, upstream matching build |

Rules:

1. A release build is claimed only from macOS Apple Silicon — the `macos-26`
   tag job, or a local machine with the documented toolchain. While GitHub's
   hosted macOS pool returns no runner (on 2026-12-02 it cancelled every macOS
   job with zero steps after the 15-minute acquisition timeout), branch and
   pull-request runs build the same tree on `ubuntu-24.04` with the same
   pinned LLVM 21 and devkitA64. That build verifies the tree; it is not a
   release build.
2. Console acceptance is a separate, mandatory gate for a release.
3. `evidence-verify` reports each environment separately; an unrun phase is
   `NOT PERFORMED`.
4. The release workflow builds the tag, not a branch, so the artifact maps to a
   commit.
5. Windows-local instructions never include an improvised cross-build.

## Consequences

Good:

- Claims match evidence.
- Releases have a clear provenance chain: tag → CI run → artifact → console pass.
- Contributors on any OS can still do useful work.

Costs:

- A maintainer needs access to macOS CI (or hardware) and a Switch for a release.
- Some changes cannot be fully verified by the author alone; they need a named
  owner and an issue for the missing console run.
- CI minutes are spent on macOS for every push and PR to `master`.

## Alternatives considered

- **Build on Windows with devkitPro/MSYS2.** The documented pipeline pins macOS
  LLVM and the guest IR pass; a Windows path would be a new, unverified
  toolchain. Rejected unless an ADR proves it reproducible.
- **Trust CI as release acceptance.** Cheaper, but misses Horizon memory layout,
  input, rendering and save behavior. Rejected.
- **Emulator-only acceptance.** Useful for smoke, not for memory layout, GPU
  load, SD card rename behavior, or clocks. Rejected as the final gate.
