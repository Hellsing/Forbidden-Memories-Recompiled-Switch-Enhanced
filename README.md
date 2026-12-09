<div align="center">

# Yu-Gi-Oh! Forbidden Memories — Switch Enhanced

**The PS1 classic, rebuilt in C and running natively on Nintendo Switch — with field-aware fusion help, guardian star grading and TCG frame colors.**

[![Listed on PlayPorted](https://playported.com/badge.svg)](https://playported.com/ports/3329-yu-gi-oh-forbidden-memories/)
[![Latest release](https://img.shields.io/github/v/release/Hellsing/Forbidden-Memories-Recompiled-Switch-Enhanced?label=release&color=1f6feb)](https://github.com/Hellsing/Forbidden-Memories-Recompiled-Switch-Enhanced/releases/latest)
[![License: MIT](https://img.shields.io/github/license/Hellsing/Forbidden-Memories-Recompiled-Switch-Enhanced?color=2ea043)](LICENSE)
![Platform: Nintendo Switch](https://img.shields.io/badge/platform-Nintendo%20Switch-e60012)

[Download](#install) · [Highlights](#switch-enhanced-highlights) · [Duel helpers](#duel-helpers) · [Build](#build) · [Credits](#credits)

</div>

![Your field at 4x resolution with 3D Monsters](docs/screenshots/field.jpg)

> [!IMPORTANT]
> **Bring your own disc.** No disc image, BIOS, save or key is included. The only game text shipped is the project's existing European translation packs. You need a legally obtained **USA** copy of *Yu-Gi-Oh! Forbidden Memories* (SLUS-01411).

This is the standalone **Switch Enhanced** build of *Yu-Gi-Oh! Forbidden Memories*: the PlayStation game decompiled into C that matches the retail executable, and ported to run as native homebrew on a Nintendo Switch 1 with Atmosphère.

It is based on [Yu-Gi-Oh! Forbidden Memories Recompiled](https://github.com/krystalgamer/Yu-Gi-Oh-Forbidden-Memories-Recompiled) by Jose Silva (krystalgamer) and the [Switch port](https://github.com/hitaloose/Yu-Gi-Oh-Forbidden-Memories-Recompiled) by Hitalo Loose (hitaloose). The PC, macOS and Android builds, FM Editor, mod SDK and matching tools live in the original project and are not maintained here. This repository is not affiliated with or endorsed by the original authors or Konami; Switch problems belong in [this repository's issues](https://github.com/Hellsing/Forbidden-Memories-Recompiled-Switch-Enhanced/issues).

> [!TIP]
> **Three changes lead this build:** the fusion helper can plan onto a monster you already control, the guardian star helper grades both stars against the real field, and TCG frame colors plus dynamic field borders are on by default. They are covered in [Duel helpers](#duel-helpers).

## Switch Enhanced highlights

| | What changed | Why it matters |
|:--:|---|---|
| **F** | **Fusion helper on your own field** | The best fusion can start from a monster you already control, marked with an amber **F** |
| **+ −** | **Guardian star helper** | Both stars are graded independently against the opponent's played monsters |
| **◆** | **TCG frame colors and dynamic borders** | Printed Fusion Monsters are purple, ritual monsters blue, Ritual Spells green — and the board shows how a monster arrived |

The rest of the build:

- **4x internal resolution**, widescreen and HD text.
- **3D Monsters**, **Hand Camera**, **AI Hard Mode** and **Yamyi Mods** built in.
- Save slots, build-bound save states, fast forward and a **Card drops** slider.
- **Five European languages** in **Game > Language**: English, French, German, Italian and Spanish.
- **StarChip multiplier** from 1x to 100x, off by default.

## Duel helpers

The two helpers are off by default. The frame colors ship enabled with the build.

### Fusion helper — plan onto a monster already on your field

Turn on **View > Fusion helper** (off by default; the setting is saved, and `MEMORIES_FUSION_HELPER=1` also enables it).

The panel finds the best fusion the hand can make by ATK, then numbers the cards to pick. It also looks at **your own monsters already on the field**, including face-down ones:

- The field monster is always the **first material**, named first in the target line (`Red-Eyes B. Dragon -> B. Skull Dragon`) and marked with an amber **F** on its cell. Put the cursor on that monster before confirming.
- The hand keeps the game's own **1, 2, …** pick numbers, so the field **F** can never be mistaken for the first pick.
- A field line is offered only when the result is **strictly stronger** on the ranking stat (ATK by default) than that monster's recorded stats. A deployed card is never traded down; a full tie keeps the hand-only line.
- A **Result** line previews what confirming gives once two or more materials are selected. The line is green when the picks make it now, red when they make something else.
- It never plays cards for you, and it hides outside the human-controlled main phase, during card inspection and in quit dialogs.

Not predicted: guardian-star bonuses, active monster-effect stat auras and later spell/trap effects. With a code mod that hooks fusion, equip, placement or stat rules, the panel says **preview unavailable for custom rule code** instead of guessing. Data, table and card mods work without extra integration.

### Guardian star helper — read both stars at a glance

Turn on **View > Guardian star helper** (off by default; saved, and `MEMORIES_GUARDIAN_STAR_HELPER=1` also enables it).

At **SELECT A GUARDIAN STAR**, each of the card's two stars is graded **independently** against the opponent's **played monsters**:

- Green `+` per advantage (`MARS+++`), red `-` per disadvantage (`MARS---`). At least one `+` turns the name green; otherwise at least one `-` turns it red; a neutral star keeps its colour.
- **Attack-position monsters decide first.** If any attack-position monster has a non-zero matchup, only attack-position monsters count. Otherwise every monster counts.
- **Face-down opponent monsters count.** Their star is shown on the field card bar, so the helper uses only what the player can see. The opponent's hand, spells and traps are not counted.
- The `+` / `-` signs are the colour-blind second signal. An exact tie has no sign and keeps the mod's colour.

It is a **matchup guide, not a battle simulation**: ATK/DEF, terrain, equips and monster effects are not part of the marks.

### TCG frame colors and dynamic field borders

The built-in data mod **TCG card borders** ships enabled with the ZIP and colors the small cards the way the trading card game does, without touching names, text, art, stats or rules:

| Card | Frame |
|---|---|
| Normal Monster | gold |
| Effect Monster | orange |
| **Fusion Monster (printed)** | **purple** |
| **Ritual Monster** | **blue** |
| Spell / Equip | green |
| **Ritual Spell** | **green** (the game draws them blue) |
| Trap | pink |

A **printed** Fusion Monster is purple; a card the fusion table happens to produce is not automatically one. Forbidden Memories has no Fusion Monster type, so the mod follows the printed card, not the fusion result.

On the field, **Dynamic field borders** (on by default) colors a monster by how it arrived:

- A card printed **purple or blue keeps that frame**, whatever summoned it.
- Every other **Fusion Summon** is purple; every other **Ritual Summon** is blue.
- A card played from the hand keeps its own color.

The hand, the card view and the board agree: printed purple and blue always win, and every other monster shows its summon color on the board and in the card view. The setting is read at startup, so changing it asks for a restart. The **card-borders** mod is data-only: the ids and the setting ship on the SD card, while the dynamic board behavior is in the `.nro`. Save states carry the summon origin, so a state saved mid-duel keeps its board colors. An anime-frame style from the HD pack still wins in the card view and hand.

## Screenshots

| ![Free Duel with HD portraits](docs/screenshots/portraits.jpg) | ![The in-game card list](docs/screenshots/more-cards.jpg) |
|:--:|:--:|
| **Free Duel** — the HD portrait pack | **Card list** — retail and added cards |

## Install

1. Download `yfm-redecomp-<version>-switch.zip` from [Releases](https://github.com/Hellsing/Forbidden-Memories-Recompiled-Switch-Enhanced/releases/latest).
2. Unpack it onto the SD card's root. Or copy `yfm-redecomp-<version>-switch.nro` alone into `sdmc:/switch/`: the first start creates `sdmc:/switch/yfm-redecomp/` with `game/`, `mods/` and `user/`.
3. Put your USA disc's `.bin` in `sdmc:/switch/yfm-redecomp/game/`.
4. Start the homebrew **in place of a game**: hold **R** while starting any game and choose it in the Homebrew Menu. From the album it gets too little memory.

To update, unpack the new release over the old one. Saves, states and settings stay in `user/`.

## Controls

| Input | Action |
|---|---|
| **R3** | Show or hide the menu bar (starts hidden) |
| **L** / **R** | Previous / next menu while the bar is shown |
| **D-pad** | Move in the open menu; left and right change a slider or open a submenu |
| **A** / **B** | Choose / back out in a panel. With **View > Japanese buttons**, confirm is the east button instead of the bottom one |
| **L3** | Fast forward on, and off on the next press |
| Touch | Tap the bar and its menus |

While the bar is shown, the controller drives the menus and the game gets no buttons. Every game button is rebindable in **Game > Controls**.

## Mods

Seven mods ship in the ZIP. Five are code mods linked into the `.nro` and switched in **Game > Mods**: 3D Monsters, Hand Camera, AI Hard Mode, Yamyi Mods and the StarChip multiplier (1x–100x). 3D Monsters and Hand Camera start on; the other three start off. **TCG card borders** and **Drop missing cards** are data-only and read from `sdmc:/switch/yfm-redecomp/mods/`; `card-borders` ships enabled, `drop-missing-cards` does not.

A `.nro`-only install has the five code mods but not the two data mods; use the ZIP to get the TCG colors and the drop table.

For the **Forbidden Memories HD** pack, download `yfm-redecomp-hd-mod-<version>.zip` from the [original project's releases](https://github.com/krystalgamer/Yu-Gi-Oh-Forbidden-Memories-Recompiled/releases), unpack its `mods/assets-hd` into `sdmc:/switch/yfm-redecomp/mods/`, and pick **Video > Resolution > Internal 2x** or more.

Other code mods do not run: Horizon gives homebrew no executable memory, so only code linked into the `.nro` can run. Any other code mod stays off in the Mods window with an explanation.

## Saves and save states

Saves, save states and settings live in `sdmc:/switch/yfm-redecomp/user/`.

- **Save states** are in **File > Save state / Load state**, with **File > State slot** choosing the slot. A state is bound to the exact `.nro` build that made it (its GNU build ID); a state from another build is refused by design.
- **From an emulator**: copy the memory card (`.mcr`, `.mcd`, `.srm`, `.gme`, `.mcs`, `.psv`, …) into `user/saves/` and pick **LOAD** on the title screen. The save is copied into an empty slot. Emulator save states are not memory cards; save in game first.

## Versions

Releases follow the upstream base in `VERSION` (currently `0.3.1`) with one shared counter:

- `vX.Y.Z.N` — a full release (for example `v0.3.1.1`);
- `vX.Y.Z.N-beta` — a beta pre-release;
- `vX.Y.Z.N-dev` — a development milestone.

`N` is shared by all three: every published tag takes the next number, so a beta and the release after it never share one. When upstream moves the base, `N` starts again at 1. Legacy `vX.Y.Z-switch.N` / `vX.Y.Z-dev.N` tags stay as they were and are never reused. `/releases/latest` never points at a pre-release. See [Nintendo Switch](notes/switch.md), "Releases".

## Build

The `.nro` is built with devkitPro's devkitA64 and a pinned LLVM 21; `tools/switch/dist.py` builds, packages and smoke-tests in one step.

<details>
<summary><strong>Build from source — Linux, macOS Apple Silicon or WSL2</strong></summary>

Linux and macOS Apple Silicon are supported. Windows cannot build the `.nro` natively: use [WSL2](notes/wsl2.md) in an ext4 clone, an Ubuntu machine, or the CI workflow. A build under `/mnt/c` is refused by default; it takes about an hour instead of about ten minutes.

```sh
# Ubuntu: devkitPro (switch-dev, switch-sdl2, switch-mesa, switch-freetype,
# switch-libpng, switch-zlib, switch-harfbuzz), pkg-config, python3, git.
python3 tools/switch/dist.py --jobs 8
```

That builds, packages and smoke-tests into `dist/`. A local build gets the stable label `dev-local`; a release passes its own label, for example `--version v0.3.1.1`. `dist/` keeps only the latest build: the previous `yfm-redecomp-*-switch.*` files and debug bundles are replaced, not accumulated. It gets the versioned `.nro`, the SD-card `.zip`, a `.sha256` beside each, and a `.build-info.json`; `tmp/switch/` keeps the intermediates. The build fetches the pinned LLVM 21, builds the guest IR pass on the host, then links with devkitA64, libnx and the Switch portlibs. CI builds and packages on `ubuntu-24.04`. The toolchain, memory layout and packaging are in [Nintendo Switch](notes/switch.md).

### Host tests

The shared runtime has a small portable test tree: save files, save states, the mod loader and guest memory.

```sh
cmake -S . -B tmp/switch/cmake-test -DBUILD_TESTING=ON
cmake --build tmp/switch/cmake-test
ctest --test-dir tmp/switch/cmake-test --output-on-failure
```

These tests are a development aid, not a PC game build.

</details>

<details>
<summary><strong>The original project and its tools</strong></summary>

The PC, macOS and Android builds, the **FM Editor**, the **mod SDK**, the matching decompilation tooling and their documentation belong to the original project and live there:

- [Yu-Gi-Oh! Forbidden Memories Recompiled](https://github.com/krystalgamer/Yu-Gi-Oh-Forbidden-Memories-Recompiled)
- [memories-decomp](https://github.com/krystalgamer/memories-decomp)

They are not maintained in this repository.

</details>

## Compatibility and limitations

- **USA disc only**: SLUS-01411. Other regions are not supported.
- **Switch 1 + Atmosphère**: start it through the title override (hold **R**); the album does not give it enough memory.
- **No code mods from the SD card**: Horizon gives homebrew no executable memory. Only the built-in, link-time mods run.
- **Save states are build-bound**: a state from another `.nro` is refused rather than loaded into a mismatched heap.
- **The HD pack is not bundled**: it is a data mod from the original project.
- **Helper limits**: the fusion helper does not predict guardian-star bonuses, stat auras or later effects; the guardian star helper is a matchup guide, not a battle simulation.
- **Frames and styles**: an anime-frame style from the HD pack replaces the TCG colors in the card view and hand; the board's dynamic colors still apply unless the style's own color is purple or blue.
- **4x is heavy** for the Switch GPU; with the HD pack, start at 2x.
- **No telemetry or update check**: the Switch update backend returns before any socket.

## Contributing and security

Read [CONTRIBUTING.md](CONTRIBUTING.md) before a change: the repository is Switch-only, and matching bytes, secrets and retail data have hard rules. Report a vulnerability privately through [SECURITY.md](SECURITY.md) or a GitHub security advisory, never a public issue. Problems with the Switch build belong here; PC, macOS, Android and tooling problems belong upstream.

## Credits

- **Switch port and releases:** Hellsing
- **Original Switch port:** Hitalo Loose ([hitaloose](https://github.com/hitaloose)), whose [Yu-Gi-Oh! Forbidden Memories Recompiled for Nintendo Switch](https://github.com/hitaloose/Yu-Gi-Oh-Forbidden-Memories-Recompiled) is the port this build started from
- **Original project and PC/macOS/Android ports:** Jose Silva ([krystalgamer](https://github.com/krystalgamer)) and the Yu-Gi-Oh! Forbidden Memories Recompiled contributors, including MaChInEgUn3, Cody ([Unchiga](https://github.com/Unchiga)), Yamyi and Syzzle07
- **Decompilation:** the [memories-decomp](https://github.com/krystalgamer/memories-decomp) authors
- **Built-in mods:** their authors' work — DecompRecomp (3D Monsters, Hand Camera, AI Hard Mode, TCG card borders), MegaRedHot and DecompRecomp (StarChip multiplier), Yamyi (Yamyi Mods), Unchiga (Drop missing cards)

Yu-Gi-Oh! and Forbidden Memories belong to Konami. Nothing here grants rights to the game or its assets.

## License

The Switch port and its tooling (`src/pc/`, `tools/switch/`, `mods/`, the release scripts and this documentation) are [MIT](LICENSE): keep the copyright notice and link back to the original project. The decompilation and the PC ports remain the original authors' MIT work. The game is Konami's.
