@AGENTS.md

# Claude Code notes

The imported `AGENTS.md` is the contract. These notes only cover Claude-specific
mechanics.

- Project skills live in `.opencode/skills/`; Claude Code can read the same
  `SKILL.md` files directly when pointed at them.
- Local git hooks are in `.githooks/`. Enable them with
  `python tools/agent/setup_repo.py` (sets `core.hooksPath`).
- Reviewers should be read-only. Use `cpp-reviewer`, `security-reviewer`,
  `silent-failure-hunter`, `pr-test-analyzer` and `python-reviewer`.
- Put plans and evidence under `tmp/agent/`; put durable decisions in
  `docs/adr/`.
- Do not use `claude`-only commands that rewrite `master` history. The fork is
  merge-only.
