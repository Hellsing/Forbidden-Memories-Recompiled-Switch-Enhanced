# Guardian star helper

Turn on **View > Guardian star helper**. It is off by default; the setting is
saved, and `MEMORIES_GUARDIAN_STAR_HELPER=1` also enables it.

When one of your monsters is summoned and the game asks **SELECT A GUARDIAN
STAR** (string `0x21`, made in `src/game/func_8001B170.c`), the helper marks
which of the two stars is the better one to pick against the opponent's
played monsters:

- the **better** star is green (the game's text ramp 3),
- the **worse** one is red (ramp 6),
- when the two are **even** both are white (ramp 0, or the mod's own
  `card_text_colors` colour).

It is a comparison between the two stars, not an absolute "good/bad": if both
are unfavourable, the less bad one is still the green one. The star icons are
untouched. With the setting off the box is exactly what it was, including a
mod's `card_text_colors` colours.

## The score

For a candidate star `S` and each monster `M` the opponent has played:

```
score(S) = sum over M of (Bonus(S, M.star) - Bonus(M.star, S))
```

`Bonus` is `Stars_Bonus` (`src/pc/cards/stars.c`): a mod's
`guardian_stars` matchup where it decides the pair, the disc's +500/-500/0
otherwise. The star with the higher score is green, the other red; an equal
score is white. This is the same arithmetic the `"choice": "best"` summon pick
uses, so the helper and the automatic pick agree.

## What counts

The field is the duel's card record table (`D_801A7AD8`), read the way
`notes/duel-card-record.md` ("Which row the two object collectors read")
lays it out: each side has fifteen records, `0-4` the hand, `5-9` the
monsters, `10-14` the spells and traps. The helper reads the opponent's
**monster row** (`side * 15 + 5`, five records):

- **face-down monsters count too.** The choice is made against what the
  opponent has played, and the record still holds the star the monster was
  given even while its card back is shown. That star is not hidden: the
  field card bar shows it for a face-down opponent monster (`func_80023144`
  puts it in `D_8009B344`; `notes/modding.md`, the `stars` part: "only that
  for an opponent's face-down monster").
- the opponent's **hand** is not counted, even when its cards are face up;
- the **spell and trap row** is not counted, and a non-monster record is
  skipped by its type as well;
- the star counted is the one the monster has
  (`DUEL_CARD_FLAG_USE_GUARDIAN_STAR_2` picks the second).

## The `"choice": "best"` fix

`Stars_PickForCard` used to read records `side * 15 + slot` with `slot` 0-4,
which is the opponent's **hand**, not its monsters. It now uses the same
monster-row collector as the helper, face-down monsters included. A mod that
sets `"guardian_stars": {"choice": "best"}` therefore picks against the field
it was always meant to read; the release notes say so. `"ask"` and `"first"`
are unchanged.

## Limits

- It is not a battle simulation: ATK/DEF, position, terrain, equips and
  monster effects are not part of the score, only the guardian-star matchup.
- The card back hides the monster's identity and stats, not its active
  guardian star: the field bar shows that star (`func_80023144`,
  `D_8009B344`), and the player can read it with R2/L2 and the field cursor.
  The helper therefore uses only information the player can see.
- Green and red are the game's own ramps; there is no second symbol for
  colour-blind players, and an exact tie is white.
- Nothing here changes gameplay, random numbers, saves or matching code;
  `src/game/` is untouched. The colour is written through the port's text
  colour hook (`src/pc/cards/card_text_colors.c`) and restored as the game
  restores every text colour.

## Verification

`pc_stars` (`tests/pc/stars_test.c`) checks the matchup tables, the summon
choice, `Stars_NetScore` and `Stars_BetterStar` by hand. `pc_stars_duel`
(`tests/pc/stars_duel_test.c`) pins the record rows: the hand and the spell
row are ignored, a face-down monster is counted, the chosen star is read, the
side follows `D_8009B1D5`, an empty field is even, and a mod's matchup is
used. `pc_settings` covers the setting's key, default and replay class.

Console acceptance of the colour on hardware: **not performed** for
`v0.1.0-dev.3`. Check on a Switch: enable the setting, summon a monster with
two stars against a played field monster it beats (green for the better star)
and one it loses to (red for the worse), then against no monster (both
white), and turn the setting off to see the previous colours.
