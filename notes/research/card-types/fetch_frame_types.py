#!/usr/bin/env python3
"""Resolve every Forbidden Memories card to its printed TCG frame type.

    python notes/research/card-types/fetch_frame_types.py

Writes `tcg_frame_types.csv` next to this file. Offline research tool: it is
not part of the build and no build or test step calls it.

Why it exists
-------------
Forbidden Memories has no "Fusion Monster" bit. Its packed card type
(`gDuel_adwCardStats` bits 26-30) holds only monster, Magic, Trap and Ritual,
and no code path selects the Fusion palette rows even though they are resident
(`notes/modding-tutorial-evidence.md`). A card that appears in the game's
fusion table is therefore *not* a Fusion Monster: 122 of the 621 monsters are
fusion results, and most of them are ordinary Normal Monsters in the TCG
(Mystical Elf, Summoned Skull, Blackland Fire Dragon). The reverse also
happens: Blue-Eyes Ultimate Dragon and Meteor Black Dragon are printed Fusion
Monsters but are not in the game's fusion table.

So the only source for "was this card printed purple" is the printed card.

Method
------
The catalog's `password` column is the official TCG passcode, which is a
unique key. Cards are looked up by passcode. The 24 cards whose in-game
passcode is absent (the Ritual monsters, the no-passcode prints and the
Japanese-only cards) fall back to an explicit name alias, then to a manual
entry when the card has no printed counterpart.

Cards with no passcode and no match are one of two things:

* a Spell/Trap/Ritual card, whose frame follows the catalog's own type column
  (`spell`, `trap`, `ritual`, `equip`) -- it can never be a Fusion Monster;
* a video-game-only card, which has no printed frame at all (`none`).

Source: YGOPRODeck card database API (https://ygoprodeck.com/api-guide/),
retrieved 2026-12-03. Only the frame type is used; no card data is
redistributed. `matched_name` is kept so a reviewer can audit every mapping.
"""

from __future__ import annotations

import csv
import json
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
CATALOG = ROOT / "notes" / "card-catalog.csv"
OUT = Path(__file__).resolve().parent / "tcg_frame_types.csv"
API = "https://db.ygoprodeck.com/api/v7/cardinfo.php"
FIELD_ORDER = ["fm_id", "catalog_name", "passcode", "matched_name", "frame_type", "source"]

# Cards whose in-game passcode is absent. The value is the TCG name to look up.
NAME_ALIASES = {
    356: "Super War-Lion",
    360: "Zera the Mant",
    364: "Black Luster Soldier",
    365: "Fiend's Mirror",
    374: "Gate Guardian",
    380: "Blue-Eyes Ultimate Dragon",
    701: "Performance of Sword",
    702: "Hungry Burger",
    703: "Sengenjin",
    704: "Skull Guardian",
    705: "Tri-Horned Dragon",
    706: "Serpent Night Dragon",
    708: "Cosmo Queen",
    709: "Chakra",
    710: "Crab Turtle",
    713: "Meteor B. Dragon",
    715: "Psycho-Puppet",
    716: "Garma Sword",
    717: "Javelin Beetle",
    718: "Fortress Whale",
    719: "Dokurorider",
    720: "Mask of Shine & Dark",
    721: "Dark Magic Ritual",
    722: "Magician of Black Chaos",
}

# Cards the API does not have under any name. Both are video-game-only
# monsters: Yugipedia files them under "video game cards with no OCG/TCG
# counterpart", so they were never printed and have no frame.
GAME_ONLY = {
    715: "video-game-only; no OCG/TCG counterpart (Yugipedia)",
    720: "video-game-only; no OCG/TCG counterpart (Yugipedia)",
}

# The catalog's own type column, for cards that are not monsters. A card that
# is not a monster in the game cannot be a Fusion Monster.
CATALOG_FRAME = {"Magic": "spell", "Trap": "trap", "Ritual": "ritual", "Equip": "equip"}


def get(params: dict[str, str]) -> list[dict]:
    """One API call, retried on rate limiting or a transient failure."""
    url = API + "?" + urllib.parse.urlencode(params)
    for attempt in range(4):
        request = urllib.request.Request(
            url, headers={"User-Agent": "yfm-redecomp-research/1.0"}
        )
        try:
            with urllib.request.urlopen(request, timeout=30) as response:
                return json.load(response)["data"]
        except urllib.error.HTTPError as error:
            if error.code == 400:  # the API's "no card found"
                return []
            if attempt == 3:
                raise
        except Exception:
            if attempt == 3:
                raise
        time.sleep(1.5 * (attempt + 1))
    return []


def passcode_rows(catalog: dict[int, dict[str, str]]) -> dict[int, dict]:
    """Resolve the cards that carry a passcode, 50 ids per request."""
    wanted = {
        card_id: row["password"].strip()
        for card_id, row in catalog.items()
        if len(row["password"].strip()) == 8 and row["password"].strip().isdigit()
    }
    resolved: dict[int, dict] = {}
    ids = sorted(wanted)
    for start in range(0, len(ids), 50):
        chunk = ids[start : start + 50]
        query = ",".join(wanted[card_id] for card_id in chunk)
        for card in get({"id": query}):
            resolved[int(card["id"])] = card
        print(f"  passcodes {start}-{start + len(chunk)}", file=sys.stderr)
    return resolved


def main() -> int:
    with CATALOG.open(newline="", encoding="utf-8-sig") as handle:
        catalog = {int(row["id"]): row for row in csv.DictReader(handle)}

    print(f"{len(catalog)} cards", file=sys.stderr)
    by_passcode = passcode_rows(catalog)

    rows: list[dict] = []
    for card_id, row in sorted(catalog.items()):
        passcode = row["password"].strip()
        card = by_passcode.get(int(passcode)) if passcode.isdigit() else None
        source = "passcode"

        if card is None and card_id in NAME_ALIASES:
            hits = get({"fname": NAME_ALIASES[card_id]})
            exact = [h for h in hits if h["name"].lower() == NAME_ALIASES[card_id].lower()]
            card = (exact or hits or [None])[0]
            source = "name"

        if card is not None:
            rows.append(
                {
                    "fm_id": card_id,
                    "catalog_name": row["name"],
                    "passcode": passcode,
                    "matched_name": card["name"],
                    "frame_type": card.get("frameType"),
                    "source": source,
                }
            )
            continue

        if card_id in GAME_ONLY:
            frame, source = "none", "game-only"
        elif row["type"] in CATALOG_FRAME:
            frame, source = CATALOG_FRAME[row["type"]], "catalog-type"
        else:
            print(f"UNRESOLVED {card_id} {row['name']}", file=sys.stderr)
            return 1
        rows.append(
            {
                "fm_id": card_id,
                "catalog_name": row["name"],
                "passcode": passcode,
                "matched_name": "",
                "frame_type": frame,
                "source": source,
            }
        )

    with OUT.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=FIELD_ORDER, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)

    print(f"wrote {OUT} ({len(rows)} rows)", file=sys.stderr)
    print("frame_type:", Counter(r["frame_type"] for r in rows).most_common(), file=sys.stderr)
    print("source:", Counter(r["source"] for r in rows).most_common(), file=sys.stderr)
    fusion = [r for r in rows if r["frame_type"] == "fusion"]
    print(f"Fusion Monsters: {len(fusion)}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
