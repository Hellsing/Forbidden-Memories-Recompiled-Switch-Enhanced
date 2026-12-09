#!/usr/bin/env python3
"""Turn `MEMORIES_TRACE=frames` runs into comparable performance reports.

The game writes one machine-parsable line per 120 frames (src/pc/sdk/libetc.c):

    perf frame <n> game_us=<u> present_us=<u> p50_us=<u> p95_us=<u> p99_us=<u>
    p999_us=<u> max_us=<u> late=<n> missed_vblanks=<n> replay_us=<u>
    settle_us=<u> settle_outside_us=<u> draws=<n> resolves=<n> patches=<n>
    vram_uploads=<n> map_uploads=<n> gpu_us=<u> gpu_samples=<n>

A window is one line. Two runs of the same replay and settings are meant to
produce the same picture (notes/replays.md), so their reports are comparable
window by window; the median of the windows is the headline, the maximum is
reported beside it so a tail that only sometimes appears is not hidden.

    python tools/agent/perf_report.py parse tmp/perf/frames.log --out tmp/perf/report.json
    python tools/agent/perf_report.py compare base.json candidate.json --tolerance 2

`compare` exits 0 when no metric regressed beyond the tolerance, 1 when one
did, and 2 when it could not read or parse a report. It never decides that a
run improved because GPU timing appeared (gpu_us 0 on one side): a measurement
that was not there is named `not measured`, not a zero.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Dict, List, Optional, Sequence

SCHEMA = 1

# Every metric the line carries, in the order the report prints them.
METRICS = (
    "game_us",
    "present_us",
    "p50_us",
    "p95_us",
    "p99_us",
    "p999_us",
    "max_us",
    "late",
    "missed_vblanks",
    "replay_us",
    "settle_us",
    "settle_outside_us",
    "draws",
    "resolves",
    "patches",
    "vram_uploads",
    "map_uploads",
    "gpu_us",
    "gpu_samples",
)
# Metrics that are only there when the driver offers GPU timing: two zeros
# mean "not measured", never "free".
NOT_MEASURED = frozenset(("gpu_us", "gpu_samples"))

LINE_RE = re.compile(r"perf frame (\d+) ((?:[a-z0-9_]+=-?\d+)(?: [a-z0-9_]+=-?\d+)*)\s*$")
FIELD_RE = re.compile(r"([a-z0-9_]+)=(-?\d+)")


def parse_line(line: str) -> Optional[Dict[str, int]]:
    """One `perf frame` line as a dict, or None for anything else.

    Strict on purpose: a field that is not `name=<integer>` makes the whole
    line unusable, so a half-written or future format is never half-read.
    """
    match = LINE_RE.search(line or "")
    if not match:
        return None
    window: Dict[str, int] = {"frame": int(match.group(1))}
    for field in FIELD_RE.finditer(match.group(2)):
        window[field.group(1)] = int(field.group(2))
    return window


def summarize(values: Sequence[int]) -> Dict[str, int]:
    """Count, minimum, median and maximum of the windows' values."""
    if not values:
        return {"count": 0}
    ordered = sorted(values)
    count = len(ordered)
    middle = count // 2
    median = ordered[middle] if count % 2 else (ordered[middle - 1] + ordered[middle]) // 2
    return {"count": count, "min": ordered[0], "median": median, "max": ordered[-1]}


def parse_report(text: str, source: str = "") -> Dict[str, object]:
    """A whole log as a report: every window, and each metric's summary."""
    windows: List[Dict[str, int]] = []
    for line in text.splitlines():
        window = parse_line(line)
        if window is not None:
            windows.append(window)
    summary = {
        metric: summarize([window[metric] for window in windows if metric in window]) for metric in METRICS
    }
    return {"schema": SCHEMA, "source": source, "windows": windows, "summary": summary}


def _values(report: Dict[str, object], metric: str) -> List[int]:
    windows = report.get("windows") or []
    return [int(window[metric]) for window in windows if metric in window]


def compare(
    baseline: Dict[str, object], candidate: Dict[str, object], tolerance_percent: float
) -> Dict[str, object]:
    """Compare two reports metric by metric, lower being better.

    The median of the windows decides; the maximum travels in the output so
    a tail that only sometimes shows is not lost. A metric that is absent
    on one side is `missing`, not a regression; GPU timing absent on both is
    `not measured`.
    """
    if tolerance_percent < 0:
        raise ValueError("tolerance percent must not be negative")
    metrics: Dict[str, Dict[str, object]] = {}
    regressed = False
    candidate_windows = candidate.get("windows") or []
    for metric in METRICS:
        base_values = _values(baseline, metric)
        candidate_values = _values(candidate, metric)
        if not base_values or not candidate_values:
            metrics[metric] = {"verdict": "missing"}
            continue
        base_median = summarize(base_values)["median"]
        candidate_median = summarize(candidate_values)["median"]
        if base_median == 0 and candidate_median == 0:
            verdict = "not measured" if metric in NOT_MEASURED else "within"
            metrics[metric] = {"verdict": verdict, "baseline": 0, "candidate": 0}
            continue
        if base_median == 0:
            # From nothing to something: any new work is a regression, unless
            # it is a measurement that simply appeared.
            verdict = "not comparable" if metric in NOT_MEASURED else "regress"
            metrics[metric] = {
                "verdict": verdict,
                "baseline": 0,
                "candidate": candidate_median,
                "median_delta_percent": None,
            }
            regressed = regressed or verdict == "regress"
            continue
        delta = (candidate_median - base_median) * 100.0 / base_median
        if delta > tolerance_percent:
            verdict = "regress"
        elif delta < -tolerance_percent:
            verdict = "better"
        else:
            verdict = "within"
        metrics[metric] = {
            "verdict": verdict,
            "baseline": base_median,
            "candidate": candidate_median,
            "median_delta_percent": round(delta, 2),
            "baseline_max": summarize(base_values)["max"],
            "candidate_max": summarize(candidate_values)["max"],
        }
        regressed = regressed or verdict == "regress"
    if not candidate_windows:
        verdict = "fail"
    elif regressed:
        verdict = "regress"
    else:
        verdict = "pass"
    return {
        "schema": SCHEMA,
        "tolerance_percent": float(tolerance_percent),
        "verdict": verdict,
        "metrics": metrics,
    }


def _load_json(path: Path) -> Dict[str, object]:
    with path.open("r", encoding="utf-8") as handle:
        data = json.load(handle)
    if not isinstance(data, dict) or data.get("schema") != SCHEMA:
        raise ValueError(f"{path}: not a perf report (schema {SCHEMA})")
    if not isinstance(data.get("windows"), list):
        raise ValueError(f"{path}: no windows")
    return data


def _print_compare(result: Dict[str, object]) -> None:
    print(f"verdict: {result['verdict']} (tolerance {result['tolerance_percent']}%)")
    for metric, entry in result["metrics"].items():
        verdict = entry["verdict"]
        if verdict in ("missing", "not measured"):
            print(f"  {metric}: {verdict}")
            continue
        delta = entry.get("median_delta_percent")
        shown = "n/a" if delta is None else f"{delta:+.2f}%"
        print(f"  {metric}: {entry['baseline']} -> {entry['candidate']} ({shown}) {verdict}")


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    commands = parser.add_subparsers(dest="command", required=True)

    parse_command = commands.add_parser("parse", help="turn a frames log into a JSON report")
    parse_command.add_argument("log", type=Path)
    parse_command.add_argument("--out", type=Path, help="write the report here (default: stdout)")
    parse_command.add_argument("--source", default="", help="what the log was (a build id, a scene)")

    compare_command = commands.add_parser("compare", help="compare two reports, lower being better")
    compare_command.add_argument("baseline", type=Path)
    compare_command.add_argument("candidate", type=Path)
    compare_command.add_argument("--tolerance", type=float, default=2.0, help="percent (default 2)")
    compare_command.add_argument("--out", type=Path, help="write the comparison here (default: stdout)")

    arguments = parser.parse_args(argv)
    if arguments.command == "parse":
        try:
            text = arguments.log.read_text(encoding="utf-8", errors="replace")
        except OSError as error:
            print(f"perf_report: {error}", file=sys.stderr)
            return 2
        report = parse_report(text, source=arguments.source or str(arguments.log))
        if arguments.out:
            arguments.out.parent.mkdir(parents=True, exist_ok=True)
            arguments.out.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
            print(f"{len(report['windows'])} windows -> {arguments.out}")
        else:
            print(json.dumps(report, indent=2))
        return 0 if report["windows"] else 1

    if arguments.command == "compare":
        try:
            result = compare(
                _load_json(arguments.baseline), _load_json(arguments.candidate), arguments.tolerance
            )
        except (OSError, ValueError, json.JSONDecodeError) as error:
            print(f"perf_report: {error}", file=sys.stderr)
            return 2
        if arguments.out:
            arguments.out.parent.mkdir(parents=True, exist_ok=True)
            arguments.out.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
        _print_compare(result)
        return 1 if result["verdict"] in ("regress", "fail") else 0

    return 2


if __name__ == "__main__":
    sys.exit(main())
