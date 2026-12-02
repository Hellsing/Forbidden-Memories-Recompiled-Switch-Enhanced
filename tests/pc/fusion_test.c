#include "pc/cards/fusion.h"
#include <assert.h>
#include <stdio.h>
#include <string.h>

static FusionCard cards[801];
static int recipes[801][801];
static FusionCard card(int id) { return cards[id]; }
static int fusion(int a, int b) { return recipes[a][b]; }
static int equip(int e, int m) { return (e == 657 || e == 301 || e == 800) && cards[m].type < 20 ? m : 0; }
static const FusionRules rules = {card, fusion, equip, NULL, NULL};
/* A mod's "bonus": card 800 gives +1000, kept under +2000 in all. */
static int bonus(int e, int m, int modifier)
{
    int value = e == 800 ? 1000 : e == 657 ? 1000 : 500;
    (void)m;
    return modifier + value > 2000 ? 2000 - modifier : value;
}
static const FusionRules modded = {card, fusion, equip, bonus, NULL};
/* Both halves: card 301 gives +200 ATK and +1500 DEF. */
static void bonuses(int e, int m, int modifier, int defense_modifier, int *attack, int *defense)
{
    (void)m; (void)modifier; (void)defense_modifier;
    *attack = e == 301 ? 200 : e == 657 ? 1000 : 500;
    *defense = e == 301 ? 1500 : *attack;
}
static const FusionRules split = {card, fusion, equip, bonus, bonuses};
static void recipe(int a, int b, int r) { recipes[a][b] = recipes[b][a] = r; }
static void init(void)
{
    int i;
    memset(recipes, 0, sizeof(recipes));
    for (i = 1; i <= 800; i++) cards[i] = (FusionCard){i, 0, 1000, 1000, 0, 0, 0};
    cards[657].type = cards[301].type = cards[800].type = 23;
}

int main(void)
{
    FusionCard hand[5], field[5], materials[FUSION_MATERIALS], out;
    FusionLine selected, best, route;
    int pick[] = {4, 0, 2, 1, 3};
    int order[FUSION_MATERIALS] = {0};
    init();
    recipe(1, 2, 723); recipe(723, 3, 724);
    cards[723].attack = 2000; cards[724].attack = 3000;
    hand[0] = card(1); hand[1] = card(2); hand[2] = card(3); hand[3] = card(657); hand[4] = card(301);
    Fusion_Plan(&rules, hand, FUSION_HAND, NULL, 0, 0, &selected, &best);
    assert(!selected.count && best.card.id == 724 && best.count == 5);
    assert(Fusion_Attack(best.card) == 4500);
    /* Equip before fusion is discarded; equips afterwards accumulate. */
    assert(Fusion_Step(&rules, card(1), card(657), &out) && Fusion_Attack(out) == 2000);
    assert(Fusion_Step(&rules, out, card(2), &out) && Fusion_Attack(out) == 2000);
    assert(Fusion_Step(&rules, card(301), out, &out) && Fusion_Attack(out) == 2500);
    /* A mod copy of Megamorph is +500: placement uses the actual card id. */
    assert(Fusion_Step(&rules, out, card(800), &out) && Fusion_Attack(out) == 3000);
    /* Failed spell/monster combinations keep the monster in either order;
     * two failed monsters or two failed spells leave the incoming card. */
    cards[300].type = 20;
    assert(!Fusion_Step(&rules, card(1), card(300), &out) && out.id == 1);
    assert(!Fusion_Step(&rules, card(300), card(1), &out) && out.id == 1);
    assert(!Fusion_Step(&rules, card(1), card(3), &out) && out.id == 3);
    assert(!Fusion_Step(&rules, card(300), card(301), &out) && out.id == 301);
    /* Zero printed stats still receive modifiers, negatives clamp to zero. */
    cards[1].attack = 0; cards[1].defense = 9800; cards[1].terrain = -500;
    assert(Fusion_Step(&rules, card(1), card(657), &out));
    assert(Fusion_Attack(out) == 500 && Fusion_Defense(out) == 9999);
    out.modifier = -1000; assert(Fusion_Attack(out) == 0);
    /* A mod's "limits" move the caps: DEF may then pass 9999. */
    out.modifier = 12000;
    Fusion_SetCaps(30000, 15000);
    assert(Fusion_Attack(out) == 11500 && Fusion_Defense(out) == 15000);
    Fusion_SetCaps(9999, 9999);
    assert(Fusion_Attack(out) == 9999 && Fusion_Defense(out) == 9999);
    out.modifier = -1000;
    /* Real pick order, failed step replaces carry, incoming live stats stay. */
    Fusion_Plan(&rules, hand, FUSION_HAND, pick, 3, 0, &selected, &best);
    assert(selected.card.id == 3 && selected.failed == 4);
    assert(best.slots[0] == 4 && best.slots[1] == 0 && best.slots[2] == 2);
    /* A bad committed prefix may be discarded to reach a later fusion. */
    init(); recipe(2, 3, 724); cards[724].attack = 3500;
    hand[0] = card(1); hand[1] = card(2); hand[2] = card(3); hand[3] = (FusionCard){0}; hand[4] = (FusionCard){0};
    pick[0] = 0;
    Fusion_Plan(&rules, hand, FUSION_HAND, pick, 1, 0, &selected, &best);
    assert(best.count == 3 && best.slots[0] == 0 && best.card.id == 724 && best.failed == 2);
    Fusion_Plan(&rules, hand, FUSION_HAND, NULL, 0, 0, &selected, &best);
    assert(best.count == 2); /* Never recommend the unnecessary discard. */
    /* Non-fusing high-stat card is not called a fusion. */
    hand[0].attack = 9999;
    Fusion_Plan(&rules, hand, FUSION_HAND, NULL, 0, 0, &selected, &best);
    assert(best.card.id == 724);
    /* Two identical cards are distinct slots; one cannot be used twice. */
    init(); recipe(1, 1, 723); cards[723].attack = 4000;
    memset(hand, 0, sizeof(hand)); hand[0] = card(1);
    Fusion_Plan(&rules, hand, FUSION_HAND, NULL, 0, 0, &selected, &best); assert(!best.count);
    hand[4] = card(1);
    Fusion_Plan(&rules, hand, FUSION_HAND, NULL, 0, 0, &selected, &best);
    assert(best.count == 2 && best.slots[0] == 0 && best.slots[1] == 4);
    /* Ranking DEF changes the winner, with deterministic minimal materials. */
    recipe(1, 2, 724); cards[724].defense = 4500; hand[2] = card(2);
    Fusion_Plan(&rules, hand, FUSION_HAND, NULL, 0, 1, &selected, &best);
    assert(best.card.id == 724 && best.count == 2);
    /* Malformed selection is rejected; spells are never ranked as monsters. */
    pick[0] = pick[1] = 4;
    Fusion_Plan(&rules, hand, FUSION_HAND, pick, 2, 0, &selected, &best); assert(!selected.count && !best.count);
    pick[0] = 5;
    Fusion_Plan(&rules, hand, FUSION_HAND, pick, 1, 0, &selected, &best); assert(!selected.count && !best.count);
    recipe(1, 1, 301); recipe(1, 2, 301);
    Fusion_Plan(&rules, hand, FUSION_HAND, NULL, 0, 0, &selected, &best);
    assert(!best.count || best.card.type < 20);
    /* Toward the target: white on the way, green when made, red when a pick
     * leaves the clean route, and either order of a pair counts. */
    init(); recipe(1, 2, 723); recipe(723, 3, 724);
    cards[723].attack = 2000; cards[724].attack = 3000;
    memset(hand, 0, sizeof(hand)); hand[0] = card(1); hand[1] = card(2); hand[2] = card(3); hand[3] = card(4);
    Fusion_Plan(&rules, hand, FUSION_HAND, NULL, 0, 0, &selected, &best);
    assert(best.card.id == 724);
    assert(Fusion_Toward(&rules, hand, FUSION_HAND, NULL, 0, best.card, &route) == 1 && route.count == 3);
    pick[0] = 1; pick[1] = 0; pick[2] = 2;
    assert(Fusion_Toward(&rules, hand, FUSION_HAND, pick, 1, best.card, &route) == 1 && route.slots[1] == 0);
    assert(Fusion_Toward(&rules, hand, FUSION_HAND, pick, 2, best.card, &route) == 1 && route.slots[2] == 2);
    assert(Fusion_Toward(&rules, hand, FUSION_HAND, pick, 3, best.card, &route) == 2);
    pick[0] = 3;
    assert(!Fusion_Toward(&rules, hand, FUSION_HAND, pick, 1, best.card, &route));  /* not a material */
    pick[0] = 0; pick[1] = 2;
    assert(!Fusion_Toward(&rules, hand, FUSION_HAND, pick, 2, best.card, &route));  /* failed step */
    /* An equip target is the monster with its bonus, not the bare monster. */
    init(); memset(hand, 0, sizeof(hand)); hand[0] = card(1); hand[1] = card(657);
    Fusion_Plan(&rules, hand, FUSION_HAND, NULL, 0, 0, &selected, &best);
    assert(best.card.id == 1 && Fusion_Attack(best.card) == 2000);
    pick[0] = 0;
    assert(Fusion_Toward(&rules, hand, FUSION_HAND, pick, 1, best.card, &route) == 1);
    pick[1] = 1;
    assert(Fusion_Toward(&rules, hand, FUSION_HAND, pick, 2, best.card, &route) == 2);
    /* A mod's bonus for an equip is what the planner adds, either order. */
    assert(Fusion_Step(&modded, card(1), card(800), &out) && Fusion_Attack(out) == 2000);
    assert(Fusion_Step(&modded, card(800), card(1), &out) && Fusion_Attack(out) == 2000);
    assert(Fusion_Step(&modded, out, card(657), &out) && out.modifier == 2000);
    init(); hand[0] = card(1); hand[1] = card(800); hand[2] = hand[3] = hand[4] = (FusionCard){0};
    Fusion_Plan(&modded, hand, FUSION_HAND, NULL, 0, 0, &selected, &best);
    assert(best.card.id == 1 && Fusion_Attack(best.card) == 2000);
    /* An equip with its own DEF bonus: DEF's part past ATK's is kept apart,
     * and a second equip adds to both. */
    assert(Fusion_Step(&split, card(1), card(301), &out) && Fusion_Attack(out) == 1200 && Fusion_Defense(out) == 2500);
    assert(out.modifier == 200 && out.defense_modifier == 1300);
    assert(Fusion_Step(&split, out, card(657), &out) && Fusion_Attack(out) == 2200 && Fusion_Defense(out) == 3500);
    hand[0] = card(1); hand[1] = card(301); hand[2] = hand[3] = hand[4] = (FusionCard){0};
    Fusion_Plan(&split, hand, FUSION_HAND, NULL, 0, 1, &selected, &best);
    assert(best.card.id == 1 && Fusion_Defense(best.card) == 2500);
    /* A field monster is material 0, always before the hand, and its line
     * must be a real upgrade of the card it would replace. */
    init(); recipe(1, 2, 723); cards[723].attack = 2000;
    recipe(10, 2, 724); cards[724].attack = 3000; cards[10].attack = 1500;
    memset(hand, 0, sizeof(hand)); hand[0] = card(1); hand[1] = card(2);
    memset(field, 0, sizeof(field)); field[0] = card(10);
    assert(Fusion_Choose(&rules, hand, field, 1, 0, &best) == 0);
    assert(best.card.id == 724 && best.count == 2 && best.slots[0] == 0 && best.slots[1] == 2);
    materials[0] = field[0];
    memcpy(materials + 1, hand, sizeof(hand));
    memset(order, 0, sizeof(order));
    assert(Fusion_Toward(&rules, materials, FUSION_MATERIALS, order, 1, best.card, &route) == 1);
    assert(route.count == 2 && route.slots[0] == 0 && route.slots[1] == 2);
    order[1] = 2;
    assert(Fusion_Toward(&rules, materials, FUSION_MATERIALS, order, 2, best.card, &route) == 2);
    /* A weaker result than the deployed monster is not recommended. */
    init(); recipe(1, 2, 723); cards[723].attack = 2000;
    recipe(11, 2, 724); cards[724].attack = 3000; cards[11].attack = 4000;
    hand[0] = card(1); hand[1] = card(2); field[0] = card(11);
    assert(Fusion_Choose(&rules, hand, field, 1, 0, &best) == -1 && best.card.id == 723);
    /* A full tie keeps the hand-only line. */
    init(); recipe(1, 2, 723); cards[723].attack = 2000;
    recipe(12, 2, 724); cards[724].attack = 2000; cards[12].attack = 1000;
    hand[0] = card(1); hand[1] = card(2); field[0] = card(12);
    assert(Fusion_Choose(&rules, hand, field, 1, 0, &best) == -1 && best.card.id == 723);
    /* Equal field lines keep the leftmost monster. */
    init(); recipe(13, 2, 724); cards[724].attack = 3000;
    cards[13].attack = cards[14].attack = 1000;
    field[0] = card(13); field[1] = card(14);
    memset(hand, 0, sizeof(hand)); hand[1] = card(2);
    assert(Fusion_Choose(&rules, hand, field, 2, 0, &best) == 0 && best.card.id == 724);
    /* The upgrade check follows the ranked stat. */
    init(); recipe(1, 2, 723); cards[723].attack = 2000;
    recipe(15, 2, 726); cards[726].attack = 1000; cards[726].defense = 4000;
    cards[15].attack = cards[15].defense = 3000;
    hand[0] = card(1); hand[1] = card(2); field[0] = card(15);
    assert(Fusion_Choose(&rules, hand, field, 1, 1, &best) == 0 && best.card.id == 726);
    assert(Fusion_Choose(&rules, hand, field, 1, 0, &best) == -1 && best.card.id == 723);
    /* All six materials: the field monster plus five hand cards. */
    init();
    recipe(20, 1, 721); recipe(721, 2, 722); recipe(722, 3, 723);
    recipe(723, 4, 724); recipe(724, 5, 725);
    cards[721].attack = 2000; cards[722].attack = 3000; cards[723].attack = 4000;
    cards[724].attack = 5000; cards[725].attack = 6000;
    hand[0] = card(1); hand[1] = card(2); hand[2] = card(3); hand[3] = card(4); hand[4] = card(5);
    field[0] = card(20);
    assert(Fusion_Choose(&rules, hand, field, 1, 0, &best) == 0);
    assert(best.count == FUSION_MATERIALS && best.card.id == 725);
    assert(best.slots[0] == 0 && best.slots[1] == 1 && best.slots[5] == 5);
    /* A missing hand is the empty line; an oversized field count is clamped. */
    assert(Fusion_Choose(&rules, NULL, field, 1, 0, &best) == -1 && !best.count);
    field[1] = (FusionCard){0};
    assert(Fusion_Choose(&rules, hand, field, FUSION_HAND + 1, 0, &best) == 0 && best.card.id == 725);
    /* A material count past the maximum is rejected, not read. */
    Fusion_Plan(&rules, hand, FUSION_MATERIALS + 1, NULL, 0, 0, &selected, &best);
    assert(!selected.count && !best.count);
    puts("fusion planner: passed");
    return 0;
}
