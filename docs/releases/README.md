# Release bodies

One file per release: `docs/releases/<tag>.md`. The tag workflow copies it to
the GitHub release when it exists and falls back to the minimal install note
otherwise (`switch-release.yml`, "Create or update the draft release").

A release body is a player-facing note, not a second README. Keep it short
(about 100–140 lines): the player should reach the install steps, the
verification result and the limitations without scrolling through a commit log.

The file must:

1. name the tag in the first heading, as a whole token, and the upstream base
   from `VERSION` (for example "v0.3.1.1 — ..., on upstream 0.3.1");
2. open with two or three sentences: what this release is, who it is for, and
   the upgrade path;
3. list at most five player-facing highlights. Lead with what changed for the
   player, name where a setting lives and whether it is off by default. Give a
   bigger feature its own short `###` section instead of one long bullet;
4. state install (the four steps) and the upgrade path (unpack over the old
   install; `user/` survives);
5. link to the README for controls, mods, saves and versions instead of
   duplicating them; a compact "At a glance" table is the maximum;
6. state what was verified and where — CI, host tests, package smoke test, and
   the console result with firmware and Atmosphère, or `NOT PERFORMED` and who
   owns the gap. A console `NOT PERFORMED` must stay visible above the fold and
   must never read as a pass;
7. list known limitations honestly;
8. keep the credits and the MIT notice;
9. carry the PlayPorted badge:

```markdown
[![Listed on PlayPorted](https://playported.com/badge.svg)](https://playported.com/ports/3329-yu-gi-oh-forbidden-memories/)
```

Long technical detail — the full commit list, CI run IDs, artifact sizes and
SHA-256, the matching statement — belongs in a `<details>` block below the
player-facing content, not above it.

A publish without a console pass needs the owner's explicit override in the
body and the release commit (AGENTS.md §7); the audit then reports G5
`NOT PERFORMED`.
