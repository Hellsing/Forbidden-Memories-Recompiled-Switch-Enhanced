# Nintendo Switch (homebrew)

The Switch build is a homebrew `.nro` for a console running custom firmware
(Atmosphère), started from the Homebrew Menu. It uses the translated-32 guest
memory model on devkitPro's newlib and libnx, with SDL2 standing in for SDL3.

## Playing

Unpack `yfm-redecomp-<version>-switch.zip` from a release onto the SD card's
root, or copy `yfm-redecomp-<version>-switch.nro` alone into `sdmc:/switch/`:

```
sdmc:/switch/yfm-redecomp.nro
sdmc:/switch/yfm-redecomp/game/       your USA disc's .bin (SLUS-01411)
sdmc:/switch/yfm-redecomp/mods/       one folder per mod
sdmc:/switch/yfm-redecomp/languages/  the European translations (from the ZIP)
sdmc:/switch/yfm-redecomp/user/       saves, save states and settings
sdmc:/switch/yfm-redecomp/log.txt     the last start's log
sdmc:/switch/yfm-redecomp/log-previous.txt  the one before it
```

The `.nro` makes `game/`, `mods/` and `user/` on its first start
(`src/pc/platform/switch.c`, `make_folders`). The disc is always read from
`game/`: there is no file picker.

Start it **in place of a game**: hold **R** while starting any game, then
choose it in the Homebrew Menu. Started from the album, homebrew runs as an
applet with a few hundred MiB, and the game says so instead of starting.

### Controls

| Button | Does |
|---|---|
| **R3** (press the right stick) | Shows the menu bar, and hides it again. The bar starts hidden. |
| **L** / **R** (bar shown) | Previous / next menu. The bar shows **L** and **R** badges at its ends. |
| **D-pad** (bar shown) | Moves in the open menu; left and right change a slider or open a submenu. |
| Confirm / back (bar shown) | Choose an item / close the menu. With no menu open, back hides the bar. |
| **L3** (press the left stick) | Fast forward on, and off again on the next press (the desktop build's held Tab). |
| Touch screen | Taps on the bar choose its menus and items. |

While the bar is shown, the controller drives the menus and the game gets no
buttons. Every game button is rebindable in **Game > Controls**; R3, L3, L
and R as above are the Switch build's defaults (`src/pc/platform/sdl.c`,
`src/pc/platform/controls.c`).

While **Game > Mods** or **Game > Controls** is open, the controller drives
that panel inside the window: **A** chooses (where the game confirms: the
east button with **View > Japanese buttons** on, the bottom one with it off),
**B** backs out and then closes, asking about unsaved changes first, the
**D-pad** moves within the current section, and **L** / **R** step between
the sections (the filter bar, the list, a mod's header, tabs and settings,
the footer). The panel's hint line says so while the pad is what last drove
it; a touch still taps and drags as on a phone. **R3** and **L3** do nothing
there (the bar and Turbo stay out of a panel).

Save states are in **File > Save state / Load state**, with **File > State
slot** choosing the slot. A state is tied to the exact `.nro` that made it
(its GNU build ID): a state from another build is refused.

### What differs from the original desktop builds

- **Code mods are linked in.** Horizon gives homebrew no executable memory
  of its own, so a mod's code is never loaded from the SD card. The
  repository's code mods (3D Monsters, AI Hard Mode, Hand Camera, Yamyi
  Mods, and the StarChip multiplier) are built into the `.nro`
  instead, and are turned on and off in
  **Game > Mods** as elsewhere; their folders in `mods/` hold `mod.json` and
  data. Any other code mod stays off, with "is a code mod this game was not
  built with" beside it. Texture packs (the HD pack too), card, fusion,
  drop and text mods work. The release ZIP ships all seven repository mods.
- **StarChip multiplier** (`mods/starchip-multiplier`):
  off by default; in **Game > Mods** it multiplies the StarChips a won
  duel adds to the save, 1x to 100x (5x unless set). It uses the existing
  StarChip event (`MEMORIES_EVENT_STARCHIP`, API 6) the maintainer took
  without the mod (PR #181), so the results screen still shows the usual
  prize; only the balance grows.
- **HD pack:** put `assets-hd` in `sdmc:/switch/yfm-redecomp/mods/`. At
  internal 1x it is resampled to the console's size and hardly shows; pick
  **Video > Resolution > Internal 2x** or higher. 4x is heavy for the
  Switch's GPU.
- No update check and no file picker.
- The log goes to `log.txt` in the game's folder, or to the terminal when
  started with `nxlink -s`; each start keeps the last one as
  `log-previous.txt`, so a restart does not lose how the run before it ended.
- **Fast forward boosts the CPU.** While the game runs above 100% (L3's
  Turbo, a raised **Speed**, uncapped) the CPU runs at 1785 MHz, the clock
  the console's own games load at, instead of 1020 MHz; the GPU's clock is
  the system's. Every game frame is computed and drawn, shown or not, so
  fast forward with widescreen or a raised internal resolution needs it
  (`Switch_ClockRateChanged`, `src/pc/platform/switch.c`). The log says
  `game at 400%: CPU at 1785 MHz`; `MEMORIES_SWITCH_CPU_BOOST=0` keeps
  the standard clock. A clock tool (sys-clk) that sets its own wins.
- **`environment.txt`** in `sdmc:/switch/yfm-redecomp/`, `NAME=value` per
  line (`#` starts a comment), sets the `MEMORIES_*` variables the desktop
  builds read from the environment, each listed at the top of `log.txt`.
  `MEMORIES_TRACE=frames` logs where a frame's time goes, every 120 game
  frames: `game ... us, present ... us per frame`, the game and shown frames
  per second (`clocks: rate 400, ...`), the software GPU's `draws: ... us
  per DrawOTag` and, at 2x and up, `OpenGL picture: ... us per replay`.
  **View > Show HUD** with **Full stats** shows the same numbers on screen.
  Each window also logs its frame percentiles and one machine-parsable
  `perf frame ...` line, and `MEMORIES_SHOWN_HASHES=<file>` writes a hash of
  the shown picture per frame for a rendering gate. How to take and compare a
  baseline: [switch-perf.md](switch-perf.md).
- A restart (after the credits, **Apply & restart**) asks the loader to start
  the same `.nro` again, then ends the way quitting does: the clock and the mods
  stop first.

## Building

Linux and macOS Apple Silicon are supported. Windows uses WSL2 or the
`ubuntu-24.04` CI workflow: the build needs POSIX devkitPro, `pkg-config` and
a host LLVM 21 build of the guest IR pass. The pinned LLVM is fetched into
`tmp/switch`; no system LLVM is required.

On Windows, [WSL2 build host](wsl2.md) records the Ubuntu 24.04 setup and the
checks it must pass.

1. Install devkitPro's pacman
   ([devkitPro's guide](https://devkitpro.org/wiki/Getting_Started)), then:

   ```sh
   sudo dkp-pacman -S switch-dev switch-sdl2 switch-mesa switch-freetype \
       switch-libpng switch-zlib switch-harfbuzz
   ```

   `DEVKITPRO` defaults to `/opt/devkitpro`. `pkg-config` must be on the
   `PATH` (Homebrew's `pkgconf` on macOS).

2. Build:

   ```sh
   python3 tools/switch/build.py
   ```

   The `.nro` is `tmp/switch/memories.nro`, beside its ELF and the build's
   logs. This is the low-level build and an intermediate: the shippable local
   artifact comes from `tools/switch/dist.py` ("Packaging and releases"), and
   on WSL the build must run in the ext4 clone, never the `/mnt/c` checkout
   (`notes/wsl2.md`). Building needs no disc.

   `python3 tools/switch/size_report.py --elf tmp/switch/memories.elf` prints
   the `.nro` segment sizes and the code size by build module. The generated
   model overlays are most of the `.text` (about 37 MB across both slots); a
   slot-B wrapper compiles its slot-A C a second time. `-Oz` was measured and
   rejected (0.14%); ADR 0009 records the next lever.

3. Send it to the console with `nxlink -s tmp/switch/memories.nro` (the
   Homebrew Menu's netloader, Y), or copy it onto the SD card.

`tools/switch/switch_deps.py` holds the toolchain: clang compiles for
`aarch64-none-elf` against devkitA64's newlib and libnx headers, devkitA64's
GCC links with libnx's `switch.specs`, and `elf2nro` packs the result with
`tools/switch/icon.jpg` (its source is `icon.svg`).

### Toolchain details

- `-mtp=el0 -femulated-tls`: libnx keeps the thread pointer behind
  `TPIDRRO_EL0`, which clang cannot read inline; thread locals go through
  libgcc's emulation.
- `-Wl,--wrap=rename`: the SD card's `rename` does not replace an existing
  file, and the port saves by writing aside and renaming over
  (`src/pc/platform/switch_posix.c`).
- `-Wl,--build-id=sha1`: names the build for save states.
- `-DMEMORIES_BUILTIN_CODE_MODS`: code mods are linked in, see below.
- `src/pc/compat/switch/` stands in for what newlib and libnx lack:
  `sys/mman.h` (anonymous mappings from the heap), fontconfig (the system's
  shared font) and SDL3 (`SDL3/sdl3_shim.h` over SDL2,
  `src/pc/platform/switch_sdl3.c`). It stays out of the original project's
  mod SDK.
- libnx's `switch.ld` defines `__start__` as an absolute 0, not moved with
  the image: the image's start is crt0's `_start`.

### Size

The `.nro` is dominated by the generated model overlays under
`src/native_overlays/`: two slots of mostly the same C, about 37 MB of the
51 MB `.text`, while `.rodata` and `.data` are close to the original port.
`tools/switch/size_report.py` reports the segments and, from the ELF, the
code by module; `dist.py` writes the same report beside the package.

`-Oz` for the overlays was measured at 0.14% (`77,824` bytes) and is not
shipped: the pass marks the data resolver `AlwaysInline`, which holds at every
optimization level. ADR 0009 records the evidence and the next candidate (a
`NoInline` resolver for the overlays).

### Code mods

`build_switch.py` (`link_builtin_mods`) builds each `mods/*` whose
`mod.json` has a `library` through the Switch mod pipeline's guest
translation (`switch_mods.build_builtin`), against this build's
`summary.json` and `mod_signatures.json`. Each mod's objects and its
registration are merged with `ld -r`; `MemoriesModInit` becomes
`MemoriesModInit__<id>` and every other name the mod defines is made local
(`objcopy --keep-global-symbol`), so mods collide neither with each other
nor with the game. `builtin_mods.c`, beside the `.nro`, is the table
(`src/pc/mods/builtin_mods.h`): library, entry, the globals' registration
and a hash of the object for save states. `mods.c` reads `"library"` (or
`"libraries": {"switch": ...}`) as a row of it (`ObjectLoader_LoadBuiltin`).
The table also carries each mod's folder (its tracked files, no source):
at every start `Switch_EarlyInit` writes them into `mods/`
(`BuiltinMods_Install`) where a file is missing or differs, so the `.nro`
alone lists its mods in **Game > Mods**, and a new `.nro` updates their
`mod.json`. `--no-builtin-mods` builds without them; `package_switch.py` then ships no
code mod's folder. Objects are cached in `tmp/switch/mods/`.

Hooks need nothing more: the translated game's hooks are typed wrappers
(`ARM64_HOOKS`, `src/pc/mods/hooks.c`), not patched code.

Data mods need no code at all and load from the SD card exactly as on the
original desktop builds: `mods/card-borders` is the current example, a manifest-only
`card_frames` table plus its `dynamic_origins` setting. The behavior that
colors a fusion- or ritual-summoned monster on the board is part of the
`.nro` (the card record's port-only origin byte and one palette-row rule — a
printed purple or blue first, then the summon origin, else the card's identity
color — applied by the builders in `src/game/`); the mod only supplies the ids
and turns the setting on.
Nothing on the SD card is executable.

### Memory

Horizon places a process's stacks, the loader and thread-local pages below
4 GiB, where the translated runtime's guest tokens are. On the Switch the
token space is cut in two: `[0, 0x20000000)` and `[0x80000000, 4 GiB)` are the
game's, and addresses in `[0x20000000, 0x80000000)` are the host's
(`MEMORIES_HOST_LOW_START`/`END` in `src/pc/memory_map.h`;
`GuestRuntime_IsHostAddress` in `src/pc/guest/translated_runtime.h`; the IR
pass's resolver in `tools/switch/llvm/guest_ir.cpp`, for `aarch64` with an unknown
OS only). At start (`src/pc/platform/switch.c`):

- `userAppInit` reserves both token ranges in libnx's virtual memory manager,
  so no thread stack or mapping libnx makes lands there.
- `Switch_Main` moves `main` onto a stack of its own when the loader started
  it on one in a token range.
- `check_layout` refuses to run when anything else of the process (other than
  the loader's code) was placed in a token range before the reservation; a
  new start (a new layout) resolves it.

### Packaging and releases

`tmp/switch/` keeps the build's intermediates (objects, IR, logs). `dist/`
holds only what ships. One command runs the build, the package and the smoke
test, and resolves the version once so the label in the `.nro` cannot drift
from the file names:

```sh
python3 tools/switch/dist.py --jobs 8
```

It sets `MEMORIES_VERSION`, runs `build.py`, `package_switch.py` and
`test_package.py`, then writes
`yfm-redecomp-<version>-switch.build-info.json` beside them (commit, sizes,
hashes). A local build defaults to the label `dev-local`; a release passes
`--version v0.3.0-switch.1`. After a successful build, `dist.py` removes the
other `yfm-redecomp-*-switch.*` files and the other `debug/<version>/` bundles,
so repeated local builds do not accumulate labels; the current version's files
are overwritten and its debug bundle is replaced. `--dry-run` prints the
planned removals. `dist.py` also writes `yfm-redecomp-<version>-switch.size.json`:
the `.nro` segments and, from the ELF, the code size by build module, which
names the model overlays apart from the resident game. `--debug` also copies
the ELF, the build provenance and the logs to `dist/debug/<version>/`; that
folder is local only and never packaged or uploaded.

The low-level steps remain available:

```sh
MEMORIES_VERSION=v0.3.0-switch.1 python3 tools/switch/build.py
python3 tools/switch/package_switch.py --version v0.3.0-switch.1
python3 tools/switch/test_package.py --version v0.3.0-switch.1
```

`dist/` gets:

- `yfm-redecomp-<version>-switch.nro`: the program alone;
- `yfm-redecomp-<version>-switch.zip`: unpacked onto the SD card's root,
  `switch/yfm-redecomp.nro` and `switch/yfm-redecomp/` with a README, the
  license, `languages/`, `game/` and the shipped data mods;
- a `.sha256` beside each, the `.build-info.json` manifest, and (from
  `dist.py`) the `.size.json` report.

`test_package.py` checks the `.nro` header, the ZIP's structure, the language
packs, the hashes, and that no disc image, save, state or log was packaged.
`dist/` is ignored by git; it is never committed.

`.github/workflows/switch-release.yml` does the same on an `ubuntu-24.04`
runner, installing devkitPro there, on every push to `master` and every pull
request; a tag's run also drafts a release with these files.

### Releases

This repository ships only the Switch homebrew. The original
[Yu-Gi-Oh! Forbidden Memories Recompiled](https://github.com/krystalgamer/Yu-Gi-Oh-Forbidden-Memories-Recompiled)
project is the home of the PC, macOS and Android builds, the FM Editor, the
mod SDK and the matching tools. A sync from it is explicit and reviewed (a
`merge/...` branch and a merge commit), never a workflow; the `upstream` remote
is fetch-only.

- **Tags**: `vX.Y.Z.N` (full release), `vX.Y.Z.N-beta` (beta) and
  `vX.Y.Z.N-dev` (development milestone, never `/releases/latest`). `X.Y.Z` is
  the upstream base in `VERSION`; one `N` counter is shared by all three, and a
  new base resets it to 1. `tools/agent/versioning.py next` prints the tag.
- **Build host**: `switch-release.yml` builds tags on `ubuntu-24.04` with the
  pinned LLVM 21 and devkitA64 (ADR 0002, ADR 0005, ADR 0013). A macOS Apple
  Silicon build with the same sources is supported locally.
- **Fixes of the Switch port alone**: commit on `master`, then tag the next
  `N` (`v0.3.1.2`) and push the tag.
- **A draft is not a release**: try it on a Switch, then publish. A published
  release is immutable; fix forward with a new `N`.
- **No native Windows build**: use WSL2 or the `ubuntu-24.04` CI workflow.
