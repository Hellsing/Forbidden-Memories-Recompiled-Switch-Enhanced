#!/usr/bin/env python3
"""Tests for the repository rules checker.

    python -m unittest discover -s tools/agent/tests
"""

from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import rules_check as rc  # noqa: E402


def token(prefix: str, length: int) -> str:
    """Build a fake token without storing a contiguous secret-like string."""
    return prefix + ("a" * length)


class ForbiddenPathTests(unittest.TestCase):
    def test_retail_disc_is_rejected(self) -> None:
        self.assertIsNotNone(rc.is_forbidden_path("game/SLUS_014.11"))
        self.assertIsNotNone(rc.is_forbidden_path("disc.bin"))
        self.assertIsNotNone(rc.is_forbidden_path("nested/image.CUE"))

    def test_save_and_build_output_are_rejected(self) -> None:
        self.assertIsNotNone(rc.is_forbidden_path("saves/card.srm"))
        self.assertIsNotNone(rc.is_forbidden_path("tmp/pc/switch/memories.nro"))
        self.assertIsNotNone(rc.is_forbidden_path("dist/release.zip"))
        self.assertIsNotNone(rc.is_forbidden_path(".ecc/reports/verify.json"))

    def test_source_is_allowed(self) -> None:
        self.assertIsNone(rc.is_forbidden_path("src/pc/platform/switch.c"))
        self.assertIsNone(rc.is_forbidden_path("docs/agent/README.md"))
        self.assertIsNone(rc.is_forbidden_path(".github/workflows/switch-release.yml"))

    def test_leading_dot_directories_keep_their_name(self) -> None:
        self.assertEqual(rc.normalize_path(".opencode/opencode.json"), ".opencode/opencode.json")
        self.assertEqual(rc.normalize_path("./AGENTS.md"), "AGENTS.md")
        self.assertEqual(rc.normalize_path("src\\pc\\switch.c"), "src/pc/switch.c")


class SecretScanTests(unittest.TestCase):
    def test_classic_github_token(self) -> None:
        text = "token = " + token("ghp_", 36)
        findings = rc.scan_text_for_secrets(text)
        self.assertEqual(findings, [(1, "github-token")])

    def test_fine_grained_github_token(self) -> None:
        text = "github_pat_" + ("A" * 24)
        kinds = [kind for _, kind in rc.scan_text_for_secrets(text)]
        self.assertIn("github-fine-grained-token", kinds)

    def test_private_key_header(self) -> None:
        text = "-----BEGIN " + "OPENSSH " + "PRIVATE KEY-----"
        kinds = [kind for _, kind in rc.scan_text_for_secrets(text)]
        self.assertIn("private-key", kinds)

    def test_plain_prose_is_clean(self) -> None:
        text = "The token is provided through repository secrets."
        self.assertEqual(rc.scan_text_for_secrets(text), [])


class TagTests(unittest.TestCase):
    def test_valid_tags(self) -> None:
        for tag in ("v0.3.1.1", "v0.3.1.10-beta", "v0.3.1.2-dev", "v1.2.3.4"):
            self.assertTrue(rc.valid_release_tag(tag), tag)

    def test_tag_kinds(self) -> None:
        self.assertEqual(rc.release_kind("v0.3.1.1"), "release")
        self.assertEqual(rc.release_kind("v0.3.1.2-beta"), "beta")
        self.assertEqual(rc.release_kind("v0.3.1.3-dev"), "dev")
        self.assertIsNone(rc.release_kind("v0.1.0"))
        self.assertIsNone(rc.release_kind("v0.3.0-switch.1"))

    def test_invalid_tags(self) -> None:
        for tag in (
            "v0.3.0",
            "v0.3.0-switch.1",
            "v0.1.0-dev.1",
            "v0.3.1.0",
            "v0.3.1.01",
            "0.3.1.1",
            "v0.3.1.1-beta.1",
            "v0.3.1.1-rc",
        ):
            self.assertFalse(rc.valid_release_tag(tag), tag)


class AttributeTests(unittest.TestCase):
    def test_parse_and_find(self) -> None:
        text = """
        # comment
        *.sh text eol=lf
        languages/*.txt text eol=lf
        """
        entries = rc.parse_attributes(text)
        self.assertTrue(rc.has_attribute(entries, "*.sh", "text"))
        self.assertTrue(rc.has_attribute(entries, "languages/*.txt", "eol=lf"))
        self.assertFalse(rc.has_attribute(entries, "*.sh", "merge=ours"))


class SwitchOnlySurfaceTests(unittest.TestCase):
    def test_removed_pc_surfaces_are_named(self) -> None:
        self.assertIn("tests/pc", rc.REMOVED_SURFACES)
        self.assertIn("tools/pc", rc.REMOVED_SURFACES)
        self.assertIn("tools/project", rc.REMOVED_SURFACES)
        self.assertIn(".github/workflows/switch-sync-upstream.yml", rc.REMOVED_SURFACES)

    def test_the_switch_build_is_not_removed(self) -> None:
        self.assertNotIn("tools/switch", rc.REMOVED_SURFACES)
        self.assertNotIn("tools/switch/build.py", rc.REMOVED_SURFACES)


class ModManifestTests(unittest.TestCase):
    def test_library_or_libraries_counts_as_code(self) -> None:
        self.assertTrue(rc.mod_manifest_has_code({"library": "x.so"}))
        self.assertTrue(rc.mod_manifest_has_code({"libraries": {"switch": "x.a"}}))
        self.assertFalse(rc.mod_manifest_has_code({"name": "data only"}))

    def test_manifest_round_trip(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            manifest = Path(directory) / "mod.json"
            manifest.write_text(json.dumps({"library": "x"}), encoding="utf-8")
            data = json.loads(manifest.read_text(encoding="utf-8"))
            self.assertTrue(rc.mod_manifest_has_code(data))


if __name__ == "__main__":
    unittest.main()
