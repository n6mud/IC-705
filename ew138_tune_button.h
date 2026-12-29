#ifndef EW138_TUNE_BUTTON_H
#define EW138_TUNE_BUTTON_H

#include "tune_button.h"

/* Address of the scan byte containing physical key index 12 in EW1.38. */
#define EW138_AUTO_TUNE_SCAN_BYTE ((const volatile uint8_t *)(uintptr_t)0x203e1f1du)

static inline enum tune_button_action ew138_tune_button_scan(struct tune_button *button,
        const volatile uint8_t *scan_byte, bool eligible, uint32_t now_ms, uint32_t hold_ms)
{
    const bool pressed = (*scan_byte & 0x10u) != 0;
    return tune_button_poll(button, pressed, eligible, now_ms, hold_ms);
}

#endif
