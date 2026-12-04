---
name: C review
description: Review C in this repository for the project's 32-bit guest memory model, G32/PSXLONG conventions, ABI, undefined behavior, libnx constraints, save-state safety and mod linkage. Use for any change under src/, mods/, tests/host/ or tools/switch/.
---

# C review

This replaces generic C++ advice. The project is C with a translated 32-bit guest
and host-specific memory models. Read `.github/copilot-instructions.md` for
matching rules and `notes/switch.md` for Horizon.

## Review order

1. **Memory model** — guest vs host pointers, token ranges, translation.
2. **ABI and layout** — 32-bit assumptions on a 64-bit host, struct offsets,
   alignment, endianness, varargs.
3. **Undefined behavior** — signed overflow, shifts, aliasing, uninitialized
   reads, out-of-bounds, division by zero.
4. **Ownership and lifetime** — allocation, free, error paths, reentrancy.
5. **Platform constraints** — libnx, SDL2 shim, no executable memory, rename.
6. **Project style** — `src/types.h`, `G32`, `CALL32`, `PSXLONG`, names.
7. **Tests and evidence** — is the claim backed by a `tests/host/` case or a
   console run?

## Required checks

### Types and names

- Every C source includes the relative path to `src/types.h`.
- Use `s8/u8`, `s16/u16`, `s32/u32`, `s64/u64`; never redeclare the aliases.
- Stored pointers: `T *G32 name`; locals walking them: `T *G32 *p`; calls through
  them: `CALL32(type, f)(args)`. Do not add `G32` to host-only pointers.
- Psy-Q 32-bit `long` is `PSXLONG` in code. Never write plain `long` in code.
- `TRANSLATED_G32` is not `G32`; use it only for a global initialized by the
  native build.
- Address-based names (`func_80012345`, `D_80012345`) stay until evidence
  supports a semantic name. Do not rename to reduce unknowns.

### Guest/host boundary

- Never store a host pointer in guest-visible memory or a guest struct.
- On Switch, guest tokens live below 4 GiB and are split:
  `[0, 0x20000000)` and `[0x80000000, 4 GiB)` are guest; the range between is
  host. Check `GuestRuntime_IsHostAddress` and `MEMORIES_HOST_LOW_*`.
- A new allocation, stack, or mapping must not land in a guest token range.
- A translation that works on 64-bit Linux is not automatically valid on
  Horizon.

### Safety

- Check every integer width conversion and every pointer cast.
- Prefer fixed-width types; check `size_t` vs `u32` boundaries.
- No `strcpy`, `sprintf`, unbounded `memcpy`; use the project's helpers.
- Check error paths: a failed allocation, file open, rename, or mod load must
  fail visibly, not continue with a null pointer.
- Do not swallow errors to make a console run "clean". Silence is a finding.

### libnx / Switch

- No `dlopen`, `mmap(PROT_EXEC)`, JIT, or self-modifying code. Code mods are
  linked in.
- `rename` does not replace an existing file; the link uses `--wrap=rename` and
  `switch_posix.c`. Do not bypass it.
- Thread locals need `-mtp=el0 -femulated-tls`.
- Save states are bound to the `.nro` build ID. Never relax the check.
- Keep log output free of secrets, save data and personal paths.

### Mods

- Built-in code mods are merged with `ld -r`; `MemoriesModInit` is renamed and
  other globals are localized. A new symbol can collide if it escapes that
  pipeline.
- `builtin_mods.c` carries the table and object hash. A mod without a table row
  will not appear.
- A data mod must not be treated as a code mod, and vice versa.

## Output

Report findings as:

```text
[SEVERITY] file:line — problem
Why it matters: <invariant or failure mode>
Fix: <smallest concrete change>
Verify: <test or console check>
```

Severity: CRITICAL (memory corruption, save loss, security), HIGH (crash, wrong
behavior on hardware), MEDIUM (portability, UB risk), LOW (style, naming).

Do not rewrite intentionally odd matching code for style. Ask before changing
anything under `src/game/`.

Pair with `cpp-reviewer` for a second pass and `silent-failure-hunter` for error
paths.
