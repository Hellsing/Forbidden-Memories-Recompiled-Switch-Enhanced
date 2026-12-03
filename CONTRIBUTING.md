# Contributing

This repository is the **Switch homebrew fork** of
[Yu-Gi-Oh! Forbidden Memories Recompiled](https://github.com/krystalgamer/Yu-Gi-Oh-Forbidden-Memories-Recompiled).
It follows upstream stable releases by merging them into `master`; it never
rebases `master`.

## Where a change belongs

| Change | Repository |
| --- | --- |
| Decompilation, matching, PC/macOS/Android behavior | Upstream |
| Switch platform, libnx, `.nro` packaging, Switch UI/input, Switch releases | Here |
| A fix that benefits every platform | Upstream first, then merge here |

Switch-only problems belong in this fork's issues. PC/macOS/Android problems
belong upstream.

## Setup

Requirements: Git, Python 3.9+, and — only for a real Switch build — macOS on
Apple Silicon with devkitPro (`switch-dev`, `switch-sdl2`, `switch-mesa`,
`switch-freetype`, `switch-libpng`, `switch-zlib`, `switch-harfbuzz`).

```sh
python tools/agent/setup_repo.py
python tools/agent/preflight.py
python tools/agent/rules_check.py
python -m unittest discover -s tools/agent/tests
```

`setup_repo.py` configures the local clone: hooks path, `merge.ours` driver for
the fork-owned files, `rerere`, merge-not-rebase pulls, and the commit template.
Run it once per clone.

## The one rule that matters most

**Never commit retail data.** No `game/`, `*.bin`, `*.cue`, `*.iso`, `*.chd`,
`SLUS_014.11`, memory cards or save states. The pre-commit hook and CI enforce
this; do not bypass them.

You need your own legally obtained USA disc image to run or build the game
locally. The build itself needs no disc.

## Verification

| What you changed | What to run |
| --- | --- |
| Docs, rules, agent tooling | `python tools/agent/rules_check.py` + unit tests |
| Native port C | Portable CMake tests (see `AGENTS.md` §4) + CI |
| Switch platform C | Switch CI build (`ubuntu-24.04`, PR and tag) + console smoke |
| Matching/decomp | `make match` to the retail SHA-256 |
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

Merge commits from upstream keep their generated message.

## Pull requests

- Keep the diff focused. Fork-owned files are listed in `AGENTS.md` §3.
- Include the verification you actually ran, and name what you could not run.
- For a Switch behavior change, attach `log.txt` excerpts and, when relevant,
  before/after screenshots at 1x and the resolution you tested.
- Do not include personal saves, retail files, or `tmp/` output.
- Upstream merges are separate PRs titled `Merge upstream vX.Y.Z`.

## Releases

Releases are cut from tags, not from feature branches:

```text
vX.Y.Z-switch.N
vX.Y.Z-dev.N
```

`N` starts at 1 for an upstream release and increments for Switch-only fixes.
A `-dev.N` tag is a fork milestone pre-release, not a release of an upstream
version: it names the upstream base it builds on and is never the
`/releases/latest` download.
A tag run drafts a GitHub release; it is published only after a console pass.
See `docs/agent/rules/50-release.md`.

## License

The port code (`src/pc/`, `tools/pc/`, `tests/pc/`, `mods/`, `examples/` and the
build/play scripts) is MIT. Keep the copyright notice and link back to the
upstream. The game and its assets belong to Konami; nothing here grants rights
to them.
