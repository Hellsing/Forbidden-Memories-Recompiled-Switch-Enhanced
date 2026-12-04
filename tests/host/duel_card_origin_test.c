/* The rule Duel_SetupCardRecord applies to frame_origin when it stages a
 * card: a slot that still holds the same card keeps its origin, a slot that
 * changed cards starts from none, and a placement's pending origin (a fusion
 * it just completed) is applied after that and consumed once. The last part
 * is what the two-hand-card fusion path needs: its destination slot changes
 * cards, so clearing alone would throw the fusion's color away. */

#include <assert.h>

#include "game/duel_card_origin.h"

int main(void)
{
    u8 pending;

    /* A screen rebuilding the same field card keeps what it had. */
    assert(DuelCard_OriginAfterStaging(CARD_ORIGIN_RITUAL, 1, 0) ==
           CARD_ORIGIN_RITUAL);

    /* A slot that now holds another card does not keep a summon's origin. */
    assert(DuelCard_OriginAfterStaging(CARD_ORIGIN_FUSION, 0, 0) ==
           CARD_ORIGIN_NONE);

    /* The placement's answer outlives the id change and is consumed. */
    pending = CARD_ORIGIN_FUSION;
    assert(DuelCard_OriginAfterStaging(CARD_ORIGIN_NONE, 0, &pending) ==
           CARD_ORIGIN_FUSION);
    assert(pending == CARD_ORIGIN_NONE);

    /* A fusion result can be the card the slot already held; the pending
     * origin still wins, because the card was created by the fusion. */
    pending = CARD_ORIGIN_FUSION;
    assert(DuelCard_OriginAfterStaging(CARD_ORIGIN_NONE, 1, &pending) ==
           CARD_ORIGIN_FUSION);
    assert(pending == CARD_ORIGIN_NONE);

    /* No pending origin: the id rule is the whole answer. */
    pending = CARD_ORIGIN_NONE;
    assert(DuelCard_OriginAfterStaging(CARD_ORIGIN_RITUAL, 1, &pending) ==
           CARD_ORIGIN_RITUAL);
    assert(pending == CARD_ORIGIN_NONE);

    /* Only the first staging after the placement consumes it. A later
     * staging of the same card keeps the applied origin. */
    pending = CARD_ORIGIN_FUSION;
    assert(DuelCard_OriginAfterStaging(CARD_ORIGIN_NONE, 0, &pending) ==
           CARD_ORIGIN_FUSION);
    assert(DuelCard_OriginAfterStaging(CARD_ORIGIN_FUSION, 1, &pending) ==
           CARD_ORIGIN_FUSION);

    return 0;
}
