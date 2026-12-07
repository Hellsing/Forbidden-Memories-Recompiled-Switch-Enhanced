#!/usr/bin/env python3
"""Tests for tools/agent/release_gates.py.

    python -m unittest discover -s tools/agent/tests

The whole point of this module is that a missing check can never become a
pass. Every "not performed" case below asserts that too.
"""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "tools" / "agent"))

import release_gates as gates  # noqa: E402


CORE_STEPS = (
    ("preflight", "PASS", "exit 0"),
    ("rules", "PASS", "exit 0"),
    ("agent unit tests", "PASS", "exit 0"),
    ("diff check", "PASS", "no whitespace errors"),
)

CONSOLE = {
    "version": "v0.3.0-switch.3",
    "firmware": "19.0.1",
    "atmosphere": "1.8.0",
    "install_method": "nxlink",
    "resolution": "1280x720 docked",
    "build_id": "abc1234",
    "result": "pass",
}

NOTES = "Switch release v0.3.0-switch.3 on top of v0.3.0.\n"


def passing_facts(**overrides):
    values = dict(
        tag="v0.3.0-switch.3",
        branch="master",
        head="abc1234567890",
        expected_commit="abc1234567890",
        tree_clean=True,
        staged_forbidden=(),
        existing_tags=("v0.3.0-switch.1", "v0.3.0-switch.2"),
        tag_exists=False,
        tag_commit="",
        tag_is_ancestor=False,
        audit=False,
        git_error="",
        verify_error="",
        verify_steps=CORE_STEPS,
        package_status=gates.PASS,
        package_detail="package smoke test passed",
        nro_path="dist/yfm-redecomp-v0.3.0-switch.3-switch.nro",
        artifact_commit="abc1234567890",
        nro_version_matches=True,
        nro_detail="Memories_Version and Memories_BuildIdentity match",
        console=dict(CONSOLE),
        console_error="",
        notes_text=NOTES,
        notes_error="",
    )
    values.update(overrides)
    return gates.Facts(**values)


class TagTests(unittest.TestCase):
    def test_parses_a_switch_tag(self) -> None:
        tag = gates.parse_tag("v0.3.0-switch.2")
        self.assertIsNotNone(tag)
        self.assertEqual(tag.base, "v0.3.0")
        self.assertEqual(tag.family, "switch")
        self.assertEqual(tag.number, 2)

    def test_parses_a_dev_tag(self) -> None:
        tag = gates.parse_tag("v0.1.0-dev.3")
        self.assertIsNotNone(tag)
        self.assertEqual(tag.family, "dev")
        self.assertEqual(tag.number, 3)

    def test_rejects_non_release_tags(self) -> None:
        for text in (
            "v0.3.0",
            "v0.3.0-switch",
            "v0.3.0-switch.0",
            "v0.3.0-switch.2-rc1",
            "0.3.0-switch.1",
            "v0.3-switch.1",
            "v0.3.0-preview.2",
            "v0.3.0-switch.1\n",
            "",
        ):
            with self.subTest(text=text):
                self.assertIsNone(gates.parse_tag(text))

    def test_next_number_starts_at_one(self) -> None:
        self.assertEqual(gates.next_number([], "switch", "v0.4.0"), 1)

    def test_next_number_follows_the_highest(self) -> None:
        existing = [
            "v0.3.0-switch.1",
            "v0.3.0-switch.4",
            "v0.3.0-dev.9",
            "v0.2.0-switch.7",
            "v0.1.4-preview.2",
        ]
        self.assertEqual(gates.next_number(existing, "switch", "v0.3.0"), 5)

    def test_next_number_ignores_the_other_family(self) -> None:
        existing = ["v0.1.0-dev.3", "v0.1.0-dev.4"]
        self.assertEqual(gates.next_number(existing, "switch", "v0.1.0"), 1)

    def test_next_tag_keeps_the_family(self) -> None:
        self.assertEqual(
            gates.next_tag(["v0.3.0-switch.2"], "switch", "v0.3.0"),
            "v0.3.0-switch.3",
        )
        self.assertEqual(
            gates.next_tag(["v0.1.0-dev.3"], "dev", "v0.1.0"),
            "v0.1.0-dev.4",
        )


class ZipTests(unittest.TestCase):
    def test_relative_names_are_fine(self) -> None:
        self.assertEqual(
            gates.zip_name_problems(
                [
                    "switch/yfm-redecomp.nro",
                    "switch/yfm-redecomp/README.txt",
                    "switch/yfm-redecomp/mods/",
                ]
            ),
            [],
        )

    def test_absolute_and_escaping_names_are_problems(self) -> None:
        for name in (
            "/etc/passwd",
            "..\\..\\windows\\system32\\evil.dll",
            "../../outside.txt",
            "switch/../../outside.txt",
            "C:/Windows/evil.dll",
        ):
            with self.subTest(name=name):
                self.assertTrue(gates.zip_name_problems([name]), name)

    def test_backslashes_are_problems_even_without_dotdot(self) -> None:
        self.assertTrue(gates.zip_name_problems(["switch\\yfm-redecomp\\a.txt"]))

    def test_a_clean_archive_reports_nothing(self) -> None:
        self.assertEqual(gates.zip_name_problems([]), [])


class GateShapeTests(unittest.TestCase):
    def test_unknown_status_is_rejected(self) -> None:
        with self.assertRaises(ValueError):
            gates.Gate("G0", "Tree", "SKIP", detail="x")

    def test_not_performed_must_name_what_is_needed(self) -> None:
        with self.assertRaises(ValueError):
            gates.Gate("G6", "Console", gates.NOT_PERFORMED, detail="missing")

    def test_failure_must_explain_itself(self) -> None:
        with self.assertRaises(ValueError):
            gates.Gate("G0", "Tree", gates.FAIL)

    def test_facts_reject_an_unknown_package_status(self) -> None:
        with self.assertRaises(ValueError):
            gates.Facts(package_status="SKIP")


class TreeGateTests(unittest.TestCase):
    def test_clean_master_passes(self) -> None:
        self.assertEqual(gates.gate_tree(passing_facts()).status, gates.PASS)

    def test_dirty_tree_fails(self) -> None:
        gate = gates.gate_tree(passing_facts(tree_clean=False))
        self.assertEqual(gate.status, gates.FAIL)
        self.assertIn("clean", gate.detail)

    def test_wrong_branch_fails(self) -> None:
        gate = gates.gate_tree(passing_facts(branch="feat/x"))
        self.assertEqual(gate.status, gates.FAIL)
        self.assertIn("feat/x", gate.detail)

    def test_staged_forbidden_path_fails(self) -> None:
        gate = gates.gate_tree(passing_facts(staged_forbidden=("game/SLUS_014.11",)))
        self.assertEqual(gate.status, gates.FAIL)
        self.assertIn("SLUS_014.11", gate.detail)

    def test_a_broken_git_is_not_a_pass(self) -> None:
        gate = gates.gate_tree(passing_facts(git_error="git status --porcelain failed"))
        self.assertEqual(gate.status, gates.NOT_PERFORMED)
        self.assertIn("git", gate.needs)

    def test_head_must_be_the_expected_commit(self) -> None:
        gate = gates.gate_tree(passing_facts(head="deadbeefdeadbeef"))
        self.assertEqual(gate.status, gates.FAIL)
        self.assertIn("deadbeef", gate.detail)

    def test_auditing_a_tag_from_a_detached_head_is_allowed(self) -> None:
        facts = passing_facts(
            audit=True,
            branch="HEAD",
            head="abc1234567890",
            tag_exists=True,
            tag_commit="abc1234567890",
        )
        self.assertEqual(gates.gate_tree(facts).status, gates.PASS)

    def test_detached_head_off_the_tag_still_fails(self) -> None:
        facts = passing_facts(
            audit=True,
            branch="HEAD",
            head="abc1234567890",
            tag_exists=True,
            tag_commit="deadbeefdeadbeef",
        )
        self.assertEqual(gates.gate_tree(facts).status, gates.FAIL)


class VerificationGateTests(unittest.TestCase):
    def test_all_core_phases_pass(self) -> None:
        self.assertEqual(gates.gate_verification(passing_facts()).status, gates.PASS)

    def test_a_failing_phase_fails(self) -> None:
        steps = tuple(
            (name, "FAIL", "exit 1") if name == "rules" else (name, status, detail)
            for name, status, detail in CORE_STEPS
        )
        gate = gates.gate_verification(passing_facts(verify_steps=steps))
        self.assertEqual(gate.status, gates.FAIL)
        self.assertIn("rules", gate.detail)

    def test_a_missing_phase_is_not_a_pass(self) -> None:
        gate = gates.gate_verification(passing_facts(verify_steps=CORE_STEPS[:2]))
        self.assertEqual(gate.status, gates.NOT_PERFORMED)
        self.assertIn("agent unit tests", gate.needs)

    def test_verify_that_did_not_run_is_not_a_pass(self) -> None:
        gate = gates.gate_verification(passing_facts(verify_error="verify.py not run"))
        self.assertEqual(gate.status, gates.NOT_PERFORMED)

    def test_skipped_phase_is_not_a_pass(self) -> None:
        steps = tuple(
            ("diff check", "SKIP", "disabled") if name == "diff check" else (name, status, detail)
            for name, status, detail in CORE_STEPS
        )
        gate = gates.gate_verification(passing_facts(verify_steps=steps))
        self.assertEqual(gate.status, gates.NOT_PERFORMED)

    def test_a_warned_core_phase_is_not_a_pass(self) -> None:
        steps = tuple(
            ("diff check", "WARN", "whitespace") if name == "diff check" else (name, status, detail)
            for name, status, detail in CORE_STEPS
        )
        gate = gates.gate_verification(passing_facts(verify_steps=steps))
        self.assertEqual(gate.status, gates.NOT_PERFORMED)


class TagGateTests(unittest.TestCase):
    def test_new_tag_with_the_next_number_passes(self) -> None:
        self.assertEqual(gates.gate_tag(passing_facts()).status, gates.PASS)

    def test_malformed_tag_fails(self) -> None:
        gate = gates.gate_tag(passing_facts(tag="v0.3.0"))
        self.assertEqual(gate.status, gates.FAIL)

    def test_already_existing_tag_fails_a_new_release(self) -> None:
        gate = gates.gate_tag(passing_facts(tag_exists=True))
        self.assertEqual(gate.status, gates.FAIL)
        self.assertIn("already", gate.detail)

    def test_skipping_a_number_fails(self) -> None:
        gate = gates.gate_tag(passing_facts(tag="v0.3.0-switch.5"))
        self.assertEqual(gate.status, gates.FAIL)
        self.assertIn("v0.3.0-switch.3", gate.detail)

    def test_reusing_a_number_fails(self) -> None:
        gate = gates.gate_tag(passing_facts(tag="v0.3.0-switch.2"))
        self.assertEqual(gate.status, gates.FAIL)

    def test_a_leading_zero_is_not_the_next_tag(self) -> None:
        gate = gates.gate_tag(passing_facts(tag="v0.3.0-switch.03"))
        self.assertEqual(gate.status, gates.FAIL)

    def test_a_broken_git_is_not_a_pass(self) -> None:
        gate = gates.gate_tag(passing_facts(git_error="git tag -l failed"))
        self.assertEqual(gate.status, gates.NOT_PERFORMED)
        self.assertIn("git", gate.needs)

    def test_audit_passes_when_the_tag_points_at_the_commit(self) -> None:
        facts = passing_facts(
            tag="v0.3.0-switch.2",
            audit=True,
            tag_exists=True,
            tag_commit="abc1234567890",
        )
        self.assertEqual(gates.gate_tag(facts).status, gates.PASS)

    def test_audit_passes_when_the_tag_is_on_the_history(self) -> None:
        facts = passing_facts(
            audit=True,
            tag_exists=True,
            tag_commit="deadbeef",
            expected_commit="",
            tag_is_ancestor=True,
        )
        gate = gates.gate_tag(facts)
        self.assertEqual(gate.status, gates.PASS)
        self.assertIn("history", gate.detail)

    def test_audit_fails_when_the_tag_is_off_the_history(self) -> None:
        facts = passing_facts(
            audit=True,
            tag_exists=True,
            tag_commit="deadbeef",
            expected_commit="",
            tag_is_ancestor=False,
        )
        self.assertEqual(gates.gate_tag(facts).status, gates.FAIL)

    def test_audit_fails_when_the_tag_is_missing(self) -> None:
        gate = gates.gate_tag(passing_facts(audit=True, tag_exists=False))
        self.assertEqual(gate.status, gates.FAIL)
        self.assertIn("does not exist", gate.detail)

    def test_audit_fails_when_the_tag_points_elsewhere(self) -> None:
        gate = gates.gate_tag(
            passing_facts(audit=True, tag_exists=True, tag_commit="deadbeef")
        )
        self.assertEqual(gate.status, gates.FAIL)
        self.assertIn("deadbeef", gate.detail)


class BuildLabelGateTests(unittest.TestCase):
    def test_matching_label_passes(self) -> None:
        self.assertEqual(gates.gate_build_label(passing_facts()).status, gates.PASS)

    def test_missing_nro_is_not_a_pass(self) -> None:
        gate = gates.gate_build_label(passing_facts(nro_path="", nro_version_matches=False))
        self.assertEqual(gate.status, gates.NOT_PERFORMED)
        self.assertTrue(gate.needs)

    def test_missing_commit_is_not_a_pass(self) -> None:
        gate = gates.gate_build_label(passing_facts(artifact_commit=""))
        self.assertEqual(gate.status, gates.NOT_PERFORMED)
        self.assertIn("commit", gate.needs)

    def test_wrong_label_fails(self) -> None:
        gate = gates.gate_build_label(
            passing_facts(nro_version_matches=False, nro_detail="Memories_Version is v0.2.0")
        )
        self.assertEqual(gate.status, gates.FAIL)
        self.assertIn("v0.2.0", gate.detail)


class PackageGateTests(unittest.TestCase):
    def test_passing_package_passes(self) -> None:
        self.assertEqual(gates.gate_package(passing_facts()).status, gates.PASS)

    def test_failed_package_fails(self) -> None:
        gate = gates.gate_package(
            passing_facts(package_status=gates.FAIL, package_detail="sidecar mismatch")
        )
        self.assertEqual(gate.status, gates.FAIL)
        self.assertIn("sidecar", gate.detail)

    def test_missing_artifacts_are_not_a_pass(self) -> None:
        gate = gates.gate_package(passing_facts(package_status=gates.NOT_PERFORMED))
        self.assertEqual(gate.status, gates.NOT_PERFORMED)
        self.assertTrue(gate.needs)


class ConsoleGateTests(unittest.TestCase):
    def test_complete_passing_record_passes(self) -> None:
        self.assertEqual(gates.gate_console(passing_facts()).status, gates.PASS)

    def test_missing_record_is_not_a_pass(self) -> None:
        gate = gates.gate_console(passing_facts(console=None))
        self.assertEqual(gate.status, gates.NOT_PERFORMED)
        self.assertIn("console", gate.needs)

    def test_unreadable_record_is_not_a_pass(self) -> None:
        gate = gates.gate_console(passing_facts(console=None, console_error="bad JSON"))
        self.assertEqual(gate.status, gates.NOT_PERFORMED)
        self.assertIn("bad JSON", gate.needs)

    def test_incomplete_record_fails(self) -> None:
        record = dict(CONSOLE)
        del record["firmware"]
        gate = gates.gate_console(passing_facts(console=record))
        self.assertEqual(gate.status, gates.FAIL)
        self.assertIn("firmware", gate.detail)

    def test_a_blank_field_is_not_a_recorded_field(self) -> None:
        record = dict(CONSOLE, firmware="")
        gate = gates.gate_console(passing_facts(console=record))
        self.assertEqual(gate.status, gates.FAIL)
        self.assertIn("firmware", gate.detail)

    def test_a_record_for_another_build_fails(self) -> None:
        record = dict(CONSOLE, version="v0.3.0-switch.2")
        gate = gates.gate_console(passing_facts(console=record))
        self.assertEqual(gate.status, gates.FAIL)
        self.assertIn("v0.3.0-switch.2", gate.detail)

    def test_a_recorded_failure_blocks_the_release(self) -> None:
        record = dict(CONSOLE, result="fail")
        gate = gates.gate_console(passing_facts(console=record))
        self.assertEqual(gate.status, gates.FAIL)


class NotesGateTests(unittest.TestCase):
    def test_notes_naming_the_tag_pass(self) -> None:
        self.assertEqual(gates.gate_notes(passing_facts()).status, gates.PASS)

    def test_missing_notes_are_not_a_pass(self) -> None:
        gate = gates.gate_notes(passing_facts(notes_text=""))
        self.assertEqual(gate.status, gates.NOT_PERFORMED)

    def test_unreadable_notes_name_the_reason(self) -> None:
        gate = gates.gate_notes(
            passing_facts(notes_text="", notes_error="notes.md not found")
        )
        self.assertEqual(gate.status, gates.NOT_PERFORMED)
        self.assertIn("not found", gate.detail)

    def test_notes_that_do_not_name_the_tag_fail(self) -> None:
        gate = gates.gate_notes(passing_facts(notes_text="Bug fixes.\n"))
        self.assertEqual(gate.status, gates.FAIL)
        self.assertIn("v0.3.0-switch.3", gate.detail)

    def test_a_longer_tag_is_not_a_match(self) -> None:
        gate = gates.gate_notes(passing_facts(notes_text="Release v0.3.0-switch.30.\n"))
        self.assertEqual(gate.status, gates.FAIL)

    def test_no_tag_is_not_a_pass(self) -> None:
        gate = gates.gate_notes(passing_facts(tag=""))
        self.assertEqual(gate.status, gates.NOT_PERFORMED)

    def test_a_dev_milestone_must_name_its_base(self) -> None:
        gate = gates.gate_notes(
            passing_facts(
                tag="v0.1.0-dev.4",
                existing_tags=("v0.1.0-dev.3",),
                notes_text="Development milestone v0.1.0-dev.4.\n",
            )
        )
        self.assertEqual(gate.status, gates.FAIL)
        self.assertIn("0.1.0", gate.detail)


class RollupTests(unittest.TestCase):
    def test_all_pass_exits_zero(self) -> None:
        result = gates.evaluate(gates.evaluate_all(passing_facts()))
        self.assertEqual(result, ("PASS", 0))

    def test_one_failure_exits_one(self) -> None:
        facts = passing_facts(tree_clean=False)
        result = gates.evaluate(gates.evaluate_all(facts))
        self.assertEqual(result, ("FAIL", 1))

    def test_a_gap_without_failure_exits_two(self) -> None:
        facts = passing_facts(console=None)
        result = gates.evaluate(gates.evaluate_all(facts))
        self.assertEqual(result, ("NOT VERIFIED", 2))

    def test_a_gap_never_hides_a_failure(self) -> None:
        facts = passing_facts(console=None, tree_clean=False)
        result = gates.evaluate(gates.evaluate_all(facts))
        self.assertEqual(result[0], "FAIL")

    def test_missing_evidence_never_becomes_a_pass(self) -> None:
        """The one property this whole module exists to guarantee."""
        facts = passing_facts(
            console=None,
            notes_text="",
            nro_path="",
            package_status=gates.NOT_PERFORMED,
            verify_error="not run",
        )
        result, code = gates.evaluate(gates.evaluate_all(facts))
        self.assertEqual(result, "NOT VERIFIED")
        self.assertEqual(code, 2)

    def test_an_empty_report_is_not_a_pass(self) -> None:
        self.assertEqual(gates.evaluate([]), ("NOT VERIFIED", 2))

    def test_every_gate_is_present(self) -> None:
        ids = [gate.id for gate in gates.evaluate_all(passing_facts())]
        self.assertEqual(ids, ["G0", "G1", "G2", "G3", "G4", "G5", "G6"])


if __name__ == "__main__":
    unittest.main()
