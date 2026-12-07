# 0007 — Fusion borders follow the printed card, not the fusion table

- **Status:** Amended by [0010](0010-summon-colors-reach-card-views.md),
  [0011](0011-field-card-identity-colors.md),
  [0012](0012-printed-summon-colors-outrank-the-summon.md)
- **Date:** 2026-12-03
- **Deciders:** project maintainer
- **Related:** [0006](0006-card-frames.md), `mods/card-borders`,
  `notes/research/card-types/README.md`, `notes/UPSTREAM.md`

## Context

0006 introduced the `card_frames` table and said, correctly, that "a fusion
monster is purple wherever it is shown". The shipped generator then picked the
purple ids as *the monsters among the 204 fusion results*, and that is a
different set.

Forbidden Memories has no Fusion Monster type. Its packed card type
(`gDuel_adwCardStats` bits 26-30) holds only monster, Magic, Trap and Ritual,
and no code path selects the resident Fusion palette rows. Its fusion table
projects a material pair onto a result id, and the result is whatever card the
designers chose. So:

- 122 of the 621 monsters appear as a fusion result, and most were printed as
  ordinary Normal Monsters: Mystical Elf (2), Blackland Fire Dragon (10),
  Summoned Skull (22), Celtic Guardian (41) and 88 more. Those 92 cards were
  drawn purple in the hand, the Library and the card view for no reason the
  player could see.
- The reverse also fails. Blue-Eyes Ultimate Dragon (380) and Skull Knight
  (707) were printed purple and are not reachable through the game's fusion
  table, so they kept their type colour.

The defect was visible as soon as the dynamic board rule landed: the board
coloured a card by how it was summoned, while the static table had already
painted a fifth of the bestiary purple.

## Decision

1. `card_frames.purple` is the set of cards **printed** as Fusion Monsters:
   the 49 ids whose frame type is `fusion` in
   `notes/research/card-types/tcg_frame_types.csv`. The generator no longer
   reads the fusion tables for a colour.
2. The printed frame type is a researched fact, not a build input. The lookup
   tool lives in `notes/research/card-types/` and is offline; no build, test
   or workflow step calls it, and the CSV is committed.
3. Blue and green are unchanged. Blue stays the game's eleven ritual monsters,
   whose recipes come from the disc's own `gDuel_awRitualData`, and green
   stays every Ritual Spell card: both follow the game's categories, not the
   TCG's. The TCG list differs in both directions — it adds Super War-Lion,
   Fiend's Mirror and Garma Sword, and the pool also holds two never-printed
   monsters, Psycho-Puppet (715) and Mask of Shine & Dark (720), that have no
   TCG frame at all. Changing ritual colours is a separate decision with its
   own research.
4. Purple also remains the board's `CARD_ORIGIN_FUSION` colour through the
   mod's `dynamic_origins` setting. The static table and the board now answer
   the same question in two places, not two different questions.
5. The `card_frames` API does not change. A mod may still name any ids purple;
   this record fixes the shipped table, not the manifest format.

## Consequences

Good:

- The hand, the Library and the card view agree with the printed card: a
  Fusion Monster is purple, an ordinary monster is not.
- The 19 printed Fusion Monsters that the fusion table missed are coloured.
- The purple list now has a source that can be audited row by row
  (`matched_name` and `source` in the CSV).

Costs:

- 92 cards lose a purple frame. That is the fix, but it is a visible change:
  players who read "purple" as "can be fused into" lose that signal. The
  mod's README says so.
- The dataset depends on an external card database. A catalog change needs a
  regeneration, and the committed CSV is the record of what was true when it
  was fetched. `tools/agent/tests/test_card_border_frames.py` fails when the
  CSV and the catalog disagree.
- Two video-game-only cards carry `frame_type = none`. They stay on their
  type colour unless the board colours them by a summon.
- The card viewer of a freshly fusion-summoned monster still showed the card's
  table colour rather than purple; only the board carried the summon origin
  (unchanged from 0006, out of scope here). [0010](0010-summon-colors-reach-card-views.md)
  resolves this.
- On the board the summon still wins over identity: a printed Fusion Monster
  played from the hand is gold, because `dynamic_origins` is defined as "by
  how it arrived". Fusion Summon it and it is purple. Changing that would
  rewrite the setting's documented contract, so it is a separate decision.

## Alternatives considered

- **Keep the fusion-result list.** Rejected: it is a category error, and it is
  what the bug report was about.
- **Hand-curate a purple list in the generator.** Rejected: no audit trail and
  no way to tell a wrong id from a deliberate one.
- **Derive blue from the TCG as well.** Rejected for now: the two lists differ
  in both directions, so it would colour three cards that the game's ritual
  table does not produce and drop two monsters that were never printed. That
  is a separate change with its own evidence, and ritual colours were not
  reported as wrong.
- **Propagate the summon origin into the card viewer.** Deferred: it touches
  matching C in more call sites and needs its own verification.

## Amendment

[0010](0010-summon-colors-reach-card-views.md) adopts the deferred propagation:
the summon origin now reaches the large card view, the small 2D card and the
Triangle viewer, still under `#ifdef MEMORIES_PC`. The printed-card rule stays
for the hand and the non-duel views; the board's `dynamic_origins` rule is
unchanged.

[0011](0011-field-card-identity-colors.md) supersedes the hand-play clause in
the consequences above. The board now answers the card's identity color when no
summon origin applies, so a printed Fusion Monster played from the hand is
purple there too. The origin still wins while `dynamic_origins` is on.

[0012](0012-printed-summon-colors-outrank-the-summon.md) narrows the board rule
again: a printed purple or blue frame outranks the summon, so such a card keeps
the printed color even when it was fusion- or ritual-summoned.
