#!/usr/bin/env python3
"""Tests for the card-borders mod's generated frame table.

    python -m unittest discover -s tools/agent/tests

The table is the only thing between the catalog research and the mod, so the
checks are about the data: it is what the generator writes, the counts match
the research, and no non-monster is ever drawn purple.
"""

from __future__ import annotations

import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "tools" / "pc"))

import card_border_frames as cbf  # noqa: E402


class CardFramesTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.catalog = cbf.read_catalog()
        cls.frames = cbf.build_card_frames()

    def test_manifest_is_in_sync(self) -> None:
        self.assertEqual(
            json.loads(cbf.MANIFEST.read_text(encoding="utf-8")),
            cbf.build_manifest(),
        )
        self.assertEqual(
            cbf.render(cbf.build_manifest()),
            cbf.MANIFEST.read_text(encoding="utf-8"),
        )

    def test_counts_match_the_research(self) -> None:
        self.assertEqual(len(self.frames["purple"]), 122)
        self.assertEqual(len(self.frames["blue"]), 11)
        self.assertEqual(len(self.frames["green"]), 24)

    def test_every_purple_card_is_a_monster(self) -> None:
        for card in self.frames["purple"]:
            self.assertNotIn(
                self.catalog[card]["type"],
                cbf.NON_MONSTER_TYPES,
                f"card {card} ({self.catalog[card]['name']}) is not a monster",
            )

    def test_blue_is_exactly_the_ritual_monsters(self) -> None:
        self.assertEqual(tuple(self.frames["blue"]), tuple(sorted(cbf.RITUAL_MONSTERS)))
        for card in self.frames["blue"]:
            self.assertNotIn(self.catalog[card]["type"], cbf.NON_MONSTER_TYPES)

    def test_green_is_exactly_the_ritual_spells(self) -> None:
        self.assertEqual(
            self.frames["green"],
            sorted(
                card
                for card, row in self.catalog.items()
                if row["type"] == "Ritual"
            ),
        )

    def test_no_card_is_both_fusion_and_ritual(self) -> None:
        self.assertFalse(set(self.frames["purple"]) & set(self.frames["blue"]))

    def test_ids_are_sorted_and_unique(self) -> None:
        for color, ids in self.frames.items():
            self.assertEqual(ids, sorted(set(ids)), color)


if __name__ == "__main__":
    unittest.main()
