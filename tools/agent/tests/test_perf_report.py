"""The `perf frame` line: its parser, the window report and the comparison."""

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import perf_report  # noqa: E402

LINE = (
    "memories-pc: perf frame 240 game_us=2500 present_us=9000 p50_us=16000 p95_us=16700 "
    "p99_us=17200 p999_us=20000 max_us=25000 late=2 missed_vblanks=0 replay_us=3000 "
    "settle_us=800 settle_outside_us=100 draws=120 resolves=0 patches=5 vram_uploads=120 "
    "map_uploads=0 gpu_us=7000 gpu_samples=118"
)


def window(frame, **values):
    record = {"frame": frame}
    record.update(values)
    return record


class ParseLineTest(unittest.TestCase):
    def test_reads_every_field(self):
        parsed = perf_report.parse_line(LINE)
        self.assertEqual(parsed["frame"], 240)
        self.assertEqual(parsed["p99_us"], 17200)
        self.assertEqual(parsed["gpu_samples"], 118)

    def test_ignores_the_human_lines(self):
        self.assertIsNone(perf_report.parse_line("game 2500 us, present 9000 us per frame"))
        self.assertIsNone(perf_report.parse_line(""))

    def test_refuses_a_malformed_field(self):
        self.assertIsNone(perf_report.parse_line("perf frame 240 game_us=abc"))
        self.assertIsNone(perf_report.parse_line("perf frame 240 game_us=1 trailing"))
        self.assertIsNone(perf_report.parse_line("perf frame game_us=1"))

    def test_a_prefix_on_the_line_is_fine(self):
        self.assertEqual(perf_report.parse_line("memories-pc: perf frame 240 game_us=1")["frame"], 240)


class SummarizeTest(unittest.TestCase):
    def test_median_of_an_odd_count(self):
        summary = perf_report.summarize([30, 10, 20])
        self.assertEqual(summary["count"], 3)
        self.assertEqual(summary["min"], 10)
        self.assertEqual(summary["median"], 20)
        self.assertEqual(summary["max"], 30)

    def test_median_of_an_even_count_is_the_mean_of_the_middle(self):
        summary = perf_report.summarize([10, 20, 30, 40])
        self.assertEqual(summary["median"], 25)

    def test_empty(self):
        self.assertEqual(perf_report.summarize([]), {"count": 0})


class ParseReportTest(unittest.TestCase):
    def test_collects_windows_in_file_order(self):
        text = "\n".join(
            [
                LINE.replace("perf frame 240", "perf frame 120"),
                "noise",
                LINE,
            ]
        )
        report = perf_report.parse_report(text, source="log.txt")
        self.assertEqual(report["schema"], perf_report.SCHEMA)
        self.assertEqual([w["frame"] for w in report["windows"]], [120, 240])
        self.assertEqual(report["summary"]["p99_us"]["median"], 17200)
        self.assertEqual(report["source"], "log.txt")

    def test_no_windows_is_not_an_error(self):
        report = perf_report.parse_report("nothing here")
        self.assertEqual(report["windows"], [])
        self.assertEqual(report["summary"]["p99_us"], {"count": 0})


class CompareTest(unittest.TestCase):
    def test_within_tolerance_passes(self):
        base = perf_report.parse_report(LINE)
        candidate = perf_report.parse_report(LINE.replace("p99_us=17200", "p99_us=17300"))
        result = perf_report.compare(base, candidate, tolerance_percent=2.0)
        self.assertEqual(result["verdict"], "pass")
        self.assertEqual(result["metrics"]["p99_us"]["verdict"], "within")

    def test_a_regression_beyond_tolerance_fails(self):
        base = perf_report.parse_report(LINE)
        candidate = perf_report.parse_report(LINE.replace("p99_us=17200", "p99_us=20000"))
        result = perf_report.compare(base, candidate, tolerance_percent=2.0)
        self.assertEqual(result["verdict"], "regress")
        self.assertEqual(result["metrics"]["p99_us"]["verdict"], "regress")
        self.assertAlmostEqual(result["metrics"]["p99_us"]["median_delta_percent"], 16.3, places=1)

    def test_an_improvement_is_reported_but_passes(self):
        base = perf_report.parse_report(LINE)
        candidate = perf_report.parse_report(LINE.replace("replay_us=3000", "replay_us=2000"))
        result = perf_report.compare(base, candidate, tolerance_percent=2.0)
        self.assertEqual(result["verdict"], "pass")
        self.assertEqual(result["metrics"]["replay_us"]["verdict"], "better")

    def test_gpu_time_missing_on_both_sides_is_not_a_zero(self):
        base = perf_report.parse_report(LINE.replace("gpu_us=7000 gpu_samples=118", "gpu_us=0 gpu_samples=0"))
        candidate = perf_report.parse_report(LINE.replace("gpu_us=7000 gpu_samples=118", "gpu_us=0 gpu_samples=0"))
        result = perf_report.compare(base, candidate, tolerance_percent=2.0)
        self.assertEqual(result["metrics"]["gpu_us"]["verdict"], "not measured")
        self.assertEqual(result["verdict"], "pass")

    def test_a_metric_missing_from_one_side_is_not_a_regression(self):
        base = perf_report.parse_report(LINE)
        candidate = perf_report.parse_report(LINE.replace(" map_uploads=0", ""))
        result = perf_report.compare(base, candidate, tolerance_percent=2.0)
        self.assertEqual(result["metrics"]["map_uploads"]["verdict"], "missing")

    def test_no_candidate_windows_fails(self):
        base = perf_report.parse_report(LINE)
        candidate = perf_report.parse_report("nothing")
        self.assertEqual(perf_report.compare(base, candidate, tolerance_percent=2.0)["verdict"], "fail")

    def test_a_negative_tolerance_is_refused(self):
        with self.assertRaises(ValueError):
            perf_report.compare({"windows": []}, {"windows": []}, tolerance_percent=-1)


if __name__ == "__main__":
    unittest.main()
