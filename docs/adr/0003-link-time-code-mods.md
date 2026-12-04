# 0003 — Switch code mods are linked into the `.nro`

- **Status:** Accepted
- **Date:** 2026-12-02
- **Deciders:** project maintainer
- **Related:** `notes/switch.md` → "Code mods",
  `src/pc/mods/builtin_mods.h`, `tools/switch/build_switch.py`

## Context

On the original desktop builds, code mods are dynamic libraries loaded at runtime. On Horizon,
homebrew has no executable memory of its own: the console does not provide a
general JIT or `dlopen` path for a homebrew process. Loading arbitrary code from
the SD card would also turn every mod folder into a code-execution vector.

The port still needs the repository's gameplay mods (3D Monsters, AI Hard Mode,
Hand Camera, Yamyi Mods, StarChip multiplier) to work.

## Decision

1. Code mods are compiled for the target and **linked into the `.nro`** at build
   time (`-DMEMORIES_BUILTIN_CODE_MODS`).
2. Each mod's objects and registration are merged with `ld -r`.
   `MemoriesModInit` becomes `MemoriesModInit__<id>`, and other globals the mod
   defines are localized with `objcopy --keep-global-symbol`.
3. `builtin_mods.c` is the table: library, entry, globals and an object hash.
   `mods.c` loads a built-in mod through `ObjectLoader_LoadBuiltin`.
4. At start, `Switch_EarlyInit` writes missing or changed mod folders into
   `mods/`, so the `.nro` alone lists its mods and updates their `mod.json`.
5. Data mods (textures, cards, text, drops, fusions) still load from the SD card.
6. A code mod not built into the `.nro` is refused with the existing message.
   There is no dynamic code path to enable.

## Consequences

Good:

- No executable memory is required at runtime.
- The SD card cannot inject code into the process.
- Mods are versioned with the build and covered by the build ID.
- Saves and save states remain tied to a known binary.

Costs:

- Adding a code mod requires a rebuild and a release.
- Users cannot install an arbitrary code mod from the SD card.
- Symbol collisions must be handled by the link pipeline, not by a loader.
- The built-in table and `mod.json` copies must stay in sync.

## Alternatives considered

- **JIT or `dlopen` on Horizon.** Not supported for homebrew and would create a
  code-execution boundary. Rejected.
- **Interpreted mod scripts.** Adds a runtime and an attack surface; no existing
  mod uses it. Rejected for now.
- **Ship mods as separate `.nro` overlays.** Duplicates the runtime and save
  handling. Rejected.
