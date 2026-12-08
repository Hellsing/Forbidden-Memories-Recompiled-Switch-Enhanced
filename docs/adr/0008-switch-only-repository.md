# 0008 — The repository is Switch-only

Date: 2026-12-04
Status: Accepted

## Context

The project began as a fork of the original Yu-Gi-Oh! Forbidden Memories
Recompiled repository. It carried the upstream PC build system, the Windows,
Linux, macOS and Android targets, the matching/decompilation tooling, the FM
Editor, the mod SDK, the host-native C test tree, and an upstream sync
workflow with fork-specific merge rules. The only product this repository
ships is the Nintendo Switch homebrew `.nro` and its SD-card ZIP.

The mixed surface caused real problems:

- Users read the README as a PC project with a Switch port attached.
- Windows users expected a native `.nro` build that the toolchain cannot
  produce: the build needs POSIX devkitPro, `pkg-config`, and a host LLVM 21
  build of the guest IR pass.
- Upstream merges repeatedly conflicted across fork-owned paths that had no
  product purpose.
- CI spent time on PC targets and PC tests that do not guard the shipped
  artifact.

## Decision

This repository is a standalone, Switch-only project.

1. `tools/switch/build.py` is the only game build entry point. It always
   targets the Switch; there is no `--target`.
2. The PC builds, the matching/decompilation tools, the FM Editor, the mod SDK
   and the PC/macOS/Android packaging are removed. They remain available in
   the original repository, which the README links to.
3. `src/pc/` stays: it is the shared native runtime the Switch build compiles,
   not a PC build target. `config/pc/` stays for the same reason.
4. A small portable host test tree stays in `tests/host/` and `CMakeLists.txt`
   for save files, save states, the mod loader and guest memory. It is a test
   harness, not a PC product. CI runs it before the Switch build.
5. Linux and macOS Apple Silicon are the supported build hosts. Windows builds
   the `.nro` through WSL2 or the `ubuntu-24.04` CI workflow; native Windows is
   not supported.
6. The upstream sync workflow, the `upstream` remote convention, the merge
   drivers and the fork-owned path attributes are removed. Published history
   and tags are not rewritten. The fork relationship on GitHub is a repository
   setting, not a tree change.
7. Attribution is kept in `README.md`, the packaged README and `LICENSE`. The
   project is not affiliated with or endorsed by the original authors or
   Konami.

## Consequences

- One build path, one release workflow, and one artifact to test.
- Windows users have a documented path (WSL2/CI) instead of a half-working
  native build.
- Upstream updates are never merged automatically. An import is an explicit,
  reviewed sync: a `merge/...` branch and a merge commit, with the PC surface
  kept deleted ([0013](0013-upstream-sync-and-versioning.md)).
- Host regression coverage is smaller. The Switch build, package smoke test
  and console acceptance are the primary gates; the portable host tests cover
  the units that are most expensive to debug on hardware.
- Release tags follow `vX.Y.Z.N` (and `-beta` / `-dev`) from
  [0013](0013-upstream-sync-and-versioning.md); the older
  `vX.Y.Z-switch.N` / `vX.Y.Z-dev.N` tags stay as published history.
- The original authors' MIT notice remains; the port's additions keep their
  own copyright.
- Source comments may still name the original project's PC tools (for example
  `tools/pc/build_game32.py`) when explaining a historical layout or test.
  Those are evidence references, not build instructions; the tools live
  upstream.

## Alternatives considered

- **Keep the fork and hide the PC surface in docs only.** Rejected: the build
  system, CI cost and Windows expectation would remain.
- **Delete all host tests.** Rejected: save, state and mod-loader regressions
  are cheaper to catch on the host than on a console, and CI already runs
  Ubuntu.
- **Rewrite `src/pc/` to `src/switch/`.** Rejected: it is the shared runtime,
  and the rename would touch every include without changing behavior.
- **Add a native Windows `.nro` build.** Rejected: devkitPro, `pkg-config`
  and the host LLVM pass are POSIX-shaped; a native path would be a separate
  research project with no deliverable today.
