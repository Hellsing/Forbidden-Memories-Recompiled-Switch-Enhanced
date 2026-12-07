#!/usr/bin/env python3
"""Tests for tools/agent/release_preflight.py's collectors and CLI.

    python -m unittest discover -s tools/agent/tests

These build synthetic artifacts in temporary directories and inject failed
subprocesses. They prove the readers and the exit codes, not that any real
release was built or accepted on hardware.
"""

from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "tools" / "agent"))

import release_gates as gates  # noqa: E402
import release_preflight as preflight  # noqa: E402


def completed(cmd, returncode=0, stdout="", stderr=""):
    return subprocess.CompletedProcess(list(cmd), returncode, stdout, stderr)


def passing_facts():
    return gates.Facts(
        tag="v0.0.0-switch.1",
        branch="master",
        head="abc1234567890",
        expected_commit="abc1234567890",
        tree_clean=True,
        existing_tags=(),
        tag_exists=False,
        git_error="",
        verify_error="",
        verify_steps=(
            ("preflight", "PASS", "exit 0"),
            ("rules", "PASS", "exit 0"),
            ("agent unit tests", "PASS", "exit 0"),
            ("diff check", "PASS", "ok"),
        ),
        package_status=gates.PASS,
        package_detail="package smoke test passed",
        nro_path="dist/x.nro",
        artifact_commit="abc1234567890",
        nro_version_matches=True,
        nro_detail="matches",
        console={
            "version": "v0.0.0-switch.1",
            "firmware": "19.0.1",
            "atmosphere": "1.8.0",
            "install_method": "nxlink",
            "resolution": "1280x720",
            "build_id": "abc1234",
            "result": "pass",
        },
        notes_text="Release v0.0.0-switch.1.\n",
    )


class ArtifactPathTests(unittest.TestCase):
    def test_names_carry_the_full_tag_and_the_switch_suffix(self) -> None:
        nro, archive = preflight.artifact_paths("v0.1.0-dev.3", Path("dist"))
        self.assertEqual(nro.name, "yfm-redecomp-v0.1.0-dev.3-switch.nro")
        self.assertEqual(archive.name, "yfm-redecomp-v0.1.0-dev.3-switch.zip")

    def test_switch_release_names_match_the_published_assets(self) -> None:
        nro, _ = preflight.artifact_paths("v0.3.0-switch.2", Path("dist"))
        self.assertEqual(nro.name, "yfm-redecomp-v0.3.0-switch.2-switch.nro")


class BuildLabelTests(unittest.TestCase):
    def test_the_embedded_zero_terminated_string_matches(self) -> None:
        blob = b"\x7fELF\x00" + b"v0.1.0-dev.3\x00" + b"more"
        self.assertTrue(preflight.nro_embeds_version(blob, "v0.1.0-dev.3"))

    def test_the_build_identity_alone_is_not_the_version(self) -> None:
        """Memories_BuildIdentity is "tag (revision)", not the version."""
        blob = b"\x00v0.1.0-dev.3 (abc1234)\x00"
        self.assertFalse(preflight.nro_embeds_version(blob, "v0.1.0-dev.3"))

    def test_a_different_version_does_not_match(self) -> None:
        blob = b"\x00v0.1.0-dev.2\x00"
        self.assertFalse(preflight.nro_embeds_version(blob, "v0.1.0-dev.3"))

    def test_empty_version_never_matches(self) -> None:
        self.assertFalse(preflight.nro_embeds_version(b"\x00\x00", ""))

    def test_the_identity_pins_the_commit(self) -> None:
        commit = "a" * 40
        blob = (
            b"\x00v0.1.0-dev.3\x00"
            + ("v0.1.0-dev.3 (%s)" % commit).encode()
            + b"\x00"
        )
        self.assertTrue(preflight.nro_embeds_identity(blob, "v0.1.0-dev.3", commit))

    def test_a_build_from_another_commit_does_not_match(self) -> None:
        blob = (
            b"\x00v0.1.0-dev.3\x00"
            + ("v0.1.0-dev.3 (%s)" % ("b" * 40)).encode()
            + b"\x00"
        )
        self.assertFalse(preflight.nro_embeds_identity(blob, "v0.1.0-dev.3", "a" * 40))

    def test_the_version_alone_is_not_the_identity(self) -> None:
        self.assertFalse(
            preflight.nro_embeds_identity(b"\x00v0.1.0-dev.3\x00", "v0.1.0-dev.3", "a" * 40)
        )


class ConsoleRecordTests(unittest.TestCase):
    def setUp(self) -> None:
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.path = Path(self.directory.name) / "console.json"

    def test_a_complete_record_is_read(self) -> None:
        self.path.write_text(
            json.dumps(
                {
                    "version": "v0.1.0-dev.3",
                    "firmware": "19.0.1",
                    "atmosphere": "1.8.0",
                    "install_method": "nxlink",
                    "resolution": "1280x720",
                    "build_id": "abc1234",
                    "result": "pass",
                }
            ),
            encoding="utf-8",
        )
        record, error = preflight.read_console_record(self.path)
        self.assertEqual(error, "")
        self.assertEqual(record["firmware"], "19.0.1")

    def test_a_null_field_is_blank_not_the_string_none(self) -> None:
        self.path.write_text(
            json.dumps({"firmware": None, "atmosphere": "1.8.0"}),
            encoding="utf-8",
        )
        record, error = preflight.read_console_record(self.path)
        self.assertEqual(error, "")
        self.assertEqual(record["firmware"], "")

    def test_a_nested_field_is_blank(self) -> None:
        self.path.write_text(json.dumps({"firmware": {"v": 1}}), encoding="utf-8")
        record, _ = preflight.read_console_record(self.path)
        self.assertEqual(record["firmware"], "")

    def test_a_missing_file_is_reported_not_guessed(self) -> None:
        record, error = preflight.read_console_record(self.path)
        self.assertIsNone(record)
        self.assertIn("not found", error)

    def test_invalid_json_is_reported(self) -> None:
        self.path.write_text("{not json", encoding="utf-8")
        record, error = preflight.read_console_record(self.path)
        self.assertIsNone(record)
        self.assertIn("JSON", error)

    def test_a_json_list_is_not_a_record(self) -> None:
        self.path.write_text("[]", encoding="utf-8")
        record, error = preflight.read_console_record(self.path)
        self.assertIsNone(record)
        self.assertIn("object", error)

    def test_no_path_means_no_record(self) -> None:
        record, error = preflight.read_console_record(None)
        self.assertIsNone(record)
        self.assertEqual(error, "")


class VerifyReportTests(unittest.TestCase):
    def test_steps_are_extracted(self) -> None:
        payload = {
            "steps": [
                {"name": "preflight", "status": "PASS", "detail": "exit 0"},
                {"name": "rules", "status": "FAIL", "detail": "exit 1"},
            ]
        }
        self.assertEqual(
            preflight.verify_steps_from_report(payload),
            [("preflight", "PASS", "exit 0"), ("rules", "FAIL", "exit 1")],
        )

    def test_an_unreadable_report_is_an_error_not_an_empty_pass(self) -> None:
        with self.assertRaises(ValueError):
            preflight.verify_steps_from_report({"steps": "nope"})

    def test_a_json_list_is_rejected(self) -> None:
        with self.assertRaises(ValueError):
            preflight.verify_steps_from_report([1, 2])

    def test_a_failed_verify_run_is_an_error(self) -> None:
        original = preflight.run_command
        preflight.run_command = lambda cmd, env=None: completed(cmd, 2, "", "boom")
        try:
            error, steps = preflight.collect_verify(True)
        finally:
            preflight.run_command = original
        self.assertIn("exited 2", error)
        self.assertEqual(steps, [])

    def test_a_missing_report_is_an_error(self) -> None:
        original = preflight.run_command
        preflight.run_command = lambda cmd, env=None: completed(cmd, 0, "", "")
        try:
            error, steps = preflight.collect_verify(True)
        finally:
            preflight.run_command = original
        self.assertIn("wrote no report", error)
        self.assertEqual(steps, [])

    def test_disabling_verify_is_not_a_pass(self) -> None:
        error, steps = preflight.collect_verify(False)
        self.assertIn("--no-verify", error)
        self.assertEqual(steps, [])


class GitCollectorTests(unittest.TestCase):
    def test_a_failed_status_is_not_a_clean_tree(self) -> None:
        def failing(cmd, env=None):
            if "status" in cmd:
                return completed(cmd, 128, "", "fatal: unable to read index")
            if "rev-parse" in cmd:
                return completed(cmd, 0, "master\n", "")
            return completed(cmd, 0, "", "")

        original = preflight.run_command
        preflight.run_command = failing
        try:
            repository = preflight.collect_git()
        finally:
            preflight.run_command = original

        self.assertFalse(repository["tree_clean"])
        self.assertIn("status", repository["error"])
        gate = gates.gate_tree(gates.Facts(git_error=str(repository["error"])))
        self.assertEqual(gate.status, gates.NOT_PERFORMED)

    def test_a_missing_git_is_a_result_not_a_crash(self) -> None:
        def missing(cmd, env=None):
            raise FileNotFoundError("git")

        original = preflight.run_command
        preflight.run_command = missing
        try:
            result = preflight.execute(["git", "status"])
        finally:
            preflight.run_command = original

        self.assertEqual(result.returncode, 127)
        self.assertIn("cannot run git", result.stderr)


class PackageTests(unittest.TestCase):
    def setUp(self) -> None:
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.dist = Path(self.directory.name)

    def test_missing_artifacts_are_not_performed(self) -> None:
        status, detail = preflight.collect_package("v0.1.0-dev.3", self.dist)
        self.assertEqual(status, gates.NOT_PERFORMED)
        self.assertIn("dist", detail)

    def test_a_failing_runner_is_a_failure(self) -> None:
        nro, archive = preflight.artifact_paths("v0.1.0-dev.3", self.dist)
        nro.write_bytes(b"x")
        archive.write_bytes(b"x")
        status, detail = preflight.collect_package(
            "v0.1.0-dev.3",
            self.dist,
            runner=lambda version, dist: (gates.FAIL, "2 check(s) failed"),
        )
        self.assertEqual(status, gates.FAIL)
        self.assertIn("2 check(s) failed", detail)

    def test_a_passing_runner_passes(self) -> None:
        nro, archive = preflight.artifact_paths("v0.1.0-dev.3", self.dist)
        nro.write_bytes(b"x")
        archive.write_bytes(b"x")
        status, _ = preflight.collect_package(
            "v0.1.0-dev.3",
            self.dist,
            runner=lambda version, dist: (gates.PASS, "package smoke test passed"),
        )
        self.assertEqual(status, gates.PASS)

    def test_exit_zero_is_a_pass(self) -> None:
        self.assertEqual(
            preflight.package_status_from_output("PASS one\npackage smoke test passed", 0),
            (gates.PASS, "package smoke test passed"),
        )

    def test_a_failed_line_names_the_failure(self) -> None:
        status, detail = preflight.package_status_from_output(
            "PASS one\nFAIL sidecar mismatch\n1 check(s) failed", 1
        )
        self.assertEqual(status, gates.FAIL)
        self.assertIn("sidecar mismatch", detail)

    def test_an_unlabelled_failure_still_fails(self) -> None:
        status, detail = preflight.package_status_from_output("traceback\nboom", 1)
        self.assertEqual(status, gates.FAIL)
        self.assertIn("exited 1", detail)


class ArchiveTests(unittest.TestCase):
    def setUp(self) -> None:
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.path = Path(self.directory.name) / "bundle.zip"

    def test_a_clean_archive_has_no_problems(self) -> None:
        with zipfile.ZipFile(self.path, "w") as bundle:
            bundle.writestr("switch/yfm-redecomp.nro", b"x")
            bundle.writestr("switch/yfm-redecomp/README.txt", b"x")
        self.assertEqual(preflight.inspect_archive(self.path), [])

    def test_an_escaping_entry_is_reported(self) -> None:
        with zipfile.ZipFile(self.path, "w") as bundle:
            bundle.writestr("../outside.txt", b"x")
        problems = preflight.inspect_archive(self.path)
        self.assertTrue(problems)
        self.assertIn("outside.txt", problems[0])

    def test_a_symbolic_link_entry_is_reported(self) -> None:
        with zipfile.ZipFile(self.path, "w") as bundle:
            info = zipfile.ZipInfo("switch/yfm-redecomp/link")
            info.external_attr = (0o120777 << 16)
            bundle.writestr(info, "/etc/passwd")
        problems = preflight.inspect_archive(self.path)
        self.assertTrue(any("symbolic link" in problem for problem in problems))


class NotesTests(unittest.TestCase):
    def setUp(self) -> None:
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.path = Path(self.directory.name) / "notes.md"

    def test_notes_are_read(self) -> None:
        self.path.write_text("release\n", encoding="utf-8")
        self.assertEqual(preflight.read_notes(self.path), ("release\n", ""))

    def test_a_bom_is_accepted(self) -> None:
        self.path.write_bytes(b"\xef\xbb\xbfrelease\n")
        text, error = preflight.read_notes(self.path)
        self.assertEqual(error, "")
        self.assertEqual(text, "release\n")

    def test_missing_notes_name_the_path(self) -> None:
        text, error = preflight.read_notes(self.path)
        self.assertEqual(text, "")
        self.assertIn("not found", error)

    def test_non_utf8_notes_are_an_error_not_a_verdict(self) -> None:
        self.path.write_bytes("release".encode("utf-16"))
        text, error = preflight.read_notes(self.path)
        self.assertEqual(text, "")
        self.assertTrue(error)

    def test_no_path_is_empty(self) -> None:
        self.assertEqual(preflight.read_notes(None), ("", ""))


class StagedForbiddenTests(unittest.TestCase):
    def test_a_staged_disc_image_is_flagged(self) -> None:
        self.assertEqual(
            preflight.forbidden_staged(["tools/agent/verify.py", "game/SLUS_014.11"]),
            ["game/SLUS_014.11"],
        )

    def test_clean_staging_is_empty(self) -> None:
        self.assertEqual(preflight.forbidden_staged(["tools/agent/verify.py"]), [])


class ReportTests(unittest.TestCase):
    def setUp(self) -> None:
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.path = Path(self.directory.name) / "report.json"

    def test_a_hostile_version_cannot_choose_the_report_path(self) -> None:
        path = preflight.write_report(
            gates.evaluate_all(passing_facts()),
            gates.Facts(tag="../../evil"),
            "PASS",
            0,
            None,
        )
        self.addCleanup(path.unlink, True)
        self.assertEqual(path.parent.resolve(), preflight.REPORT_DIR.resolve())
        self.assertNotIn("/", path.name)
        self.assertNotIn("\\", path.name)

    def test_the_report_records_every_gate(self) -> None:
        facts = passing_facts()
        path = preflight.write_report(
            gates.evaluate_all(facts), facts, "PASS", 0, self.path
        )
        payload = json.loads(path.read_text(encoding="utf-8"))
        self.assertEqual(payload["overall"], "PASS")
        self.assertEqual(len(payload["gates"]), 7)
        self.assertEqual(payload["exit_code"], 0)


class MainExitCodeTests(unittest.TestCase):
    def setUp(self) -> None:
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.report = Path(self.directory.name) / "report.json"

    def run_main(self, facts) -> int:
        original_build = preflight.build_facts
        original_print = preflight.print_report
        preflight.build_facts = lambda args: facts
        preflight.print_report = lambda *args, **kwargs: None
        try:
            return preflight.main(
                ["--version", facts.tag or "v0.0.0-switch.1", "--no-verify", "--json", str(self.report)]
            )
        finally:
            preflight.build_facts = original_build
            preflight.print_report = original_print

    def test_all_pass_exits_zero(self) -> None:
        self.assertEqual(self.run_main(passing_facts()), 0)

    def test_a_failure_exits_one(self) -> None:
        self.assertEqual(self.run_main(gates.Facts(tag="v0.0.0-switch.1", tree_clean=False)), 1)

    def test_missing_evidence_exits_two(self) -> None:
        facts = passing_facts()
        facts.console = None
        self.assertEqual(self.run_main(facts), 2)

    def test_a_crash_exits_three_not_one(self) -> None:
        original_build = preflight.build_facts
        preflight.build_facts = lambda args: (_ for _ in ()).throw(RuntimeError("boom"))
        try:
            code = preflight.main(["--version", "v0.0.0-switch.1", "--no-verify"])
        finally:
            preflight.build_facts = original_build
        self.assertEqual(code, 3)


if __name__ == "__main__":
    unittest.main()
