#!/usr/bin/env python3
"""Tests for the card-borders mod's generated frame table.

    python -m unittest discover -s tools/agent/tests

The table is the only thing between the catalog research and the mod, so the
checks are about the data: it is what the generator writes, the counts match
the research, and a card is purple because it was *printed* a Fusion Monster
rather than because the game's fusion table can produce it.
"""

from __future__ import annotations

import csv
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
        cls.frame_types = cbf.read_frame_types()
        cls.printed_fusions = {card for card, frame in cls.frame_types.items() if frame == "fusion"}
        cls.game_fusions = set(cbf.fusion_results())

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
        self.assertEqual(len(self.frames["purple"]), 49)
        self.assertEqual(len(self.frames["blue"]), 11)
        self.assertEqual(len(self.frames["green"]), 24)

    def test_purple_is_exactly_the_printed_fusion_monsters(self) -> None:
        self.assertEqual(self.frames["purple"], sorted(self.printed_fusions))

    def test_every_purple_card_is_a_monster(self) -> None:
        for card in self.frames["purple"]:
            self.assertNotIn(
                self.catalog[card]["type"],
                cbf.NON_MONSTER_TYPES,
                f"card {card} ({self.catalog[card]['name']}) is not a monster",
            )

    def test_a_fusion_result_that_is_not_a_fusion_monster_is_not_purple(self) -> None:
        """The regression: the game's fusion table is not a colour.

        2 Mystical Elf, 10 Blackland Fire Dragon and 41 Celtic Guardian can be
        produced by a fusion in Forbidden Memories, but were printed as Normal
        Monsters. They were static purple in the hand, Library and card view
        before this rule existed.
        """
        ordinary = (2, 10, 41)
        for card in ordinary:
            self.assertIn(card, self.game_fusions, f"{card} is no longer a fusion result")
            self.assertNotIn(card, self.printed_fusions)
            self.assertNotIn(card, self.frames["purple"])
            self.assertIn(
                self.catalog[card]["type"],
                {"Spellcaster", "Dragon", "Warrior"},
                f"card {card} changed type; the check needs reviewing",
            )

    def test_printed_fusion_monsters_absent_from_the_fusion_table_are_purple(self) -> None:
        """Karbonala Warrior, Blue-Eyes Ultimate Dragon and Skull Knight.

        All three were printed purple and none is reachable through the game's
        fusion table, so the old rule left them uncoloured.
        """
        for card in (43, 380, 707):
            self.assertNotIn(card, self.game_fusions)
            self.assertIn(card, self.frames["purple"])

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

    def test_frame_table_covers_the_catalog(self) -> None:
        self.assertEqual(set(self.frame_types), set(self.catalog))

    def test_frame_table_names_match_the_catalog(self) -> None:
        """The audit column: a row names the card it claims to describe."""
        with cbf.FRAME_TYPES.open(newline="", encoding="utf-8-sig") as handle:
            for row in csv.DictReader(handle):
                card = int(row["fm_id"])
                self.assertEqual(
                    row["catalog_name"],
                    self.catalog[card]["name"],
                    f"frame table row {card} names a different card than the catalog",
                )


if __name__ == "__main__":
    unittest.main()
