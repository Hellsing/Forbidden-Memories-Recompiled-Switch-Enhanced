#ifndef MEMORIES_PC_FUSION_H
#define MEMORIES_PC_FUSION_H
/* Pure planner. Slots identify materials, including duplicates. A prefix is
 * the player's actual pick order. No query changes game state.
 *
 * The hand alone is five materials. A field monster makes a sixth and is
 * always the first: the duel fuses the marked hand cards onto it, so the
 * game's material list puts that card at index 0 (duel_scene_hand_actions.c)
 * and every later step consumes the previous result. */
#define FUSION_HAND 5
#define FUSION_MATERIALS 6
/* modifier goes to ATK and DEF; defense_modifier to DEF beyond it (an equip
 * whose DEF bonus differs, duel_card.h). */
typedef struct { int id, type, attack, defense, modifier, terrain, defense_modifier; } FusionCard;
typedef struct { FusionCard card; int count, slots[FUSION_MATERIALS], failed; } FusionLine;
typedef struct {
    FusionCard (*card)(int id);
    int (*fusion)(int a, int b);
    int (*equip)(int equipment, int monster);
    /* What `equipment` adds to `monster`, which already carries `modifier`.
     * NULL: the disc's +500 (+1000 for Megamorph, 657). */
    int (*bonus)(int equipment, int monster, int modifier);
    /* Both halves, over `bonus` when set: what `equipment` adds to ATK and
     * to DEF of a monster carrying `modifier` and `defense_modifier`. */
    void (*bonuses)(int equipment, int monster, int modifier, int defense_modifier, int *attack, int *defense);
} FusionRules;
int Fusion_Step(const FusionRules *, FusionCard first, FusionCard second, FusionCard *out);
int Fusion_Attack(FusionCard card);
int Fusion_Defense(FusionCard card);
/* The caps Fusion_Attack and Fusion_Defense clamp to (9999 each until set):
 * the duel's, which a mod's "limits" may move (tables.h). */
void Fusion_SetCaps(int attack, int defense);
/* Invalid/duplicate picks fail closed. Best ends in a successful combination;
 * ties consume fewer cards, then use the other stat, then leftmost order.
 * `materials` is the hand (FUSION_HAND) or a field monster followed by the
 * hand (FUSION_MATERIALS). A field line must start its prefix with material
 * 0; the planner does not infer which material is the field. */
void Fusion_Plan(const FusionRules *, const FusionCard materials[], int material_count,
                 const int *prefix, int count, int defense, FusionLine *selected, FusionLine *best);
/* Whether the picks so far head cleanly (no failed step) for `target`, as
 * Fusion_Plan's best: 2 when they make it now, 1 when more picks can (the
 * shortest such line in *route), 0 when they cannot. A field line must put
 * material 0 in the prefix. */
int Fusion_Toward(const FusionRules *, const FusionCard materials[], int material_count,
                  const int *prefix, int count, FusionCard target, FusionLine *route);
/* Whether line `a` ranks above `b`: the selected stat, then fewer materials,
 * then the other stat. An empty line ranks below every made one. */
int Fusion_Rank(const FusionLine *a, const FusionLine *b, int defense);
/* The best line over the hand alone or over the hand fused onto one of
 * `field`'s monsters. `hand` may be NULL (the empty line). A field line is
 * considered only when its result is strictly stronger on the ranked stat
 * than the monster's recorded stats, so a deployed card is never traded down
 * (active monster-effect auras are not predicted). `field_count` outside
 * 0..FUSION_HAND is clamped. Returns the field index used (-1 for the hand
 * alone); then best->slots index the field first and the hand slots after it. */
int Fusion_Choose(const FusionRules *, const FusionCard hand[FUSION_HAND],
                  const FusionCard field[FUSION_HAND], int field_count, int defense,
                  FusionLine *best);
#endif
