"""The vX.Y.Z.N tag grammar and the shared release counter."""

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import versioning  # noqa: E402


class ParseTagTest(unittest.TestCase):
    def test_a_full_release(self):
        tag = versioning.parse("v0.3.1.1")
        self.assertEqual(tag.base, "v0.3.1")
        self.assertEqual(tag.number, 1)
        self.assertEqual(tag.kind, "release")
        self.assertFalse(tag.is_pre_release)

    def test_a_beta(self):
        tag = versioning.parse("v0.3.1.2-beta")
        self.assertEqual((tag.base, tag.number, tag.kind), ("v0.3.1", 2, "beta"))
        self.assertTrue(tag.is_pre_release)

    def test_a_development_milestone(self):
        tag = versioning.parse("v0.3.1.3-dev")
        self.assertEqual((tag.base, tag.number, tag.kind), ("v0.3.1", 3, "dev"))

    def test_rejects_everything_else(self):
        for text in (
            "",
            "v0.3.1",
            "v0.3.1-preview.1",
            "v0.3.1.0",
            "v0.3.1.01",
            "v0.3.1.1-alpha",
            "v0.3.1.1-beta.1",
            "0.3.1.1",
            "v0.3.1.1 ",
            "v0.3.1.%d" % (2**31),
        ):
            self.assertIsNone(versioning.parse(text), text)

    def test_legacy_tags_are_recognised_but_not_new_tags(self):
        for text in ("v0.3.0-switch.2", "v0.1.0-dev.3"):
            self.assertTrue(versioning.is_legacy(text), text)
            self.assertIsNone(versioning.parse(text), text)
        self.assertFalse(versioning.is_legacy("v0.3.1.1"))


class BaseTest(unittest.TestCase):
    def test_version_line(self):
        self.assertEqual(versioning.normalize_base("0.3.1\n"), "0.3.1")
        self.assertEqual(versioning.normalize_base("v0.3.1"), None)
        self.assertEqual(versioning.normalize_base("0.3"), None)
        self.assertEqual(versioning.normalize_base(""), None)

    def test_read_base_from_a_tree(self):
        import tempfile

        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            (root / "VERSION").write_text("0.3.1\n", encoding="utf-8")
            self.assertEqual(versioning.read_base(root), "0.3.1")
        self.assertIsNone(versioning.read_base(Path(folder)))


class CounterTest(unittest.TestCase):
    def test_one_counter_for_every_kind(self):
        tags = ["v0.3.1.1", "v0.3.1.2-dev", "v0.3.1.3-beta"]
        self.assertEqual(versioning.next_number(tags, "v0.3.1"), 4)
        self.assertEqual(versioning.next_tag(tags, "0.3.1"), "v0.3.1.4")
        self.assertEqual(versioning.next_tag(tags, "v0.3.1", "beta"), "v0.3.1.4-beta")
        self.assertEqual(versioning.next_tag(tags, "v0.3.1", "dev"), "v0.3.1.4-dev")

    def test_a_new_base_starts_at_one(self):
        tags = ["v0.3.1.9", "v0.2.0.7"]
        self.assertEqual(versioning.next_tag(tags, "0.3.2"), "v0.3.2.1")

    def test_legacy_tags_do_not_feed_the_counter(self):
        tags = ["v0.3.0-switch.2", "v0.1.0-dev.3"]
        self.assertEqual(versioning.next_tag(tags, "0.3.0"), "v0.3.0.1")

    def test_the_smallest_number_wins(self):
        self.assertEqual(versioning.next_tag([], "0.3.1"), "v0.3.1.1")

    def test_an_unknown_kind_is_refused(self):
        with self.assertRaises(ValueError):
            versioning.next_tag([], "0.3.1", "preview")


class ProblemsTest(unittest.TestCase):
    def test_a_good_tag(self):
        self.assertEqual(versioning.problems("v0.3.1.1", "0.3.1"), [])

    def test_a_base_mismatch(self):
        found = versioning.problems("v0.3.1.1", "0.3.2")
        self.assertTrue(found)
        self.assertIn("0.3.2", found[0])

    def test_a_legacy_tag(self):
        found = versioning.problems("v0.3.1-switch.1", "0.3.1")
        self.assertTrue(found)
        self.assertIn("legacy", found[0])

    def test_a_missing_version_file(self):
        self.assertTrue(versioning.problems("v0.3.1.1", None))


class CliTest(unittest.TestCase):
    def test_check_accepts_a_matching_tag(self):
        self.assertEqual(
            versioning.main(["check", "--tag", "v0.3.1.1", "--base", "0.3.1"]), 0
        )

    def test_check_rejects_a_wrong_base(self):
        self.assertEqual(
            versioning.main(["check", "--tag", "v0.3.1.1", "--base", "0.3.2"]), 1
        )


if __name__ == "__main__":
    unittest.main()
