# Agent operating system

This directory is the durable, human-readable half of the repository's agent
setup. `AGENTS.md` is the always-on contract; everything here is loaded on
demand by a skill, a command, or a reviewer.

## Layers

| Layer | File | When it applies |
| --- | --- | --- |
| Contract | `AGENTS.md` | Every session, automatically |
| Rules | `docs/agent/rules/` | When a skill or reviewer points here |
| Procedures | `.opencode/skills/` | When the task matches the skill description |
| Entry points | `.opencode/commands/` | When a human types `/verify`, `/release`, etc. |
| Executable checks | `tools/agent/` | Preflight, rules, verification |
| Local guards | `.githooks/` | Commit and push |
| Remote guards | `.github/workflows/agent-rules.yml` | PR and `master` push |
| Decisions | `docs/adr/` | When a choice is expensive to reverse |
| Quality bar | `docs/product/` | Before a release or a roadmap decision |

## Principles

1. **One source of truth per topic.** Platform behavior lives in
   `notes/switch.md`. Matching lives in `.github/copilot-instructions.md`. This
   tree does not restate them; it routes to them.
2. **Rules are executable where possible.** A rule that can be checked by
   `tools/agent/rules_check.py` must be. Prose is for judgment, not for
   mechanical invariants.
3. **Evidence names its environment.** Local, CI, and console are different
   claims. `evidence-verify` enforces the distinction.
4. **Project-owned surface is small.** The agent system is ordinary repository
   content; it needs no merge attributes or special remote.
5. **No silent automation.** Tools report; they do not rewrite history, tag
   releases, or publish. Those are explicit human decisions.

## Common entry points

```sh
python tools/agent/preflight.py       # what can this machine do?
python tools/agent/rules_check.py     # repository invariants
python tools/agent/verify.py          # local verification report
python tools/agent/setup_repo.py      # hooks, pull strategy, commit template
python -m unittest discover -s tools/agent/tests
```

Slash commands: `/preflight`, `/verify`, `/review-c`, `/release`.

## Changing the system

When a rule changes:

1. Update `AGENTS.md` if it affects every session.
2. Update the relevant `docs/agent/rules/` file for the detail.
3. Add or adjust a check in `tools/agent/rules_check.py` and a test in
   `tools/agent/tests/` when the rule is mechanical.
4. Update a skill or command if the procedure changed.
5. Write an ADR if the change is expensive to reverse, changes an authority, or
   trades one risk for another.

Do not add a rule that no one can check and no reviewer will apply. A rule that
is not enforced is a wish.

## Maintenance

| Cadence | Action |
| --- | --- |
| Each release line | Verify active workflows, tag naming, `notes/switch.md` accuracy |
| Each release | Run the full `evidence-verify` report and the console checklist |
| Monthly | `config-gc` for local ECC bloat; review `tmp/agent/` leftovers |
| Quarterly | `skill-stocktake` on project skills; remove stale commands or rules |
| After an incident | Add a check or a stop condition, not just a paragraph |

## Scope boundary

This system is for the Switch project. Matching work still follows
`.github/copilot-instructions.md`. The original project's PC, macOS, Android and
matching work has its own review process; do not move these repository rules
there unless they are genuinely useful.
