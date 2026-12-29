#ifndef TUNE_BUTTON_H
#define TUNE_BUTTON_H

#include <stdbool.h>
#include <stdint.h>

enum tune_button_action { TUNE_NONE, TUNE_TAP, TUNE_START, TUNE_STOP };
enum tune_button_phase { TUNE_WAIT_RELEASE, TUNE_READY, TUNE_PENDING, TUNE_ACTIVE };

/* Zero-initialize before polling. A button held at startup must be released. */
struct tune_button {
    enum tune_button_phase phase;
    uint32_t pressed_at_ms;
};

/* Poll on each scan, including release and loss of eligibility. START and STOP
 * refer only to this button's carrier request. The caller owns RF arbitration. */
static inline enum tune_button_action tune_button_poll(struct tune_button *button,
        bool pressed, bool eligible, uint32_t now_ms, uint32_t hold_ms)
{
    enum tune_button_phase previous = button->phase;
    if (!pressed || !eligible) {
        button->phase = pressed ? TUNE_WAIT_RELEASE : TUNE_READY;
        if (previous == TUNE_ACTIVE)
            return TUNE_STOP;
        if (previous == TUNE_PENDING && !pressed && eligible)
            return TUNE_TAP;
        return TUNE_NONE;
    }
    if (previous == TUNE_READY) {
        button->pressed_at_ms = now_ms;
        button->phase = TUNE_PENDING;
    } else if (previous == TUNE_PENDING &&
               now_ms - button->pressed_at_ms >= hold_ms) {
        button->phase = TUNE_ACTIVE;
        return TUNE_START;
    }
    return TUNE_NONE;
}

#endif
