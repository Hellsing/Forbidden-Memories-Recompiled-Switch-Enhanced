# Card frame types

`tcg_frame_types.csv` is the printed frame type of every one of the game's 722
cards. It exists because Forbidden Memories has no "Fusion Monster" bit: its
packed card type holds only monster, Magic, Trap and Ritual, and no code path
selects the Fusion palette rows (`notes/modding-tutorial-evidence.md`).

`mods/card-borders` reads this file to decide which cards are purple. It is a
one-time research artifact: nothing in the build fetches it.

## Columns

| Column | Meaning |
| --- | --- |
| `fm_id` | The card's id in Forbidden Memories, 1-722. |
| `catalog_name` | The name in `notes/card-catalog.csv`, for auditing. |
| `passcode` | The in-game passcode, or `N/A` where the game stores none. |
| `matched_name` | The card name the lookup returned. Empty for rows resolved without a database lookup. |
| `frame_type` | `normal`, `effect`, `fusion`, `ritual`, `spell`, `trap`, `equip` or `none`. |
| `source` | How the row was resolved: `passcode`, `name`, `catalog-type` or `game-only`. |

## Source and method

Primary key is the passcode in the catalog, which is the official TCG
passcode and unique per card. 684 cards resolve that way; 21 more resolve by
an explicit TCG name where the game stores no passcode (Blue-Eyes Ultimate
Dragon and Meteor Black Dragon among them).

The remaining 17 rows are resolved without a lookup, and say so:

- `catalog-type` (15): the game's own type column says Magic, Trap, Ritual or
  Equip, so the card is not a monster and cannot be a Fusion Monster. Its
  `frame_type` follows that column (`spell`, `trap`, `ritual`, `equip`).
- `game-only` (2): Psycho-Puppet (715) and Mask of Shine & Dark (720) were
  never printed. Yugipedia files both under "video game cards with no
  OCG/TCG counterpart"; their `frame_type` is `none`.

Frame types come from the [YGOPRODeck](https://ygoprodeck.com/api-guide/) card
database API, retrieved 2026-12-03. `matched_name` is kept so every mapping
can be checked by eye. No card text, art or stats are copied; only the
printed frame type is used.

## Why "fusion result" is not "Fusion Monster"

The game's fusion table (`notes/research/fusion-and-drop-tables/`) lists the
result of each material pair. 122 of the 621 monsters appear as a fusion
result, but most of them were printed as ordinary Normal Monsters: Mystical
Elf, Summoned Skull, Blackland Fire Dragon, Celtic Guardian and 88 more. The
conversion fails in the other direction too: Blue-Eyes Ultimate Dragon (380),
Meteor Black Dragon (713) and Skull Knight (707) are printed Fusion Monsters
that the game does not reach through the fusion table.

So a card id from the fusion tables is not a color. Only the printed card is.

## Regenerating

```sh
python notes/research/card-types/fetch_frame_types.py
```

The script fetches the API and rewrites the CSV. It needs network access; it
is not run by the build, by CI, or by `python tools/agent/preflight.py`.
`tools/agent/tests/test_card_border_frames.py` checks the committed file
against the catalog offline.

If a future upstream merge edits `notes/card-catalog.csv`, the test fails on
the id set and the file must be regenerated. A changed *name* alone does not
invalidate a passcode resolution, but `catalog_name` would drift; regenerate
to keep the audit column true.
