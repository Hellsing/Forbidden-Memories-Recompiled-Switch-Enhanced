# Guardian star helper

Turn on **View > Guardian star helper**. It is off by default; the setting is
saved, and `MEMORIES_GUARDIAN_STAR_HELPER=1` also enables it.

When one of your monsters is summoned and the game asks **SELECT A GUARDIAN
STAR** (string `0x21`, made in `src/game/func_8001B170.c`), the helper marks
each of the card's two stars by its own matchups against the opponent's
played monsters:

- next to the name, one green `+` per advantage (`MARS+++`), or one red `-`
  per disadvantage (`MARS---`);
- at least one `+` makes the whole name green (the game's text ramp 3);
  otherwise at least one `-` makes it red (ramp 6);
- neither mark leaves the name as it was: white (ramp 0) or the mod's
  `card_text_colors` colour.

The two stars are judged **independently**: both can be green, both red, one
of each, or unchanged. A neutral star is never red merely because the other
star is better. The star icons are untouched. With the setting off the box
is exactly what it was, including a mod's `card_text_colors` colours.

## The marks

For a candidate star `S` and each monster `M` the opponent has played:

```
net(S, M) = Bonus(S, M.star) - Bonus(M.star, S)
```

Positive is an advantage, negative a disadvantage, zero neutral. `Bonus` is
`Stars_Bonus` (`src/pc/cards/stars.c`): a mod's `guardian_stars` matchup
where it decides the pair, the disc's +500/-500/0 otherwise. This is the
same pair arithmetic `Stars_NetScore` uses for the `"choice": "best"` summon
pick, so a mod's table stays in charge.

**Attack-position monsters decide first.** If at least one monster in attack
position has a non-zero `net`, only attack-position monsters are counted.
Otherwise every monster counts. An attack monster that loses therefore
blocks a misleading green from a passive defense monster, while a neutral
attack monster lets the defense line speak.

For the counted monsters:

- `plus` is the number of positive `net`, `minus` the number of negative;
- `plus > 0` shows green with `plus` `+` signs;
- else `minus > 0` shows red with `minus` `-` signs;
- else the name keeps its colour and no signs.

## What counts

The field is the duel's card record table (`D_801A7AD8`), read the way
`notes/duel-card-record.md` ("Which row the two object collectors read")
lays it out: each side has fifteen records, `0-4` the hand, `5-9` the
monsters, `10-14` the spells and traps. The helper reads the opponent's
**monster row** (`side * 15 + 5`, five records):

- **face-down monsters count**, and are never in attack position: the
  record still holds the star the monster was given even while its card
  back is shown. That star is not hidden: the field card bar shows it for a
  face-down opponent monster (`func_80023144` puts it in `D_8009B344`;
  `notes/modding.md`, the `stars` part).
- the opponent's **hand** is not counted, even when its cards are face up;
- the **spell and trap row** is not counted, and a non-monster record is
  skipped by its type as well;
- the star counted is the active one (`DUEL_CARD_FLAG_USE_GUARDIAN_STAR_2`
  picks the second);
- attack position is neither `DUEL_CARD_FLAG_DEFENSE_POSITION` nor
  `DUEL_CARD_FLAG_FACE_DOWN` (`Stars_AttackPosition`).

## The name and its signs

The sign is appended after the resolved name, so a translation's or a mod's
name is kept. The line already spends nine of the box's twenty-two 8 px
cells on the six leading spaces, the 16 px icon and the space, leaving
thirteen; the helper caps the composed name at twelve to keep one cell of
margin. `Stars_MarksText` refuses a name that would need more, so a long mod
name loses its signs rather than wrapping the box. The sign itself is the
retail `+` or `-` glyph (`Glyphs_Code`); only a single-byte code is used.

The colour is written through `CardTextColors_Apply`'s guardian-star part
and restored as the game restores every text colour. The name is replaced
only for the summon box's `0x21` name command, through the port-only hook
in `src/game/duel_effect_command.c` (`#ifdef MEMORIES_PC`; the retail path
is unchanged).

## The `"choice": "best"` fix

`Stars_PickForCard` used to read records `side * 15 + slot` with `slot` 0-4,
which is the opponent's **hand**, not its monsters. It now uses the same
monster-row collector as the helper, face-down monsters included. A mod that
sets `"guardian_stars": {"choice": "best"}` therefore picks against the field
it was always meant to read; the release notes say so. `"ask"` and `"first"`
are unchanged.

## Limits

- It is not a battle simulation: ATK/DEF, terrain, equips and monster
  effects are not part of the marks, only the guardian-star matchup.
- The helper uses only information the player can see: the field bar shows
  a face-down opponent monster's active star (`func_80023144`,
  `D_8009B344`), and its position is visible.
- Green and red are the game's own ramps; the `+`/`-` signs are the
  colour-blind second signal. An exact tie has neither sign and keeps the
  mod's colour.
- Nothing here changes gameplay, random numbers, saves or matching code.
  The retail path of `src/game/duel_effect_command.c` is unchanged; the
  hook is under `MEMORIES_PC`.

## Verification

`host_stars_marks` (`tests/host/stars_marks_test.c`) checks
`Stars_AttackPosition`, `Stars_MarksCount` (empty, neutral, advantage,
disadvantage, mixed, the attack-position preference and its neutral
fallback) and `Stars_MarksText` (plain and extended glyphs, sign counts,
cell and buffer limits). The record-row collector is shared with
`Stars_PickForCard` and was not changed beyond reading the position flag;
this tree's 64-bit host tests cannot compile `duel_card.h`'s 32-bit retail
layout assertions, so the row and active-star part is covered by review
and the console check, not by `host_stars_marks`.

Console acceptance of the marks on hardware: **not performed** in this
change. Check on a Switch: enable the setting, summon a monster with two
stars against an attack-position monster it beats (green `+`, the other
star unchanged) and one it loses to (red `-`); then against all defense
monsters it beats (green `+++`), against no monster (both unchanged), and
with the setting off (previous colours, no signs).
