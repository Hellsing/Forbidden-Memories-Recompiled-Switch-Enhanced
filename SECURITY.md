# Security Policy

## Supported versions

Only the latest published `vX.Y.Z-switch.N` release is supported. A
`vX.Y.Z-dev.N` build is a pre-release for testing and is not a support target.
Fixes go into the next `N`; published releases and tags are never rewritten.

## Reporting a vulnerability

Use this repository's **private security advisory** form
(`Security` → `Advisories` → `Report a vulnerability`). Do not open a public
issue for a vulnerability.

Please include:

- affected release or commit;
- console firmware, Atmosphère version and install method;
- a minimal reproduction;
- impact: crash, memory corruption, save loss, code execution, or data exposure;
- any suggested fix.

Do not attach retail disc data, BIOS files, encryption keys, personal saves, or
secrets. Redact tokens and paths before sharing logs.

## Scope

In scope:

- the `.nro`, its Switch platform layer, memory layout, save/save-state handling;
- build and release workflows in this repository;
- the bundled mods and their manifest handling;
- anything that could execute untrusted code or expose user data.

Out of scope:

- the original project's PC/macOS/Android ports, FM Editor, mod SDK and
  matching tools (report upstream);
- Konami's game, assets, or emulator behavior;
- piracy, ROM distribution, or modified-console setup guides;
- physical console compromise unrelated to this homebrew.

## Handling secrets

This repository needs no long-lived secret. CI uses the workflow token with
`contents: read`, and a release job uses GitHub's own token for the draft.
If a credential is ever exposed: revoke it, rotate it, audit recent workflow
runs, and open a private advisory. Never paste a token into an issue, log,
commit, or chat.

## Response

This is a volunteer project. Reports are acknowledged as soon as practical, and
a fix is released as the next `-switch.N` patch when confirmed. There is no bug
bounty.
