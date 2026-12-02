#ifndef MEMORIES_PC_DEBUG_REPLAY_SEEK_H
#define MEMORIES_PC_DEBUG_REPLAY_SEEK_H
/* The checkpoints of a player's replay in play (notes/replays.md, "Jumping in a replay"): save states kept in
 * memory every few seconds of game time, which the seek of a later change loads. This holds them: the store
 * (state_pages.h: the pages of one state shared with the next), a record of what the recorder was at for each, the
 * budget and the thinning. It knows nothing of the game: the recorder takes the state (Memories_StateSaveToMemory)
 * and hands the bytes over with the record (tests/pc/replay_seek_test.c).
 *
 * Everything it allocates is allocated here: on arm64 (Android, macOS) every block a src/pc unit mallocs is in a
 * save state unless the unit is in HOST_HEAP_UNITS (tools/pc/build_arm64.py), and a load that went back to a
 * checkpoint would otherwise roll the list of checkpoints back with it. The recorder keeps no pointer to a block
 * of this unit in a guest-heap block, only in statics; and none of this is lent to a mod.
 *
 * The game's thread only. */
#include <stddef.h>
#include <stdint.h>
#include "pc/guest/state_pages.h"

/* The game settings a replay lays over the viewer's (Settings_Override): about 16 of them. */
#define REPLAY_SEEK_SETTINGS 32

typedef struct ReplaySeekSetting {
    int id, value;
} ReplaySeekSetting;

/* What the recorder's own statics were when a checkpoint was taken: what a seek will put back (D3). Plain data,
 * no pointer. The values are the recorder's, named as it names them. */
typedef struct ReplayCursors {
    /* The I lines: the cursor in the file's pad changes, and the bits the last VBlank was given. */
    size_t script_at;
    uint16_t played[2], played_fixed[2];
    /* The A and P lines. */
    size_t action_at;
    /* The settings overlay: each G and P setting the replay holds, with the value it gave. */
    unsigned setting_count;
    ReplaySeekSetting settings[REPLAY_SEEK_SETTINGS];
    /* The test knobs' done flags (MEMORIES_REPLAY_SET_AT, HOLD_AT, SAVE_AT), by position in their tables. */
    unsigned set_done, hold_done, save_at_next;
    /* The safe point the recorder last passed (where a client's commands are taken). */
    unsigned point_index, point_frame;
    /* The out-of-step check: the second read cursor on recording.txt and what it holds. */
    long check_offset;                 /* ftell of the cursor (-1: none) */
    unsigned check_lines;
    int expected_valid;
    unsigned expected_index, expected_frame;
    unsigned long long expected_hash;
    int check_on, check_begun;
    int have_last;
    unsigned last_index, last_frame;
    int unordered, malformed_told;
    unsigned check_count, check_skipped;
    int parted;
    unsigned parted_frame;
} ReplayCursors;

/* Where and when a checkpoint was taken. */
typedef struct ReplayCheckpointInfo {
    unsigned index;     /* the VBlank, counted from the start of the play (the I and H lines' index) */
    unsigned frame;     /* the presented frame in the replay's own numbering (the H lines' frame) */
    unsigned presented; /* Memories_PresentedFrames() then: the count is the process's, not the state's */
    unsigned mode;      /* the game's main mode byte then (a trace line says it) */
    unsigned time_us;   /* what the checkpoint took on the game's thread: the caller's part (the serializer) on the way in,
                         * with what Add itself took (the pages, the thinning) added to it */
} ReplayCheckpointInfo;

typedef struct ReplayCheckpoint {
    ReplayCheckpointInfo info;
    StateImage *image;
    int bad;            /* a seek found that this one did not resume exactly (S2c): not used for a seek */
    ReplayCursors cursors;
} ReplayCheckpoint;

/* MEMORIES_REPLAY_CHECKPOINT_EVERY (VBlanks, 0 is off, the default of this PR) and MEMORIES_REPLAY_CHECKPOINT_MB
 * (the budget, counted in the unique bytes of the pages: StatePages_UniqueBytes), as the strings of the
 * environment (NULL or empty: the default). A value that is no number says so on stderr and is the default.
 * Defaults: 128 MiB where a pointer is 32 bits (the address space also holds the picture's buffers), 256 MiB on a
 * 64-bit desktop, 64 MiB on Android. Safe to call again: it only sets the two numbers. */
void ReplaySeek_Configure(const char *every, const char *megabytes);
unsigned ReplaySeek_Every(void);
size_t ReplaySeek_Budget(void);

/* Whether the play is due a checkpoint at VBlank `index`: it is on, and none was taken or asked for yet, or
 * `every` VBlanks have passed since the last. A point that could not take one (not from game code, a movie
 * streaming) is not counted: the next is due again. */
int ReplaySeek_Due(unsigned index);

/* Keep the state `data` (`size` bytes; copied) with its record. Over the budget, every second checkpoint of the
 * older half is dropped, oldest first, until it holds; the first checkpoint and the newest are never dropped. When
 * the store cannot take it (memory) the older half is thinned the same way, to half what the store holds, and it
 * is tried once more; then the checkpoint is left out and the failure said on stderr. Never crashes. 0 kept, -1
 * left out (the next is due `every` VBlanks on). */
int ReplaySeek_Add(const uint8_t *data, size_t size, const ReplayCheckpointInfo *info, const ReplayCursors *cursors);

/* A checkpoint that was due and could not be made at all (the serializer ran out of memory): counted and said on
 * stderr as one left out, and the next is due `every` VBlanks on. */
void ReplaySeek_LeftOut(const ReplayCheckpointInfo *info, const char *why);

/* What there is: how many are kept, the unique bytes of their pages, the newest one's frame (0 with none). */
size_t ReplaySeek_Count(void);
size_t ReplaySeek_UniqueBytes(void);
int ReplaySeek_Newest(unsigned *frame, unsigned *index);
/* The i-th kept checkpoint, oldest first (0 is the first, never dropped); NULL past the end. Valid until the next
 * Add or Free. For the seek. */
const ReplayCheckpoint *ReplaySeek_At(size_t i);
/* The numbers of this store: taken (kept or since thinned), thinned, left out. */
void ReplaySeek_Counts(unsigned *taken, unsigned *thinned, unsigned *skipped);
/* One line on stderr (once per store): how many were kept, thinned and left out, the unique bytes against the budget
 * and the time a checkpoint took (median, and the longest). Nothing when the checkpoints are off. */
void ReplaySeek_Report(void);
/* Everything: the checkpoints, their pages, the lists. The next Add starts a new store. */
void ReplaySeek_Free(void);

/* The thinning, apart from the store so that a test can drive it with sizes it makes up. `alive` has a flag for each
 * checkpoint, oldest first, 1 for the ones kept.
 *
 * ThinPass: the ones one pass drops, oldest first, into `victims` (room for `count`): of the kept ones the older
 * half (the first count / 2), every second one, starting with the second: the first is never dropped, the newest
 * ones stay dense. Returns how many. */
size_t ReplaySeek_ThinPass(const unsigned char *alive, size_t count, size_t *victims);

typedef struct ReplaySeekThinOps {
    size_t (*unique)(void *context);           /* the bytes the budget counts, now */
    void (*drop)(void *context, size_t slot);  /* the checkpoint of this slot is released */
} ReplaySeekThinOps;
/* Passes, each dropping its victims in order, until unique() <= budget. A pass that finds none (the older half has
 * no second one) drops the second kept checkpoint instead, while three or more are kept: the first and the newest
 * stay whatever the budget. Sets alive[slot] to 0 after each drop. Returns how many it dropped; always ends. */
size_t ReplaySeek_Thin(unsigned char *alive, size_t count, size_t budget, const ReplaySeekThinOps *ops, void *context);
#endif
