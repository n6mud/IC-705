#ifndef IC705_SSB_FILTER_H
#define IC705_SSB_FILTER_H

/* Portable baseband prototype. One state per signal path. */
typedef struct { float i, q; } SsbIQ;
typedef enum { SSB_USB, SSB_LSB } SsbSideband;
typedef enum { SSB_HIGH_4000, SSB_HIGH_5000 } SsbProfile;
enum { SSB_SAMPLE_RATE = 16000, SSB_TAPS = 2049 };
typedef struct {
    SsbIQ kernel[SSB_TAPS], history[SSB_TAPS];
    unsigned next;
} SsbFilter;

void ssb_init(SsbFilter *filter, SsbProfile profile, SsbSideband sideband);
SsbIQ ssb_transmit(SsbFilter *filter, float audio);
float ssb_receive(SsbFilter *filter, SsbIQ baseband);
#endif
