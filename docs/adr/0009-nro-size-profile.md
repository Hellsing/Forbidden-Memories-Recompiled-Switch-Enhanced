# 0009 — The `.nro` size is measured, not guessed

- **Status:** Accepted
- **Date:** 2026-12-04
- **Deciders:** project maintainer
- **Related:** `tools/switch/size_report.py`, `tools/switch/dist.py`,
  `notes/switch.md` → "Size"

## Context

The Switch `.nro` is 55,156,335 bytes, against 15,875,695 bytes for the
original Switch port. The growth is code, not assets: `.text` is 50,974,720
bytes, while `.rodata` (3,268,608) and `.data` (880,640) are close to the
original. `--gc-sections` is already on, no debug sections ship, and
`test_package.py` already refuses retail data, saves, states and logs.

The new size report attributes the `.text`:

| Group | Bytes | Share |
|---|---:|---:|
| model variant slot A | 18,636,024 | 36.6% |
| model variant slot B | 18,632,284 | 36.6% |
| game, libc and other | 9,371,896 | 18.4% |
| port runtime and libraries | 4,176,404 | 8.2% |
| model primary, both slots | 51,288 | 0.1% |

`src/native_overlays/` holds 1,665 C files; the USA variant set is 654 slot-A
files and 655 slot-B wrappers, and every slot-B wrapper `#include`s its slot-A
C after renaming the symbols. The guest IR pass also marks
`Memories_ResolveDataFast` `AlwaysInline`, so every lowered guest load and
store carries the resolver's branches.

A trial built the overlays at `-Oz` (`--size-overlays`). It reduced the `.nro`
by 77,824 bytes (0.14%), because `alwaysinline` is honored at `-Oz` as well.
The ZIP grew slightly. The profile is not shipped.

## Decision

1. Keep `-O2`. `-Oz` for the overlays is rejected: it does not pay for a
   codegen change.
2. `tools/switch/size_report.py` is the evidence tool. It reads the `.nro`
   segments and, from the ELF, the code size by build module; `dist.py` writes
   `yfm-redecomp-<version>-switch.size.json` and CI uploads it.
3. The next size lever is a `NoInline` `Memories_ResolveDataFast` for the
   overlays, not a lower optimization level. On one real unit, changing just
   that attribute reduced the object from 195,216 to 56,888 bytes (3.4x). It
   is a separate change with its own console measurement.
4. Slot deduplication (compile the variant logic once, pass the slot base at
   runtime) stays a separate design: it would remove roughly half of the
   model code, but the generated C fixes symbols, pins and gate hashes.

## Consequences

Good:

- The size claim is backed by one reproducible report, and a regression is
  visible in the build artifact.
- No codegen is changed for a 0.14% win.
- The next lever is chosen from evidence, not from an estimate.

Costs:

- The `.nro` stays at 55.2 MB until the resolver change is implemented and
  measured on a console.
- The report depends on the ELF being kept beside the `.nro` (`--debug`, or the
  build directory); without it only the segment table is reported.
- `_start` carries the whole `.text` size in `nm`, so the report skips symbols
  larger than half of `.text` and names them.

## Alternatives considered

- **`-Oz` for the overlays.** Measured 77,824 bytes (0.14%). Rejected.
- **`-Oz` for the whole build.** Slows the runtime, audio and renderer hot
  paths. Rejected.
- **Interpreter-only model overlays.** Returns the `.nro` near the original
  size but makes 3D monster animation visibly slower. Rejected as a default.
- **Compressed `.nro`.** `hbloader` does not support NRO compression; the ZIP
  is already compressed for download. Rejected.
