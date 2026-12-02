# Git hooks

Enabled per clone by:

```sh
python tools/agent/setup_repo.py
```

which sets `core.hooksPath=.githooks`.

| Hook | Does | Bypass |
| --- | --- | --- |
| `pre-commit` | Rejects staged retail data, secrets, `tmp/`, `dist/`, `.ecc/` and >20 MB files | `git commit --no-verify` (do not use for data/secrets) |
| `commit-msg` | Conventional Commits for human commits | `--no-verify`; merge/revert/fixup/squash are exempt |
| `pre-push` | Refuses `upstream` pushes and non-fast-forward branch updates | `ALLOW_NON_FF=1` for a private branch |

These are fast local guards, not the full ruleset. CI runs the same checker plus
the repository checks, and `python tools/agent/verify.py` runs the verification
phases.

If Python is unavailable, `pre-commit` warns and allows the commit; CI still
blocks it. Install Python 3.9+ for the local guard.
