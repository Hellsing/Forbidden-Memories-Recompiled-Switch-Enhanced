/* The board's frame-color rule and the origin rule Duel_SetupCardRecord
 * applies when it stages a card: a slot that still holds the same card keeps
 * its origin, a slot that changed cards starts from none, and a placement's
 * pending origin (a fusion it just completed) is applied after that and
 * consumed once. The last part is what the two-hand-card fusion path needs:
 * its destination slot changes cards, so clearing alone would throw the
 * fusion's color away. DuelCard_FieldFrameColor is the one answer every field
 * builder gives: a printed purple or blue identity, else a summon origin, else
 * the identity color, else the kind's own row. */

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

    /* Records 0-4 and 15-19 are the two hands; 5-14 and 20-29 are the
     * field rows. Only a field card, or a hand record already carrying a
     * summon origin (the fusion animation), draws with the board's rule. */
    assert(DuelCard_IsFieldSlot(0) == 0);
    assert(DuelCard_IsFieldSlot(4) == 0);
    assert(DuelCard_IsFieldSlot(15) == 0);
    assert(DuelCard_IsFieldSlot(19) == 0);
    assert(DuelCard_IsFieldSlot(5) == 1);
    assert(DuelCard_IsFieldSlot(14) == 1);
    assert(DuelCard_IsFieldSlot(20) == 1);
    assert(DuelCard_IsFieldSlot(29) == 1);

    assert(DuelCard_SmallUsesBoardColor(0, CARD_ORIGIN_NONE) == 0);
    assert(DuelCard_SmallUsesBoardColor(19, CARD_ORIGIN_NONE) == 0);
    assert(DuelCard_SmallUsesBoardColor(5, CARD_ORIGIN_NONE) == 1);
    assert(DuelCard_SmallUsesBoardColor(0, CARD_ORIGIN_FUSION) == 1);
    assert(DuelCard_SmallUsesBoardColor(19, CARD_ORIGIN_RITUAL) == 1);

    /* The large card view: a mod's style wins, then a printed purple/blue
     * identity, then the summon origin, then the card's printed identity
     * color. A non-monster keeps its kind's color, and dynamic_origins off
     * disables the origin colors. */
    assert(DuelCard_ViewFrameColor(
               CARD_FRAME_ORANGE, CARD_ORIGIN_FUSION, CARD_FRAME_MONSTER, 1,
               1) == CARD_FRAME_ORANGE);
    assert(DuelCard_ViewFrameColor(
               -1, CARD_ORIGIN_FUSION, CARD_FRAME_MONSTER, 1, 1) ==
           CARD_FRAME_PURPLE);
    assert(DuelCard_ViewFrameColor(
               -1, CARD_ORIGIN_RITUAL, CARD_FRAME_MONSTER, 1, 1) ==
           CARD_FRAME_RITUAL);
    assert(DuelCard_ViewFrameColor(
               -1, CARD_ORIGIN_FUSION, CARD_FRAME_MONSTER, 1, 0) ==
           CARD_FRAME_MONSTER);
    assert(DuelCard_ViewFrameColor(
               -1, CARD_ORIGIN_FUSION, CARD_FRAME_MAGIC, 0, 1) ==
           CARD_FRAME_MAGIC);
    assert(DuelCard_ViewFrameColor(
               -1, CARD_ORIGIN_NONE, CARD_FRAME_PURPLE, 1, 1) ==
           CARD_FRAME_PURPLE);

    /* A battle lift is a presentation deactivation, not a field departure:
     * the record keeps its summon origin, and the staging after the battle
     * finds the same card and keeps it. A card that leaves the field does
     * lose it. */
    assert(DuelCard_OriginAfterDeactivate(CARD_ORIGIN_FUSION, 0) ==
           CARD_ORIGIN_FUSION);
    assert(DuelCard_OriginAfterDeactivate(CARD_ORIGIN_RITUAL, 0) ==
           CARD_ORIGIN_RITUAL);
    assert(DuelCard_OriginAfterDeactivate(CARD_ORIGIN_FUSION, 1) ==
           CARD_ORIGIN_NONE);
    assert(DuelCard_OriginAfterDeactivate(CARD_ORIGIN_NONE, 1) ==
           CARD_ORIGIN_NONE);
    assert(DuelCard_OriginAfterStaging(
               DuelCard_OriginAfterDeactivate(CARD_ORIGIN_FUSION, 0), 1, 0) ==
           CARD_ORIGIN_FUSION);

    /* The board's one rule (duel_card_origin.h DuelCard_FieldFrameColor): a
     * printed purple or blue identity first, then a fusion or ritual origin
     * while dynamic_origins is on and the card is a monster, then the identity
     * color, then the kind's row. */
    assert(DuelCard_FieldFrameColor(1, 1, CARD_ORIGIN_FUSION,
                                    CARD_FRAME_MONSTER, CARD_FRAME_MONSTER) ==
           CARD_FRAME_PURPLE);
    assert(DuelCard_FieldFrameColor(1, 1, CARD_ORIGIN_RITUAL, -1,
                                    CARD_FRAME_MONSTER) ==
           CARD_FRAME_RITUAL);

    /* A printed purple or blue frame says what the card is, so a summon does
     * not repaint it: a blue Ritual Monster fusion-summoned stays blue, a
     * purple Fusion Monster ritual-summoned stays purple. */
    assert(DuelCard_FieldFrameColor(1, 1, CARD_ORIGIN_FUSION, CARD_FRAME_RITUAL,
                                    CARD_FRAME_MONSTER) ==
           CARD_FRAME_RITUAL);
    assert(DuelCard_FieldFrameColor(1, 1, CARD_ORIGIN_RITUAL, CARD_FRAME_PURPLE,
                                    CARD_FRAME_MONSTER) ==
           CARD_FRAME_PURPLE);

    /* Any other identity still lets the origin show: an orange effect
     * monster fusion-summoned is purple, not orange. */
    assert(DuelCard_FieldFrameColor(1, 1, CARD_ORIGIN_FUSION, CARD_FRAME_ORANGE,
                                    CARD_FRAME_MONSTER) ==
           CARD_FRAME_PURPLE);

    /* A Ritual Spell's blue is its kind's row, not a printed summon color;
     * a non-monster has no origin anyway, so the value is the same either
     * way and the branch is harmless. */
    assert(DuelCard_FieldFrameColor(1, 0, CARD_ORIGIN_FUSION, -1,
                                    CARD_FRAME_RITUAL) ==
           CARD_FRAME_RITUAL);

    /* A printed Fusion Monster played from the hand keeps its identity color
     * on the board: there is no hand-play conversion to the type's color. */
    assert(DuelCard_FieldFrameColor(1, 1, CARD_ORIGIN_NONE, CARD_FRAME_PURPLE,
                                    CARD_FRAME_MONSTER) ==
           CARD_FRAME_PURPLE);
    assert(DuelCard_FieldFrameColor(1, 1, CARD_ORIGIN_NONE, CARD_FRAME_RITUAL,
                                    CARD_FRAME_MONSTER) ==
           CARD_FRAME_RITUAL);

    /* A card with no identity color keeps its kind's row. */
    assert(DuelCard_FieldFrameColor(1, 1, CARD_ORIGIN_NONE, -1,
                                    CARD_FRAME_MONSTER) ==
           CARD_FRAME_MONSTER);
    assert(DuelCard_FieldFrameColor(1, 0, CARD_ORIGIN_NONE, -1,
                                    CARD_FRAME_MAGIC) ==
           CARD_FRAME_MAGIC);

    /* dynamic_origins off: the origin is not a color, so the identity stands
     * even on a fusion-summoned monster. */
    assert(DuelCard_FieldFrameColor(0, 1, CARD_ORIGIN_FUSION, -1,
                                    CARD_FRAME_MONSTER) ==
           CARD_FRAME_MONSTER);
    assert(DuelCard_FieldFrameColor(0, 1, CARD_ORIGIN_FUSION,
                                    CARD_FRAME_ORANGE, CARD_FRAME_MONSTER) ==
           CARD_FRAME_ORANGE);

    /* A Spell or Trap stays its kind, even when a fusion produced it: the
     * disc's own rule that only a monster carries a summon's color. */
    assert(DuelCard_FieldFrameColor(1, 0, CARD_ORIGIN_FUSION, -1,
                                    CARD_FRAME_MAGIC) ==
           CARD_FRAME_MAGIC);
    assert(DuelCard_FieldFrameColor(1, 0, CARD_ORIGIN_RITUAL, -1,
                                    CARD_FRAME_TRAP) ==
           CARD_FRAME_TRAP);

    /* A non-monster never takes a summon's color; the printed purple identity
     * would keep this card purple on a monster too. */
    assert(DuelCard_FieldFrameColor(1, 0, CARD_ORIGIN_FUSION, CARD_FRAME_PURPLE,
                                    CARD_FRAME_MAGIC) ==
           CARD_FRAME_PURPLE);

    /* The large card view shares that priority: a printed purple/blue identity
     * outranks the origin there too, so the field and the card view agree. */
    assert(DuelCard_ViewFrameColor(-1, CARD_ORIGIN_FUSION, CARD_FRAME_RITUAL, 1,
                                   1) == CARD_FRAME_RITUAL);
    assert(DuelCard_ViewFrameColor(-1, CARD_ORIGIN_RITUAL, CARD_FRAME_PURPLE, 1,
                                   1) == CARD_FRAME_PURPLE);
    assert(DuelCard_ViewFrameColor(-1, CARD_ORIGIN_FUSION, CARD_FRAME_PURPLE, 1,
                                   1) == CARD_FRAME_PURPLE);
    assert(DuelCard_ViewFrameColor(-1, CARD_ORIGIN_FUSION, CARD_FRAME_MONSTER, 1,
                                   1) == CARD_FRAME_PURPLE);

    return 0;
}
