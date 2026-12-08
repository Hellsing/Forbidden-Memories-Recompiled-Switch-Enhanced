# Yu-Gi-Oh! Forbidden Memories Recompiled — Switch Enhanced

[![Listed on PlayPorted](https://playported.com/badge.svg)](https://playported.com/ports/3329-yu-gi-oh-forbidden-memories/)

**Yu-Gi-Oh! Forbidden Memories** (PS1, USA) as a native homebrew for a Nintendo
Switch with custom firmware (Atmosphère). Bring your own disc image; no game
data is included except the text of the European translations.

This is the standalone **Switch Enhanced** build based on
[Yu-Gi-Oh! Forbidden Memories Recompiled](https://github.com/krystalgamer/Yu-Gi-Oh-Forbidden-Memories-Recompiled),
which rebuilt the game from C that matches the original byte for byte and
ported it to Windows, Linux, macOS and Android. The Switch port this build
started from is
[Yu-Gi-Oh! Forbidden Memories Recompiled for Nintendo Switch](https://github.com/hitaloose/Yu-Gi-Oh-Forbidden-Memories-Recompiled)
by Hitalo Loose ([hitaloose](https://github.com/hitaloose)). This repository
ships the Switch homebrew and nothing else. It is not affiliated with or
endorsed by the original authors or Konami. Problems with the Switch build
belong in this repository's
[issues](https://github.com/Hellsing/Forbidden-Memories-Recompiled-Switch-Enhanced/issues).

![Your field at 4x resolution with 3D Monsters](docs/screenshots/field.jpg)

## Features

- Up to 4x internal resolution, widescreen and HD text
- **3D Monsters**, **AI Hard Mode**, **Hand Camera**, **Yamyi Mods** and a
  **StarChip multiplier** built in
- Data mods, including the **Forbidden Memories HD** pack (redrawn cards,
  frames and portraits)
- Save slots, save states, fusion and guardian star helpers, card drop rates,
  fast forward
- **Game > Language**: the European releases' own English, French, German,
  Italian and Spanish

![HD Free Duel portraits](docs/screenshots/portraits.jpg)

## Install

1. Download `yfm-redecomp-<version>-switch.zip` from
   [Releases](https://github.com/Hellsing/Forbidden-Memories-Recompiled-Switch-Enhanced/releases/latest).
2. Unpack it onto the SD card's root (or copy
   `yfm-redecomp-<version>-switch.nro` alone into `sdmc:/switch/`: it makes
   `sdmc:/switch/yfm-redecomp/` with `game/`, `mods/` and `user/` on its first
   start).
3. Put your USA disc's `.bin` in `sdmc:/switch/yfm-redecomp/game/`.
4. Start the homebrew **in place of a game**: hold **R** while starting any
   game. From the album it gets too little memory.

To update, unpack the new release over the old one: saves are kept in `user/`.

### Controls

- **R3** (press the right stick) shows or hides the menu bar, which starts
  hidden. While it shows, **L** / **R** switch menus, the D-pad moves and the
  controller drives the menus, not the game. Taps on the bar work too.
- **L3** (press the left stick) turns fast forward on, and off on the next
  press.

### Mods

3D Monsters, AI Hard Mode, Hand Camera, Yamyi Mods and StarChip multiplier
(off by default: 1x to 100x the StarChips a won duel adds to the save) are
built into the `.nro`. Data mods go in `sdmc:/switch/yfm-redecomp/mods/`.
For the HD pack, download `yfm-redecomp-hd-mod-<version>.zip` from the
[original project's releases](https://github.com/krystalgamer/Yu-Gi-Oh-Forbidden-Memories-Recompiled/releases),
unpack its `mods/assets-hd` there and pick **Internal 2x** or more. Other mods
with code do not run on the Switch: Horizon gives homebrew no executable
memory to load them.

### Bring your save from an emulator

Copy the memory card file (`.mcr`, `.mcd`, `.srm`, `.gme`, `.mcs`, `.psv`, ...)
into `sdmc:/switch/yfm-redecomp/user/saves/` and pick **LOAD** on the title
screen: the save is copied into an empty slot. Emulator save states are not
memory cards; save in game first.

## Versions

Releases follow the upstream base in `VERSION` (currently `0.3.1`) with one
counter:

- `vX.Y.Z.N` — a full release (for example `v0.3.1.1`);
- `vX.Y.Z.N-beta` — a beta pre-release;
- `vX.Y.Z.N-dev` — a development milestone.

`N` is shared by all three: every published tag takes the next number, so a
beta and the release after it never share one. When upstream moves the base,
`N` starts again at 1. Legacy `vX.Y.Z-switch.N` / `vX.Y.Z-dev.N` tags stay as
they were and are never reused.

`/releases/latest` never points at a pre-release. See
[Nintendo Switch](notes/switch.md), "Releases".

## Build

Linux and macOS Apple Silicon are supported. Windows cannot build the `.nro`
natively: use [WSL2](notes/wsl2.md), an Ubuntu machine, or the CI workflow.

```sh
# Ubuntu: devkitPro (switch-dev, switch-sdl2, switch-mesa, switch-freetype,
# switch-libpng, switch-zlib, switch-harfbuzz), pkg-config, python3, git.
python3 tools/switch/dist.py --jobs 8
```

That builds, packages and smoke-tests in one step. A local build gets the
stable label `dev-local`; a release passes its own label, for example
`--version v0.3.1.1`. `dist/` keeps only the latest build: the previous
`yfm-redecomp-*-switch.*` files and debug bundles are replaced, not accumulated.
It gets the versioned `.nro`, the SD-card `.zip`, a `.sha256` beside each, and
a `.build-info.json`; `tmp/switch/` keeps the intermediates. The build fetches
the pinned LLVM 21 and builds the guest IR pass on the host, then links with
devkitA64, libnx and the Switch portlibs. CI builds and packages on
`ubuntu-24.04`. The toolchain, memory layout and packaging are in
[Nintendo Switch](notes/switch.md).

### Host tests

The shared runtime has a small portable test tree: save files, save states,
the mod loader and guest memory.

```sh
cmake -S . -B tmp/switch/cmake-test -DBUILD_TESTING=ON
cmake --build tmp/switch/cmake-test
ctest --test-dir tmp/switch/cmake-test --output-on-failure
```

These tests are a development aid, not a PC game build.

## The original project and its tools

The PC, macOS and Android builds, the **FM Editor**, the **mod SDK**, the
matching decompilation tooling and their documentation belong to the original
project and live there:

- [Yu-Gi-Oh! Forbidden Memories Recompiled](https://github.com/krystalgamer/Yu-Gi-Oh-Forbidden-Memories-Recompiled)
- [memories-decomp](https://github.com/krystalgamer/memories-decomp)

They are not maintained in this repository.

## Credits

- **Switch port and releases:** Hellsing
- **Original Switch port:** Hitalo Loose
  ([hitaloose](https://github.com/hitaloose)), whose
  [Yu-Gi-Oh! Forbidden Memories Recompiled for Nintendo Switch](https://github.com/hitaloose/Yu-Gi-Oh-Forbidden-Memories-Recompiled)
  is the port this build started from
- **Original project and PC/macOS/Android ports:** Jose Silva
  ([krystalgamer](https://github.com/krystalgamer)) and the Yu-Gi-Oh!
  Forbidden Memories Recompiled contributors, including MaChInEgUn3, Cody
  ([Unchiga](https://github.com/Unchiga)), Yamyi and Syzzle07
- **Decompilation:** the [memories-decomp](https://github.com/krystalgamer/memories-decomp)
  authors
- **Built-in mods:** 3D Monsters, AI Hard Mode, Hand Camera and Yamyi Mods are
  their authors' work

Yu-Gi-Oh! and Forbidden Memories belong to Konami. Nothing here grants rights
to the game or its assets.

## License

The Switch port and its tooling (`src/pc/`, `tools/switch/`, `mods/`, the
release scripts and this documentation) are [MIT](LICENSE): keep the copyright
notice and link back to the original project. The decompilation and the PC
ports remain the original authors' MIT work. The game is Konami's.
