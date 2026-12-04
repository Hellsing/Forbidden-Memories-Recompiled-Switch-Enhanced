# 0002 — Build and verification topology

- **Status:** Accepted; amended by [0005](0005-fork-versioning.md) and
  [0008](0008-switch-only-repository.md)
- **Date:** 2026-12-02
- **Deciders:** project maintainer
- **Related:** `.github/workflows/switch-release.yml`, `notes/switch.md` →
  "Building", `docs/agent/rules/10-verification.md`

## Context

The Switch build needs a POSIX host: the pinned LLVM 21, the guest IR pass,
`pkg-config`, and devkitPro's devkitA64, libnx and portlibs. Linux and macOS
Apple Silicon provide that; native Windows does not. Development often happens
on Windows, where the same build is not reproducible.

At the same time, a green CI build does not prove the `.nro` boots, lays out
memory correctly, accepts input, or preserves saves on a real console.

Treating these environments as interchangeable produces false "verified" claims.

## Decision

Four environments, four authorities:

| Environment | Authority |
| --- | --- |
| Windows workstation | Analysis, docs, Python tooling, static review, git; host tests under WSL2 |
| `ubuntu-24.04` runner | Authoritative Switch release build, package and host tests |
| macOS Apple Silicon | Supported local Switch build with the same sources |
| Switch 1 + Atmosphère | Acceptance: boot, memory, input, rendering, saves, performance |

Rules:

1. A release build is claimed from the `ubuntu-24.04` tag job, or from a local
   Linux/macOS machine with the documented toolchain. Both use the same pinned
   LLVM 21 and devkitA64.
2. Console acceptance is a separate, mandatory gate for a release.
3. `evidence-verify` reports each environment separately; an unrun phase is
   `NOT PERFORMED`.
4. The release workflow builds the tag, not a branch, so the artifact maps to a
   commit.
5. Windows-local instructions never include an improvised native cross-build;
   use WSL2 or CI.

## Consequences

Good:

- Claims match evidence.
- Releases have a clear provenance chain: tag → CI run → artifact → console pass.
- Contributors on any OS can still do useful work.

Costs:

- A maintainer needs a Switch for console acceptance.
- Some changes cannot be fully verified by the author alone; they need a named
  owner and an issue for the missing console run.
- CI minutes are spent building on `ubuntu-24.04` for every push and PR to
  `master`.

## Alternatives considered

- **Build on Windows with devkitPro/MSYS2.** The documented pipeline needs
  POSIX devkitPro, `pkg-config` and a host LLVM pass; a Windows path would be a
  new, unverified toolchain. Rejected unless an ADR proves it reproducible.
- **Trust CI as release acceptance.** Cheaper, but misses Horizon memory layout,
  input, rendering and save behavior. Rejected.
- **Emulator-only acceptance.** Useful for smoke, not for memory layout, GPU
  load, SD card rename behavior, or clocks. Rejected as the final gate.
