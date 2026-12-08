# Release bodies

One file per release: `docs/releases/<tag>.md`. The tag workflow copies it to
the GitHub release when it exists and falls back to the minimal install note
otherwise (`switch-release.yml`, "Create or update the draft release").

The file must:

1. name the tag in the first heading, and the upstream base from `VERSION`
   (for example "v0.3.1.1, on upstream 0.3.1");
2. stand alone as a README for someone who arrives from the release page:
   what the project is, install, controls, mods, saves and versions;
3. group the changes since the previous release by theme, with compare links
   to this fork and to the upstream range a sync imported;
4. state what was verified and where — CI, host tests, package smoke test, and
   the console result with firmware and Atmosphère, or `NOT PERFORMED` and who
   owns the gap;
5. state the upgrade path (unpack over the old install; `user/` survives);
6. list known limitations honestly;
7. keep the credits and the MIT notice;
8. carry the PlayPorted badge:

```markdown
[![Listed on PlayPorted](https://playported.com/badge.svg)](https://playported.com/ports/3329-yu-gi-oh-forbidden-memories/)
```

A publish without a console pass needs the owner's explicit override in the
body and the release commit (AGENTS.md §7); the audit then reports G5
`NOT PERFORMED`.
