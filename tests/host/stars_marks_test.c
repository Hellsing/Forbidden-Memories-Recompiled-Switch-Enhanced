/* The guardian star helper's marks (stars.h, notes/guardian-star-helper.md):
 * each of a card's two stars is judged by its own matchups against the
 * opponent's played monsters. Attack-position monsters decide the marks
 * while at least one of them is non-neutral; otherwise every monster
 * counts. The text keeps the name's own glyphs (two-byte ones included)
 * and appends one sign per mark. */
#include "pc/cards/stars.h"
#include "game/duel_card_layout.h"
#include "game/text_constants.h"

#include <assert.h>
#include <string.h>

static void expect_marks(Stars_Marks marks, int plus, int minus)
{
    assert(marks.plus == plus);
    assert(marks.minus == minus);
}

static void attack_position(void)
{
    /* Nor defense nor face down: attack. */
    assert(Stars_AttackPosition(0));
    assert(Stars_AttackPosition(DUEL_CARD_FLAG_OCCUPIED));
    assert(Stars_AttackPosition(DUEL_CARD_FLAG_USE_GUARDIAN_STAR_2));
    assert(Stars_AttackPosition(DUEL_CARD_FLAG_USED_THIS_TURN));

    /* Either one takes it out of attack position. */
    assert(!Stars_AttackPosition(DUEL_CARD_FLAG_DEFENSE_POSITION));
    assert(!Stars_AttackPosition(DUEL_CARD_FLAG_FACE_DOWN));
    assert(!Stars_AttackPosition(DUEL_CARD_FLAG_DEFENSE_POSITION | DUEL_CARD_FLAG_FACE_DOWN));
}

static void counting(void)
{
    static const unsigned char attack_all[] = {1, 1, 1, 1};
    static const unsigned char attack_first[] = {1, 0, 0, 0};
    static const unsigned char attack_first_two[] = {1, 1, 0, 0};
    static const unsigned char attack_none[] = {0, 0, 0, 0};
    static const int neutral[] = {0, 0, 0, 0};
    static const int wins[] = {1, 1, 1, 1};
    static const int losses[] = {-1, -1, -1, -1};
    static const int mixed[] = {1, -1, 1, -1};
    static const int one_win[] = {1, 0, 0, 0};
    static const int one_loss[] = {-1, 0, 0, 0};
    static const int attack_neutral[] = {0, 0, 1, -1};

    /* No monsters, or none that the star gains or loses against. */
    expect_marks(Stars_MarksCount(neutral, attack_all, 0), 0, 0);
    expect_marks(Stars_MarksCount(neutral, attack_all, 4), 0, 0);

    /* Every monster counts while no attack-position monster decides. */
    expect_marks(Stars_MarksCount(wins, attack_none, 4), 4, 0);
    expect_marks(Stars_MarksCount(losses, attack_none, 4), 0, 4);
    expect_marks(Stars_MarksCount(mixed, attack_none, 4), 2, 2);
    expect_marks(Stars_MarksCount(one_win, attack_none, 4), 1, 0);
    expect_marks(Stars_MarksCount(one_loss, attack_none, 4), 0, 1);

    /* A non-neutral attack-position monster makes the attack set decide:
     * a defense-position advantage or disadvantage is left out. */
    expect_marks(Stars_MarksCount(one_win, attack_first, 4), 1, 0);
    expect_marks(Stars_MarksCount(one_loss, attack_first, 4), 0, 1);
    expect_marks(Stars_MarksCount(mixed, attack_first_two, 4), 1, 1);

    /* Neutral attack-position monsters do not decide; all monsters count. */
    expect_marks(Stars_MarksCount(attack_neutral, attack_first_two, 4), 1, 1);

    /* A NULL attack array means the whole field decides. */
    expect_marks(Stars_MarksCount(wins, NULL, 4), 4, 0);
}

static void text(void)
{
    static const unsigned char mars[] = {'M', 'A', 'R', 'S', TEXT_STRING_TERMINATOR};
    static const unsigned char mars_plus[] = {'M', 'A', 'R', 'S', '+', '+', '+', TEXT_STRING_TERMINATOR};
    static const unsigned char mars_none[] = {'M', 'A', 'R', 'S', TEXT_STRING_TERMINATOR};
    static const unsigned char extended[] = {0xF0, 0xFF, 'A', TEXT_STRING_TERMINATOR};
    static const unsigned char extended_minus[] = {0xF0, 0xFF, 'A', '-', '-', TEXT_STRING_TERMINATOR};
    static const unsigned char empty[] = {TEXT_STRING_TERMINATOR};
    static const unsigned char empty_plus[] = {'+', '+', TEXT_STRING_TERMINATOR};
    unsigned char out[32];
    unsigned char small[7];

    /* The signs come after the name, and only the requested number. */
    assert(Stars_MarksText(mars, '+', 3, 12, out, (int)sizeof(out)));
    assert(!memcmp(out, mars_plus, sizeof(mars_plus)));
    assert(Stars_MarksText(mars, '-', 0, 12, out, (int)sizeof(out)));
    assert(!memcmp(out, mars_none, sizeof(mars_none)));

    /* A two-byte glyph's low byte may be 0xFF without ending the name. */
    assert(Stars_MarksText(extended, '-', 2, 12, out, (int)sizeof(out)));
    assert(!memcmp(out, extended_minus, sizeof(extended_minus)));

    /* An empty name is only the signs. */
    assert(Stars_MarksText(empty, '+', 2, 12, out, (int)sizeof(out)));
    assert(!memcmp(out, empty_plus, sizeof(empty_plus)));

    /* A name and its signs must fit the line's cells and the buffer. */
    assert(!Stars_MarksText(mars, '+', 3, 6, out, (int)sizeof(out)));
    assert(!Stars_MarksText(mars, '+', 3, 12, small, (int)sizeof(small)));

    /* A sign the game would read as a two-byte glyph (or the terminator)
     * and a negative count are refused. */
    assert(!Stars_MarksText(mars, 0xF0, 1, 12, out, (int)sizeof(out)));
    assert(!Stars_MarksText(mars, TEXT_STRING_TERMINATOR, 1, 12, out, (int)sizeof(out)));
    assert(!Stars_MarksText(mars, '+', -1, 12, out, (int)sizeof(out)));

    /* Missing arguments are refused, not read. */
    assert(!Stars_MarksText(NULL, '+', 1, 12, out, (int)sizeof(out)));
    assert(!Stars_MarksText(mars, '+', 1, 12, NULL, 32));
}

int main(void)
{
    attack_position();
    counting();
    text();
    return 0;
}
