#ifndef YUGIOH_GAME_DUEL_CARD_ORIGIN_H
#define YUGIOH_GAME_DUEL_CARD_ORIGIN_H

#ifdef MEMORIES_PC
#include "../types.h"
#include "pc/cards/cards.h"

/* The origin a staged record carries after Duel_SetupCardRecord has written
 * its new card id. A slot that still holds the same card keeps its origin (a
 * screen rebuilding a field card); a slot that changed cards starts from none.
 * A placement's pending origin -- a fusion it just completed -- is applied on
 * top and consumed, even when the id did not change, because a fusion result
 * can be the card the slot already held. Applying it here, after the id is
 * written, is what keeps a re-staging from clearing what the fusion earned. */
static inline u8 DuelCard_OriginAfterStaging(u8 current, int same_card,
                                             u8 *pending)
{
    u8 origin = same_card ? current : (u8)CARD_ORIGIN_NONE;

    if (pending != 0 && *pending != CARD_ORIGIN_NONE) {
        origin = *pending;
        *pending = CARD_ORIGIN_NONE;
    }
    return origin;
}
#endif

#endif
