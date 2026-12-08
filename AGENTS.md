# AGENTS.md — Yu-Gi-Oh! Forbidden Memories Recompiled (Nintendo Switch)

This is the operating contract for every AI agent working in this repository.
It does not replace the project's own documentation. It says which document wins,
how work is planned, and what evidence a change must carry.

Read in this order:

1. `.github/copilot-instructions.md` — decompilation, matching, metadata and C
   conventions. Authoritative for `src/game/`, `config/`.
2. `notes/switch.md` — Switch port, toolchain, memory layout, mods, packaging.
   Authoritative for `src/pc/platform/switch*`, `tools/switch/`.
3. `docs/agent/rules/` — repository rules, summarized here.
4. `docs/adr/` — decisions that are expensive to reverse.

If this file and a linked document disagree about platform behavior, the linked
document wins. Update this file in the same change that invalidates it.

---

## 1. Product

**What it is.** A native decompilation/recompilation of *Yu-Gi-Oh! Forbidden
Memories* (PS1, USA, SLUS-01411), built as a `.nro` homebrew for a Nintendo
Switch 1 running Atmosphère. This is a standalone Switch project based on the
original Yu-Gi-Oh! Forbidden Memories Recompiled work; it is not a fork that
tracks upstream releases.

**What ships.** `yfm-redecomp-<version>-switch.nro` and
`yfm-redecomp-<version>-switch.zip`, with SHA-256 files, built from a tag on
`ubuntu-24.04` and drafted as a GitHub release.

**What never ships.** Retail disc data, BIOS files, encryption keys, memory-card
images, or any user save. The player supplies their own legally obtained disc.

**Success.** A player can install the ZIP over an older release, start the
homebrew in place of a game, play with their existing save, use the built-in
mods and menus, and update to the next Switch release without losing data.

---

## 2. Non-negotiables

These are hard rules. A change that violates one is rejected even if it works.

1. **No retail data.** Never commit, read for convenience, upload, or attach
   `game/`, `*.bin`, `*.cue`, `*.iso`, `*.chd`, `*.pbp`, `SLUS_014.11`, memory
   cards, or save states. `game/` is ignored and immutable. BYO disc.
2. **No secrets in the tree.** No credentials, tokens, keys, or `.env` files.
   A credential is never printed, echoed, committed, or passed on a command line.
3. **Switch-only surface.** The PC builds, matching/decompilation tools, FM
   Editor, mod SDK, Android and macOS products do not live here. Their home is
   the original repository linked from `README.md`. Do not reintroduce PC build
   targets, PC test trees, or PC workflows.
4. **Published history is not rewritten.** No rebase, amend, or force-push of
   `master`. Never rewrite a published tag. Fix forward with a new commit.
5. **Switch code mods are link-time only.** Horizon gives homebrew no executable
   memory. Never add `dlopen`/`mmap(PROT_EXEC)` loading of mod code on Switch.
   Code mods ship inside the `.nro`; data mods load from the SD card.
6. **Save states are build-bound.** A state is tied to the exact `.nro` build ID.
   Refusing a foreign state is correct. Never weaken that check to make a test
   pass.
7. **No silent dependency growth.** A new runtime dependency, vendored tool, or
   network call in the build needs an ADR and a license/size review.
8. **Only the Switch workflows run.** `switch-release.yml` and
   `agent-rules.yml` are active. Do not add PC, matching, or upstream-sync
   workflows.
9. **Matching is byte-exact.** For `src/game/` and `config/`, functional
   equivalence is not enough. Preserve instruction bytes, relocations, object
   order, section placement, size and the final SHA-256. Do not simplify
   intentionally odd source to make it prettier.
10. **"Verified" names its environment.** Local Windows analysis is not a build.
    A green CI build is not console acceptance. State which one you actually did.
11. **Attribution stays.** The original authors' MIT notice and credits stay in
    `README.md`, the packaged README and `LICENSE`. Do not imply endorsement.

---

## 3. Repository map

| Path | Owns | Change rule |
| --- | --- | --- |
| `src/game/`, `config/` | Decompilation and matching | Retail bytes win |
| `src/pc/` | Shared native runtime, including the Switch platform layer | Edit carefully |
| `tools/switch/` | Switch build, packaging, guest IR pass, package smoke test | Project-owned |
| `tests/host/`, `CMakeLists.txt` | Portable host tests (save, state, mod, memory) | Project-owned |
| `mods/` | Built-in code mods and data mods | Edit carefully |
| `languages/` | European text packs used by the port | Retail bytes win |
| `notes/` | Durable research and workflows | Edit carefully |
| `AGENTS.md`, `.opencode/`, `docs/agent/`, `tools/agent/`, `.githooks/` | Agent operating system | Project-owned |
| `docs/adr/`, `docs/product/` | Decisions and product quality bar | Project-owned |
| `.github/workflows/switch-*`, `agent-rules.yml` | Switch build, release and invariants | Project-owned |

Rules for the map:

- Read `notes/switch.md` before touching any Switch-specific file.
- Read `.github/copilot-instructions.md` before touching matching code.
- Keep scratch work under `tmp/`; it is ignored. Never use paths outside the
  repository for build output, probes or logs.
- Generated output under `tmp/` is never edited or committed.
- `src/pc/` keeps its historical name: it is the shared runtime, not a PC
  product. Do not rename it.

---

## 4. Environment and verification

There are four environments. They are not interchangeable.

| Environment | Can do | Cannot do | Authority |
| --- | --- | --- | --- |
| Windows workstation | Docs, rules, Python tooling, static review, git work, the portable host tests under WSL2, and local Switch artifacts through `tools/switch/dist.py` in the ext4 WSL clone | Native Switch build in the Windows checkout, console run | Analysis and rules host |
| `ubuntu-24.04` GitHub runner | Rules, portable CMake tests, and the Switch release build (pinned LLVM 21 + devkitA64) | Real console behavior | Release-build and regression authority |
| macOS Apple Silicon | The same Switch build with devkitPro (supported local host) | CI automation | Supported build host (ADR 0005) |
| Switch 1 + Atmosphère | Boot, memory layout, input, rendering, saves, performance | Reproducible clean build | Acceptance authority |

### Commands

```sh
# Repository + agent preflight (safe everywhere)
python tools/agent/preflight.py
python tools/agent/rules_check.py
python -m unittest discover -s tools/agent/tests

# One release-gate report: PASS / FAIL / NOT PERFORMED (exit 0 / 1 / 2 / 3)
python tools/agent/release_preflight.py --version vX.Y.Z.N

# The next free tag under VERSION (release, or --kind beta / --kind dev)
python tools/agent/versioning.py next

# Portable host tests (Linux/macOS; runs under WSL2 on Windows)
cmake -S . -B tmp/switch/cmake-test -DBUILD_TESTING=ON
cmake --build tmp/switch/cmake-test
ctest --test-dir tmp/switch/cmake-test --output-on-failure

# Local Switch artifact (Windows + WSL2, or Linux/macOS Apple Silicon).
# Build in the ext4 clone, never in the /mnt/c checkout: a full build there
# takes ~1 h instead of ~10 min, and build_switch.py refuses it.
cd ~/src/YuGiOh
git pull --ff-only
python3 tools/switch/dist.py --jobs 8
# then copy only dist/ back to the Windows checkout
# (notes/wsl2.md, "Collect the artifacts on Windows")

# Release build (Linux or macOS Apple Silicon; CI on ubuntu-24.04)
MEMORIES_VERSION=vX.Y.Z.N python3 tools/switch/build.py
python3 tools/switch/package_switch.py --version vX.Y.Z.N
python3 tools/switch/test_package.py --version vX.Y.Z.N

# Deploy to a networked console
nxlink -s tmp/switch/memories.nro
```

A local build is the `dist/` folder `tools/switch/dist.py` writes, with its
package smoke test; `tmp/switch/memories.nro` is an intermediate and is never
handed over. `build_switch.py` exits with code 2 in a `/mnt/c` checkout;
`MEMORIES_ALLOW_9P_BUILD=1` overrides that deliberately, and a warning is
printed.

`python tools/agent/verify.py` runs the checks that are possible here, marks the
rest `NOT PERFORMED`, and writes a JSON report under `.ecc/reports/`.

### Definition of done

| Change | Required evidence |
| --- | --- |
| Docs / rules only | `rules_check.py` passes; links resolve; no build claim |
| `tools/agent/**` | Unit tests pass; `rules_check.py` passes |
| Switch platform C | Switch verification build passes (`ubuntu-24.04`, for a PR and for a tag); a local artifact is `tools/switch/dist.py` + package smoke test, not `tmp/switch`; console smoke or a named owner + issue for the missing console run |
| Shared runtime C | Relevant `tests/host/` target passes (WSL2 or CI); CI build passes |
| Release | Console acceptance, SHA-256, draft release notes, upgrade-over-old test |
| Matching/decomp | A local private-disc match; this repository has no matching workflow |

Never write "tested" or "works" without naming the environment and the command.
Never turn a missing check into a pass.

Every row also ends on `origin`: committed on the working branch and pushed
(§5.5). Evidence that is not pushed is not handed over.

---

## 5. How work is done (ECC workflow)

### 5.1 Plan

- Small, local change: state the intent and the verification command in one
  paragraph, then proceed.
- Multi-file, risky, or cross-boundary change: write a plan first with
  `blueprint` or `plan-orchestrate`. Put it in `tmp/agent/plans/` while active;
  promote durable decisions to `docs/adr/`.
- A plan must name: files touched, invariants at risk, test/verification,
  rollback, and what is explicitly out of scope.

### 5.2 Red → Green → Refactor

- Prefer a failing test first. For C behavior, add or extend a `tests/host/`
  case; run it and capture the failure.
- For matching work, the "red" state is a candidate that does not reproduce the
  bytes; the "green" state is the full-executable match.
- For the Switch platform, a failing case can be a log line, a screenshot, or a
  documented reproduction on hardware. Capture it before changing code.
- Implement the smallest change that makes the check pass.
- Refactor only with the check still green.
- Do not edit tests to match a broken implementation unless the test itself is
  demonstrably wrong; say why in the commit.

### 5.3 Review

Run at least one independent review before committing non-trivial code:

- C / memory / ABI: `cpp-reviewer` plus the `c-review` project skill.
- Errors and fallbacks: `silent-failure-hunter`.
- Secrets, permissions, Actions, input paths: `security-reviewer`.
- Python tooling: `python-reviewer`.
- Tests: `pr-test-analyzer` or `tdd-guide`.

Reviewers are read-only. They return findings with file, line, severity and a
concrete fix. Address CRITICAL and HIGH before continuing.

### 5.4 Verify

Use the `evidence-verify` skill. Minimum:

1. `python tools/agent/rules_check.py`
2. `python -m unittest discover -s tools/agent/tests`
3. `git diff --check`
4. The change-specific command from §4
5. Diff review: every changed file is intentional; no generated, retail or
   secret file is staged

### 5.5 Commit and push

Conventional Commits, imperative, scoped:

```text
<type>(<scope>): <description>

Why: <the problem or invariant>
How: <the approach, only if not obvious>
Verify: <exact command and result, or NOT PERFORMED + owner>
```

Types: `feat`, `fix`, `refactor`, `docs`, `test`, `chore`, `perf`, `ci`,
`build`, `revert`. Merge commits keep their generated message.

One logical change per commit. Checkpoint commits are allowed while iterating;
squash only after the evidence is copied into the PR body or final commit.

**Done means committed and pushed.** A task that changes the tree is not
finished until the intended change is committed on the working branch and
pushed to `origin`:

```sh
git push origin <branch>
git status -sb                      # no "ahead"
git rev-list --count '@{u}..HEAD'   # 0
```

Report the **pushed** commit hash and the remote branch. `git status --short`
is empty and the branch is level with its upstream. Leave work local only when
the user explicitly asked for a review, a diff, or a checkpoint without a
commit, or when the push is impossible (no credentials, remote rejected): say
so and name exactly what is left unpushed. Never force-push and never publish a
release before its console acceptance (`docs/agent/rules/50-release.md`). A
credential is never printed, echoed or passed on a command line.

A missing check does not block the commit: record `Verify: NOT PERFORMED +
owner` and keep the gap visible.

---

## 6. The original project

The PC, macOS and Android builds, the matching/decompilation tooling, the FM
Editor and the mod SDK live in the original project:

- `https://github.com/krystalgamer/Yu-Gi-Oh-Forbidden-Memories-Recompiled`
- `https://github.com/krystalgamer/memories-decomp`

An upstream change is imported only as an ordinary, reviewed port decision: read
the change, decide whether the Switch needs it, and carry the smallest part that
does. A sync is explicit — a `merge/...` branch and a reviewed merge commit on
`master` — never automatic. The `upstream` remote is fetch-only; there is no
sync workflow and no merge-driver machinery. Published tags and releases are
never rewritten. A sync never reintroduces the PC surface (§2.3).

---

## 7. Releases

- Tag formats, one shared counter per upstream base:
  - `v<X>.<Y>.<Z>.<N>` — a Switch full release (e.g. `v0.3.1.1`);
  - `v<X>.<Y>.<Z>.<N>-beta` — a beta pre-release;
  - `v<X>.<Y>.<Z>.<N>-dev` — a development milestone (never
    `/releases/latest`).
- `X.Y.Z` is the upstream base in `VERSION` (e.g. `0.3.1`). `N` is shared by
  all three kinds: every published tag takes the next number, so a beta and the
  release after it never share one. When the upstream base moves, `N` restarts
  at 1.
- The grammar, the next number and the `VERSION` check live in
  `tools/agent/versioning.py`; `rules_check.py`, `release_gates.py` and CI use
  that one definition. Do not restate or fork it.
- Legacy `vX.Y.Z-switch.N` / `vX.Y.Z-dev.N` tags are grandfathered: never
  reused, never rewritten, and they do not feed the counter.
- `switch-release.yml` builds every push and PR; a tag drafts a release.
- **A draft is not a release.** Publish only after a console pass, unless the
  owner records an explicit override in the release notes and the release
  commit.
- Every release carries the `.nro`, the SD-card ZIP, and `.sha256` files.
- Upgrade means unpacking over the old install; `user/` must survive.
- A published release is immutable. Fix forward with a new `N`.

Full checklist: `docs/agent/rules/50-release.md`; the decision:
`docs/adr/0013-upstream-sync-and-versioning.md`.

---

## 8. Security and legal

- Report vulnerabilities through a private GitHub security advisory, never a
  public issue. See `SECURITY.md`.
- Workflows use least privilege (`contents: read` by default), never
  `pull_request_target` with secrets, and never `write-all`.
- No telemetry, analytics, phone-home, or update check on the Switch build.
- Do not add copyrighted card art, music, fonts, or translations that the
  project does not already ship. The European text packs are existing project
  data; do not expand their scope casually.
- Yu-Gi-Oh! and Forbidden Memories belong to Konami. The port's MIT license
  covers the port code, not the game.

Details: `docs/agent/rules/40-security-legal.md`.

---

## 9. Context discipline

- Read the smallest authoritative document first: `notes/switch.md` for
  platform work, `.github/copilot-instructions.md` for matching.
- Do not load the whole `notes/` tree; search it.
- Keep active plans and evidence under `tmp/agent/`. Keep durable decisions in
  `docs/adr/` and durable operations in `docs/agent/`.
- Compact at phase boundaries (research → plan → implementation → release), not
  mid-implementation.
- Before a long session, check `python tools/agent/preflight.py`.

---

## 10. ECC routing

The local ECC installation provides the generic skills. This repo adds four
project skills that take precedence by ID:

| Task | Use |
| --- | --- |
| Build, deploy, diagnose the Switch port | `switch-port` |
| Cut a Switch release | `switch-release` |
| Review C, ABI, memory, libnx | `c-review` |
| Produce a verification report | `evidence-verify` |

High-value generic ECC skills for this repo:

| Phase | Skills |
| --- | --- |
| Plan | `blueprint`, `plan-orchestrate`, `intent-driven-development`, `product-capability` |
| Decide | `architecture-decision-records`, `change-impact`, `council` |
| Build | `tdd-workflow`, `cpp-testing`, `test-collaboration` |
| Review | `security-review`, `verification-loop`, `module-regression` |
| Ship | `git-workflow`, `github-ops`, `issue-review`, `split-to-prs` |
| Operate | `safety-guard`, `terminal-ops`, `strategic-compact`, `continuous-learning-v2` |
| Improve agents | `agent-self-evaluation`, `skill-stocktake`, `config-gc` |
| Research | `deep-research`, `documentation-lookup`, `search-first` |
| Binaries | `reverse-engineer-anything`, `leanrea` |

Do not load frontend, mobile, healthcare, supply-chain, or marketing skills for
this repository. They add context without changing the work.

Full map with entry points: `docs/agent/ECC-SKILL-MAP.md`.

---

## 11. Stop conditions

Stop and ask a human when:

- A change would touch retail data, secrets, tags, or published releases.
- A change would reintroduce a PC build target, matching tool, FM Editor, mod
  SDK, or an upstream-sync workflow.
- A test can only pass by weakening the build-ID check, memory guard, or
  licensing boundary.
- A release is about to be published without a console run.
- The build works locally but CI fails, or the reverse, and the difference is
  not understood.
- The requested change contradicts `notes/switch.md` or
  `.github/copilot-instructions.md`.

When in doubt, prefer a smaller change, a written plan, and a named unverified
gap over a confident guess.
