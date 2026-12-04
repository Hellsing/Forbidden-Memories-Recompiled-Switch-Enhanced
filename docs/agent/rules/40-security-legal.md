# 40 — Security and legal

## Retail data

Never commit, upload, attach or paste:

- `game/`, `SLUS_014.11`, `*.bin`, `*.cue`, `*.iso`, `*.chd`, `*.pbp`;
- BIOS files, encryption keys, or decrypted executables;
- memory cards (`*.mcr`, `*.mcd`, `*.srm`, `*.gme`, `*.mcs`, `*.psv`);
- save states or user settings from a real console.

The player supplies their own disc. The Switch build needs no disc, and this
repository has no matching workflow that would need one.

## Secrets

- This repository needs no long-lived secret. CI uses the workflow token with
  `contents: read`; the release job uses GitHub's own token for the draft.
- Workflows must not print secrets. A command that echoes an environment
  variable is a finding.
- If a secret leaks: revoke, rotate, audit runs, and open a private advisory.
- Do not add a long-lived token if the workflow's `GITHUB_TOKEN` with the right
  permissions can do the job.

## GitHub Actions

- Default `permissions: contents: read`. Elevate per job, not at the top.
- Never `pull_request_target` with secrets on a workflow that checks out PR code.
- Never `write-all`.
- Pin third-party actions to a reviewed major version or commit; do not add an
  action that executes unpinned remote code.
- A workflow that pushes must say why the default token is insufficient.
- Pull requests from forks do not receive secrets; a job that needs one must
  fail clearly, not silently skip the check.

## Runtime

- No telemetry, analytics, crash upload, phone-home, or update check in the
  Switch build.
- Logs may contain paths and build IDs, not saves, tokens, or personal data.
- A crash handler must not upload anything without explicit consent.
- A data mod is untrusted input. Validate manifests, paths, sizes and file types;
  do not let a mod escape its folder or overwrite `user/`.
- A code mod is build-time trusted. Never load arbitrary code from the SD card.

## Dependencies and supply chain

- A new runtime dependency needs an ADR and a license/size review. Prefer the
  devkitPro portlibs and SDL2 shim already in use.
- Do not vendor a toolchain, binary blob or generated archive without recording
  its source, version, hash and license.
- Keep downloaded tools under `tmp/switch/tools/` (ignored), never in the tree.
- A build that fetches from the network must fail closed and verify a hash.

## Licensing

- The Switch port and tooling (`src/pc/`, `tools/switch/`, `tests/host/`,
  `mods/`, `CMakeLists.txt`, release scripts) is MIT. Keep the copyright notice
  and link to the original project.
- The original decompilation and PC ports build on `memories-decomp` and the
  Recompiled project; preserve their attribution.
- Yu-Gi-Oh! and Forbidden Memories belong to Konami. The MIT license does not
  grant rights to the game, its art, music, text or trademarks.
- The European text packs are existing project data. Do not expand their scope,
  add new copyrighted translations, or redistribute assets the project does not
  already ship.
- A new asset needs a documented source and a compatible license, or it does not
  ship.

## Reporting

Use a private GitHub security advisory. See `SECURITY.md`. Do not open a public
issue for a vulnerability, and do not attach retail data or personal saves to a
report.
