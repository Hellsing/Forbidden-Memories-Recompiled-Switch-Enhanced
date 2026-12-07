# 0011 — A field card has one color, and it is its own

- **Status:** Amended by
  [0012](0012-printed-summon-colors-outrank-the-summon.md)
- **Date:** 2026-12-07
- **Deciders:** project maintainer
- **Related:** [0006](0006-card-frames.md),
  [0007](0007-fusion-borders-are-printed.md),
  [0010](0010-summon-colors-reach-card-views.md), `mods/card-borders`,
  `notes/card-placement-controller.md`

## Context

0006 introduced `dynamic_origins`, 0007 made the static table follow the
printed card, and 0010 carried the summon origin into every view. Each was
consistent in itself, but the field color was still computed in several
places, and two of them disagreed:

- `Cards_FrameColorForOrigin` converted a monster played from the hand from its
  table color to its type's color. A printed Fusion Monster was therefore
  purple in the hand, the Library and the large card view and gold on the
  board, for the same card in the same duel. 0007 called that conversion part
  of the setting's contract and left it alone.
- The field color was written twice. `func_80024C1C` wrote the identity color
  and `func_80024D34` conditionally overwrote it with the origin color;
  `func_80017F04` did the same two writes in its own body. Which write survived
  depended on `dynamic_origins` and on the card type, not on one rule.
- `func_80015EF4` neutralized a face-down card's palette row only when
  `Cards_FrameColor(id) >= 0`. A card whose row came from the origin — a
  fusion-summoned monster — therefore kept a non-neutral row on its back.

The same question ("what color is this field card?") had four answers: the 3D
card, the small 2D card, the large card view and the animation. A report of a
card that changed color between views could not be traced to one of them.

## Decision

1. `DuelCard_FieldFrameColor` in `src/game/duel_card_origin.h` is the one
   field rule: a summon origin wins — purple for `CARD_ORIGIN_FUSION`, blue for
   `CARD_ORIGIN_RITUAL` — while `dynamic_origins` is on and the card is a
   monster. Otherwise the card keeps its identity color, and a card with none
   keeps its kind's own row (gold, green, pink or blue).
2. `Cards_FrameColorForOrigin` is that rule and nothing else. The hand-play
   conversion is removed: a printed purple or blue monster keeps that frame on
   the board, exactly as it does in the hand and the card view. 0007's
   "gold when played from the hand" clause is superseded.
3. Each builder writes the palette row once. `func_80024C1C` no longer writes a
   color at all; `func_80024D34` and `func_80017F04` write the final answer,
   `Cards_FrameColorForOrigin(id, record->frame_origin)`. `func_80024D34` is
   the one the 3D renderer reads (`icon_variant`, object offset 0x42). The
   write in `func_80017F04` is defensive: its objects are drawn by the 2D
   drawer (`func_80016784`), which asks the same function from the record and
   does not read `icon_variant`, so that write changes no pixel today; it keeps
   the object's row well-defined for any renderer that does read it.
4. The face-down correction in `func_80015EF4` now keys on the row the card
   actually draws, not on `Cards_FrameColor`'s identity: rows 4 and 5 are this
   port's own (a style's color, orange, or a fusion's purple) and a face-down
   card showing one gets retail's neutral back. Rows 0-3 are the disc's and
   are left alone, so no retail face-down card changes.
5. A mod's own field texture still replaces the retail palette outright. The
   dynamic color does not tint a `field_image` or `field_back_image`; those
   cells are the mod's art, and tinting them would need generated palettes, not
   a row switch. This is recorded here so nobody reads the absence as a bug.
6. No new guest state: the origin stays the port-only `frame_origin` byte, the
   card record stays `0x1C`, and save states keep their format.

Everything is under `#ifdef MEMORIES_PC`; matching bytes are unchanged.

## Consequences

Good:

- A card has one field color. The 3D card, the small 2D card, the overhead
  field and the fusion animation ask the same function, so they cannot
  disagree. The large card view shares the origin half of the rule; it still
  lets a `card_layout` style win, as 0010 recorded.
- A printed Fusion Monster is purple everywhere in the duel, whether it was
  fused into or played from the hand. A ritual monster printed blue stays blue.
- A face-down fusion result shows a neutral back and its summon color when
  turned face up.

Costs:

- The rule reversal is visible: a printed Fusion Monster played from the hand
  is no longer gold on the board. 0007 and 0010 said it would be, and
  `mods/card-borders` documented it. Both records are amended and the mod's
  README and setting description say the new behavior.
- A summon origin still beats a printed color while `dynamic_origins` is on: a
  ritual monster that arrives by fusion is purple, not blue. That is the
  setting's point ("by how it arrived"); turn it off for identity everywhere.
- The color is sampled at build time. Anything that changes a field card's
  palette row without rebuilding the object (there is no such writer today)
  would need the same treatment as `func_80015EF4`'s face-down correction.
- An equip applies its bonus to the live record (`equip_climb`) and does not
  rebuild the monster, so it cannot clear the origin. This was checked in code,
  not on hardware; see the verification section of the change.

## Out of scope

These keep the identity color on purpose, and a reader should not take them for
missed call sites:

- `duel_card_type_icon.c` (the corner type icon) and `library_runtime.c`'s grid
  are not frame palette rows. The icon sheet has no purple, and the grid is not
  a field card.
- `trade_screen_helpers.c` and `func_80035E20` (the textbox card picture) draw
  a card outside the duel board.
- `Cards_FrameColorForView` keeps the large card's style-first rule: the hand
  and the card view let a `card_layout` style win, the board lets a summon
  origin win. That is the same separation 0010 recorded.

## Alternatives considered

- **Keep the hand-play conversion and fix only the double writes.** Rejected:
  that is the inconsistency the report is about — the same card, purple in the
  hand and gold on the board, with nothing in the game explaining why.
- **Let the printed identity always win, and drop the origin on the board.**
  Rejected: `dynamic_origins` is a shipped feature and the only way to show
  that a normal-printed monster was fusion-summoned.
- **Make the origin win only for cards without a printed color.** That is
  indistinguishable from "identity wins" for printed Fusion Monsters and
  produces a third rule; the setting is either on or off.
- **Tint custom field textures.** Deferred, not rejected: it needs palette
  generation per texture, a mod-API question, and its own verification. A row
  switch cannot express it.

## Amendment

[0012](0012-printed-summon-colors-outrank-the-summon.md) moves the printed
purple and blue frames ahead of the summon origin. Everything else in this
record stands: the identity color for cards without those two, the kind row for
the rest, one write per builder, the face-down correction for the port's own
rows, and the custom-field-texture boundary. Decision 1's "a summon origin
wins" now applies only to cards that are not printed purple or blue.

Two parts of this record no longer hold:

- The Costs bullet "a summon origin still beats a printed color while
  dynamic_origins is on: a ritual monster that arrives by fusion is purple, not
  blue". A printed blue card that arrives by fusion is blue.
- The rejected alternative "make the origin win only for cards without a
  printed color". 0012 adopts that, narrowed to the two identity colors that
  name a card's kind.
