#!/usr/bin/env python3
"""Tests for tools/agent/release_preflight.py's collectors.

    python -m unittest discover -s tools/agent/tests

These build synthetic artifacts in temporary directories. They prove the
readers, not that any real release was built or accepted on hardware.
"""

from __future__ import annotations

import json
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "tools" / "agent"))

import release_gates as gates  # noqa: E402
import release_preflight as preflight  # noqa: E402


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


class ConsoleRecordTests(unittest.TestCase):
    def setUp(self) -> None:
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.path = Path(self.directory.name) / "console.json"

    def test_a_complete_record_is_read(self) -> None:
        self.path.write_text(
            json.dumps(
                {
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


class NotesTests(unittest.TestCase):
    def setUp(self) -> None:
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.path = Path(self.directory.name) / "notes.md"

    def test_notes_are_read(self) -> None:
        self.path.write_text("release\n", encoding="utf-8")
        self.assertEqual(preflight.read_notes(self.path), "release\n")

    def test_missing_notes_are_empty(self) -> None:
        self.assertEqual(preflight.read_notes(self.path), "")

    def test_no_path_is_empty(self) -> None:
        self.assertEqual(preflight.read_notes(None), "")


class StagedForbiddenTests(unittest.TestCase):
    def test_a_staged_disc_image_is_flagged(self) -> None:
        self.assertEqual(
            preflight.forbidden_staged(["tools/agent/verify.py", "game/SLUS_014.11"]),
            ["game/SLUS_014.11"],
        )

    def test_clean_staging_is_empty(self) -> None:
        self.assertEqual(preflight.forbidden_staged(["tools/agent/verify.py"]), [])


if __name__ == "__main__":
    unittest.main()
