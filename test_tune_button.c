#include "ew138_tune_button.h"
#include <inttypes.h>
#include <stdio.h>
#include <string.h>

#define CHECK_EVENT(time, down, allowed, expected) \
    do { if (tune_button_poll(&button, down, allowed, time, 750) != expected) \
        return __LINE__; } while (0)

/* Feed timestamp, scan byte and eligibility to the offline firmware test. */
static int trace_scans(void)
{
    struct tune_button button = {0};
    uint32_t time;
    unsigned raw, eligible;
    bool active = false;
    int fields;
    while ((fields = scanf("%" SCNu32 " %u %u", &time, &raw, &eligible)) == 3) {
        if (raw > UINT8_MAX || eligible > 1)
            return 1;
        uint8_t scan = (uint8_t)raw;
        enum tune_button_action event = ew138_tune_button_scan(&button, &scan, eligible, time, 750);
        if (event == TUNE_START)
            active = true;
        if (event == TUNE_STOP)
            active = false;
        printf("%d\n", active);
    }
    return fields == EOF ? 0 : 1;
}

int main(int argc, char **argv)
{
    if (argc == 2 && strcmp(argv[1], "--trace") == 0)
        return trace_scans();
    struct tune_button button = {0};
    CHECK_EVENT(0, true, true, TUNE_NONE);
    CHECK_EVENT(800, true, true, TUNE_NONE);
    CHECK_EVENT(801, false, true, TUNE_NONE);
    CHECK_EVENT(900, true, true, TUNE_NONE);
    CHECK_EVENT(950, false, true, TUNE_TAP);
    CHECK_EVENT(UINT32_MAX - 100, true, true, TUNE_NONE);
    CHECK_EVENT(648, true, true, TUNE_NONE);
    CHECK_EVENT(649, true, true, TUNE_START);
    CHECK_EVENT(650, true, true, TUNE_NONE);
    CHECK_EVENT(651, false, true, TUNE_STOP);
    CHECK_EVENT(652, false, true, TUNE_NONE);
    CHECK_EVENT(700, true, true, TUNE_NONE);
    CHECK_EVENT(1450, true, true, TUNE_START);
    CHECK_EVENT(1451, true, false, TUNE_STOP);
    CHECK_EVENT(2500, true, true, TUNE_NONE);
    CHECK_EVENT(2501, false, true, TUNE_NONE);
    /* A neighboring key remains held while AUTO TUNE is pressed and released. */
    volatile uint8_t scan_byte = 0x08;
    if (ew138_tune_button_scan(&button, &scan_byte, true, 3000, 750) != TUNE_NONE)
        return __LINE__;
    scan_byte |= 0x10;
    if (ew138_tune_button_scan(&button, &scan_byte, true, 3010, 750) != TUNE_NONE ||
        ew138_tune_button_scan(&button, &scan_byte, true, 3760, 750) != TUNE_START)
        return __LINE__;
    scan_byte = 0x08;
    if (ew138_tune_button_scan(&button, &scan_byte, true, 3761, 750) != TUNE_STOP)
        return __LINE__;
    return 0;
}
