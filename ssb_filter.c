#include "ssb_filter.h"
#include <math.h>
#include <string.h>

void ssb_init(SsbFilter *filter, SsbProfile profile, SsbSideband sideband)
{
    const double pi = acos(-1.0);
    const double high = profile == SSB_HIGH_5000 ? 5000.0 : 4000.0;
    const double width = (high - 50.0) / SSB_SAMPLE_RATE;
    const double center = (high + 50.0) / (2.0 * SSB_SAMPLE_RATE);
    memset(filter, 0, sizeof *filter);
    for (int n = 0; n < SSB_TAPS; ++n) {
        int t = n - SSB_TAPS / 2;
        double angle = 2.0 * pi * n / (SSB_TAPS - 1);
        double window = 0.42 - 0.5 * cos(angle) + 0.08 * cos(2.0 * angle);
        double amplitude = window * (t ? sin(pi * width * t) / (pi * t) : width);
        double phase = 2.0 * pi * center * t;
        if (sideband == SSB_LSB) phase = -phase;
        filter->kernel[n].i = (float)(amplitude * cos(phase));
        filter->kernel[n].q = (float)(amplitude * sin(phase));
    }
}

static SsbIQ process(SsbFilter *filter, SsbIQ sample)
{
    unsigned index = filter->next;
    SsbIQ output = {0};
    filter->history[index] = sample;
    filter->next = (index + 1) % SSB_TAPS;
    for (int n = 0; n < SSB_TAPS; ++n) {
        SsbIQ h = filter->kernel[n], x = filter->history[index];
        output.i += h.i * x.i - h.q * x.q;
        output.q += h.i * x.q + h.q * x.i;
        index = index ? index - 1 : SSB_TAPS - 1;
    }
    return output;
}

SsbIQ ssb_transmit(SsbFilter *filter, float audio)
{
    /* A real tone has half its amplitude in each complex sideband. */
    SsbIQ input = {2.0f * audio, 0};
    return process(filter, input);
}

float ssb_receive(SsbFilter *filter, SsbIQ baseband)
{
    return process(filter, baseband).i;
}
