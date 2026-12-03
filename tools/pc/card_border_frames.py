#!/usr/bin/env python3
"""Regenerate the card-borders mod's "card_frames" table.

    python tools/pc/card_border_frames.py
    python tools/pc/card_border_frames.py --check

The table is data: `mods/card-borders/mod.json` names retail card ids by the
frame color they should have, and the port reads it before every mod's
"cards" entries (cards.h, notes/modding.md). Nothing here replaces a card's
name, text, art, stats or rules.

Where each color comes from:

* purple: the cards printed as Fusion Monsters
  (notes/research/card-types/tcg_frame_types.csv). The game has no Fusion
  Monster type: 122 of its 621 monsters appear as a fusion result, but most
  of them were printed as ordinary Normal Monsters, and printed Fusion
  Monsters such as Blue-Eyes Ultimate Dragon are not in its fusion table. A
  fusion result is not a color (notes/research/card-types/README.md).
* blue: the game's eleven ritual monsters, the results of the 24 Ritual
  Spell cards.
* green: every Ritual Spell card in notes/card-catalog.csv.

Purple is also the board's color for a monster that was actually Fusion
Summoned, through the mod's "dynamic_origins" setting.
"""

from __future__ import annotations

import argparse
import csv
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CATALOG = ROOT / "notes" / "card-catalog.csv"
FUSIONS = ROOT / "notes" / "research" / "fusion-and-drop-tables" / "fusions_by_result.csv"
FRAME_TYPES = ROOT / "notes" / "research" / "card-types" / "tcg_frame_types.csv"
MANIFEST = ROOT / "mods" / "card-borders" / "mod.json"

# The catalog's type column for the cards that are not monsters. A card that
# is not a monster in the game cannot be a Fusion Monster.
NON_MONSTER_TYPES = {"Magic", "Trap", "Ritual", "Equip"}

# The eleven ritual monsters of Forbidden Memories (the 24 Ritual Spell cards
# are in the catalog; these are the monsters they summon). They are not
# fusion results.
RITUAL_MONSTERS = (360, 364, 701, 702, 704, 709, 710, 717, 718, 719, 722)


def read_catalog() -> dict[int, dict[str, str]]:
    with CATALOG.open(newline="", encoding="utf-8-sig") as handle:
        return {int(row["id"]): row for row in csv.DictReader(handle)}


def fusion_results() -> list[int]:
    """Every card the game's fusion table can produce.

    Not a color source: most of these were printed as ordinary Normal
    Monsters and some printed Fusion Monsters are missing from it. The tests
    use it to prove that a fusion result alone never makes a card purple.
    """
    with FUSIONS.open(newline="", encoding="utf-8-sig") as handle:
        return [int(row["result_id"]) for row in csv.DictReader(handle)]


def read_frame_types() -> dict[int, str]:
    """The printed TCG frame type of every card, by Forbidden Memories id."""
    with FRAME_TYPES.open(newline="", encoding="utf-8-sig") as handle:
        rows = list(csv.DictReader(handle))
    seen: dict[int, str] = {}
    for row in rows:
        card = int(row["fm_id"])
        if card in seen:
            raise SystemExit(f"{FRAME_TYPES.name} lists card {card} twice")
        seen[card] = row["frame_type"]
    return seen


def build_card_frames() -> dict[str, list[int]]:
    catalog = read_catalog()
    frame_types = read_frame_types()
    missing = sorted(set(catalog) - set(frame_types))
    if missing:
        raise SystemExit(f"cards with no printed frame type: {missing}")
    extra = sorted(set(frame_types) - set(catalog))
    if extra:
        raise SystemExit(f"printed frame types for cards not in the catalog: {extra}")
    for card in RITUAL_MONSTERS:
        if card not in catalog:
            raise SystemExit(f"ritual monster {card} is not in the catalog")
        if catalog[card]["type"] in NON_MONSTER_TYPES:
            raise SystemExit(f"ritual monster {card} is a {catalog[card]['type']}")

    purple = sorted(card for card, frame in frame_types.items() if frame == "fusion")
    for card in purple:
        if catalog[card]["type"] in NON_MONSTER_TYPES:
            raise SystemExit(f"fusion monster {card} is a {catalog[card]['type']}")
    blue = sorted(RITUAL_MONSTERS)
    green = sorted(
        card for card, row in catalog.items() if row["type"] == "Ritual"
    )
    overlap = set(purple) & set(blue)
    if overlap:
        raise SystemExit(f"cards are both fusion and ritual monsters: {sorted(overlap)}")
    return {"purple": purple, "blue": blue, "green": green}


def build_manifest() -> dict:
    return {
        "id": "card-borders",
        "name": "TCG card borders",
        "version": "1.1",
        "author": "DecompRecomp",
        "description": (
            "Colors printed Fusion Monsters purple, ritual monsters blue and "
            "Ritual Spell cards green, as in the card game. Its Dynamic field "
            "borders setting also colors a monster on the board by how it "
            "was summoned."
        ),
        "min_api": 31,
        "restart": True,
        "enabled": True,
        "settings": [
            {
                "key": "dynamic_origins",
                "label": "Dynamic field borders",
                "type": "bool",
                "default": 1,
                "description": (
                    "A monster on the board is purple when Fusion Summoned "
                    "and blue when Ritual Summoned, and has its type's color "
                    "when played from the hand. Off: the card's own color "
                    "everywhere."
                ),
            }
        ],
        "card_frames": build_card_frames(),
    }


def render(manifest: dict) -> str:
    text = json.dumps(manifest, indent=4, ensure_ascii=False)

    def one_line(match: re.Match[str]) -> str:
        ids = [part.strip() for part in match.group(1).split(",") if part.strip()]
        return "[" + ", ".join(ids) + "]"

    text = re.sub(r"\[\s*((?:\d+\s*,\s*)*\d+)\s*\]", one_line, text)
    return text + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--check",
        action="store_true",
        help="fail when mods/card-borders/mod.json is not what this writes",
    )
    args = parser.parse_args(argv)

    expected = render(build_manifest())
    if args.check:
        actual = MANIFEST.read_text(encoding="utf-8") if MANIFEST.exists() else ""
        if actual != expected:
            print(f"{MANIFEST} is out of date; run {Path(__file__).name}", file=sys.stderr)
            return 1
        print(f"{MANIFEST} is up to date")
        return 0

    MANIFEST.parent.mkdir(parents=True, exist_ok=True)
    with MANIFEST.open("w", encoding="utf-8", newline="\n") as handle:
        handle.write(expected)
    print(f"wrote {MANIFEST}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
