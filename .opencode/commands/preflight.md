---
description: Preflight the repository and print what can be verified here
---

Run the repository preflight and summarize the result.

1. Run `python tools/agent/preflight.py`.
2. If it reports missing local configuration, run `python tools/agent/setup_repo.py`
   only after confirming the change is safe, then rerun preflight.
3. Report: platform, remotes, merge driver, hooks, build capability, and the
   single next action.

Do not claim a Switch build or console check from this machine.
