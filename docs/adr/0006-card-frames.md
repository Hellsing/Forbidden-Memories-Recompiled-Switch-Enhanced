# 0006 — Card frame colors are a data table, not card replacements

- **Status:** Accepted
- **Amended by:** [0007](0007-fusion-borders-are-printed.md) — the shipped
  purple list is the printed Fusion Monster set, not the game's fusion results;
  [0011](0011-field-card-identity-colors.md) — a card played from the hand keeps
  its identity color on the board (decision 3's type-color conversion is gone)
- **Date:** 2026-12-03
- **Deciders:** project maintainer
- **Related:** `notes/modding.md` → "Card frames", `notes/more-cards.md` →
  "Frame color", `mods/card-borders`, `src/pc/cards/cards.c`,
  `src/game/duel_card.h`

## Context

The port can already give a card any of the six frame colors through a
`cards` entry's `"frame"`. But a `cards` entry is a card *replacement*: it
takes over the card's name, text, art, stats and rules wherever the entry is
the last one for that card. A mod that only wants fusion monsters purple would
have to write 122 replacement entries, and the last one would silently reset
another mod's name, art or stats for those cards. That is the kind of
compatibility trap the mod API exists to avoid.

The TCG colors are identity information: a fusion monster is purple wherever
it is shown. The board is different: the same card played from the hand is a
normal summon, while a card produced by a fusion is a fusion summon. The port
needs to know how a field card arrived, not just what it is.

## Decision

1. Add a manifest-level `card_frames` table: color names to retail card ids.
   It is read before every `cards` entry, in load order, so an explicit
   `"frame"` still wins and a later color table wins per id. It sets only the
   existing `frames[]` value.
2. Keep the dynamic board behavior in the `.nro`, not in code shipped with a
   mod. `DuelCardRecord` gets a port-only `frame_origin` byte at the unused
   `0x19` (size stays `0x1C`), set when a fusion or ritual completes and
   cleared when the card leaves the field or the slot changes card.
3. The table's mod decides whether the dynamic colors apply, through its
   `dynamic_origins` setting. `Cards_FrameColorForOrigin` returns purple for a
   fusion origin, blue for a ritual origin, and the type's color for a direct
   play of a monster whose table color is an identity color.
4. Raise `MEMORIES_MOD_API` to 31, so a build without `card_frames` refuses
   the mod with a message instead of loading it with no colors.

## Consequences

Good:

- A color-only mod cannot clobber another mod's card work.
- The feature is data-only, so the Switch loads it from the SD card like any
  texture or card mod; no executable memory, no linked code.
- The summon origin is part of the port's card record, so save states (which
  carry the whole guest RAM) keep it, and a screen rebuilding a field card
  keeps its color.
- The static and dynamic rules share one table; there is no second list of
  card ids.

Costs:

- The origin detection lives next to the fusion and ritual completion code in
  `src/game/`, which is matching C. Every addition is `MEMORIES_PC`-only and
  the matching build sees nothing new, but an upstream merge can change the
  surrounding functions.
- A `card_layout` anime style still wins the color in the card view and the
  hand, as every style does; the TCG colors need the style off there.
- Card copies take their base's table color, so a copy of a fusion monster is
  purple in the card view even though it is not a fusion result; the dynamic
  rule gives it its type's color on the field unless it is actually
  fusion-summoned.
- `min_api` 31 keeps older builds from loading the mod, which is the intended
  failure but means the shipped mod cannot be used with a pre-31 build.
