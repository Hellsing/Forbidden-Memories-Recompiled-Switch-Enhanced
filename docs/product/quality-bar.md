# Quality bar

A release is judged by what a player experiences on a real console, not by a
green build. Each gate names the evidence to collect. Thresholds are deliberately
qualitative where the project has no established baseline; replacing them with
numbers requires measured runs, not guesses.

## Gate 1 — Install and start

- The ZIP unpacks at the SD card root; paths are correct.
- The `.nro` starts **in place of a game**, not from the album.
- The title screen appears within a reasonable time; no black screen, no crash.
- `log.txt` shows a successful layout; no `check_layout` refusal.
- Evidence: firmware, Atmosphère, install method, screenshot, log excerpt.

## Gate 2 — Existing player data

- A save from the previous release loads.
- A new save is written and survives a restart.
- Settings persist.
- Unpacking over the old install keeps `user/`.
- Evidence: save slot names, restart steps, screenshot.

## Gate 3 — Core play

- New game → first duel → result → save.
- Overworld movement, menu, deck edit, shop or free duel as applicable.
- No crash or hang in a 30-minute soak across those screens.
- Evidence: route, duration, log tail; any crash log.

## Gate 4 — Switch controls and UI

- R3 shows/hides the menu bar; L/R switch menus; D-pad drives menus only.
- The game receives no buttons while the bar is shown.
- L3 toggles fast forward; the log confirms the CPU clock behavior at >100%.
- Every game button can be rebound in **Game > Controls**.
- Touch taps on the bar work.
- Evidence: control matrix, screenshots.

## Gate 5 — Rendering and performance

- 1x, 2x (and 4x if requested) at 16:9 and 4:3.
- HD pack behaves as documented at the chosen internal resolution.
- Text is legible; no missing or corrupted assets.
- `MEMORIES_TRACE=frames` and the HUD Full stats are used to record frame time,
  including the window's p50/p95/p99/p99.9 and the `perf frame` attribution.
- The same replay and settings produce the same `MEMORIES_SHOWN_HASHES` lines
  as the previous release (HUD off, hash mode separate from timing runs).
- Compare the same scene and hardware against the previous release with
  `tools/agent/perf_report.py compare`; flag any metric beyond the tolerance
  and investigate before publishing.
- Evidence: resolution/mode, build ID, trace excerpt, report and hashes,
  comparison. `notes/switch-perf.md` is the runbook; a run without a console
  is NOT PERFORMED, never a pass.

## Gate 6 — Save states and mods

- Save state → change state → load restores the expected state.
- A state from another build is refused.
- Each built-in mod toggles and behaves as documented.
- A data mod loads; a foreign code mod is refused.
- Evidence: build ID, mod list, state file, refusal message.

## Gate 7 — Package integrity

- `.nro` and ZIP hashes match the published `.sha256`.
- The ZIP contains no disc, save, log, state, `tmp/` or build intermediate.
- The standalone `.nro` is byte-identical to the one in the ZIP.
- Version string matches the tag.
- Evidence: file list, hash commands, size.

## Gate 8 — Documentation

- README install and controls match the build.
- Release notes name the source commit and the Switch changes.
- Known limitations are stated (album memory, 4x cost, code mods, save states).
- Evidence: links and a read-through.

## Non-gates

These are useful but do not block a release by themselves:

- A clean CI run with no console pass (blocks, actually — see Gate 1/3).
- A matching-build hash unrelated to the Switch package.
- A subjective "feels smooth" report without a scene and a trace.
- A code-mod feature that only works in the original desktop build.

## When a gate fails

1. Stop the release.
2. Record the failing gate, build ID, firmware and reproduction.
3. Fix forward; do not move the tag.
4. If the failure is environmental, say so and re-run the gate on a known-good
   setup.
5. Add a check or a rule if the failure could recur silently.
