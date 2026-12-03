# AGENTS.md — Yu-Gi-Oh! Forbidden Memories Recompiled (Nintendo Switch)

This is the operating contract for every AI agent working in this repository.
It does not replace the project's own documentation. It says which document wins,
how work is planned, and what evidence a change must carry.

Read in this order:

1. `.github/copilot-instructions.md` — decompilation, matching, metadata and C
   conventions. Authoritative for `src/game/`, `config/`, `tools/project/`.
2. `notes/switch.md` — Switch port, toolchain, memory layout, mods, packaging.
   Authoritative for `src/pc/platform/switch*`, `tools/pc/switch*`.
3. `docs/agent/rules/` — fork-specific rules, summarized here.
4. `docs/adr/` — decisions that are expensive to reverse.

If this file and a linked document disagree about platform behavior, the linked
document wins. Update this file in the same change that invalidates it.

---

## 1. Product

**What it is.** A native decompilation/recompilation of *Yu-Gi-Oh! Forbidden
Memories* (PS1, USA, SLUS-01411), built as a `.nro` homebrew for a Nintendo
Switch 1 running Atmosphère. The upstream project runs on Windows, Linux, macOS
and Android; this fork adds and maintains the Switch port and releases it.

**What ships.** `yfm-redecomp-<version>-switch.nro` and
`yfm-redecomp-<version>-switch.zip`, with SHA-256 files, built from a tag on
`ubuntu-24.04` and drafted as a GitHub release.

**What never ships.** Retail disc data, BIOS files, encryption keys, memory-card
images, or any user save. The player supplies their own legally obtained disc.

**Success.** A player can install the ZIP over an older release, start the
homebrew in place of a game, play with their existing save, use the built-in
mods and menus, and update to the next upstream release without losing data.

---

## 2. Non-negotiables

These are hard rules. A change that violates one is rejected even if it works.

1. **No retail data.** Never commit, read for convenience, upload, or attach
   `game/`, `*.bin`, `*.cue`, `*.iso`, `*.chd`, `*.pbp`, `SLUS_014.11`, memory
   cards, or save states. `game/` is ignored and immutable. BYO disc.
2. **No secrets in the tree.** `SYNC_TOKEN` exists only as a GitHub repository
   secret. Never print it, echo it, commit it, or pass it on a command line.
3. **Fork history is merge-only.** Never rebase, amend, or force-push `master`.
   Never rewrite a published tag. Upstream merges are real merge commits.
4. **Fork-owned surface is protected.** `AGENTS.md`, `.opencode/**`,
   `.githooks/**`, `tools/agent/**`, `docs/agent/**` and
   `.github/workflows/agent-rules.yml` are `merge=ours` in `.gitattributes`.
   Do not "fix" an upstream merge by deleting them.
5. **Switch code mods are link-time only.** Horizon gives homebrew no executable
   memory. Never add `dlopen`/`mmap(PROT_EXEC)` loading of mod code on Switch.
   Code mods ship inside the `.nro`; data mods load from the SD card.
6. **Save states are build-bound.** A state is tied to the exact `.nro` build ID.
   Refusing a foreign state is correct. Never weaken that check to make a test
   pass.
7. **No silent dependency growth.** A new runtime dependency, vendored tool, or
   network call in the build needs an ADR and a license/size review.
8. **Only fork workflows run.** `switch-release.yml`,
   `switch-sync-upstream.yml` and `agent-rules.yml` are active. Upstream
   workflows stay in the tree but disabled; do not re-enable them.
9. **Matching is byte-exact.** For `src/game/` and `tools/project/`, functional
   equivalence is not enough. Preserve instruction bytes, relocations, object
   order, section placement, size and the final SHA-256. Do not simplify
   intentionally odd source to make it prettier.
10. **"Verified" names its environment.** Local Windows analysis is not a build.
    A green CI build is not console acceptance. State which one you actually did.

---

## 3. Repository map

| Path | Owns | Merge behavior |
| --- | --- | --- |
| `src/game/`, `config/`, `tools/project/` | Upstream decompilation and matching | Upstream wins |
| `src/pc/` | Native port, including the Switch platform layer | Merge carefully |
| `tools/pc/` | PC/Switch build, packaging, tool descriptors | Merge carefully |
| `tests/pc/` | Native unit, contract and smoke tests | Merge carefully |
| `mods/` | Built-in code mods and data mods | Merge carefully |
| `languages/` | European text packs used by the port | Upstream wins |
| `notes/` | Durable research and workflows | Upstream wins |
| `AGENTS.md`, `.opencode/`, `docs/agent/`, `tools/agent/`, `.githooks/` | Fork agent operating system | Fork wins |
| `docs/adr/`, `docs/product/` | Fork decisions and product quality bar | Fork-owned, resolve manually if upstream adds |
| `.github/workflows/switch-*` | Switch build, release and upstream sync | Fork wins |
| `.github/workflows/agent-rules.yml` | Repository invariant checks | Fork wins |

Rules for the map:

- Read `notes/switch.md` before touching any Switch-specific file.
- Read the relevant `notes/` document and `.github/copilot-instructions.md`
  before touching matching code.
- Keep scratch work under `tmp/`; it is ignored. Never use paths outside the
  repository for build output, probes or logs.
- Generated output under `tmp/splat/` and `tmp/generated/` is never edited or
  committed.

---

## 4. Environment and verification

There are four environments. They are not interchangeable.

| Environment | Can do | Cannot do | Authority |
| --- | --- | --- | --- |
| Windows workstation (this checkout) | Docs, rules, Python tooling, static review, git work, and the native CTest tree with the pinned llvm-mingw (`tools/pc/check_pc_windows.py`) | Authoritative Switch build, console run | Analysis and native-test host |
| `ubuntu-24.04` GitHub runner | Rules, portable CMake tests, and the Switch release build (pinned LLVM 21 + devkitA64) | Real console behavior | Release-build and regression authority |
| macOS Apple Silicon (local) | The same Switch build with devkitPro | CI automation | Supported build host (ADR 0005) |
| Switch 1 + Atmosphère | Boot, memory layout, input, rendering, saves, performance | Reproducible clean build | Acceptance authority |

### Commands

```sh
# Repository + agent preflight (safe everywhere)
python tools/agent/preflight.py
python tools/agent/rules_check.py
python -m unittest discover -s tools/agent/tests

# Portable native tests (Linux/macOS; needs the project toolchain)
cmake -S . -B tmp/pc/cmake-test -DBUILD_TESTING=ON
cmake --build tmp/pc/cmake-test
ctest --test-dir tmp/pc/cmake-test --output-on-failure

# Native test gate on Windows: fetches the pinned llvm-mingw, CMake, Ninja and
# static libraries into tmp/pc the first time, then configures, builds, runs
# CTest and the Windows-only gates. MSVC is not a supported compiler.
python tools/pc/check_pc_windows.py

# Switch build (macOS Apple Silicon + devkitPro only)
MEMORIES_VERSION=vX.Y.Z-switch.N python3 tools/pc/build.py --target switch
python3 tools/pc/package_switch.py --version vX.Y.Z-switch.N

# Deploy to a networked console
nxlink -s tmp/pc/switch/memories.nro
```

`python tools/agent/verify.py` runs the checks that are possible here, marks the
rest `NOT PERFORMED`, and writes a JSON report under `.ecc/reports/`.

### Definition of done

| Change | Required evidence |
| --- | --- |
| Docs / rules only | `rules_check.py` passes; links resolve; no build claim |
| `tools/agent/**` | Unit tests pass; `rules_check.py` passes |
| Switch platform C | Switch verification build passes (`ubuntu-24.04`, for a PR and for a tag); console smoke or a named owner + issue for the missing console run |
| Native port C | Relevant `tests/pc/` target passes (`python tools/pc/check_pc_windows.py` on Windows); CI build passes |
| Upstream merge | Clean merge, `ubuntu-24.04` tag build, console smoke, new `-switch.N` tag |
| Release | Console acceptance, SHA-256, draft release notes, upgrade-over-old test |
| Matching/decomp | Clean `make match` reaches the retail SHA-256 on the upstream tree or a local private-disc run; this fork's matching workflows are disabled |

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

- Prefer a failing test first. For C behavior, add or extend a `tests/pc/`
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
so and name exactly what is left unpushed. Never force-push, never push
`upstream`, and never publish a release before its console acceptance
(`docs/agent/rules/50-release.md`). A credential is never printed, echoed or
passed on a command line.

A missing check does not block the commit: record `Verify: NOT PERFORMED +
owner` and keep the gap visible.

---

## 6. Upstream sync

The fork follows upstream stable releases. `master` is upstream plus the Switch
port, kept up by merges — never a rebase.

```sh
python tools/agent/upstream_status.py          # read-only drift report
git fetch upstream tag vX.Y.Z
git switch master
git merge vX.Y.Z
```

Conflict protocol:

1. Stop if the conflict touches matching code you do not understand.
2. `src/game/`, `config/`, `tools/project/`, `notes/`: take upstream unless the
   Switch port genuinely needs a change.
3. `src/pc/`, `tools/pc/`, `tests/pc/`, `mods/`: preserve both intents; run the
   native tests and the Switch build.
4. `README.md`: ours (`merge=ours`). `AGENTS.md` and fork-owned paths: ours.
5. `.github/workflows/`: keep upstream files for future merges, but they must
   remain disabled; only `switch-*` and `agent-rules` run.
6. Abort rather than guess: `git merge --abort`, then open an issue listing the
   conflicting files.

After a successful merge: build on `ubuntu-24.04`, smoke on console, tag
`vX.Y.Z-switch.1`, push the tag, test the draft, publish. A Switch-only fix gets
the next `N` (`vX.Y.Z-switch.N+1`).

Full procedure: `docs/agent/rules/20-fork-and-upstream.md` and
`notes/switch.md` → "Fork releases".

---

## 7. Releases

- Tag formats: `v<upstream>.<minor>.<patch>-switch.<N>` for a Switch build of
  an upstream release (e.g. `v0.3.0-switch.3`), and
  `v<X>.<Y>.<Z>-dev.<N>` for a fork milestone (e.g. `v0.1.0-dev.1`), which is
  a GitHub **pre-release** and never `/releases/latest`.
- `switch-release.yml` builds every push and PR; a tag drafts a release.
- **A draft is not a release.** Publish only after a console pass.
- Every release carries the `.nro`, the SD-card ZIP, and `.sha256` files.
- Upgrade means unpacking over the old install; `user/` must survive.
- A published release is immutable. Fix forward with a new `N`.

Full checklist: `docs/agent/rules/50-release.md`.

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
- Before a long session, check `python tools/agent/preflight.py`; after a
  release, run `config-gc` / `skill-stocktake` if the local ECC setup changed.

---

## 10. ECC routing

The local ECC installation provides the generic skills. This repo adds five
project skills that take precedence by ID:

| Task | Use |
| --- | --- |
| Build, deploy, diagnose the Switch port | `switch-port` |
| Merge an upstream release | `upstream-sync` |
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
- An upstream merge conflicts in matching code, memory layout, or save format.
- A test can only pass by weakening the build-ID check, memory guard, or
  licensing boundary.
- A release is about to be published without a console run.
- The build works locally but CI fails, or the reverse, and the difference is
  not understood.
- The requested change contradicts `notes/switch.md` or
  `.github/copilot-instructions.md`.

When in doubt, prefer a smaller change, a written plan, and a named unverified
gap over a confident guess.
