# Performance measurement on the Switch

Measurement before optimisation. Everything on this page is instrumentation
and comparison; it changes nothing about what a frame looks like, and it makes
no claim about speed until a run on a console says so. The optimisation plan's
first milestone is this page's workflow, not a rendering change.

**Status: the baseline below is NOT PERFORMED.** No console run has been made
with these instruments yet. Owner for the first run: a maintainer with a
Switch 1 and Atmosphère. Until that run exists, every performance statement
about the Switch build is unmeasured, and a PC or Android number is not a
substitute (`AGENTS.md` §4).

## What a build reports

With `MEMORIES_TRACE=frames` (in `environment.txt`, or the terminal with
`nxlink -s`), every 120 game frames now include:

- **Frame percentiles**, in the human `frame interval over ...` line: p50,
  p95, p99, p99.9 and the maximum, plus how many intervals passed one 60 Hz
  VBlank (16667 us). The buckets are 1 us to 32 ms, 1 ms to 99 ms, and one
  bucket past 100 ms (`src/pc/sdk/frame_histogram.h`), so a percentile above
  32 ms is exact to 1 ms low. The HUD's Full stats shows the same numbers.
- **One `perf frame ...` line**, machine-parsable, carrying the window's
  frame times, its percentiles, the software GPU's deferred-raster time, and
  the OpenGL pass's own CPU time, draw calls, resolves, patches, VRAM and map
  uploads. `game_us`/`present_us` are the same averages as the human line;
  `replay_us` is the GL replay's CPU time; `settle_us` is the deferred raster
  (and `settle_outside_us` of it, outside `DrawOTag`).
- **GPU time**, when the driver has `EXT_disjoint_timer_query`: one query per
  replay, read two replays later without waiting, in `gpu_us`/`gpu_samples`.
  The log says once at start either `GPU timing on (...)` or
  `GPU timing not available on this driver (...): GPU time is not measured`.
  A missing timer is **not** a zero: `gpu_us=0 gpu_samples=0` means the
  measurement does not exist, and `perf_report.py` calls it `not measured`.
- **A shown-picture hash** with `MEMORIES_SHOWN_HASHES=<file>`:
  one line per shown frame, the frame number and an FNV-1a hash of the
  window's pixels as they go up (back buffer before the swap, or SDL's
  renderer read back the same way). `MEMORIES_SHOWN_HASHES_EVERY=<n>` hashes
  every n-th frame. This is the rendering gate: same replay and settings must
  give the same hashes.

The read-back for the hash costs a frame's bandwidth, so it is a comparison
mode, not a timing mode. Take the timing run with it off; take the hash run
separately, with the HUD off (the fps counter would change the pixels).

## Taking a baseline

1. Build a release or `tools/switch/dist.py` artifact and write down its
   **build ID** (`gnu build id` of the `.nro`, or the version string). A run
   without a build ID is not a baseline.
2. On the console, record the environment: firmware, Atmosphère version,
   SD card, handheld or docked, CPU/GPU clocks (no overclock; the build boosts
   only above 100 %, which a baseline does not use), mods on, and every
   setting that affects the picture (internal resolution, widescreen, HD pack,
   anti-aliasing, filter, texture xBR, present pass).
3. Warm up for at least 300 frames before the window you keep: the first
   seconds load the pack and fill the recorder.
4. Record **three** runs of the same scene, same settings, same replay.
5. Keep the `log.txt` for each run. The report is derived, never edited.

Scenes, and what they stress:

| Name | How to reach | Stresses |
| --- | --- | --- |
| `duel-3d` | a duel's 3D battle animation | fill rate, HD-pack shader, widescreen's second draw |
| `duel-field` | a duel with monsters on the field | VRAM uploads, texture sampling, HUD text |
| `overworld` | map movement and a menu | 2D primitives, overlays, present path |
| `menus` | deck edit or shop | HD text, glyph atlas, small draws |

Core settings set (a release should also cover the full matrix):

| Run | Resolution | Widescreen | HD pack | Mode |
| --- | --- | --- | --- | --- |
| worst | 4x | on | on | docked |
| handheld | 2x | on | on | handheld |
| fallback | 1x | off | off | handheld |

Record the `log.txt` for each cell and each repeat.

## Comparing two builds

```sh
# A log (from log.txt or the nxlink terminal) into a JSON report.
python tools/agent/perf_report.py parse log.txt --source "<build id> duel-3d 4x docked" --out tmp/perf/duel-3d-4x.json

# Two reports: lower is better; the median of the windows decides, the
# maximum travels in the output so a tail is not hidden.
python tools/agent/perf_report.py compare tmp/perf/baseline.json tmp/perf/candidate.json --tolerance 2
```

Exit codes: `0` no metric beyond tolerance, `1` a regression (or no candidate
windows), `2` an unreadable report. The comparison is only meaningful when
both sides ran the same replay, scene, settings and hardware; the runner
cannot know that, so name it in `--source`.

Rendering gate:

```sh
# Two runs of the same replay and settings, hash mode on and HUD off.
cmp base-shown.txt candidate-shown.txt
```

Every line must match: same frame number, same hash. A different hash is a
rendering change, whether or not the frame time improved.

## What a change has to show

- The shown-picture hashes are identical for the same replay and settings.
- `perf_report.py compare` shows no metric beyond the tolerance, naming the
  scene and setting where each was measured.
- Any new `patches`, `vram_uploads`, `resolves` or draw calls are explained,
  not just accepted: they are work that did not exist before.
- The environment and build ID are named in the commit or PR. A run on
  another machine, or a PC build, is not evidence for the Switch.

## Open gaps

- The console baseline above: NOT PERFORMED (owner: a maintainer with a
  Switch).
- The runner is not wired into CI: the `ubuntu-24.04` runner has no GPU and
  no console, so it cannot produce frame times.
- The GPU timer may be absent from the Switch's Mesa build; the probe says so
  in the log, and the plan treats "GPU time unknown" as a gap to close, not as
  a zero.
