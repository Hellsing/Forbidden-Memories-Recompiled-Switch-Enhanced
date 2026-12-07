# Card-placement controller

`DuelScene_UpdateCardPlacement` at `0x80019D18` is the 5,044-byte resident
scene-state 7 controller. Its eight-state table at `0x800100F8` and five-state
combination subtable at `0x80010118` occupy another 52 bytes. Both tables and
all 1,261 instruction words were checked against the North American target.

The controller arranges the selected cards, resolves fusion and equipment in
order, requests their image resources, presents stat changes and fusion motion,
discards an unsuccessful combination, and selects the next scene. State 1
deliberately falls through to state 2 after its motion callback completes;
initialization returns without advancing the new phase.

## Source and ownership

The matching source uses the existing display-object, card-record, deck-card,
selection, hand, side-statistics, effect-request and resource layouts.
`D_800E9EF0` is shared work storage, not an object pool: this controller reaches
six consecutive pointer words, including the independently named word at
`0x800E9F04`. It must not be reduced to a five-element array.

`D_8009B150` retains the unsigned halfword used by card use. Placement also
requires a signed read of those same two bytes. `DuelPlacementCardIdCell`
expresses that read without allocating or enlarging storage. Bit 15 marks a
fusion result; the low twelve bits identify the resource. The six-byte
`DuelDeckCardRecord` supplies the signed index byte and image-block index.
Fusion readback is an 8-by-88-pixel rectangle into a 1,408-byte block.

The tentative `D_8009B206` definition and uniform
`gcc_2_8_1_g8_split_comm` profile preserve a real load-delay nop on equipment-id
publication. The initialized data owner remains unchanged. An extern-only
control loses that nop and fails the instruction execution comparison.

## Matching discriminators

- Retain the selected display object **after** its null guard. Assigning it in
  the short-circuit condition folds the load/copy and removes one instruction.
- Publish the primary object's flags through `D_800E9EF0[0]`, not a cached
  local work-base read. Old GCC otherwise forwards the cached pointer, removes
  retail's reload and emits a different fade-call tail.
- The successful first equipment check enters the resource request directly.
  Its shared entry prevents moving the unsigned id load into the final signed
  zero-test's delay slots.
- The two effect phases share the computed phase-clear store. The midpoint,
  stat-limit and alpha values are captured before their related publications.
- The signed velocity helper retains division rounding after fixed-point
  scaling. Loop-local bases and reused working values preserve register
  allocation; the indexed hand walk avoids a second advancing pointer.

The remaining unusual scopes and scalar halfword stores are measured
instruction-scheduling inputs, not attempts to introduce volatile state or
hardware-register bindings. No generated assembly or compiler checkout is
modified.

## Port-only: the summon origin

On the port, a completed fusion sets `gDuel_bPlacementOrigin`
(`CARD_ORIGIN_FUSION`) and the source record's own `frame_origin`;
initialization clears the global on every placement. `Duel_SetupCardRecord`
consumes the global for `D_8009B19C`, the placement's destination slot, **after**
it has written that slot's new card id: a slot that changed cards starts from
none, then the pending origin is applied and consumed (`duel_card_origin.h`).
`func_80024D34` then builds the field object from that record, so a landed
fusion keeps its dynamic color while a hand play keeps its identity color
(0011: the board no longer converts a hand-played card to its type's color).
A card printed purple or blue keeps that frame through any summon (0012: the
printed color outranks the origin).
Applying the origin before the staging -- as `func_8001B170` used to -- is the
bug: it clears the byte it was just given.

The origin then reaches every card view through one rule,
`DuelCard_FieldFrameColor` (`duel_card_origin.h`), which every builder writes
once:

- `func_80015EF4`'s 3D field card reads it through `func_80024D34`'s
  `icon_variant`; a face-down card shows the neutral row whatever its row is.
- The small 2D card (`func_80016784`) uses
  `DuelCard_SmallUsesBoardColor`/`Cards_FrameColorForOrigin`: a field record,
  or the fusion animation's hand record while it carries the origin, follows
  the board; a hand card at rest keeps its printed identity color.
- The large card (`func_800291E0`) reads `DuelEffectResourceRecord.frame_origin`
  through `Cards_FrameColorForView`: a mod's style wins, then a printed purple
  or blue identity, then the summon origin, then the printed identity.
  `func_80029164` resets the byte on every request; the fusion, ritual, viewer
  and battle call sites set it afterwards.
- The Triangle viewer publishes the field record's origin through
  `gDuel_bViewerOrigin`; `DuelEffect_UpdateCardViewerState` copies it into slot
  3 and clears the global.

The short-lived fusion origin that `func_80017F04` reads for the animation is
removed from a non-destination source record only at the end of the
presentation (`func_8001B170`, after `func_80024D34`), so the animation is
drawn in color and a later card of the same id cannot inherit it. Do not
blanket-clear `frame_origin` in the presentation: that discards the color a
fusion just earned. Everything here sits inside `#ifdef MEMORIES_PC` and does
not affect the matched bytes.

A battle lifts both participants out of their zones for the exchange and
stages them back afterwards. That lift uses `DuelCard_DeactivateForPresentation`
so it does not clear the origin: the card has not left the field. Clearing
there made a fusion-summoned monster that survived an attack return gold after
the battle, while a printed Fusion Monster kept its static purple and hid the
bug.

## Behavioral evidence

The local instruction differential exercises 16,929 cases and 24,378 callbacks,
including 1,526 cases with callback mutations. It visits every retail instruction
and rejects modified scene completion, an incorrect card-id mask, and the old
extern-only equipment publication.

The independent native ILP32 C comparison runs 702 selected cases at both `O0`
and `O2`, preserving all observed instruction paths and 276 branch/transfer
edges. It compares callback arguments, rectangle bytes, card/object/work state
and image-readback bytes. Wrong completion, fusion resource masking and motion
increments are rejected.

These are bounded tests with explicit ABI stubs, not full-game or SDK/GTE
emulation. Their sources and generated retail-derived fixtures stay under
local `tmp/`. Neither behavioral equivalence nor function-only byte equality
replaces the clean complete-executable match gate.

`tools/project/tests/test_card_placement_match.py` recompiles the tracked unit
with the production profile and checks its complete linked text and both
tables. It requires the legal target, local toolchain and a matched baseline;
it stores no retail bytes in the repository.
