---
description: Merge an upstream release into the Switch fork safely
---

Use the `upstream-sync` skill for tag `$ARGUMENTS`.

1. Run `python tools/agent/upstream_status.py` and confirm the requested tag is
   a stable upstream release (`vX.Y.Z`).
2. Confirm the tree is clean, the branch is `master`, and
   `merge.ours.driver` is `true`.
3. Fetch the upstream tag and merge it. Do not rebase.
4. Resolve conflicts by ownership from the skill. If a conflict touches matching
   bytes, memory layout or save format and both sides are not understood, abort
   and report the files. Do not guess.
5. Verify: rules, unit tests, diff check, then the `ubuntu-24.04` tag build and console
   smoke. A merge is not done until the build is green.
6. Report the tag, merge commit, conflicts resolved, verification status, and
   the next tag (`vX.Y.Z-switch.1`).

Do not push, tag or publish without explicit confirmation.
