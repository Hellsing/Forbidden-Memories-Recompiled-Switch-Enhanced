# Contributing

This repository is the **Nintendo Switch homebrew** build of
[Yu-Gi-Oh! Forbidden Memories Recompiled](https://github.com/krystalgamer/Yu-Gi-Oh-Forbidden-Memories-Recompiled).
It is a standalone Switch project: it does not merge upstream releases, and it
ships no PC, macOS or Android build.

## Where a change belongs

| Change | Repository |
| --- | --- |
| Decompilation, matching, PC/macOS/Android behavior, FM Editor, mod SDK | [Original project](https://github.com/krystalgamer/Yu-Gi-Oh-Forbidden-Memories-Recompiled) |
| Switch platform, libnx, `.nro` packaging, Switch UI/input, Switch releases | Here |
| A fix that benefits every platform | Upstream first, then an ordinary port decision here |

Switch-only problems belong in this repository's issues. PC/macOS/Android
problems and tooling questions belong upstream.

## Setup

Requirements: Git, Python 3.9+, CMake for the host tests, and — only for a real
Switch build — Linux or macOS Apple Silicon with devkitPro (`switch-dev`,
`switch-sdl2`, `switch-mesa`, `switch-freetype`, `switch-libpng`,
`switch-zlib`, `switch-harfbuzz`). On Windows, run the build and host tests
under WSL2 or use CI.

```sh
python tools/agent/setup_repo.py
python tools/agent/preflight.py
python tools/agent/rules_check.py
python -m unittest discover -s tools/agent/tests
```

`setup_repo.py` configures the local clone: hooks path, `rerere`,
merge-not-rebase pulls, and the commit template. Run it once per clone.

## The one rule that matters most

**Never commit retail data.** No `game/`, `*.bin`, `*.cue`, `*.iso`, `*.chd`,
`SLUS_014.11`, memory cards or save states. The pre-commit hook and CI enforce
this; do not bypass them.

You need your own legally obtained USA disc image to run the game locally. The
build itself needs no disc.

## Verification

| What you changed | What to run |
| --- | --- |
| Docs, rules, agent tooling | `python tools/agent/rules_check.py` + unit tests |
| Shared runtime C | `tests/host/` target via CMake/CTest (WSL2 or CI) + CI |
| Switch platform C | Switch CI build (`ubuntu-24.04`, PR and tag) + console smoke |
| Matching/decomp | A local private-disc match; this repository has no matching workflow |
| Release | Full checklist in `docs/agent/rules/50-release.md` |

A local Windows checkout cannot produce the authoritative Switch build. Say
`NOT PERFORMED` rather than implying a console or build check happened.

## Commits

Conventional Commits; one logical change per commit; imperative subject.

```text
fix(switch): keep the menu bar out of the guest button mask

Why: R3 toggled the bar but the game still received the press.
How: consume the toggle before the guest input mapping.
Verify: switch CI build + console smoke (firmware 19.0.1, Atmosphère 1.8.0)
```

Merge commits keep their generated message.

## Pull requests

- Keep the diff focused. Project-owned files are listed in `AGENTS.md` §3.
- Include the verification you actually ran, and name what you could not run.
- For a Switch behavior change, attach `log.txt` excerpts and, when relevant,
  before/after screenshots at 1x and the resolution you tested.
- Do not include personal saves, retail files, or `tmp/` output.
- Do not reintroduce PC build targets, PC test trees, upstream-sync workflows,
  the FM Editor or the mod SDK.

## Releases

Releases are cut from tags, not from feature branches:

```text
vX.Y.Z.N
vX.Y.Z.N-beta
vX.Y.Z.N-dev
```

`X.Y.Z` is the upstream base in `VERSION`; a new base resets `N` to 1. `N` is
shared by all three kinds, so every published tag takes the next number.
`-beta` and `-dev` tags are pre-releases and are never the `/releases/latest`
download. A tag run drafts a GitHub release; it is published only after a
console pass unless the owner records an override.
See `docs/agent/rules/50-release.md` and
`docs/adr/0013-upstream-sync-and-versioning.md`.

## License

The Switch port and its tooling (`src/pc/`, `tools/switch/`, `tests/host/`,
`mods/`, `CMakeLists.txt` and the release scripts) are MIT. Keep the copyright
notice and link back to the original project. The original decompilation and
PC ports remain their authors' MIT work; the game and its assets belong to
Konami, and nothing here grants rights to them.
