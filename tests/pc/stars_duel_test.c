/* The Guardian star helper's view of the field (src/pc/cards/stars_duel.c):
 * which of two stars is the better one to summon against the opponent's
 * played monsters, read from the card record table's monster row, not from
 * the hand or the spell and trap row, and face-down monsters included
 * (notes/duel-card-record.md, "Which row the two object collectors read"). */
#include "../../src/pc/cards/stars.c"
#include "game/duel_card_layout.h"
#include <assert.h>
#include <stdarg.h>
#include <string.h>

int gCard_nCount = 8;
int gDuel_adwCardStats[8];
unsigned char D_8009B1D5;
static int notes;
static char last_note[512];
static int language;

/* tests/pc/stars_duel_unit.c, where DuelCardRecord is the real type. */
void StarsTest_SetCard(int record, int card_id, int flags);
void StarsTest_ClearField(void);

void Mods_Note(const char *id, const char *format, ...)
{
    va_list arguments;
    (void)id;
    va_start(arguments, format);
    vsnprintf(last_note, sizeof(last_note), format, arguments);
    va_end(arguments);
    fprintf(stderr, "note: %s\n", last_note);
    notes++;
}
int Mods_LoadedCount(void) { return 0; }
int Mods_Loaded(int index) { return index; }
int Mods_Active(int mod) { return mod >= 0; }
const char *Mods_Id(int mod) { (void)mod; return ""; }
const char *Mods_Directory(int mod) { (void)mod; return "."; }
const JsonValue *Mods_Manifest(int mod) { (void)mod; return NULL; }
int Paths_Contained(const char *relative) { return relative[0] != '/' && !strstr(relative, ".."); }
int Tables_StatCapEither(void) { return 9999; }
int Language_Current(void) { return language; }
const char *Language_Code(int which) { return which ? "fr" : "en-us"; }
uint32_t Glyphs_NextCharacter(const char **text) { return (unsigned char)*(*text)++; }
int Glyphs_Code(uint32_t character) { return character < 0x80 ? (int)character : -1; }

/* A card's stats: type and its two guardian stars. */
static void card(int id, int type, int first, int second)
{
    gDuel_adwCardStats[id - 1] = (int)(((unsigned)type << CARD_STAT_TYPE_SHIFT) |
                                       ((unsigned)first << CARD_STAT_GUARDIAN_STAR_1_SHIFT) |
                                       ((unsigned)second << CARD_STAT_GUARDIAN_STAR_2_SHIFT));
}

/* An occupied card record, with the flags a field card carries. */
static void occupy(int record, int id, int flags)
{
    StarsTest_SetCard(record, id, flags);
}

static void clear_field(void)
{
    StarsTest_ClearField();
}

static void best_choice(void)
{
    JsonDocument *document = Json_Parse("{\"guardian_stars\": {\"choice\": \"best\"}}", NULL, 0);
    assert(document);
    Stars_Clear();
    Stars_Add("test", Json_Root(document));
    Json_Free(document);
}

int main(void)
{
    /* 1 Mars/Saturn (the card being summoned), 2 Uranus, 3 a Spell (type
       past CARD_TYPE_MAGIC), 4 Sun/Uranus, 5 Jupiter. */
    card(1, CARD_TYPE_DRAGON, 1, 3);
    card(2, CARD_TYPE_DRAGON, 4, 0);
    card(3, CARD_TYPE_MAGIC, 4, 0);
    card(4, CARD_TYPE_DRAGON, 8, 4);
    card(5, CARD_TYPE_DRAGON, 2, 0);

    /* The opponent's hand is not the field: the old "best" read records
       0-4, which are the hand (side 0's here). A Uranus there would make
       Saturn the better star; with the monster row empty the first star
       wins instead. */
    clear_field();
    best_choice();
    D_8009B1D5 = 1;   /* side 1's turn: the opponent is side 0 */
    occupy(0, 2, 0);  /* side 0, hand slot 0 */
    assert(Stars_FieldScore(3) == 0);
    assert(Stars_PickForCard(1) == 0);

    /* The monster row (5-9 for side 0) is read: Uranus there is even for
       Mars and +1000 for Saturn (it beats it 500 and loses 500). */
    clear_field();
    occupy(5, 2, 0);
    assert(Stars_FieldScore(1) == 0);
    assert(Stars_FieldScore(3) == 1000);
    assert(Stars_FieldBetter(1, 3) == 3 && Stars_FieldBetter(3, 1) == 3);
    assert(Stars_PickForCard(1) == 1);

    /* The spell and trap row (10-14) is not: a Spell with a star in it is
       not a monster to face. */
    clear_field();
    occupy(10, 3, 0);
    assert(Stars_FieldScore(3) == 0);

    /* A face-down monster counts too: the choice is made against what the
       opponent has played, and the record still has its star. */
    clear_field();
    occupy(5, 2, DUEL_CARD_FLAG_FACE_DOWN);
    assert(Stars_FieldScore(3) == 1000);
    assert(Stars_FieldBetter(1, 3) == 3);
    /* "choice": "best" reads the same row: a face-down Uranus makes Saturn
       the better star. The old reader skipped it (and read the hand). */
    assert(Stars_PickForCard(1) == 1);
    /* A face-down monster using its second star is scored with that star,
       the active one the field bar shows. */
    clear_field();
    occupy(5, 4, DUEL_CARD_FLAG_FACE_DOWN | DUEL_CARD_FLAG_USE_GUARDIAN_STAR_2);
    assert(Stars_FieldScore(3) == 1000);   /* Uranus, not Sun */
    assert(Stars_FieldBetter(1, 3) == 3);
    assert(Stars_PickForCard(1) == 1);

    /* A monster's chosen star is the second once the record says so. */
    clear_field();
    occupy(5, 4, DUEL_CARD_FLAG_USE_GUARDIAN_STAR_2);
    assert(Stars_FieldScore(1) == 0);    /* Uranus against Mars: no cycle between them */
    assert(Stars_FieldScore(3) == 1000);
    occupy(5, 4, 0);                     /* its first, Sun (8): even for Saturn */
    assert(Stars_FieldScore(3) == 0);
    occupy(5, 5, 0);                     /* Jupiter (2): Saturn loses 1000 */
    assert(Stars_FieldScore(3) == -1000);

    /* Whose turn it is picks the side read: with side 0's turn, side 0's
       front row is the player's own and side 1's is read instead. */
    clear_field();
    occupy(5, 2, 0);
    D_8009B1D5 = 1;
    assert(Stars_FieldScore(3) == 1000);
    D_8009B1D5 = 0;
    assert(Stars_FieldScore(3) == 0);
    occupy(20, 2, 0);
    assert(Stars_FieldScore(3) == 1000);

    /* An empty field is even for every star. */
    clear_field();
    assert(Stars_FieldScore(1) == 0 && Stars_FieldScore(3) == 0 && Stars_FieldScore(8) == 0);
    assert(Stars_FieldBetter(1, 3) == 0);

    /* The mods' matchup table is the score's, as it is the duel's. */
    clear_field();
    {
        JsonDocument *document = Json_Parse("{\"guardian_stars\": {\"matchups\":"
                                            " [{\"attacker\": 1, \"defender\": 2, \"bonus\": 1000}]}}",
                                            NULL, 0);
        assert(document);
        Stars_Clear();
        Stars_Add("test", Json_Root(document));
        Json_Free(document);
    }
    D_8009B1D5 = 1;
    occupy(5, 5, 0);   /* Jupiter (2) */
    assert(Stars_FieldScore(1) == 1500);   /* 1000 attacking, -(-500) attacked */
    assert(Stars_FieldBetter(1, 3) == 1);

    /* The card's two stars, as the summon box draws them. */
    {
        int first, second;
        Stars_CardStars(1, &first, &second);
        assert(first == 1 && second == 3);
        Stars_CardStars(5, &first, &second);
        assert(first == 2 && second == 0);
    }

    /* Without "best" the summon asks, as the disc does. */
    Stars_Clear();
    clear_field();
    assert(Stars_PickForCard(1) == -1);
    assert(notes == 0);

    puts("stars_duel: ok");
    return 0;
}
