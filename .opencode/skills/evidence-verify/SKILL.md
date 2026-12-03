---
name: Evidence verify
description: Produce an ECC-style verification report that separates local checks, CI build, and Switch console acceptance. Use before a commit, PR, upstream merge or release, or when someone asks whether a change is verified.
---

# Evidence verify

Verification is a claim about an environment. Name the environment. A local
Windows check cannot verify a Switch build, and a green CI build cannot verify
console behavior.

## Phases

| Phase | Command | Authority |
| --- | --- | --- |
| 0. Preflight | `python tools/agent/preflight.py` | local |
| 1. Rules | `python tools/agent/rules_check.py` | local + CI |
| 2. Unit | `python -m unittest discover -s tools/agent/tests` | local + CI |
| 3. Native tests | CMake/CTest target for the touched code | Linux/macOS/CI |
| 4. Build | Switch CI build (`ubuntu-24.04`, PR and tag) or local Apple Silicon build | release authority (ADR 0005) |
| 5. Console | `switch-port` acceptance checklist | acceptance authority |
| 6. Security | secret/path diff review, workflow permissions | local + CI |
| 7. Diff | `git diff --check`, staged-file review | local |
| 8. Push | `git push origin <branch>`, `git status -sb` shows no `ahead` | local + origin |

`python tools/agent/verify.py` runs phases 0–2 and 7, reports the branch's
relationship with its upstream (the read-only half of phase 8), and optionally
runs 3–4 with flags. It never pushes. It writes
`.ecc/reports/verify-<utc>.json`.

Do not run a phase that the environment cannot support just to fill a row. Mark
it `NOT PERFORMED` and state the dependency.

## Report

```text
VERIFICATION REPORT — <task> — <commit>

Local:
  Preflight:   PASS
  Rules:       PASS
  Unit:        PASS (12 tests)
  Native:      NOT PERFORMED (no toolchain)
  Diff:        PASS (7 files)

Build:
  ubuntu-24.04: NOT PERFORMED (no CI run yet)
  Artifact:    n/a
  SHA-256:     n/a

Console:
  Status:      NOT PERFORMED
  Owner:       <name or issue>
  Firmware:    n/a

Security:
  Retail data: PASS (no game files tracked)
  Secrets:     PASS (no matches)
  Workflows:   PASS (contents: read)

Overall:       LOCAL PASS / TARGET NOT VERIFIED
Push:          origin/<branch> <sha> (level with upstream)
Blocked by:    macOS build + console smoke
```

## Rules

- Quote the exact command and the result. Do not summarize a failure as "minor".
- A warning is not a pass. Either fix it, or list it as an accepted risk with a
  reason.
- A skipped test is `NOT PERFORMED`, never `PASS`.
- If the diff includes generated or retail files, stop and remove them.
- Verification ends in a commit and a push. After the report, commit the
  intended changes with `Why/How/Verify`, push the branch, and confirm
  `git status -sb` shows no `ahead` with `git status --short` empty. An
  uncommitted or unpushed handover is incomplete unless the user asked for a
  review-only diff or a no-commit checkpoint, or the push is impossible (say
  which, and what remains local). Never force-push, never push `upstream`, and
  never publish a release before console acceptance.
- The native phase on Windows is `python tools/pc/check_pc_windows.py`, not a
  bare `cmake`: MSVC is unsupported and would build 64-bit while skipping the
  `-m32` tests.
- After an upstream merge, phases 4 and 5 are mandatory before tagging.
- After a release, verify the published assets, not the local `dist/`.

## Where evidence lives

- Working notes: `tmp/agent/evidence/<task>.md` (ignored).
- PR body: the final table and any console details.
- Release notes: the version, upstream base, console-tested firmware, SHA-256.
- Durable decisions: `docs/adr/`.
