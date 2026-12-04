/* Guardian Stars in the duel (stars.h): which star a monster summoned now
 * takes, read off the duel's card records. Kept out of stars.c, which the
 * tests build without the game. */
#include "stars.h"
#include "game/card_constants.h"
#include "game/duel_card.h"
#include "game/duel_card_layout.h"
#include "game/duel_grid.h"

extern unsigned char D_8009B1D5;   /* the side whose turn it is */

static void stars_of(int card_id, int *first, int *second)
{
    unsigned stats = card_id >= 1 ? (unsigned)gDuel_adwCardStats[card_id - 1] : 0;
    *first = (int)((stats >> CARD_STAT_GUARDIAN_STAR_1_SHIFT) & CARD_STAT_GUARDIAN_STAR_MASK);
    *second = (int)((stats >> CARD_STAT_GUARDIAN_STAR_2_SHIFT) & CARD_STAT_GUARDIAN_STAR_MASK);
}

/* The opponent's played monsters, each with the star it showed and whether
 * it is in attack position (stars.h). The card records are laid out by row
 * (notes/duel-card-record.md, "Which row the two object collectors read"):
 * 0-4 the hand, 5-9 the monsters, 10-14 the spells and traps, so the
 * monster row starts at DUEL_FIELD_ROW_SIZE. A monster set face down still
 * has its star in the record, and the helper counts it: the choice is made
 * against what the opponent has played. The star read is the active one
 * (DUEL_CARD_FLAG_USE_GUARDIAN_STAR_2), the same func_80023144 puts in
 * D_8009B344 for the field bar, so it is the star the player can read there
 * even while the card back is shown. `attack` may be NULL. */
static int enemy_stars(int *enemy, unsigned char *attack)
{
    int slot, count = 0;
    int side = (D_8009B1D5 & 1) ^ 1;
    for (slot = 0; slot < DUEL_FIELD_ROW_SIZE; slot++) {
        const DuelCardRecord *record =
            &D_801A7AD8[side * DUEL_CARD_SIDE_RECORD_COUNT + DUEL_FIELD_ROW_SIZE + slot];
        unsigned stats;
        int a, b;
        if (!(record->flags & DUEL_CARD_FLAG_OCCUPIED)) continue;
        if (record->card_id < 1 || record->card_id > gCard_nCount) continue;
        stats = (unsigned)gDuel_adwCardStats[record->card_id - 1];
        /* A spell or trap is not a monster to face. */
        if (((stats >> CARD_STAT_TYPE_SHIFT) & CARD_STAT_TYPE_MASK) >= CARD_TYPE_MAGIC) continue;
        stars_of(record->card_id, &a, &b);
        if (attack) attack[count] = (unsigned char)Stars_AttackPosition(record->flags);
        enemy[count++] = (record->flags & DUEL_CARD_FLAG_USE_GUARDIAN_STAR_2) ? b : a;
    }
    return count;
}

int Stars_PickForCard(int card_id)
{
    int enemy[DUEL_FIELD_ROW_SIZE], count, first, second;
    stars_of(card_id, &first, &second);
    if (Stars_Single(first, second)) return 0;
    if (Stars_ChoiceMode() == STARS_CHOICE_ASK) return -1;
    count = enemy_stars(enemy, 0);
    return Stars_SummonChoice(first, second, enemy, count);
}

int Stars_FieldScore(int star)
{
    int enemy[DUEL_FIELD_ROW_SIZE], count;
    count = enemy_stars(enemy, 0);
    return Stars_NetScore(star, enemy, count);
}

int Stars_FieldBetter(int first, int second)
{
    int enemy[DUEL_FIELD_ROW_SIZE], count;
    count = enemy_stars(enemy, 0);
    return Stars_BetterStar(first, second, enemy, count);
}

Stars_Marks Stars_FieldMarks(int star)
{
    int enemy[DUEL_FIELD_ROW_SIZE], net[DUEL_FIELD_ROW_SIZE], count, i;
    unsigned char attack[DUEL_FIELD_ROW_SIZE];

    count = enemy_stars(enemy, attack);
    for (i = 0; i < count; i++)
        net[i] = Stars_Bonus(star, enemy[i]) - Stars_Bonus(enemy[i], star);
    return Stars_MarksCount(net, attack, count);
}

void Stars_CardStars(int card_id, int *first, int *second)
{
    stars_of(card_id, first, second);
}

int Stars_CardSingle(int card_id)
{
    int first, second;
    stars_of(card_id, &first, &second);
    return Stars_Single(first, second);
}

int Stars_NoStarCard(int card_id)
{
    unsigned stats;
    if (!Stars_NoStarUsed() || card_id < 1) return 0;
    stats = (unsigned)gDuel_adwCardStats[card_id - 1];
    return (int)((stats >> CARD_STAT_TYPE_SHIFT) & CARD_STAT_TYPE_MASK) < CARD_TYPE_MAGIC &&
           !((stats >> CARD_STAT_GUARDIAN_STAR_1_SHIFT) & CARD_STAT_GUARDIAN_STAR_MASK);
}
