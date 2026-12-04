#!/usr/bin/env python3
"""Tests for the dist/ cleanup in tools/switch/dist.py.

    python -m unittest discover -s tools/switch -p "test_dist.py"
"""

from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import dist  # noqa: E402

VERSION = "dev-local"


def touch(folder: Path, name: str) -> Path:
    path = folder / name
    path.write_text(name)
    return path


class StaleBuildTests(unittest.TestCase):
    def test_finds_only_other_build_files_and_debug_bundles(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            out = Path(folder)
            current = [
                touch(out, f"{dist.NAME}-{VERSION}-switch.nro"),
                touch(out, f"{dist.NAME}-{VERSION}-switch.zip"),
                touch(out, f"{dist.NAME}-{VERSION}-switch.zip.sha256"),
                touch(out, f"{dist.NAME}-{VERSION}-switch.size.json"),
                touch(out, f"{dist.NAME}-{VERSION}-switch.build-info.json"),
            ]
            stale = [
                touch(out, f"{dist.NAME}-dev-old-switch.nro"),
                touch(out, f"{dist.NAME}-dev-old-switch.zip.sha256"),
                touch(out, f"{dist.NAME}-v0.3.0-switch.1-switch.size.json"),
            ]
            unrelated = [
                touch(out, "README.txt"),
                touch(out, f"{dist.NAME}-dev-old-switch.log"),
            ]
            old_debug = out / "debug" / "dev-old"
            old_debug.mkdir(parents=True)
            touch(old_debug, "memories.elf")
            current_debug = out / "debug" / VERSION
            current_debug.mkdir()
            touch(current_debug, "memories.elf")
            touch(out / "debug", "keep.txt")

            artifacts, bundles = dist.stale_builds(out, VERSION)

            self.assertEqual({path.name for path in artifacts},
                             {path.name for path in stale})
            self.assertTrue(all(path.is_file() for path in artifacts))
            self.assertEqual({path.name for path in bundles}, {"dev-old", VERSION})
            self.assertTrue(all(path.is_dir() for path in bundles))
            self.assertTrue(all(path.is_file() for path in current + unrelated))

    def test_clean_removes_only_the_previous_build(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            out = Path(folder)
            current = [
                touch(out, f"{dist.NAME}-{VERSION}-switch.nro"),
                touch(out, f"{dist.NAME}-{VERSION}-switch.build-info.json"),
            ]
            stale = [
                touch(out, f"{dist.NAME}-dev-old-switch.nro"),
                touch(out, f"{dist.NAME}-dev-old-switch.zip"),
                touch(out, f"{dist.NAME}-dev-old-switch.zip.sha256"),
            ]
            unrelated = touch(out, "keep-me.txt")
            old_debug = out / "debug" / "dev-old"
            old_debug.mkdir(parents=True)
            touch(old_debug, "memories.elf")
            current_debug = out / "debug" / VERSION
            current_debug.mkdir()
            touch(current_debug, "memories.elf")

            dist.clean_dist(out, VERSION)

            self.assertTrue(all(path.is_file() for path in current))
            self.assertTrue(unrelated.is_file())
            self.assertFalse(any(path.exists() for path in stale))
            self.assertFalse(old_debug.exists())
            self.assertFalse(current_debug.exists())
            self.assertFalse((out / "debug").exists())

    def test_dry_run_removes_nothing(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            out = Path(folder)
            stale_nro = touch(out, f"{dist.NAME}-dev-old-switch.nro")
            old_debug = out / "debug" / "dev-old"
            old_debug.mkdir(parents=True)

            dist.clean_dist(out, VERSION, dry_run=True)

            self.assertTrue(stale_nro.is_file())
            self.assertTrue(old_debug.is_dir())

    def test_unrelated_debug_files_keep_the_folder(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            out = Path(folder)
            current_debug = out / "debug" / VERSION
            current_debug.mkdir(parents=True)
            touch(current_debug, "memories.elf")
            marker = touch(out / "debug", "local-note.txt")

            dist.clean_dist(out, VERSION)

            self.assertFalse(current_debug.exists())
            self.assertTrue(marker.is_file())
            self.assertTrue((out / "debug").is_dir())


class CommandLineTests(unittest.TestCase):
    def test_local_build_has_a_stable_default_label(self) -> None:
        self.assertEqual(dist.DEFAULT_VERSION, "dev-local")

    def test_build_file_pattern_covers_every_written_artifact(self) -> None:
        names = [
            f"{dist.NAME}-{VERSION}-switch.nro",
            f"{dist.NAME}-{VERSION}-switch.nro.sha256",
            f"{dist.NAME}-{VERSION}-switch.zip",
            f"{dist.NAME}-{VERSION}-switch.zip.sha256",
            f"{dist.NAME}-{VERSION}-switch.size.json",
            f"{dist.NAME}-{VERSION}-switch.build-info.json",
        ]
        for name in names:
            with self.subTest(name=name):
                self.assertIsNotNone(dist.BUILD_FILE_RE.fullmatch(name))
        self.assertIsNone(dist.BUILD_FILE_RE.fullmatch("yfm-redecomp-notes.md"))


if __name__ == "__main__":
    unittest.main()
