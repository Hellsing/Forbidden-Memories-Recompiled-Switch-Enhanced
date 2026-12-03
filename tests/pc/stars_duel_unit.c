/* stars_duel.c for pc_stars_duel, in a unit of its own: game/duel_card.h's
 * offset asserts are a permerror to GCC when they are not constant
 * expressions, and the game units silence that with -w -fpermissive (see
 * tools/pc/build_game32.py). The card table lives here, where DuelCardRecord
 * is the real type; the test includes only stars.h and sets the table through
 * the two helpers below. */
#include <string.h>
#include "../../src/pc/cards/stars_duel.c"

DuelCardRecord D_801A7AD8[DUEL_CARD_RECORD_COUNT];

void StarsTest_SetCard(int record, int card_id, int flags)
{
    DuelCardRecord *card;
    if (record < 0 || record >= DUEL_CARD_RECORD_COUNT) return;
    card = &D_801A7AD8[record];
    memset(card, 0, sizeof(*card));
    card->card_id = (s16)card_id;
    card->flags = (u16)(flags | DUEL_CARD_FLAG_OCCUPIED);
}

void StarsTest_ClearField(void)
{
    memset(D_801A7AD8, 0, sizeof(D_801A7AD8));
}
