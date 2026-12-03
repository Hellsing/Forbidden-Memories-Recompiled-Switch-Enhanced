# 10 — Verification topology

The repository has four environments with different authority. A verification
claim must name one.

| Environment | What it proves | What it cannot prove |
| --- | --- | --- |
| Windows workstation | Rules, docs, Python tooling, static review, git state, the native CTest tree with the pinned llvm-mingw | Switch build, console behavior |
| `macos-15` GitHub runner | Pinned LLVM 21 + guest IR pass, devkitA64/libnx, `.nro` and ZIP | Real hardware behavior |
| Switch 1 + Atmosphère | Boot, memory layout, input, rendering, saves, performance | Clean reproducible build |
| `ubuntu-24.04` runner | Rules, portable CMake tests | Switch package; matching CI is disabled here |

Upstream's `matching-build.yml`, `pc-build.yml`, `overlay-build.yml`,
`metadata.yml` and `pc-release.yml` are disabled on this fork. A change to
matching code is upstream work: verify it in the upstream tree or with a local
private-disc `make match`, and say which one you used.

## Commands by phase

```sh
# 0. What can this machine do?
python tools/agent/preflight.py

# 1. Repository invariants
python tools/agent/rules_check.py

# 2. Agent tooling tests
python -m unittest discover -s tools/agent/tests

# 3. Native tests (Linux/macOS/CI)
cmake -S . -B tmp/pc/cmake-test -DBUILD_TESTING=ON
cmake --build tmp/pc/cmake-test
ctest --test-dir tmp/pc/cmake-test --output-on-failure

# Windows: the same gate CI's core-windows job runs, with the pinned
# llvm-mingw, Ninja, CMake and static libraries. MSVC is not supported: a
# Visual Studio cache builds 64-bit and silently skips every -m32 test.
python tools/pc/check_pc_windows.py

# Native smoke gate, with the retail disc and the pinned 32-bit toolchain.
# This is the upstream tree's gate, not a Switch gate.
make check-pc

# 4. Switch build (macOS Apple Silicon)
MEMORIES_VERSION=vX.Y.Z-switch.N python3 tools/pc/build.py --target switch
python3 tools/pc/package_switch.py --version vX.Y.Z-switch.N

# 5. Console
nxlink -s tmp/pc/switch/memories.nro
```

`python tools/agent/verify.py` runs 0–2 and the diff check. Add `--cmake` for
phase 3 when the toolchain exists; add `--switch-build` on Apple Silicon.

## Evidence format

```text
VERIFICATION REPORT — <task> — <commit>

Local:    preflight PASS · rules PASS · unit PASS (N) · native NOT PERFORMED
Build:    macos-15 NOT PERFORMED
Console:  NOT PERFORMED (owner: <name or issue>)
Security: retail PASS · secrets PASS · workflows PASS
Overall:  LOCAL PASS / TARGET NOT VERIFIED
```

Rules:

- Quote the command and the result.
- A skipped phase is `NOT PERFORMED`, not `PASS`.
- A warning is an accepted risk or a failure; it is never a pass.
- Do not run a destructive or environment-inappropriate command to fill a row.

## Done means committed and pushed

Verification is not the handover. After the checks pass, commit the intended
change with its evidence (`AGENTS.md` §5.5), push it, then confirm:

```sh
git status --short                  # empty
git log -1 --oneline                # the commit you name in the report
git status -sb                      # no "ahead"
git rev-list --count '@{u}..HEAD'   # 0
```

A task that changes the tree ends on `origin`, and the report names the pushed
hash. An uncommitted or unpushed handover is incomplete unless the user
explicitly asked for a review-only diff, a no-commit checkpoint, or the push is
impossible; say which and what remains local. Never force-push, never push
`upstream`, and never publish a release before console acceptance. A
`NOT PERFORMED` phase is recorded in the commit body, not hidden by skipping the
commit.

## Definition of done by change type

| Change | Must pass | Must state |
| --- | --- | --- |
| Docs/rules | `rules_check.py`, link check | No build claim |
| `tools/agent/**` | Unit tests, rules | Python version |
| Agent skills/commands | Rules; skill description is discoverable | Which skill was loaded |
| Native C | Relevant CTest + CI | Which tests ran |
| Switch platform C | `macos-15` build + console smoke | Firmware/Atmosphère |
| Upstream merge | Build + console + tag | Merge commit, conflicts |
| Release | Console + package inspection | Build ID, SHA-256 |
| Matching | `make match` SHA-256 | Clean vs incremental |

## Failure handling

- A failing check is fixed, or the change is reverted. It is not re-run until it
  happens to pass.
- A flaky test is quarantined with an issue and a named owner; it is not deleted.
- If local and CI disagree, the difference is the bug until explained.
- If a check cannot run, say why and who can run it. Do not lower the bar.
