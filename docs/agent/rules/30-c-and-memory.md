# 30 — C, memory and the Switch

This is the project-specific checklist. `.github/copilot-instructions.md`
remains authoritative for matching and naming. `notes/switch.md` is
authoritative for the platform.

## Types and conventions

- Include `src/types.h` by relative path; use `s8/u8`, `s16/u16`, `s32/u32`,
  `s64/u64`. Do not redeclare the aliases.
- Stored pointers: `T *G32 name`. Locals walking them: `T *G32 *p`. Calls:
  `CALL32(type, f)(args)`. `G32` is a no-op on this host but marks guest data.
- `TRANSLATED_G32` is not `G32`. It fits a global initialized by the native build
  and locals walking that table. Retail-image data takes `G32`.
- Psy-Q 32-bit `long` is `PSXLONG` in code, never a plain `long`.
- Keep uncertain structs and callback types local until repeated offsets and
  ownership justify a shared header.
- Address-based names stay until evidence supports a rename. Do not rename to
  reduce the unknown count.
- Matching code may look odd on purpose (register allocation, scheduling).
  Do not simplify it without a byte-exact match.

## Guest and host memory

The translated runtime uses 32-bit guest tokens. On Horizon, the token space is
split:

```text
[0x00000000, 0x20000000)  guest
[0x20000000, 0x80000000)  host
[0x80000000, 0x100000000) guest
```

Rules:

- Never store a host pointer in guest-visible memory.
- A new allocation, thread stack or mapping must not land in a guest range.
  `userAppInit` reserves the ranges; do not bypass or shrink that reservation.
- `Switch_Main` moves `main` to its own stack if the loader placed it in a token
  range. A new entry path must preserve that.
- `check_layout` refuses to run if the process was placed in a token range.
  A restart resolves a bad layout; changing the check does not.
- Test 32-bit assumptions explicitly: `size_t`/pointer truncation, struct
  offsets, alignment, varargs, endianness.

## libnx and the platform layer

- No executable memory: no `dlopen`, `mmap(PROT_EXEC)`, JIT or self-modifying
  code. Code mods are linked into the `.nro`.
- `rename` on the SD card does not replace an existing file. The link wraps it
  (`-Wl,--wrap=rename`) and `switch_posix.c` implements the safe path. Do not
  call the raw symbol.
- Thread locals use `-mtp=el0 -femulated-tls`; do not remove these flags.
- `--build-id=sha1` names the build for save states. Do not strip it.
- SDL2 stands in for SDL3 through `src/pc/compat/switch/` and
  `src/pc/platform/switch_sdl3.c`. A new SDL3 call needs a shim or a fallback.
- Fontconfig is replaced by the system shared font. Do not add a fontconfig
  dependency to the Switch build.
- The `.nro` has no file picker and no update check. The disc is read from
  `game/`; saves and settings live in `user/`.

## Mods

- Built-in code mods are compiled for the build, merged with `ld -r`,
  `MemoriesModInit` becomes `MemoriesModInit__<id>`, and other globals are
  localized with `objcopy --keep-global-symbol`. A new exported symbol can
  collide if it escapes the pipeline.
- `builtin_mods.c` is the table: library, entry, globals and object hash. A mod
  without a row does not appear in **Game > Mods**.
- At start, `Switch_EarlyInit` writes missing or changed mod folders into
  `mods/`. A new built-in mod needs its tracked files and a table entry.
- Data mods (textures, cards, text, drops, fusions) load from the SD card; they
  are not code mods. Do not blur the two.
- A foreign code mod must be refused with the existing message. Do not "fix" the
  refusal.

## Review checklist

```text
[ ] types.h and fixed-width types
[ ] G32 / CALL32 placement; no host pointer in guest memory
[ ] PSXLONG, no plain long
[ ] struct layout, alignment, endianness, 32-bit boundaries
[ ] signed overflow, shifts, aliasing, uninitialized reads, bounds
[ ] allocation/free and every error path
[ ] no exec memory; rename wrapper; TLS flags; build ID
[ ] SDL3 shim coverage
[ ] save/save-state compatibility
[ ] mod table and symbol visibility
[ ] log output free of secrets, saves and personal paths
[ ] test or console evidence named
```

## Build and test map

| Area | Check |
| --- | --- |
| Guest/translated runtime | `tests/host/state_*`, `tests/host/core_test.c` |
| Memory/pointers | `tests/host/core_test.c`; review of `G32` placement |
| Mods | `tests/host/mods_test.c`, `tests/host/json_test.c` |
| Save files | `tests/host/save_slots_test.c`, `tests/host/save_menu_test.c` |
| Platform | Switch build + console smoke; no local substitute |

The list is a map, not a guarantee. Run the targets that match the change and
say which ones you ran. The wider PC test inventory was removed with the PC
builds; its home is the original repository.
