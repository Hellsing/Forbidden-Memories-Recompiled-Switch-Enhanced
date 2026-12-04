---
description: Prepare and publish a Switch release
---

Use the `switch-release` skill for version `$ARGUMENTS` (for example
`v0.3.0-switch.3`, or a pre-release milestone such as `v0.1.0-dev.1`).

1. Validate the version against the tag format. Check for an existing tag;
   never reuse or move one.
2. Run preflight, rules, unit tests, and the diff review.
3. Build and package on `ubuntu-24.04` via the tag workflow (Linux and macOS
   Apple Silicon with the same sources also work). Run
   `tools/switch/test_package.py`, and record the build ID and SHA-256.
4. Inspect the ZIP: no disc, save, user file or `tmp/` content; paths relative;
   `.nro` matches the standalone artifact.
5. Tag and push only with explicit confirmation. Let CI create the draft.
6. Console acceptance is mandatory before publishing. If it was not run, stop
   and say so.
7. After publishing, verify the public assets and checksums, then report the
   release URL and what was tested on hardware.

Do not publish a draft, move a tag, or claim a console test that did not happen.
