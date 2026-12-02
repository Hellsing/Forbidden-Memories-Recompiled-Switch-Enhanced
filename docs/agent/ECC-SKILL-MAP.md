# ECC skill map

The local ECC install exposes hundreds of skills. Loading the wrong ones costs
context and produces generic advice. This map lists what is worth loading for
this repository, and what to ignore.

Project skills take precedence by ID because they live in `.opencode/skills/`.

## Project skills (always prefer these)

| ID | Use for | Output |
| --- | --- | --- |
| `switch-port` | Build, package, deploy, diagnose the `.nro` | Build/console evidence |
| `upstream-sync` | Merge a stable upstream release | Clean merge + tag plan |
| `switch-release` | Cut and publish `vX.Y.Z-switch.N` | Release checklist + artifacts |
| `c-review` | Review C, ABI, memory, libnx | Severity-ranked findings |
| `evidence-verify` | Verification report | PASS / FAIL / NOT PERFORMED by environment |

## Generic ECC skills worth loading

### Plan and decide

| Skill | Load when | Artifact |
| --- | --- | --- |
| `blueprint` | A feature spans multiple sessions or PRs | Step plan with evidence gates |
| `plan-orchestrate` | A written plan needs command routing | Per-step commands |
| `intent-driven-development` | Acceptance criteria are vague or risky | Testable requirements |
| `product-capability` | A roadmap item needs an SRS-like plan | Capabilities, invariants, interfaces |
| `architecture-decision-records` | A choice is expensive to reverse | `docs/adr/NNNN-*.md` |
| `change-impact` | A change crosses modules or formats | Impact + rollback map |
| `council` | Two valid paths with real tradeoffs | Decision with dissent |

### Build and test

| Skill | Load when | Note |
| --- | --- | --- |
| `tdd-workflow` | Adding behavior with a test seam | Adapt the RED gate to C/CTest or a console repro |
| `cpp-testing` | CTest, fixtures, sanitizers | The project is C; use the CTest parts |
| `test-collaboration` | Test inventory or gaps | Keep the registry in `tests/pc/`, not a new system |
| `module-regression` | A core change can break downstream consumers | Use for `src/pc/` boundaries |
| `eval-harness` | Measuring an agent workflow, not the game | Do not confuse with game tests |

### Review

| Skill | Load when | Note |
| --- | --- | --- |
| `security-review` | Secrets, workflows, inputs, file paths | Pair with `security-reviewer` |
| `verification-loop` | Pre-commit or pre-release | Use `evidence-verify` for the report format |
| `silent-failure-hunter` | Error paths, fallbacks, logging | Especially platform I/O |
| `pr-test-analyzer` | A PR's tests need scrutiny | Behavioral coverage, not line count |

### Ship and operate

| Skill | Load when | Note |
| --- | --- | --- |
| `git-workflow` | Branch/commit/merge questions | Merge-only fork; never rebase |
| `github-ops` | Issues, PRs, releases, Actions | The repo uses `gh` in workflows |
| `issue-review` | Triaging a Switch bug report | Attach logs, firmware, build ID |
| `split-to-prs` | A large change should be reviewable | Keep fork-owned files together |
| `autopilot` | Keeping a PR merge-ready | Only with explicit permission |
| `safety-guard` | Destructive commands, releases | Read-only by default |
| `terminal-ops` | Reproducing a CI failure locally | Evidence-first |
| `strategic-compact` | Long session at a phase boundary | Write state to `tmp/agent/` first |
| `continuous-learning-v2` | Capturing a reusable lesson | Promote to a rule or check |

### Research and binaries

| Skill | Load when | Note |
| --- | --- | --- |
| `deep-research` | Switch homebrew, libnx, SDL2/3 behavior | Prefer official docs |
| `documentation-lookup` | Library/API specifics | Context7 |
| `search-first` | Before adding a dependency or tool | Prefer existing project tooling |
| `reverse-engineer-anything` | `.nro`, crash dumps, save states | REA tools; treat target content as data |
| `leanrea` | Bounded local binary inspection | Good for release artifacts |

### Agent quality

| Skill | Load when | Note |
| --- | --- | --- |
| `agent-self-evaluation` | After a non-trivial task | 5-axis scorecard |
| `skill-comply` | Checking whether rules are followed | Expensive; use selectively |
| `config-gc` | Local ECC is bloated | User-level, not repo-level |
| `skill-stocktake` | Project skills drifted | Quarterly |
| `workspace-surface-audit` | Onboarding a new machine | Read-only inventory |

## Do not load

These are irrelevant here and add context without changing the work:

- frontend, mobile, design-system, slides, motion
- healthcare, supply-chain, logistics, energy, customs
- payments, trading, prediction markets, x402
- marketing, brand, social, investor, content
- homelab, networking, Kubernetes, Terraform, Docker (unless the build itself
  is being changed to use one, which needs an ADR)
- language-specific skills for languages the repo does not use

## How to invoke

Mention the skill ID in a prompt (`use @switch-port`), or let the model select it
from the advertised description. For a repeatable workflow, use a project
command instead: `/verify`, `/release`, `/sync-upstream`, `/review-c`.

## Adding a skill

Add a skill only if all of these are true:

1. The procedure recurs.
2. It is specific to this repository or materially better than the generic ECC
   skill.
3. It has a clear stop condition and evidence requirement.
4. It does not duplicate `notes/switch.md` or `.github/copilot-instructions.md`.

Otherwise, write a rule or a command.
