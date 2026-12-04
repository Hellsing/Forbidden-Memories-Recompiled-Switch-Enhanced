#!/usr/bin/env python3
"""Tests for tools/agent/verify.py's platform and push reporting.

    python -m unittest discover -s tools/agent/tests

The push phase is read-only by design: these tests check the message it
produces, never a real push.
"""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "tools" / "agent"))

import verify  # noqa: E402


class PushStateTests(unittest.TestCase):
    def test_level_with_upstream_passes(self) -> None:
        self.assertEqual(
            verify.push_state(0, 0, "origin/master"),
            ("PASS", "up to date with origin/master"),
        )

    def test_unpushed_commits_warn(self) -> None:
        status, detail = verify.push_state(2, 0, "origin/master")
        self.assertEqual(status, "WARN")
        self.assertIn("2 unpushed", detail)
        self.assertIn("origin/master", detail)

    def test_behind_warns(self) -> None:
        status, detail = verify.push_state(0, 3, "origin/master")
        self.assertEqual(status, "WARN")
        self.assertIn("3 commit(s) behind", detail)

    def test_diverged_says_both(self) -> None:
        status, detail = verify.push_state(1, 4, "origin/master")
        self.assertEqual(status, "WARN")
        self.assertIn("1 unpushed", detail)
        self.assertIn("4 behind", detail)

    def test_missing_upstream_warns(self) -> None:
        status, detail = verify.push_state(0, 0, "")
        self.assertEqual(status, "WARN")
        self.assertIn("upstream", detail)

    def test_is_never_a_failure(self) -> None:
        """verify runs before the commit as often as after it."""
        for ahead in (0, 1, 99):
            self.assertNotEqual(verify.push_state(ahead, 0, "origin/master")[0], "FAIL")


class PushPhaseTests(unittest.TestCase):
    def test_phase_reports_the_counts_without_pushing(self) -> None:
        original_value, original_count = verify.git_value, verify.git_count
        try:
            verify.git_value = lambda *args: "origin/master"
            verify.git_count = lambda *args: 3 if args[-1] == "@{u}..HEAD" else 0
            report = verify.Report()
            verify.phase_push(report)
        finally:
            verify.git_value, verify.git_count = original_value, original_count
        self.assertEqual(report.steps[-1].name, "push")
        self.assertEqual(report.steps[-1].status, "WARN")
        self.assertIn("3 unpushed", report.steps[-1].detail)
        self.assertEqual(report.failed(), 0)


class NativePhaseTests(unittest.TestCase):
    def test_disabled_native_phase_is_a_skip_not_a_pass(self) -> None:
        report = verify.Report()
        verify.phase_cmake(report, enabled=False)
        self.assertEqual(report.steps[-1].status, "SKIP")
        self.assertIn("--cmake", report.steps[-1].detail)

    def test_windows_points_at_wsl_or_ci(self) -> None:
        source = (ROOT / "tools" / "agent" / "verify.py").read_text(encoding="utf-8")
        self.assertIn("WSL2", source)
        self.assertNotIn("check_pc_windows", source)

    def test_switch_build_uses_the_switch_entry_point(self) -> None:
        source = (ROOT / "tools" / "agent" / "verify.py").read_text(encoding="utf-8")
        self.assertIn("tools/switch/build.py", source)
        self.assertNotIn("--target", source)


if __name__ == "__main__":
    unittest.main()
