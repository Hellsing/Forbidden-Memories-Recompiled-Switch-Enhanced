# TCG card borders

Colors the small cards of *Yu-Gi-Oh! Forbidden Memories* the way the trading
card game does, without replacing any card's name, text, art, stats or rules.

## What it changes

| Card | Border |
| --- | --- |
| Normal Monster | gold (unchanged) |
| Effect Monster | orange (unchanged) |
| Fusion Monster | **purple** |
| Ritual Monster | **blue** |
| Spell / Equip | green (unchanged) |
| Ritual Spell | **green** (the game draws them blue) |
| Trap | pink (unchanged) |

The table comes from the project's own research:

- 122 monsters among the 204 fusion results (`notes/card-catalog.csv` and
  `notes/research/fusion-and-drop-tables/fusions_by_result.csv`);
- the eleven ritual monsters — Zera The Mant, Black Luster Soldier,
  Performance of Sword, Hungry Burger, Skull Guardian, Chakra, Crab Turtle,
  Javelin Beetle, Fortress Whale, Dokurorider, Magician of Black Chaos;
- the 24 Ritual Spell cards (every card whose catalog type is `Ritual`).

A fusion result that is a Spell, Trap, Ritual or Equip card keeps its kind's
color: only a monster becomes purple.

## Dynamic field borders

The mod's **Dynamic field borders** setting (on by default) changes the color
of a monster on the duel board by how it arrived:

- a monster produced by a **Fusion Summon** is purple;
- a monster produced by a **Ritual Summon** is blue;
- the same card **played from the hand** has its type's color (gold, or
  orange for an effect monster).

The card view, the hand, the Library and the deck keep the static identity
color: a fusion monster is purple in the card viewer even when it was played
from the hand. The setting is read when the game starts, so changing it asks
for a restart, like the rest of the mod.

## Switch

This is a data-only mod. It has no `library` and no code: the Switch build
ships the `mod.json` in the SD-card ZIP and reads it like any other data mod.
The dynamic behavior is part of the `.nro` (the port's card record and the
fusion/ritual completion code); the mod only supplies the ids and turns the
setting on. Nothing on the SD card is executable.

It needs mod API 31. An older build refuses the mod in the Mods window with a
message instead of loading it and silently showing no colors.

## Compatibility

- **Other card mods.** The table only sets a palette row. It never writes a
  name, text, art, stat or rule, and a card's own `"frame"` in a `cards` entry
  still wins. If two mods provide `card_frames`, the later one in load order
  wins per card.
- **Copies.** A mod's copy of a retail card takes its base's table color,
  unless the copy names its own frame. On the field, the dynamic rule gives a
  copy its type's color unless it was actually fusion- or ritual-summoned.
- **HD texture pack.** The colors are palette rows. With the HD pack's anime
  frames off, the static colors show with HD art. With anime frames on, the
  style's own color wins in the card view and the hand, as every style does;
  the board's dynamic colors still apply. Turn anime frames off if you want
  the TCG colors in the card view.
- **3D Monsters, Hand Camera, AI Hard Mode, Yamyi Mods, StarChip Multiplier.**
  No interaction: this mod touches no hook, event, deck or rule.
- **Save states and saves.** The summon origin is in the port's card record,
  which is part of the guest RAM a save state carries, so a state saved during
  a duel keeps the field colors. The mod stores nothing in the memory card.

## Regenerating the table

The ids are generated, not hand-written:

```sh
python tools/pc/card_border_frames.py
python tools/pc/card_border_frames.py --check
python -m unittest tools.agent.tests.test_card_border_frames
```

`mod.json` is the source of truth once generated; the test fails when the
committed table and `notes/` disagree.
