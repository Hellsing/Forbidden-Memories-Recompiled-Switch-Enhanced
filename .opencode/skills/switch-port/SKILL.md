---
name: Switch port
description: Build, package, deploy and smoke-test the Forbidden Memories Switch homebrew; diagnose Horizon memory, libnx, SDL2-shim and performance issues. Use for any work in src/pc/platform/switch*, tools/switch/, the .nro packaging, or a console report.
---

# Switch port

Read `notes/switch.md` before changing platform code. It is the source of truth
for the memory model, toolchain flags, code-mod linkage, packaging and release
behavior. This skill is the operating procedure around it.

## Preconditions

- Real build: Linux or macOS Apple Silicon, devkitPro at `/opt/devkitpro` (or
  `DEVKITPRO`), `pkg-config`, Python 3.12+. On Windows use WSL2 or CI.
- Console: Switch 1 with Atmosphère, Homebrew Menu reachable, ideally `nxlink`
  over the network.
- No disc is needed to build. A disc is needed to run.

```sh
python tools/agent/preflight.py
```

If preflight says the local build is unavailable, do not improvise a Windows
cross-build. Use the ext4 WSL clone with `tools/switch/dist.py` (below), or the
CI artifact: `ubuntu-24.04` builds both branches and tags (a macOS Apple
Silicon build with the same sources also works).

## Build and package

### Local artifact (the default)

Build in the ext4 WSL clone, never in the Windows checkout:

```sh
cd ~/src/YuGiOh && git pull --ff-only
python3 tools/switch/dist.py --jobs 8
```

`dist.py` sets the label `dev-local`, builds into `tmp/switch`, packages into
`dist/`, runs the package smoke test and writes `.size.json` and
`.build-info.json`. Copy only `dist/` back to the Windows checkout
(`notes/wsl2.md`, "Collect the artifacts on Windows"). Never hand over
`tmp/switch/memories.nro`: it is an intermediate.

A full build in `/mnt/c` (OneDrive through 9p) takes about an hour instead of
ten minutes; `build_switch.py` refuses it unless `MEMORIES_ALLOW_9P_BUILD=1`.

### Release build

```sh
export MEMORIES_VERSION=vX.Y.Z-switch.N
python3 tools/switch/dist.py --jobs 8 --version "$MEMORIES_VERSION"
```

The separate steps, when a step needs inspection:

```sh
python3 tools/switch/build.py
python3 tools/switch/package_switch.py --version "$MEMORIES_VERSION"
python3 tools/switch/test_package.py --version "$MEMORIES_VERSION"
```

Outputs:

- `dist/yfm-redecomp-<version>-switch.nro` — the artifact to hand over.
- `dist/yfm-redecomp-<version>-switch.zip`
- `.sha256` beside each.
- `tmp/switch/memories.nro` — the ELF, logs and build ID beside it; intermediate.

Rules:

- Never ship a `dev-*` version unless the user explicitly asks for a test build.
- Record the GNU build ID: save states are bound to it.
- `--no-builtin-mods` is a diagnostic, not a release configuration.
- A package change must be checked from the ZIP, not only from the build tree.

## Deploy

Network:

```sh
nxlink -s tmp/switch/memories.nro
```

SD card: unpack the ZIP at the card root, or copy the `.nro` to
`sdmc:/switch/`. Start it **in place of a game** (hold R while starting a game),
not from the album: the album gives an applet's small memory budget.

## Acceptance checklist

Record firmware, Atmosphère version, install method and resolution for every
run. Minimum smoke:

1. Cold start in place of a game; title screen appears; `log.txt` has layout OK.
2. New game → first duel → win/lose → save. Restart and load the save.
3. R3 opens/hides the menu bar; L/R switch menus; D-pad drives menus only.
4. L3 toggles fast forward; log shows the boosted CPU clock at >100%.
5. 1x, 2x and (if the user asks) 4x; 16:9 and 4:3; HD pack if installed.
6. Save state: save, change state, load; a state from another build is refused.
7. Game > Mods: toggle each built-in mod; an unknown code mod is refused.
8. Settings persist across restart; `environment.txt` values appear in the log.
9. Quit and restart; no crash, no truncated log, `log-previous.txt` exists.

Attach: build ID, SHA-256, `log.txt`, screenshots, exact reproduction steps, and
what was **not** tested.

## Diagnosis map

| Symptom | First look |
| --- | --- |
| Refuses to start, layout message | `check_layout`, token ranges in `src/pc/memory_map.h`, `Switch_Main` stack move |
| Out of memory / slow | album launch vs in-place launch; internal resolution; HD pack; 4x is heavy for the GPU |
| Menu bar eats game input | `src/pc/platform/sdl.c`, `controls.c`, bar-shown branch |
| Save rename fails | `--wrap=rename`, `switch_posix.c` |
| Thread-local crash | `-mtp=el0 -femulated-tls`, devkitA64 newlib |
| Foreign save state | expected: build-ID check; do not weaken it |
| Code mod ignored | code mods are linked in; only the repository set runs |
| Slow frame time | `MEMORIES_TRACE=frames`, HUD Full stats, CPU boost, resolution |
| SD card path issues | `game/` is fixed, no file picker; `user/` survives upgrades |

## Close-out

Report:

- what was built (version, build ID, SHA-256);
- what was run on hardware, with firmware/Atmosphère;
- what was only built in CI;
- what remains `NOT PERFORMED`, and who owns it.

Never turn a CI build into a console claim.
