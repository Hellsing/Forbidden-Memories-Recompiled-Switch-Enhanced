/* The guardian star helper's marks (stars.h, notes/guardian-star-helper.md).
 *
 * Each of a card's two stars is judged by its own matchups against the
 * opponent's played monsters. Attack-position monsters decide the marks
 * while at least one of them is non-neutral; otherwise every monster counts.
 * One plus per advantage, one minus per disadvantage; the caller shows the
 * pluses (green) before the minuses (red). */
#include "stars.h"
#include "game/duel_card_layout.h"
#include "game/text_constants.h"

int Stars_AttackPosition(unsigned short flags)
{
    return (flags & (DUEL_CARD_FLAG_DEFENSE_POSITION | DUEL_CARD_FLAG_FACE_DOWN)) == 0;
}

Stars_Marks Stars_MarksCount(const int *net, const unsigned char *attack, int count)
{
    Stars_Marks all = {0, 0}, attacking = {0, 0};
    int i, attack_decides = 0;

    if (!net || count <= 0) return all;
    for (i = 0; i < count; i++) {
        int sign = net[i] > 0 ? 1 : net[i] < 0 ? -1 : 0;
        int in_attack = attack && attack[i];
        if (sign > 0) {
            all.plus++;
            if (in_attack) attacking.plus++;
        } else if (sign < 0) {
            all.minus++;
            if (in_attack) attacking.minus++;
        }
        if (sign && in_attack) attack_decides = 1;
    }
    return attack_decides ? attacking : all;
}

int Stars_MarksText(const unsigned char *name, unsigned char sign, int count,
                    int max_cells, unsigned char *out, int size)
{
    const unsigned char *p;
    int cells = 0, bytes, i;

    if (!name || !out || count < 0 || sign >= TEXT_SINGLE_BYTE_GLYPH_LIMIT)
        return 0;
    for (p = name; *p != TEXT_STRING_TERMINATOR; cells++)
        p += (*p >= TEXT_SINGLE_BYTE_GLYPH_LIMIT) ? 2 : 1;
    bytes = (int)(p - name);
    if (cells + count > max_cells) return 0;
    if (bytes + count + 1 > size) return 0;
    for (i = 0; i < bytes; i++) out[i] = name[i];
    for (i = 0; i < count; i++) out[bytes + i] = sign;
    out[bytes + count] = TEXT_STRING_TERMINATOR;
    return 1;
}
