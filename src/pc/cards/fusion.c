#include "fusion.h"
#include <string.h>

/* The duel's ATK and DEF caps (Duel_CalcCardStats): 9999 unless a mod's
 * "limits" moved them (Fusion_SetCaps). */
static int caps[2] = {9999, 9999};
void Fusion_SetCaps(int attack, int defense)
{
    caps[0] = attack;
    caps[1] = defense;
}
static int clamp(int value, int cap) { return value < 0 ? 0 : value > cap ? cap : value; }
int Fusion_Attack(FusionCard card) { return clamp(card.attack + card.modifier + card.terrain, caps[0]); }
int Fusion_Defense(FusionCard card)
{
    return clamp(card.defense + card.modifier + card.defense_modifier + card.terrain, caps[1]);
}

/* The bonus rule (the game's and the fusion helper's Tables_EquipBonus)
 * follows the equip's effect, as placement does; without one (the tests)
 * only Megamorph's own id gives 1000. */
static void equip(const FusionRules *rules, FusionCard equipment, FusionCard *monster)
{
    int attack, defense;
    if (rules->bonuses) {
        rules->bonuses(equipment.id, monster->id, monster->modifier, monster->defense_modifier, &attack, &defense);
    } else {
        attack = defense = rules->bonus ? rules->bonus(equipment.id, monster->id, monster->modifier)
                                        : equipment.id == 657 ? 1000 : 500;
    }
    monster->modifier += attack;
    monster->defense_modifier += defense - attack;
}

int Fusion_Step(const FusionRules *rules, FusionCard a, FusionCard b, FusionCard *out)
{
    int result = rules->fusion(a.id, b.id);
    if (result) {
        *out = rules->card(result); /* A new monster loses prior equip bonuses. */
        return out->id != 0;
    }
    if (rules->equip(b.id, a.id)) {
        *out = a;
        equip(rules, b, out);
        return 1;
    }
    if (rules->equip(a.id, b.id)) {
        *out = b;
        equip(rules, a, out);
        return 1;
    }
    /* Placement discards an incoming non-monster when a monster stands. */
    *out = a.type < 20 && b.type >= 20 ? a : b;
    return 0;
}

int Fusion_Rank(const FusionLine *a, const FusionLine *b, int defense)
{
    int av, bv;
    if (!a->count) return 0;
    if (!b->count) return 1;
    av = defense ? Fusion_Defense(a->card) : Fusion_Attack(a->card);
    bv = defense ? Fusion_Defense(b->card) : Fusion_Attack(b->card);
    if (av != bv) return av > bv;
    if (a->count != b->count) return a->count < b->count;
    av = defense ? Fusion_Attack(a->card) : Fusion_Defense(a->card);
    bv = defense ? Fusion_Attack(b->card) : Fusion_Defense(b->card);
    return av > bv;
}

static void search(const FusionRules *rules, const FusionCard *materials, int material_count,
                   FusionLine line, unsigned used, int defense, FusionLine *best)
{
    int slot;
    if (line.count == material_count) return;
    for (slot = 0; slot < material_count; slot++) {
        FusionLine next = line;
        int fused = 0;
        if ((used & (1u << slot)) || !materials[slot].id) continue;
        if (!line.count) next.card = materials[slot];
        else {
            fused = Fusion_Step(rules, line.card, materials[slot], &next.card);
            if (!fused) next.failed |= 1 << next.count;
        }
        next.slots[next.count++] = slot;
        if (next.count >= 2 && fused && next.card.type < 20 && Fusion_Rank(&next, best, defense)) *best = next;
        search(rules, materials, material_count, next, used | (1u << slot), defense, best);
    }
}

/* The line the player's picks make; 0 when a pick is invalid or repeated. */
static int begin(const FusionRules *rules, const FusionCard *materials, int material_count,
                 const int *prefix, int count, FusionLine *line, unsigned *used, int *fused)
{
    int i;
    memset(line, 0, sizeof(*line));
    *used = 0; *fused = 0;
    if (material_count < 0 || material_count > FUSION_MATERIALS || (!materials && material_count)) return 0;
    if (count < 0 || count > material_count || (count && !prefix)) return 0;
    for (i = 0; i < count; i++) {
        int slot = prefix[i];
        if (slot < 0 || slot >= material_count || (*used & (1u << slot)) || !materials[slot].id) return 0;
        if (!i) line->card = materials[slot];
        else {
            *fused = Fusion_Step(rules, line->card, materials[slot], &line->card);
            if (!*fused) line->failed |= 1 << i;
        }
        line->slots[line->count++] = slot;
        *used |= 1u << slot;
    }
    return 1;
}

void Fusion_Plan(const FusionRules *rules, const FusionCard materials[], int material_count,
                 const int *prefix, int count, int defense, FusionLine *selected, FusionLine *best)
{
    FusionLine line;
    unsigned used;
    int fused;
    memset(best, 0, sizeof(*best));
    if (!begin(rules, materials, material_count, prefix, count, &line, &used, &fused)) {
        memset(selected, 0, sizeof(*selected));
        return;
    }
    *selected = line;
    if (count >= 2 && fused && line.card.type < 20) *best = line;
    search(rules, materials, material_count, line, used, defense, best);
}

static int same(FusionCard a, FusionCard b)
{
    return a.id == b.id && Fusion_Attack(a) == Fusion_Attack(b) && Fusion_Defense(a) == Fusion_Defense(b);
}

static void toward(const FusionRules *rules, const FusionCard *materials, int material_count,
                   FusionLine line, unsigned used, FusionCard target, FusionLine *route)
{
    int slot;
    for (slot = 0; slot < material_count; slot++) {
        FusionLine next = line;
        if ((used & (1u << slot)) || !materials[slot].id) continue;
        if (next.count >= FUSION_MATERIALS) return;
        if (route->count && next.count + 1 >= route->count) return;
        if (!Fusion_Step(rules, line.card, materials[slot], &next.card)) continue;
        next.slots[next.count++] = slot;
        if (same(next.card, target)) *route = next;
        else toward(rules, materials, material_count, next, used | (1u << slot), target, route);
    }
}

int Fusion_Toward(const FusionRules *rules, const FusionCard materials[], int material_count,
                  const int *prefix, int count, FusionCard target, FusionLine *route)
{
    FusionLine line;
    unsigned used;
    int fused, slot;
    memset(route, 0, sizeof(*route));
    if (!target.id || !begin(rules, materials, material_count, prefix, count, &line, &used, &fused) ||
        line.failed) return 0;
    if (count >= 2 && fused && same(line.card, target)) { *route = line; return 2; }
    if (count) toward(rules, materials, material_count, line, used, target, route);
    else for (slot = 0; slot < material_count; slot++) {
        /* Nothing picked: any card can start the line. */
        FusionLine first = {0};
        if (!materials[slot].id) continue;
        first.card = materials[slot];
        first.slots[first.count++] = slot;
        toward(rules, materials, material_count, first, 1u << slot, target, route);
    }
    return route->count ? 1 : 0;
}

/* The ranked stat of a card, as Fusion_Rank reads it. */
static int ranked_stat(FusionCard card, int defense)
{
    return defense ? Fusion_Defense(card) : Fusion_Attack(card);
}

int Fusion_Choose(const FusionRules *rules, const FusionCard hand[FUSION_HAND],
                  const FusionCard field[FUSION_HAND], int field_count, int defense,
                  FusionLine *best)
{
    FusionLine chosen, candidate, selected;
    int index, used = -1;
    if (!hand) field_count = 0;
    if (field_count < 0) field_count = 0;
    if (field_count > FUSION_HAND) field_count = FUSION_HAND;
    Fusion_Plan(rules, hand, FUSION_HAND, NULL, 0, defense, &selected, &chosen);
    for (index = 0; index < field_count; index++) {
        FusionCard materials[FUSION_MATERIALS];
        /* The field monster is always material 0: the duel fuses onto it. */
        int prefix[1] = {0};
        if (!field[index].id || field[index].type >= 20) continue;
        materials[0] = field[index];
        memcpy(materials + 1, hand, sizeof(FusionCard) * FUSION_HAND);
        Fusion_Plan(rules, materials, FUSION_MATERIALS, prefix, 1, defense, &selected, &candidate);
        /* A deployed card is never traded down for a weaker one. This reads
         * the stats the planner models (printed, modifiers, terrain); active
         * monster-effect auras are not predicted. */
        if (!candidate.count || ranked_stat(candidate.card, defense) <= ranked_stat(field[index], defense)) continue;
        if (!Fusion_Rank(&candidate, &chosen, defense)) continue;
        chosen = candidate;
        used = index; /* First (leftmost) field monster keeps a full tie. */
    }
    *best = chosen;
    return used;
}
