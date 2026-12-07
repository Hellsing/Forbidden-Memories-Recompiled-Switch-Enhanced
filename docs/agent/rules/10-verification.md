# 10 — Verification topology

The repository has four environments with different authority. A verification
claim must name one.

| Environment | What it proves | What it cannot prove |
| --- | --- | --- |
| Windows workstation | Rules, docs, Python tooling, static review, git state; host tests under WSL2; local Switch artifacts through `tools/switch/dist.py` in the ext4 WSL clone | Native Switch build in the Windows checkout, console behavior |
| `ubuntu-24.04` GitHub runner | Rules, portable CMake tests, pinned LLVM 21 + guest IR pass, devkitA64/libnx, `.nro` and ZIP | Real hardware behavior |
| macOS Apple Silicon | The same Switch build locally with devkitPro | CI automation |
| Switch 1 + Atmosphère | Boot, memory layout, input, rendering, saves, performance | Clean reproducible build |

This repository has no matching workflow. A change to matching code is verified
with a local private-disc match or in the original project's tree; say which one
you used.

## Commands by phase

```sh
# 0. What can this machine do?
python tools/agent/preflight.py

# 1. Repository invariants
python tools/agent/rules_check.py

# 2. Agent tooling tests
python -m unittest discover -s tools/agent/tests

# 3. Host tests (Linux/macOS; WSL2 on Windows)
cmake -S . -B tmp/switch/cmake-test -DBUILD_TESTING=ON
cmake --build tmp/switch/cmake-test
ctest --test-dir tmp/switch/cmake-test --output-on-failure

# 4a. Local Switch artifact (Windows + WSL2, Linux or macOS Apple Silicon)
#     In the ext4 clone, never the /mnt/c checkout (9p: ~1 h vs ~10 min).
cd ~/src/YuGiOh && git pull --ff-only
python3 tools/switch/dist.py --jobs 8
# copy only dist/ back to the Windows checkout (notes/wsl2.md)

# 4b. Release build (Linux or macOS Apple Silicon; CI on ubuntu-24.04)
MEMORIES_VERSION=vX.Y.Z-switch.N python3 tools/switch/build.py
python3 tools/switch/package_switch.py --version vX.Y.Z-switch.N
python3 tools/switch/test_package.py --version vX.Y.Z-switch.N

# 5. Console
nxlink -s tmp/switch/memories.nro
```

A local artifact is the `dist/` folder `dist.py` writes and its package smoke
test; `tmp/switch/memories.nro` is an intermediate. `build_switch.py` exits
with code 2 in a `/mnt/c` checkout; `MEMORIES_ALLOW_9P_BUILD=1` overrides that
deliberately.

`python tools/agent/verify.py` runs 0–2 and the diff check. Add `--cmake` for
phase 3 when the toolchain exists; add `--switch-build` on Linux or macOS
Apple Silicon.

For a release, `python tools/agent/release_preflight.py --version vX.Y.Z-switch.N`
composes 0–2, the package smoke test, and the tag, build-label, console and
notes gates into one `PASS` / `FAIL` / `NOT PERFORMED` report. Exit `2` means
nothing failed but the tree is not releasable yet.

## Evidence format

```text
VERIFICATION REPORT — <task> — <commit>

Local:    preflight PASS · rules PASS · unit PASS (N) · native NOT PERFORMED
Build:    ubuntu-24.04 NOT PERFORMED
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
impossible; say which and what remains local. Never force-push and never publish
a release before console acceptance. A `NOT PERFORMED` phase is recorded in the
commit body, not hidden by skipping the commit.

## Definition of done by change type

| Change | Must pass | Must state |
| --- | --- | --- |
| Docs/rules | `rules_check.py`, link check | No build claim |
| `tools/agent/**` | Unit tests, rules | Python version |
| Agent skills/commands | Rules; skill description is discoverable | Which skill was loaded |
| Shared runtime C | Relevant `tests/host/` CTest + CI | Which tests ran |
| Switch platform C | `ubuntu-24.04` build + console smoke; a local artifact is `tools/switch/dist.py` + package smoke test, not `tmp/switch` | Firmware/Atmosphère |
| Release | Console + package inspection | Build ID, SHA-256 |
| Matching | Local private-disc SHA-256 | Clean vs incremental |

## Failure handling

- A failing check is fixed, or the change is reverted. It is not re-run until it
  happens to pass.
- A flaky test is quarantined with an issue and a named owner; it is not deleted.
- If local and CI disagree, the difference is the bug until explained.
- If a check cannot run, say why and who can run it. Do not lower the bar.
