#ifndef YUGIOH_GAME_DUEL_CARD_ORIGIN_H
#define YUGIOH_GAME_DUEL_CARD_ORIGIN_H

#ifdef MEMORIES_PC
#include "../types.h"
#include "duel_card_layout.h"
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

/* A card lifted for a presentation -- a battle participant -- has not left
 * the field: its summon origin survives the temporary deactivation, because
 * the staging after the battle rebuilds the same card. A card that really
 * leaves the field loses it. */
static inline u8 DuelCard_OriginAfterDeactivate(u8 current, int leaves_field)
{
    return leaves_field ? (u8)CARD_ORIGIN_NONE : current;
}

/* The card record layout keeps each side's hand in records 0-4/15-19 and its
 * field rows in 5-14/20-29 (duel_card_layout.h, D_800907D8). A hand record at
 * rest draws its printed identity color; a field card draws by how it arrived. */
static inline int DuelCard_IsFieldSlot(int index)
{
    return index >= 0 && index % DUEL_CARD_SIDE_RECORD_COUNT >= 5;
}

/* The small 2D card (hand and flat field) uses the board color on a field
 * record, and on a hand record only while it carries the fusion animation's
 * origin. */
static inline int DuelCard_SmallUsesBoardColor(int index, int origin)
{
    return DuelCard_IsFieldSlot(index) || origin != CARD_ORIGIN_NONE;
}

/* A printed purple or blue frame is an identity a summon does not take away:
 * those two colors say what the card is (a Fusion or Ritual Monster), so the
 * hand, the card view and the board show it whatever summoned the card. */
static inline int DuelCard_PrintedSummonColor(int identity_color)
{
    return identity_color == CARD_FRAME_PURPLE ||
           identity_color == CARD_FRAME_RITUAL;
}

/* The priority every view shares: a printed purple/blue identity, then the
 * summon origin (dynamic_origins on and a monster), then the identity. */
static inline int DuelCard_SummonColor(int dynamic, int is_monster, int origin,
                                       int identity_color)
{
    if (DuelCard_PrintedSummonColor(identity_color)) {
        return identity_color;
    }
    if (dynamic && is_monster) {
        if (origin == CARD_ORIGIN_FUSION) {
            return CARD_FRAME_PURPLE;
        }
        if (origin == CARD_ORIGIN_RITUAL) {
            return CARD_FRAME_RITUAL;
        }
    }
    return identity_color;
}

/* The one rule every field card answers with, whatever built it: a printed
 * purple or blue identity first, then a summon origin, then the card's own
 * color, and a card with none keeps its kind's row. A card played from the
 * hand therefore keeps a printed purple or blue frame on the board; there is
 * no separate hand-play conversion. `type_color` is the row the card's kind
 * draws (cards.c type_frame_color). */
static inline int DuelCard_FieldFrameColor(int dynamic, int is_monster,
                                           int origin, int identity_color,
                                           int type_color)
{
    int identity = identity_color >= 0 ? identity_color : type_color;

    return DuelCard_SummonColor(dynamic, is_monster, origin, identity);
}

/* The large card view's color: a mod's style wins, then a printed purple/blue
 * identity, then a summon origin (dynamic_origins on and a monster), then the
 * card's identity color. */
static inline int DuelCard_ViewFrameColor(int style_color, int origin,
                                          int identity_color, int is_monster,
                                          int dynamic)
{
    if (style_color >= 0) {
        return style_color;
    }
    return DuelCard_SummonColor(dynamic, is_monster, origin, identity_color);
}
#endif

#endif
