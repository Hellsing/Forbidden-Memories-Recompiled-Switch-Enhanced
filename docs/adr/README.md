# Architecture decision records

Durable decisions for the Switch fork. Use the
`architecture-decision-records` skill to add one, or copy the shape of an
existing record.

| ADR | Decision | Status |
| --- | --- | --- |
| [0001](0001-fork-merge-history.md) | Merge-only fork history and protected fork-owned files | Accepted |
| [0002](0002-build-verification-topology.md) | macOS CI builds, console accepts, Windows analyzes | Accepted |
| [0003](0003-link-time-code-mods.md) | Switch code mods are linked into the `.nro` | Accepted |
| [0004](0004-agent-operating-system.md) | ECC-based agent operating system with executable rules | Accepted |

An ADR is needed when a choice is expensive to reverse, changes an authority, or
trades one risk for another. Small style choices belong in `AGENTS.md` or the
rules, not here.

Format: Status, Context, Decision, Consequences, Alternatives. Keep it short
enough to read before the next change.
