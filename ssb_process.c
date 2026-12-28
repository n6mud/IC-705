#include "ssb_filter.h"
#include <stdio.h>
#include <string.h>
#ifdef _WIN32
#include <fcntl.h>
#include <io.h>
#endif

/* Process native float samples. Input and output use separate streams. */
int main(int argc, char **argv)
{
    if (argc != 4 || (strcmp(argv[1], "tx") && strcmp(argv[1], "rx")) ||
        (strcmp(argv[2], "usb") && strcmp(argv[2], "lsb")) ||
        (strcmp(argv[3], "4000") && strcmp(argv[3], "5000"))) {
        fprintf(stderr, "Usage: ssb_process tx|rx usb|lsb 4000|5000 < input > output\n");
        return 2;
    }
#ifdef _WIN32
    if (_setmode(_fileno(stdin), _O_BINARY) < 0 ||
        _setmode(_fileno(stdout), _O_BINARY) < 0) return 1;
#endif
    static SsbFilter filter;
    int tx = strcmp(argv[1], "tx") == 0;
    ssb_init(&filter, strcmp(argv[3], "5000") == 0 ? SSB_HIGH_5000 : SSB_HIGH_4000,
             strcmp(argv[2], "usb") == 0 ? SSB_USB : SSB_LSB);
    const size_t frame_bytes = (tx ? 1u : 2u) * sizeof(float);
    float frame[2];
    size_t bytes;
    while ((bytes = fread(frame, 1, frame_bytes, stdin)) == frame_bytes) {
        if (tx) {
            SsbIQ iq = ssb_transmit(&filter, frame[0]);
            frame[0] = iq.i;
            frame[1] = iq.q;
        } else {
            SsbIQ iq = {frame[0], frame[1]};
            frame[0] = ssb_receive(&filter, iq);
        }
        size_t count = tx ? 2u : 1u;
        if (fwrite(frame, sizeof(float), count, stdout) != count) return 1;
    }
    if (bytes) fprintf(stderr, "Incomplete input sample frame.\n");
    return bytes || ferror(stdin) || fflush(stdout) == EOF;
}
