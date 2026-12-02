#ifndef P905I_CLOCK_RENDERER_H
#define P905I_CLOCK_RENDERER_H

#include <stdint.h>

typedef struct P905iClockTime {
    unsigned year;
    unsigned month;
    unsigned day;
    unsigned hour;
    unsigned minute;
    unsigned second;
} P905iClockTime;

/* Render 0x00RRGGBB pixels into a caller-owned buffer. Returns 0 on success. */
int p905i_clock_render_rgb888(uint32_t *pixels, unsigned width,
                              unsigned height, unsigned stride_pixels,
                              const P905iClockTime *time);

#endif
