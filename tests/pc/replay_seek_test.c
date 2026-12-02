#include "pc/debug/replay_seek.h"
#include <assert.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

/* The checkpoints of a replay in play (replay_seek.h): the thinning's order, which never drops the first or the
 * newest, the budget, the way out when the store runs out of memory, and the interval. The states are made up. */

/* The thinning with sizes made up: a checkpoint's size is the bytes it holds alone. */
typedef struct Fake {
    size_t size[64];
    unsigned char alive[64];
    size_t order[64], dropped;
} Fake;

static size_t fake_unique(void *context)
{
    Fake *fake = context;
    size_t total = 0, i;
    for (i = 0; i < 64; i++) total += fake->alive[i] ? fake->size[i] : 0;
    return total;
}

static void fake_drop(void *context, size_t slot)
{
    Fake *fake = context;
    fake->order[fake->dropped++] = slot;
}

static const ReplaySeekThinOps fake_ops = {fake_unique, fake_drop};

static void fake_make(Fake *fake, size_t count, size_t size)
{
    size_t i;
    memset(fake, 0, sizeof(*fake));
    for (i = 0; i < count; i++) {
        fake->size[i] = size;
        fake->alive[i] = 1;
    }
}

static size_t kept(const Fake *fake, size_t count)
{
    size_t i, found = 0;
    for (i = 0; i < count; i++) found += fake->alive[i] != 0;
    return found;
}

static void thinning_order(void)
{
    unsigned char alive[16];
    size_t victims[16], found, i;
    Fake fake;

    /* Twelve kept: the older half is the first six; every second, from the second one, goes: 1, 3, 5. */
    memset(alive, 1, sizeof(alive));
    found = ReplaySeek_ThinPass(alive, 12, victims);
    assert(found == 3 && victims[0] == 1 && victims[1] == 3 && victims[2] == 5);
    /* With some already gone, it is the kept ones that count: 0 1 . 3 . 5 6 7 8 9 (eight kept: the older four are
     * slots 0, 1, 3, 5, and the second and fourth of them go). */
    memset(alive, 0, sizeof(alive));
    alive[0] = alive[1] = alive[3] = alive[5] = alive[6] = alive[7] = alive[8] = alive[9] = 1;
    found = ReplaySeek_ThinPass(alive, 10, victims);
    assert(found == 2 && victims[0] == 1 && victims[1] == 5);
    /* One to three kept: no older half has a second one. Four: one. */
    for (i = 0; i <= 3; i++) {
        memset(alive, 0, sizeof(alive));
        memset(alive, 1, i);
        assert(ReplaySeek_ThinPass(alive, 8, victims) == 0);
    }
    memset(alive, 1, 4);
    found = ReplaySeek_ThinPass(alive, 4, victims);
    assert(found == 1 && victims[0] == 1);

    /* A budget that holds drops nothing. */
    fake_make(&fake, 12, 100);
    assert(ReplaySeek_Thin(fake.alive, 12, 1200, &fake_ops, &fake) == 0 && fake.dropped == 0);

    /* One over: the first drop is the oldest victim, and only it. */
    fake_make(&fake, 12, 100);
    assert(ReplaySeek_Thin(fake.alive, 12, 1100, &fake_ops, &fake) == 1);
    assert(fake.order[0] == 1 && kept(&fake, 12) == 11 && !fake.alive[1]);

    /* A pass runs to its end only as far as the budget needs, oldest first: 1, 3, 5, then the next pass on what is
     * left (0 2 4 6 7 8 9 10 11: nine kept, the older four 0 2 4 6, the second and fourth go: 2 and 6). */
    fake_make(&fake, 12, 100);
    assert(ReplaySeek_Thin(fake.alive, 12, 600, &fake_ops, &fake) == 6);
    /* The third pass: 0 4 7 8 9 10 11 has the older three, 0 4 7, and the second of them goes: 4. */
    assert(fake.order[0] == 1 && fake.order[1] == 3 && fake.order[2] == 5 && fake.order[3] == 2 && fake.order[4] == 6 &&
           fake.order[5] == 4);
    assert(fake.alive[0] && fake.alive[11]);

    /* A budget under one checkpoint: the first and the newest stay, and it ends. */
    fake_make(&fake, 20, 100);
    assert(ReplaySeek_Thin(fake.alive, 20, 50, &fake_ops, &fake) == 18);
    assert(kept(&fake, 20) == 2 && fake.alive[0] && fake.alive[19]);
    for (i = 0; i < fake.dropped; i++) assert(fake.order[i] != 0 && fake.order[i] != 19);
    /* Fewer than three can give nothing. */
    for (i = 0; i <= 2; i++) {
        fake_make(&fake, i, 100);
        assert(ReplaySeek_Thin(fake.alive, i, 0, &fake_ops, &fake) == 0 && kept(&fake, i) == i);
    }
    /* Three: the middle one goes. */
    fake_make(&fake, 3, 100);
    assert(ReplaySeek_Thin(fake.alive, 3, 0, &fake_ops, &fake) == 1 && fake.order[0] == 1);
    /* Sizes that are not equal: it stops as soon as the budget holds (the second one is the big one). */
    fake_make(&fake, 8, 10);
    fake.size[1] = 500;
    assert(ReplaySeek_Thin(fake.alive, 8, 200, &fake_ops, &fake) == 1 && fake.order[0] == 1);
}

/* An image the way a state file lays it out (state_io.h): 16 bytes of header, then chunks. */
typedef struct Builder {
    uint8_t *data;
    size_t used;
} Builder;

static void put(Builder *builder, const void *bytes, size_t size)
{
    builder->data = realloc(builder->data, builder->used + size + 1);
    assert(builder->data);
    memcpy(builder->data + builder->used, bytes, size);
    builder->used += size;
}

/* A state whose one chunk is `size` bytes of `seed`: another seed shares no page with it. */
static Builder make(size_t size, uint8_t seed)
{
    Builder builder = {NULL, 0};
    uint32_t words[2] = {3, 0x1234};
    char tag[16] = "memory";
    uint32_t length = (uint32_t)size;
    size_t i;
    uint8_t *payload = malloc(size + 1);
    assert(payload);
    for (i = 0; i < size; i++) payload[i] = (uint8_t)(seed * 31 + i * 7 + i / 251);
    put(&builder, "YFMSTATE", 8);
    put(&builder, words, 8);
    put(&builder, tag, 16);
    put(&builder, &length, 4);
    put(&builder, payload, size);
    free(payload);
    return builder;
}

static long live;
static long allowed = -1;   /* allocations left before they fail; -1 for all */
static int recycle;         /* a block given back makes room for another one */
static void *counting_allocate(size_t size)
{
    void *memory;
    if (allowed == 0) return NULL;
    if (allowed > 0) allowed--;
    memory = malloc(size);
    if (memory) live++;
    return memory;
}

static void counting_release(void *memory)
{
    if (memory) live--;
    if (memory && recycle && allowed >= 0) allowed++;
    free(memory);
}

static ReplayCheckpointInfo where(unsigned index)
{
    ReplayCheckpointInfo info;
    memset(&info, 0, sizeof(info));
    info.index = index;
    info.frame = index + 1;
    info.presented = index + 5;
    info.mode = 3;
    info.time_us = 1000 + index % 7;
    return info;
}

static int add(unsigned index, uint8_t seed, size_t size)
{
    Builder state = make(size, seed);
    ReplayCheckpointInfo info = where(index);
    ReplayCursors cursors;
    int result;
    memset(&cursors, 0, sizeof(cursors));
    cursors.script_at = index;
    cursors.action_at = index / 2;
    cursors.setting_count = 1;
    cursors.settings[0].id = 3;
    cursors.settings[0].value = (int)index;
    cursors.check_offset = (long)index * 10;
    result = ReplaySeek_Add(state.data, state.used, &info, &cursors);
    free(state.data);
    return result;
}

/* Every kept checkpoint under VBlank `below` comes back whole: added as add(60 * i, i + 1, size). What was dropped
 * and the failed add released only their own pages. */
static void kept_whole(unsigned below, size_t size)
{
    size_t i;
    for (i = 0; i < ReplaySeek_Count(); i++) {
        const ReplayCheckpoint *checkpoint = ReplaySeek_At(i);
        Builder expected;
        uint8_t *out;
        if (checkpoint->info.index >= below) continue;
        expected = make(size, (uint8_t)(checkpoint->info.index / 60 + 1));
        out = malloc(expected.used + 8);
        assert(out && StatePages_Assemble(checkpoint->image, out, expected.used) == expected.used);
        assert(!memcmp(out, expected.data, expected.used));
        free(out);
        free(expected.data);
    }
}

static void the_store(void)
{
    unsigned taken, thinned, skipped, frame, index, i;
    const ReplayCheckpoint *first;
    size_t before;

    ReplaySeek_Configure("60", "2");
    assert(ReplaySeek_Every() == 60 && ReplaySeek_Budget() == 2u * 1024 * 1024);

    /* The interval: due at once, and `every` VBlanks after the last one kept or left out. */
    assert(ReplaySeek_Due(0));
    assert(add(100, 1, 600000) == 0);
    assert(!ReplaySeek_Due(100) && !ReplaySeek_Due(159) && ReplaySeek_Due(160) && ReplaySeek_Due(5000));
    assert(ReplaySeek_Due(7));   /* a load that went back: the count is behind the last, and wraps */
    assert(ReplaySeek_Count() == 1);
    first = ReplaySeek_At(0);
    assert(first && first->info.index == 100 && first->info.frame == 101 && first->info.presented == 105 && !first->bad);
    assert(first->cursors.script_at == 100 && first->cursors.action_at == 50 && first->cursors.settings[0].value == 100);
    assert(first->cursors.check_offset == 1000);
    assert(ReplaySeek_At(1) == NULL);
    assert(ReplaySeek_Newest(&frame, &index) && frame == 101 && index == 100);

    /* Eight more, each sharing nothing: 600 KB each, a 2 MiB budget. Thinning holds it; the first stays; the
     * newest is the last added. */
    for (i = 1; i <= 8; i++) {
        assert(add(100 + 60 * i, (uint8_t)(i + 1), 600000) == 0);
        assert(ReplaySeek_UniqueBytes() <= ReplaySeek_Budget());
        assert(ReplaySeek_At(0)->info.index == 100);
        assert(ReplaySeek_Newest(&frame, &index) && index == 100 + 60 * i);
    }
    ReplaySeek_Counts(&taken, &thinned, &skipped);
    assert(taken == 9 && thinned > 0 && skipped == 0 && ReplaySeek_Count() == taken - thinned);
    assert(ReplaySeek_Count() >= 2);
    /* What is kept is in order, and each record is its own (the cursors went with it). */
    for (i = 1; i < ReplaySeek_Count(); i++) {
        assert(ReplaySeek_At(i)->info.index > ReplaySeek_At(i - 1)->info.index);
        assert(ReplaySeek_At(i)->cursors.script_at == ReplaySeek_At(i)->info.index);
    }
    /* Their pages are what the store holds, and the images come back whole. */
    {
        const ReplayCheckpoint *last = ReplaySeek_At(ReplaySeek_Count() - 1);
        Builder expected = make(600000, 9);
        uint8_t *out = malloc(expected.used + 8);
        assert(out && StatePages_Assemble(last->image, out, expected.used) == expected.used);
        assert(!memcmp(out, expected.data, expected.used));
        free(out);
        free(expected.data);
    }
    ReplaySeek_Report();

    /* A budget under one state: the first and the newest are all that stay, and nothing fails. */
    ReplaySeek_Free();
    assert(ReplaySeek_Count() == 0 && ReplaySeek_UniqueBytes() == 0 && ReplaySeek_Due(0));
    ReplaySeek_Configure("60", "1");
    for (i = 0; i < 6; i++) assert(add(60 * i, (uint8_t)(i + 1), 700000) == 0);
    assert(ReplaySeek_Count() == 2 && ReplaySeek_At(0)->info.index == 0 && ReplaySeek_At(1)->info.index == 300);
    assert(ReplaySeek_UniqueBytes() > ReplaySeek_Budget());   /* told once, on stderr */
    ReplaySeek_Free();

    /* Out of memory. Four kept, then the store's allocations all fail: the checkpoint is left out, what was kept
     * stays whole (the first and the newest among them), and the next one, with memory again, is kept. */
    ReplaySeek_Configure("60", "64");
    StatePages_SetAllocator(counting_allocate, counting_release);
    for (i = 0; i < 4; i++) assert(add(60 * i, (uint8_t)(i + 1), 100000) == 0);
    before = ReplaySeek_UniqueBytes();
    allowed = 0;
    assert(add(240, 50, 100000) == -1);
    allowed = -1;
    ReplaySeek_Counts(&taken, &thinned, &skipped);
    assert(taken == 4 && skipped == 1);
    assert(ReplaySeek_Count() + thinned == 4 && ReplaySeek_At(0)->info.index == 0 && ReplaySeek_At(ReplaySeek_Count() - 1)->info.index == 180);
    assert(ReplaySeek_UniqueBytes() <= before);
    kept_whole(240, 100000);
    assert(!ReplaySeek_Due(240) && ReplaySeek_Due(300));   /* the next is `every` on from the one left out */
    assert(add(300, 60, 100000) == 0 && ReplaySeek_Newest(&frame, &index) && index == 300);
    assert(ReplaySeek_At(ReplaySeek_Count() - 1)->info.index == 300);
    ReplaySeek_Free();

    /* Memory runs out partway through a checkpoint and comes back as the older half is thinned (each block given back
     * makes room for one): the retry keeps it, and nothing is left out. */
    recycle = 1;
    for (i = 0; i < 6; i++) assert(add(60 * i, (uint8_t)(i + 1), 100000) == 0);
    allowed = 3;
    assert(add(360, 70, 100000) == 0);
    allowed = -1;
    recycle = 0;
    ReplaySeek_Counts(&taken, &thinned, &skipped);
    assert(taken == 7 && skipped == 0 && thinned > 0 && ReplaySeek_Count() == taken - thinned);
    assert(ReplaySeek_At(0)->info.index == 0 && ReplaySeek_At(ReplaySeek_Count() - 1)->info.index == 360);
    kept_whole(360, 100000);
    {
        /* And the one the retry kept. */
        Builder expected = make(100000, 70);
        uint8_t *out = malloc(expected.used + 8);
        assert(out && StatePages_Assemble(ReplaySeek_At(ReplaySeek_Count() - 1)->image, out, expected.used) == expected.used);
        assert(!memcmp(out, expected.data, expected.used));
        free(out);
        free(expected.data);
    }
    ReplaySeek_Free();
    assert(live == 0);   /* the allocator saw every block go */
    StatePages_SetAllocator(NULL, NULL);

    /* A free makes a new store: the counts start again. */
    ReplaySeek_Configure("60", "2");
    assert(add(0, 1, 50000) == 0 && ReplaySeek_Count() == 1);
    ReplaySeek_Counts(&taken, &thinned, &skipped);
    assert(taken == 1 && thinned == 0 && skipped == 0);
    ReplaySeek_Free();
    ReplaySeek_Free();   /* twice is nothing */
}

static void the_knobs(void)
{
    ReplaySeek_Configure(NULL, NULL);
    assert(ReplaySeek_Every() == 0 && !ReplaySeek_Due(0));
    assert(ReplaySeek_Budget() == (sizeof(void *) == 4 ? 128u : 256u) * 1024u * 1024u);
    ReplaySeek_Configure("", "");
    assert(ReplaySeek_Every() == 0);
    ReplaySeek_Configure("600", "16");
    assert(ReplaySeek_Every() == 600 && ReplaySeek_Budget() == 16u * 1024 * 1024);
    ReplaySeek_Configure("abc", "0");
    assert(ReplaySeek_Every() == 0 && ReplaySeek_Budget() == (sizeof(void *) == 4 ? 128u : 256u) * 1024u * 1024u);
    ReplaySeek_Configure("-5", "-1");
    assert(ReplaySeek_Every() == 0 && ReplaySeek_Budget() >= 128u * 1024 * 1024);
    ReplaySeek_Configure("2000000", "99999999999999");
    assert(ReplaySeek_Every() == 0);
    ReplaySeek_Configure("0", "3");
    assert(ReplaySeek_Every() == 0 && !ReplaySeek_Due(0) && ReplaySeek_Budget() == 3u * 1024 * 1024);
    ReplaySeek_Configure(NULL, NULL);
}

int main(void)
{
    thinning_order();
    the_knobs();
    the_store();
    puts("Replay seek: thinning order, the first and newest kept, the budget, running out of memory and the interval passed");
    return 0;
}
