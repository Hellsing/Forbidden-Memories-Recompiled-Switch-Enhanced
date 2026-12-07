# 0012 — A printed purple or blue frame outranks the summon

- **Status:** Accepted
- **Date:** 2026-12-07
- **Deciders:** project maintainer
- **Related:** [0007](0007-fusion-borders-are-printed.md),
  [0010](0010-summon-colors-reach-card-views.md),
  [0011](0011-field-card-identity-colors.md), `mods/card-borders`,
  `notes/modding.md`

## Context

0011 settled that the board answers the card's identity color when no summon
origin applies, but kept the origin first: any fusion-summoned monster was
purple and any ritual-summoned one blue, even when the card was printed purple
or blue. A player asked for the opposite for those two colors: every card whose
frame is purple or blue should show that frame on the field too, not only a card
that has just been fused.

Those two colors are the ones that name the card's kind in the card game: purple
is a Fusion Monster, blue a Ritual Monster. Orange (effect monster) and green
(spell) name a different property and do not conflict with how a card arrived.
The board and the hand therefore disagreed again for a blue Ritual Monster that
arrived by fusion: blue in the hand, purple in the card view and on the board.

## Decision

1. `DuelCard_SummonColor` (`duel_card_origin.h`) checks the identity first:
   `CARD_FRAME_PURPLE` and `CARD_FRAME_RITUAL` are returned unchanged. Then the
   summon origin applies as 0011 defined it, then the identity or kind row.
2. `DuelCard_FieldFrameColor` and `DuelCard_ViewFrameColor` share that helper,
   so the 3D board card, the small 2D card, the fusion animation and the large
   card view answer the same color again. `Cards_FrameColorForOrigin` is
   otherwise unchanged.
3. "Printed" means the card's identity color, however it was set: the
   `card_frames` table, a `cards` entry's `"frame"`, or a `card_layout` style.
   A mod can therefore keep any card's color through a summon by giving it
   purple or blue.
4. Nothing else changes: `dynamic_origins` still decides whether origin colors
   apply at all; a normal or orange monster still shows its summon; a face-down
   card still shows the neutral back; a custom `field_image` still replaces the
   palette.

## Consequences

Good:

- A blue Ritual Monster is blue on the board whether it was played from the
  hand, Ritual Summoned or Fusion Summoned. A purple Fusion Monster is purple
  however it arrived.
- The hand, the board, the animation and the card view agree for those cards.
- The rule still answers "how did this card arrive" for every card without a
  printed purple/blue frame, which is what `dynamic_origins` is for.

Costs:

- `dynamic_origins` can no longer turn a printed purple/blue card into the
  other color. A player who reads purple on the board as "this was Fusion
  Summoned" loses that signal for the 11 ritual monsters, which now stay blue;
  the 49 printed Fusion Monsters already carried the color through a summon.
  That is the request: the printed color is the stronger statement.
- The priority now has three tiers rather than "origin always wins". The ADR and
  the notes have to name the two special colors; orange and green are not.
- A mod that colors a normal monster purple to mark it keeps that purple
  through a summon. Intended: the rule is identity-based, not table-based.

## Alternatives considered

- **Origin first (0011).** Rejected by the product owner: the blue card turned
  purple on the board.
- **Every identity color outranks the origin (orange and green too).** Not
  chosen: an orange effect monster would stop showing that it was
  fusion-summoned, and the request names purple and blue. A later record can
  extend the rule if that changes.
- **Special-case only the static `card_frames` table, not a style or a
  `"frame"`.** Rejected: the player sees one color in the hand; the board
  should not care which mechanism produced it.
- **Keep the origin and tint the printed frame.** Rejected: one palette row per
  card, there is no blend.
