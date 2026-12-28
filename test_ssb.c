#include "ssb_filter.h"
#include <math.h>
#include <stdio.h>

/* Measure the actual streaming entry points using their impulse responses. */
static SsbIQ tx[SSB_TAPS];
static float rx_i[SSB_TAPS], rx_q[SSB_TAPS];
static SsbFilter filter;

static int check(double hz, double expected, double tolerance)
{
    double ti = 0, tq = 0, ri = 0, rq = 0;
    for (int n = 0; n < SSB_TAPS; ++n) {
        double phase = 2 * acos(-1.0) * hz * n / SSB_SAMPLE_RATE;
        double c = cos(phase), s = sin(phase);
        ti += tx[n].i * c + tx[n].q * s;
        tq += tx[n].q * c - tx[n].i * s;
        ri += rx_i[n] * c - rx_q[n] * s;
        rq += -rx_i[n] * s - rx_q[n] * c;
    }
    double transmit = hypot(ti, tq) / 2, receive = hypot(ri, rq);
    if (fabs(transmit - expected) <= tolerance && fabs(receive - expected) <= tolerance)
        return 0;
    fprintf(stderr, "%.0f Hz: TX %.7f RX %.7f expected %.4f +/- %.4f\n",
            hz, transmit, receive, expected, tolerance);
    return 1;
}

int main(void)
{
    int failures = 0;
    for (int p = 0; p < 2; ++p) for (int b = 0; b < 2; ++b) {
        double sign = b ? -1 : 1, high = p ? 5000 : 4000;
        for (int path = 0; path < 3; ++path) {
            ssb_init(&filter, (SsbProfile)p, (SsbSideband)b);
            for (int n = 0; n < SSB_TAPS; ++n) {
                float impulse = n == 0 ? 1.0f : 0.0f;
                SsbIQ input = {path == 1 ? impulse : 0, path == 2 ? impulse : 0};
                if (path == 0) tx[n] = ssb_transmit(&filter, impulse);
                else if (path == 1) rx_i[n] = ssb_receive(&filter, input);
                else rx_q[n] = ssb_receive(&filter, input);
            }
        }
        failures += check(0, 0, 0.001);
        failures += check(sign * 50, 0.5, 0.005);
        failures += check(sign * high, 0.5, 0.005);
        for (int hz = 100; hz <= high - 50; hz += 50)
            failures += check(sign * hz, 1, 0.001);
        for (int hz = 50; hz < 7950; hz += 50) {
            failures += check(-sign * hz, 0, 0.001);
            if (hz >= high + 50) failures += check(sign * hz, 0, 0.001);
        }
    }
    if (!failures) puts("Both TX/RX profiles passed for USB and LSB.");
    return failures != 0;
}
