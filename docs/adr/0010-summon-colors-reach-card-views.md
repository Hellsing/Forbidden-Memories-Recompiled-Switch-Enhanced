# 0010 — Summon colors reach the card views

- **Status:** Amended by [0011](0011-field-card-identity-colors.md),
  [0012](0012-printed-summon-colors-outrank-the-summon.md)
- **Date:** 2026-12-04
- **Deciders:** project maintainer
- **Related:** [0006](0006-card-frames.md),
  [0007](0007-fusion-borders-are-printed.md), `mods/card-borders`,
  `notes/card-placement-controller.md`

## Context

0007 settled the printed frame: a Fusion Monster is purple in the hand, the
Library and the card view, and the board colours a card by how it arrived when
`dynamic_origins` is on. It deliberately deferred one gap: the card viewer of a
freshly fusion-summoned monster still showed the card's printed colour, because
only the 3D field object read `CARD_ORIGIN_FUSION`.

That gap was wider than the viewer:

- `func_80024D34` coloured the 3D field object through
  `Cards_FrameColorForOrigin`.
- The small 2D card (`func_80016784`), the large card view (`func_800291E0`)
  and the Triangle viewer all asked only `Cards_FrameColor`, the printed
  identity. A fusion-summoned normal-printed monster such as Flame Cerebrus
  (529) therefore stayed gold in those views.
- The fusion animation lost its colour too: the placement scene cleared the
  source record's `frame_origin` immediately after building the animation
  object, before the animation was drawn.

## Decision

1. The large card view gets a colour function that knows the summon origin:
   `Cards_FrameColorForView(id, origin)` returns the mod's style colour first,
   then purple for `CARD_ORIGIN_FUSION` or blue for `CARD_ORIGIN_RITUAL` when
   `dynamic_origins` is on and the card is a monster, then the card's printed
   identity colour. A Spell or Trap keeps its kind's colour.
2. `DuelEffectResourceRecord` carries the origin in the unused byte at 0x3D,
   under `MEMORIES_PC` only; the struct keeps its 0x40 size and the offset is
   statically asserted. `func_80029164` resets it on every new card request.
   Fusion placement, ritual presentation, the Triangle viewer and the battle
   preview set it after their request; Library, Shop, Trade, Build Deck and
   debug views therefore keep the printed colour.
3. The small 2D card follows the board on a field record, and on a hand record
   only while it carries a summon origin (the fusion animation). A hand card at
   rest keeps its printed identity colour. `DuelCard_SmallUsesBoardColor` and
   `DuelCard_IsFieldSlot` make that rule explicit in `duel_card_origin.h`.
4. The Triangle viewer publishes the field record's origin in
   `gDuel_bViewerOrigin`; `DuelEffect_UpdateCardViewerState` copies it into the
   large card's record and clears the global. The hand viewer clears it, so a
   hand card's large view never inherits a field summon's colour.
5. The fusion animation keeps the origin on its hand record until the
   presentation ends; `func_8001B170` clears a non-destination source record
   after `func_80024D34` has built the field object. Clearing before the
   animation is drawn was the regression.

Everything is under `#ifdef MEMORIES_PC`; matching bytes, the 0x1C card record
and the 0x40 resource record are unchanged.

## Consequences

Good:

- A fusion-summoned or ritual-summoned monster shows its summon colour in the
  3D field, the small 2D field card, the large card view, the fusion animation
  and the Triangle viewer.
- A fusion-summoned monster that survives a battle keeps its colour: the
  battle lift is a presentation deactivation, not a field departure, so the
  post-battle staging keeps `frame_origin`.
- A hand card, a non-duel viewer and a printed Fusion Monster played from the
  hand keep the printed identity colour (the board still shows a hand-played
  printed Fusion Monster gold under `dynamic_origins`, as 0007 defines it).
- A mod's card-layout style still wins over the summon origin in the large
  view; a printed "frame" still wins on the board where the table has no
  dynamic answer.

Costs:

- The origin is now duplicated in a second record (`DuelEffectResourceRecord`),
  so every new large-card request must go through `func_80029164` (which resets
  it) and set it only where the summon origin is known. A missed reset would
  leak a colour into the next card shown in that slot; the reset is centralized
  for that reason.
- The animation clear moved from creation time to presentation end. An
  interrupted presentation could leave the origin on a hand record until the
  next staging or duel reset; the next `Duel_SetupCardRecord` with a different
  id clears it, and a new duel clears every record.
- The viewer colour is a one-shot global between the Triangle request and the
  viewer's initialization. It is cleared on consumption and on the hand-viewer
  path; a request that never opens a viewer could leave it set, which the next
  consumer would then use once.

## Alternatives considered

- **Patch each renderer to read the card record directly.** Rejected: the
  large card path has already lost the record and works from a resource slot;
  the origin has to travel with that request.
- **Colour by the fusion table instead of the origin.** Rejected by 0007: the
  table is what the card can become, not how this card arrived.
- **Keep the origin only on the 3D object.** Rejected: the report was about the
  other views, and the animation already had the origin before it was cleared.
- **Clear the animation origin immediately after building the animation
  object.** Rejected: `func_80016784` reads the record every frame, so the
  animation loses its colour. Clear at the end of the presentation instead.

## Amendment

[0011](0011-field-card-identity-colors.md) removes the hand-play conversion the
consequences above still describe: a printed Fusion Monster played from the
hand keeps its purple frame on the board. It also turns the two conditional
writes into one `Cards_FrameColorForOrigin` call per builder, so this record's
"the board still shows a hand-played printed Fusion Monster gold" no longer
holds.

[0012](0012-printed-summon-colors-outrank-the-summon.md) changes decision 1's
order for two colors: a printed purple or blue identity now comes before the
summon origin in `DuelCard_ViewFrameColor` as well, so the large card view shows
a fusion-summoned blue Ritual Monster blue, matching the board.
