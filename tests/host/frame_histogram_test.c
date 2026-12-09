/* The frame-interval histogram behind MEMORIES_TRACE=frames' percentiles
 * (frame_histogram.h): 1 us buckets to 32 ms, 1 ms buckets to 100 ms, and
 * one bucket past that. A percentile is the lower edge of the bucket its
 * rank falls in, so a coarse bucket reads up to 1 ms low. */
#include "pc/sdk/frame_histogram.h"

#include <assert.h>

static void empty_histogram(void)
{
    FrameHistogram histogram;
    FrameHistogram_Reset(&histogram);
    assert(histogram.total == 0);
    assert(FrameHistogram_Percentile(&histogram, 500) == 0);
    assert(FrameHistogram_Percentile(&histogram, 999) == 0);
    assert(FrameHistogram_Percentile(&histogram, 1000) == 0);
}

static void one_sample(void)
{
    FrameHistogram histogram;
    FrameHistogram_Reset(&histogram);
    FrameHistogram_Add(&histogram, 16667);
    assert(histogram.total == 1);
    assert(FrameHistogram_Percentile(&histogram, 500) == 16667);
    assert(FrameHistogram_Percentile(&histogram, 999) == 16667);
    assert(FrameHistogram_Percentile(&histogram, 1000) == 16667);
}

static void percentiles_of_a_thousand(void)
{
    FrameHistogram histogram;
    unsigned i;
    FrameHistogram_Reset(&histogram);
    for (i = 1; i <= 1000; i++) FrameHistogram_Add(&histogram, i);
    assert(histogram.total == 1000);
    assert(FrameHistogram_Percentile(&histogram, 500) == 500);
    assert(FrameHistogram_Percentile(&histogram, 950) == 950);
    assert(FrameHistogram_Percentile(&histogram, 990) == 990);
    assert(FrameHistogram_Percentile(&histogram, 999) == 999);
    assert(FrameHistogram_Percentile(&histogram, 1000) == 1000);
}

static void bucket_edges(void)
{
    FrameHistogram histogram;

    /* The last fine bucket, and the first coarse one. */
    FrameHistogram_Reset(&histogram);
    FrameHistogram_Add(&histogram, 32767);
    assert(FrameHistogram_Percentile(&histogram, 1000) == 32767);
    FrameHistogram_Reset(&histogram);
    FrameHistogram_Add(&histogram, 32768);
    assert(FrameHistogram_Percentile(&histogram, 1000) == 32768);

    /* A coarse bucket answers with its lower edge: 99999 us is in 99 ms. */
    FrameHistogram_Reset(&histogram);
    FrameHistogram_Add(&histogram, 40000);
    assert(FrameHistogram_Percentile(&histogram, 1000) == 40000);
    FrameHistogram_Reset(&histogram);
    FrameHistogram_Add(&histogram, 99999);
    assert(FrameHistogram_Percentile(&histogram, 1000) == 99000);

    /* 100 ms and beyond share the overflow bucket. */
    FrameHistogram_Reset(&histogram);
    FrameHistogram_Add(&histogram, 100000);
    assert(FrameHistogram_Percentile(&histogram, 1000) == 100000);
    FrameHistogram_Reset(&histogram);
    FrameHistogram_Add(&histogram, 250000);
    assert(FrameHistogram_Percentile(&histogram, 1000) == 100000);
}

static void ranks(void)
{
    FrameHistogram histogram;
    FrameHistogram_Reset(&histogram);
    FrameHistogram_Add(&histogram, 30000);
    FrameHistogram_Add(&histogram, 1000);
    FrameHistogram_Add(&histogram, 2000);

    /* ceil(3 * p / 1000): 333 -> 1, 334 -> 2, 666 -> 2, 667 -> 3. */
    assert(FrameHistogram_Percentile(&histogram, 333) == 1000);
    assert(FrameHistogram_Percentile(&histogram, 334) == 2000);
    assert(FrameHistogram_Percentile(&histogram, 666) == 2000);
    assert(FrameHistogram_Percentile(&histogram, 667) == 30000);

    /* A percentile below 1 still names a sample once there is one. */
    assert(FrameHistogram_Percentile(&histogram, 1) == 1000);
}

int main(void)
{
    empty_histogram();
    one_sample();
    percentiles_of_a_thousand();
    bucket_edges();
    ranks();
    return 0;
}
