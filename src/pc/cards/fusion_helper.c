/* The static recomp's in-duel helper, adapted to native game records and
 * shared mod-aware rules. No fixed 722-card database or guest-pixel canvas. */
#include "fusion_helper.h"
#include "fusion.h"
#include "cards.h"
#include "rules.h"
#include "tables.h"
#include "pc/platform/settings.h"
#include "pc/platform/platform.h"
#include "pc/mods/events.h"
#include "pc/mods/hooks.h"
#include "pc/text/overlay_text.h"
#include "game/duel_card.h"
#include "game/duel_grid.h"
#include "game/duel_hand.h"
#include "game/duel_scene_state.h"
#include "game/duel_screen_tables.h"
#include "game/duel_card_checks.h"
#include "game/duel_scene_card_placement.h"
#include "game/duel_terrain_boost.h"
#include "game/display_object.h"
#include "game/duel_effect.h"
#include "game/duel_action_lock.h"
#include "game/duel_check_quit_input.h"
#define D_8009B360_AS_SIDE_ARRAY
#include "game/duel_side_state.h"
#include "game/view_state.h"
#include "game/screen_projection.h"
#include "psyq/libgte.h"
#include <stdio.h>
#include <string.h>

extern unsigned char D_8009B26C, D_8009B26E, D_8009B174;
/* func_800177C4.c has no header of its own: it projects the thirty card-slot
 * positions into D_800EA070 for the view the duel last set up
 * (duel_screen_tables.h). The field card is a 3D object, so its cell has no
 * hand-card coordinate to read. */
extern void func_800177C4(void);
static struct { int x, y, w, h; } viewport;
static struct {
    int visible, unsupported, picked, status;
    FusionLine target, route, current; /* the best; the way to it; the picks' own */
    int card_x[FUSION_HAND], card_y[FUSION_HAND];
    int field, field_record; /* the field monster used, or -1; its record */
    int field_x, field_y, field_z; /* its object's position, for the HUD signature */
    int camera[16];          /* the view fields and D_800FE148, for the signature */
    char name[256], field_name[256], current_name[256];
} view;

void FusionHelper_Viewport(int x, int y, int w, int h)
{ viewport.x = x; viewport.y = y; viewport.w = w; viewport.h = h; }

void FusionHelper_GetViewport(int *x, int *y, int *w, int *h)
{ *x = viewport.x; *y = viewport.y; *w = viewport.w; *h = viewport.h; }

static FusionCard card(int id)
{
    FusionCard result = {0};
    unsigned stats;
    if (!Cards_Valid(id)) return result;
    stats = (unsigned)gDuel_adwCardStats[id - 1];
    result.id = id;
    result.type = Cards_Type(id);
    result.attack = (int)(stats & CARD_STAT_VALUE_MASK) * CARD_STAT_SCALE;
    result.defense = (int)(stats >> CARD_STAT_DEFENSE_SHIFT & CARD_STAT_VALUE_MASK) * CARD_STAT_SCALE;
    result.terrain = Duel_GetTerrainBoost(result.type);
    return result;
}

/* Not the duel's own `D_801D5800 & 0xFFFF0000` bank arithmetic: clang can
 * fold that to 0 for the pinned symbol (it did in the Windows build, leaving
 * a blank name). Cards_NameUtf8 uses the bank's address. */
static void name(int id, char out[256])
{
    out[0] = 0;
    if (Cards_Valid(id) && Cards_NameUtf8(id, out, 256) && out[0]) return;
    if (Cards_Valid(id)) snprintf(out, 256, "Card %d", id);
}

/* What placement gives (duel_scene_card_placement.c): a mod's bonuses for
 * the equip and monster, kept where the 16-bit modifiers hold them. */
static void bonuses(int equipment, int monster, int modifier, int defense_modifier, int *attack, int *defense)
{
    int value, guard, had;
    int room = 2 * Tables_StatCapEither();
    Tables_EquipBoost(equipment, monster, &value, &guard);
    if (room > TABLES_LIMIT_STAT_MAX) room = TABLES_LIMIT_STAT_MAX;
    if (modifier + value > room) value = room - modifier;
    if (modifier + value < -room) value = -room - modifier;
    had = modifier + defense_modifier;
    if (had + guard > room) guard = room - had;
    if (had + guard < -room) guard = -room - had;
    if (defense_modifier + guard - value > TABLES_LIMIT_STAT_MAX) guard = TABLES_LIMIT_STAT_MAX - defense_modifier + value;
    if (defense_modifier + guard - value < -TABLES_LIMIT_STAT_MAX) guard = -TABLES_LIMIT_STAT_MAX - defense_modifier + value;
    *attack = value;
    *defense = guard;
}

static void update(void)
{
    static const FusionRules rules = {card, CardRules_Fusion, CardRules_Equip, NULL, bonuses};
    FusionCard hand[FUSION_HAND] = {{0}};
    FusionCard fields[FUSION_HAND] = {{0}};
    int field_records[FUSION_HAND] = {-1, -1, -1, -1, -1};
    int prefix[FUSION_HAND] = {-1, -1, -1, -1, -1};
    int slot, picked = 0, count = 0, field_count = 0, side = D_8009B1D5;
    memset(&view, 0, sizeof(view));
    view.field = view.field_record = -1;
    if (!Settings_Get(SET_FUSION_HELPER) || (D_8009B26C & 31) != 3 || D_8009B26E != 0x81 ||
        (gDuel_wSceneStateFlags & DUEL_SCENE_PHASE_MASK) != 4 ||
        (D_8009B174 & 15) != 1 || side > 1 || D_8009B360[side] >= 0 || gDuel_bEffectState ||
        gDuel_wCardEffectFlags || gDuel_bQuitDialogState) return;
    for (slot = 0; slot < FUSION_HAND; slot++) {
        const DuelHandSlot *pick = &D_800EA030[slot];
        const DisplayObject *object = (const DisplayObject *)pick->object;
        const DuelCardRecord *record;
        int index;
        if (!object) continue;
        /* The object's actual record also works for side 2 and moved hands. */
        index = object->field_6A;
        if (index < 0 || index >= DUEL_CARD_RECORD_COUNT) return;
        record = &D_801A7AD8[index];
        if (!Cards_Valid(record->card_id) || !(record->flags & DUEL_CARD_FLAG_OCCUPIED)) return;
        hand[slot] = (FusionCard){record->card_id, Cards_Type(record->card_id),
            record->attack, record->defense, record->stat_modifier, record->terrain_modifier,
            record->defense_modifier};
        view.card_x[slot] = (short)object->field_30.h.field_30;
        view.card_y[slot] = (short)object->field_30.h.field_32;
        count++;
        if (pick->child) {
            int order = pick->active_09;
            if (order < 1 || order > FUSION_HAND || prefix[order - 1] >= 0) return;
            prefix[order - 1] = slot;
            picked++;
        }
    }
    if (!count) return;
    for (slot = 0; slot < picked; slot++) if (prefix[slot] < 0) return;
    /* The monster row of this side's block (duel_check_ritual.c): the only
     * row hand cards are placed on, face-up or face-down. */
    for (slot = 0; slot < FUSION_HAND; slot++) {
        int index = D_800907D8[side * DUEL_FIELD_SIDE_GRID_SLOT_COUNT +
                               2 * DUEL_FIELD_ROW_SIZE + slot];
        const DuelCardRecord *record;
        if (index >= DUEL_CARD_RECORD_COUNT) continue;
        record = &D_801A7AD8[index];
        if (!(record->flags & DUEL_CARD_FLAG_OCCUPIED) || !Cards_Valid(record->card_id)) continue;
        fields[field_count] = (FusionCard){record->card_id, Cards_Type(record->card_id),
            record->attack, record->defense, record->stat_modifier, record->terrain_modifier,
            record->defense_modifier};
        field_records[field_count++] = index;
    }
    view.visible = 1;
    /* The badge's cell is projected from the view, not the card's own
     * transform: hash the view fields and the matrix they produce, so a
     * camera move (the hand-camera mod) redraws and the badge follows. */
    view.camera[0] = D_800F2848.projection;
    view.camera[1] = D_800F2848.field_00;
    view.camera[2] = D_800F2848.angle;
    view.camera[3] = D_800F2848.field_04;
    for (slot = 0; slot < 3; slot++) {
        int column;
        for (column = 0; column < 3; column++)
            view.camera[4 + slot * 3 + column] = D_800FE148.m[slot][column];
        view.camera[13 + slot] = D_800FE148.t[slot];
    }
    /* Arbitrary gameplay callbacks may consume RNG or write state. Never run
     * them while searching, and never claim data-only advice is exact. */
    view.unsupported = Mods_HasSubscribers(MEMORIES_EVENT_FUSION) || Mods_HasSubscribers(MEMORIES_EVENT_EQUIP) ||
        Hooks_IsHooked((const void *)Duel_CheckFusion) || Hooks_IsHooked((const void *)Duel_CheckEquip) ||
        Hooks_IsHooked((const void *)CardRules_Fusion) || Hooks_IsHooked((const void *)CardRules_Equip) ||
        Hooks_IsHooked((const void *)DuelScene_UpdateCardPlacement) || Hooks_IsHooked((const void *)Duel_GetTerrainBoost) ||
        Hooks_IsHooked((const void *)Duel_CalcCardStats);
    if (view.unsupported) return;
    {
        FusionLine ahead;
        Fusion_SetCaps(Tables_StatCap(0), Tables_StatCap(1));
        view.field = Fusion_Choose(&rules, hand, fields, field_count, 0, &view.target);
        if (view.field >= 0) {
            /* The duel's own order: the field card first, then the picks. */
            FusionCard materials[FUSION_MATERIALS];
            int order[FUSION_MATERIALS];
            int i;
            materials[0] = fields[view.field];
            memcpy(materials + 1, hand, sizeof(hand));
            order[0] = 0;
            for (i = 0; i < picked; i++) order[i + 1] = prefix[i] + 1;
            Fusion_Plan(&rules, materials, FUSION_MATERIALS, order, picked + 1, 0, &view.current, &ahead);
            view.status = Fusion_Toward(&rules, materials, FUSION_MATERIALS, order, picked + 1,
                                        view.target.card, &view.route);
            view.field_record = field_records[view.field];
            name(fields[view.field].id, view.field_name);
            {
                /* Read-only: the cell is a 3D object, projected only when the
                 * badge is drawn. Its position also feeds the HUD signature,
                 * so a moving card redraws the overlay. */
                const DisplayObject *object =
                    (const DisplayObject *)D_801A7AD8[view.field_record].object;
                view.field_x = object ? (short)object->field_30.h.field_30 : 0;
                view.field_y = object ? (short)object->field_30.h.field_32 : 0;
                /* The duel-effect overlays read this half as z (effect_17.c);
                 * it only feeds the signature here. */
                view.field_z = object ? (short)object->field_34.h.field_34 : 0;
            }
        } else {
            Fusion_Plan(&rules, hand, FUSION_HAND, prefix, picked, 0, &view.current, &ahead);
            view.status = Fusion_Toward(&rules, hand, FUSION_HAND, prefix, picked, view.target.card, &view.route);
        }
    }
    view.picked = picked;
    name(view.target.card.id, view.name);
    name(view.current.card.id, view.current_name);
}

unsigned FusionHelper_Signature(void)
{
    const unsigned char *bytes = (const unsigned char *)&view;
    unsigned hash = 2166136261u;
    size_t i;
    update();
    for (i = 0; i < sizeof(view); i++) hash = (hash ^ bytes[i]) * 16777619u;
    return view.visible ? hash : 0;
}

static void fill(MenuCanvas *canvas, int x, int y, int w, int h, uint32_t color, unsigned alpha)
{
    int row, col;
    for (row = y; row < y + h; row++)
        for (col = x; col < x + w; col++) OverlayText_Blend(canvas, col, row, color, alpha);
}

/* Game picture coordinates (320x240; 2D stays centred when widened) to window pixels. */
/* The field card's picture width is twice the 0x1A bias func_800177C4 applies
 * to a slot; a card-drawing mod may move the badge. */
enum { FIELD_BOX_LEFT = 13, FIELD_BOX_TOP = 24, HAND_CARD_WIDTH = 47, FIELD_CARD_WIDTH = 52 };
static int screen_x(int x)
{ return viewport.x + viewport.w / 2 + (x - 160) * viewport.w / (Platform_Widescreen() ? 426 : 320); }
static int screen_y(int y) { return viewport.y + y * viewport.h / 240; }

static void describe(char *out, size_t size, const char *label, const char *card_name, FusionCard card)
{
    if (card.type >= 20) snprintf(out, size, "%s%s   Spell / trap", label, card_name);
    else snprintf(out, size, "%s%s   ATK %d  DEF %d", label, card_name, Fusion_Attack(card), Fusion_Defense(card));
}

/* The field monster is a lettered, amber badge: a hand card's number is the
 * game's own pick number, so the two must not both read "1". */
#define FIELD_BADGE_COLOR 0xffc46bu
#define HAND_BADGE_COLOR 0xf2f6f8u

/* One pick-order badge, and the bounds it adds to the redraw. */
static void mark(MenuCanvas *canvas, int bx, int by, int size, int badge, const char *number, uint32_t color,
                 int *x, int *y, int *w, int *h)
{
    int right = *x + *w, bottom = *y + *h;
    if (!*w) { *x = bx; *y = by; right = bx; bottom = by; }
    fill(canvas, bx, by, size, size, 0x0b0f18u, 170);
    OverlayText_Draw(canvas, bx + (size - OverlayText_Width(number, badge)) / 2, by + size / 2,
                     bx + size, number, badge, color);
    if (bx < *x) *x = bx;
    if (by < *y) *y = by;
    if (bx + size > right) right = bx + size;
    if (by + size > bottom) bottom = by + size;
    *w = right - *x; *h = bottom - *y;
}

/* The projected top-left of a field card's slot, in picture pixels. The
 * projection is the game's own (func_800177C4); the screen distance is
 * restored. Rotation and translation are loaded from the game's own
 * D_800FE148, and the offset is left at (0,0) as its draw paths leave it;
 * the next draw sets its own. Only D_800EA070 survives. 0 for a bad record. */
static int field_cell(int record, ScreenPair *at)
{
    PSXLONG h;
    if (record < 0 || record >= DUEL_CARD_RECORD_COUNT) return 0;
    h = ReadGeomScreen();
    func_800177C4();
    *at = D_800EA070[record];
    SetGeomScreen(h);
    return 1;
}

/* The best card the hand, or the hand fused onto a field monster, can make
 * and its stats: white before a real choice is made, green when the picks
 * make it, red when they make anything else or cannot get there. Under it,
 * from two materials on, what going ahead now gives. */
void FusionHelper_Draw(MenuCanvas *canvas, int *x, int *y, int *w, int *h)
{
    char lines[2][512] = {"", ""};
    uint32_t color = 0xf2f6f8u;
    int i, rows = 1, font, badge, pad, row, width, height, margin, gap, materials;
    *x = *y = *w = *h = 0;
    update();
    if (!view.visible || viewport.w <= 0 || viewport.h <= 0) return;
    font = badge = viewport.h / 42 < 8 ? 8 : viewport.h / 42 > 40 ? 40 : viewport.h / 42;
    materials = view.picked + (view.field >= 0);
    if (view.unsupported)
        snprintf(lines[0], sizeof(lines[0]), "Fusion preview unavailable for custom rule code");
    else if (!view.target.count)
        snprintf(lines[0], sizeof(lines[0]), "No fusions");
    else {
        char label[256];
        if (view.field >= 0) snprintf(label, sizeof(label), "%s -> ", view.field_name);
        else label[0] = 0;
        describe(lines[0], sizeof(lines[0]), label, view.name, view.target.card);
        /* Green only when going ahead now gives it. Two or more materials
         * (the field monster counts as one) that give anything else, even on
         * the way, are red; so is a first pick that is not a material. */
        if (materials >= 2) color = view.status == 2 ? 0x8fd6a0u : 0xe8867cu;
        else if (materials && !view.status) color = 0xe8867cu;
        if (materials >= 2) describe(lines[rows++], sizeof(lines[1]), "Result: ", view.current_name, view.current.card);
    }
    if (lines[0][0]) {
        /* A see-through strip above the FIELD box (game lines 0-23),
         * left-aligned with it, clear of the zones and the hand. The font
         * shrinks until every row fits there. */
        margin = viewport.h / 240 > 1 ? viewport.h / 240 : 1;
        gap = screen_y(FIELD_BOX_TOP) - viewport.y - 2 * margin;
        if (font > gap * 4 / (rows * 5 + 2)) font = gap * 4 / (rows * 5 + 2);
        if (font < 8) font = 8;
        pad = font / 2;
        row = font + font / 4;
        width = OverlayText_Width(lines[0], font);
        if (rows > 1 && OverlayText_Width(lines[1], font) > width) width = OverlayText_Width(lines[1], font);
        width += 2 * pad;
        height = rows * row + font / 2;
        *x = screen_x(FIELD_BOX_LEFT);
        *y = viewport.y + margin + (gap - height) / 2;
        if (*y < viewport.y) *y = viewport.y;
        if (width > viewport.x + viewport.w - margin - *x) width = viewport.x + viewport.w - margin - *x;
        if (width <= 0) return;
        *w = width; *h = height;
        fill(canvas, *x, *y, width, height, 0x0b0f18u, 150);
        for (i = 0; i < rows; i++)
            OverlayText_Draw(canvas, *x + pad, *y + font / 4 + row * i + row / 2, *x + width - pad, lines[i], font,
                             i ? 0xc4ccd2u : color);
    }
    if (!view.unsupported && view.status == 1) {
        /* Pick-order badges in each hand card's top-right corner (the game's
         * own selection tags take the top-left one) while the card can still
         * be made. Picks made are skipped. The field monster is the first
         * material, so its cell gets an amber "F"; the hand cards keep the
         * game's own pick numbers (1..n), which its selection tags show. */
        int first = view.picked + (view.field >= 0);
        if (view.field >= 0) {
            ScreenPair at;
            if (field_cell(view.field_record, &at)) {
                int size = badge + badge / 2;
                mark(canvas, screen_x(at.x + FIELD_CARD_WIDTH - 3) - size, screen_y(at.y + 5),
                     size, badge, "F", FIELD_BADGE_COLOR, x, y, w, h);
            }
        }
        for (i = first; i < view.route.count; i++) {
            char number[8];
            int slot = view.route.slots[i] - (view.field >= 0), size = badge + badge / 2;
            int bx = screen_x(view.card_x[slot] + HAND_CARD_WIDTH - 3) - size;
            int by = screen_y(view.card_y[slot] + 5);
            /* Hand badges keep the game's own pick numbers (1..n), so they
             * agree with its selection tags on the same cards; the field's
             * letter cannot collide with them. */
            snprintf(number, sizeof(number), "%d", i + 1 - (view.field >= 0));
            mark(canvas, bx, by, size, badge, number, HAND_BADGE_COLOR, x, y, w, h);
        }
    }
    /* Bounds are consumed by the platform's partial upload/clear path. */
    if (*x < 0) { *w += *x; *x = 0; }
    if (*y < 0) { *h += *y; *y = 0; }
    if (*w > canvas->width - *x) *w = canvas->width - *x;
    if (*h > canvas->height - *y) *h = canvas->height - *y;
}
