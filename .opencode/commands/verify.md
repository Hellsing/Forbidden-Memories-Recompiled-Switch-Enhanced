---
description: Run the ECC verification loop and produce an evidence report
---

Use the `evidence-verify` skill. Verify $ARGUMENTS (or the current diff if empty).

Run, in order:

1. `python tools/agent/preflight.py`
2. `python tools/agent/rules_check.py`
3. `python -m unittest discover -s tools/agent/tests`
4. `git diff --check`
5. `python tools/agent/verify.py` (add flags only when the environment supports them)
6. The change-specific check from `AGENTS.md` §4.

Then read the actual diff (`git diff` and `git diff --cached`) and review every
changed file for intent, generated files, retail data, secrets and missing tests.

If the checks pass and the user did not ask for a review-only run, commit the
intended change with the evidence (`AGENTS.md` §5.5) and confirm
`git status --short` is empty. Name the commit hash in the final report.

Produce the report format from the skill. Mark any phase you did not run as
`NOT PERFORMED` and name the dependency. Do not edit code as part of this
command unless a check fails and the fix is trivial and in scope.
