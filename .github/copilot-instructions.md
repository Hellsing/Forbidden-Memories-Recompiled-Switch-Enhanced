# C and matching conventions

This repository ships the Nintendo Switch homebrew. The matching build, the
Splat/MASPSX pipeline and the decompilation tooling live in the original
project:

- [Yu-Gi-Oh! Forbidden Memories Recompiled](https://github.com/krystalgamer/Yu-Gi-Oh-Forbidden-Memories-Recompiled)
- [memories-decomp](https://github.com/krystalgamer/memories-decomp)

This file remains authoritative for the C conventions used by `src/game/` and
`config/`, and for the byte-exact rule.

## Build and validation here

```sh
# Switch build (Linux or macOS Apple Silicon; CI on ubuntu-24.04)
MEMORIES_VERSION=vX.Y.Z-switch.N python3 tools/switch/build.py
python3 tools/switch/package_switch.py --version vX.Y.Z-switch.N
python3 tools/switch/test_package.py --version vX.Y.Z-switch.N

# Portable host tests (save, state, mod, memory)
cmake -S . -B tmp/switch/cmake-test -DBUILD_TESTING=ON
cmake --build tmp/switch/cmake-test
ctest --test-dir tmp/switch/cmake-test --output-on-failure
```

- There is no matching workflow, Makefile or `tools/project/` tree here.
- A matching change is verified with a local private-disc match or in the
  original project's tree. Say which one you used.
- Keep temporary sources, probes, build artifacts, logs and diffs under `tmp/`.
- A legally obtained USA executable at `game/SLUS_014.11` is needed only to run
  the game, never to build it. `game/` is ignored and immutable.

## Repository layout

- `game/` contains ignored, immutable retail inputs. Nothing from it may be
  committed.
- `config/slus_01411/` is the retail metadata: function inventory, matching
  map, compiler profiles, symbol and disc metadata. Keep it byte-faithful.
- `src/game/` contains tracked matching C. A source may define one function or
  a contiguous group. `src/types.h` is the sole definition point for the
  fixed-width aliases.
- `src/pc/` is the shared native runtime the Switch build compiles.
- `notes/` holds durable research and workflow documentation.
- `tmp/` is generated, ignored scratch; never edit or commit it.

## Matching conventions

- Functional equivalence is insufficient. Preserve instruction bytes,
  relocations, object order, section placement, executable size, and final
  SHA-256. Source that looks unusual may intentionally control old-GCC register
  allocation or scheduling; do not simplify it without an exact match.
- Keep unmatched code as the generated assembly fallback until a C candidate
  passes full-executable matching. Only game-owned functions are decompilation
  candidates; Psy-Q CRT/SDK functions never belong in attempt ledgers.
- Use the named profiles from `config/slus_01411/compiler_profiles.json`; GCC
  2.8.1 paired with MASPSX 2.81 is the only supported pipeline.
- Record every materially distinct source/compiler experiment and its precise
  mismatch reason. Keep candidate sources, probes, objects and diffs under
  `tmp/` until an exact result is ready.
- When a verified match is imported, preserve the grouped translation unit's
  invariants: contiguous functions, one compiler profile, source definition
  order, exact object coverage. Do not split, reorder or partially replace it
  without the full executable match.
- Do not hand-edit generated Splat or `tmp/generated/` manifests.

## C and naming conventions

- Every C source must include the relative path to `src/types.h` and use
  `s8/u8`, `s16/u16`, `s32/u32`, and `s64/u64`; do not redeclare these aliases.
  Keep uncertain structs and callback types local until repeated offsets and
  ownership justify a shared header.
- Stored pointers (struct/union members, globals without an initializer) take
  `G32` after the `*` (`T *G32 name`, `Typedef G32 name` for pointer typedefs),
  locals walking them are `T *G32 *p`, and calls through them are
  `CALL32(type, f)(args)`; both are no-ops here (see `src/port_ptr.h`).
  `TRANSLATED_G32` is not `G32`: it only fits a global some declaration
  initializes (native .data) and locals walking such a table; data of the
  retail image takes `G32`.
- Write the Psy-Q 32-bit `long` as `PSXLONG` in code (`PSXLONG x`,
  `unsigned PSXLONG`, `(PSXLONG)v`), never in comments or strings; `long long`
  stays as is. It is `long` here and `int` in a native LP64 build (see
  `src/port_ptr.h`).
- Use address-based names such as `func_80012345` and `D_80012345` until
  semantics are supported by callers, data layout, strings, SDK signatures, or
  observed behavior. Do not rename symbols merely to reduce the unknown count.
- Evidence-backed function names use `<Subsystem>_<Verb><Object>`; named
  globals generally use `g<Subsystem>_<Role>`. Preserve accepted sound-driver
  forms such as `SD_...` and `g_SDValue`.
- Record semantic renames with the original address, evidence, confidence and
  caveats in `notes/semantic-symbol-map.csv`. Only confirmed or high-confidence
  names replace address-based symbols.
- Do not track retail files, generated `tmp/` output, downloaded tools,
  installed environments, vendor checkouts or local toolchains. Durable
  Markdown belongs under `notes/`, except for per-directory `README.md` files
  and this instruction file.
