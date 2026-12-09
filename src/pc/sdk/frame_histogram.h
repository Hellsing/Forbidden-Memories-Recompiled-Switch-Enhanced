#ifndef MEMORIES_PC_SDK_FRAME_HISTOGRAM_H
#define MEMORIES_PC_SDK_FRAME_HISTOGRAM_H
#include <stdint.h>
/* Frame intervals, counted into fixed buckets for MEMORIES_TRACE=frames'
 * percentiles: 1 us from 0 to 32767, 1 ms from 32 to 99 ms, and one bucket
 * for 100 ms and beyond. No allocation, and adding is a couple of adds, so
 * it can run in the frame path. A percentile answers with the lower edge of
 * the bucket its rank falls in: exact to 32 ms, up to 1 ms low above. A
 * window holds 120 frames (libetc.c), so a bucket's uint16_t cannot fill;
 * it stops counting at 0xFFFF and keeps total in step if it ever did. */

#define FRAME_HISTOGRAM_FINE_US 32768u
#define FRAME_HISTOGRAM_COARSE_MS 32u
#define FRAME_HISTOGRAM_COARSE_COUNT 68u /* 32 ms .. 99 ms, one bucket a millisecond */
#define FRAME_HISTOGRAM_OVER_US 100000u
#define FRAME_HISTOGRAM_BUCKETS (FRAME_HISTOGRAM_FINE_US + FRAME_HISTOGRAM_COARSE_COUNT + 1u)

typedef struct FrameHistogram {
    uint16_t count[FRAME_HISTOGRAM_BUCKETS];
    unsigned total;
} FrameHistogram;

static inline void FrameHistogram_Reset(FrameHistogram *histogram)
{
    unsigned i;
    for (i = 0; i < FRAME_HISTOGRAM_BUCKETS; i++) histogram->count[i] = 0;
    histogram->total = 0;
}

static inline unsigned FrameHistogram_Bucket(unsigned us)
{
    if (us < FRAME_HISTOGRAM_FINE_US) return us;
    if (us < FRAME_HISTOGRAM_OVER_US) return FRAME_HISTOGRAM_FINE_US + us / 1000u - FRAME_HISTOGRAM_COARSE_MS;
    return FRAME_HISTOGRAM_BUCKETS - 1u;
}

/* The bucket's lower edge, never below the fine range it follows. */
static inline unsigned FrameHistogram_Value(unsigned bucket)
{
    unsigned value;
    if (bucket < FRAME_HISTOGRAM_FINE_US) return bucket;
    if (bucket == FRAME_HISTOGRAM_BUCKETS - 1u) return FRAME_HISTOGRAM_OVER_US;
    value = (FRAME_HISTOGRAM_COARSE_MS + bucket - FRAME_HISTOGRAM_FINE_US) * 1000u;
    return value < FRAME_HISTOGRAM_FINE_US ? FRAME_HISTOGRAM_FINE_US : value;
}

static inline void FrameHistogram_Add(FrameHistogram *histogram, unsigned us)
{
    unsigned bucket = FrameHistogram_Bucket(us);
    if (histogram->count[bucket] == 0xFFFFu) return; /* saturated: the total stays the count */
    histogram->count[bucket]++;
    histogram->total++;
}

/* per_mille 1..1000 (500 is p50, 999 is p99.9, 1000 is the maximum). The
 * rank is ceil(total * per_mille / 1000), so with three samples p333 is the
 * first and p334 the second. 0 when the histogram is empty. */
static inline unsigned FrameHistogram_Percentile(const FrameHistogram *histogram, unsigned per_mille)
{
    unsigned long long rank, seen = 0;
    unsigned i;
    if (!histogram->total || !per_mille) return 0;
    if (per_mille > 1000u) per_mille = 1000u;
    rank = ((unsigned long long)histogram->total * per_mille + 999u) / 1000u;
    if (!rank) rank = 1;
    for (i = 0; i < FRAME_HISTOGRAM_BUCKETS; i++) {
        seen += histogram->count[i];
        if (seen >= rank) return FrameHistogram_Value(i);
    }
    return FRAME_HISTOGRAM_OVER_US; /* unreachable while total is in step */
}

#endif
