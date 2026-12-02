---
description: Review C changes against the project's memory, ABI and Switch rules
---

Use the `c-review` skill on $ARGUMENTS (or the current diff if empty).

1. Read `.github/copilot-instructions.md` and, for Switch files,
   `notes/switch.md`.
2. Review the diff in this order: memory model, ABI/layout, undefined behavior,
   ownership, libnx constraints, project style, test evidence.
3. Check the specific risks: guest/host pointer mixing, token ranges, `G32`
   placement, `PSXLONG`, 32-bit assumptions, rename/SD behavior, save-state
   build ID, mod linkage.
4. Return findings as `[SEVERITY] file:line — problem`, with why it matters, the
   smallest fix, and the verification command.

Do not modify files. Do not ask for style changes in matching code.
