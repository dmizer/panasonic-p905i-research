/* Fixed test timestamp and the isolated synthetic framebuffer adapter. */
#include "clock_renderer.h"

#define DISPLAY_REGS ((volatile unsigned *)0x10000000u)
#define DISPLAY_PIXELS ((uint32_t *)0x10001000u)

void clock_guest_main(void)
{
    const P905iClockTime test_time = {
        .year = 2026, .month = 12, .day = 2,
        .hour = 12, .minute = 34, .second = 56,
    };

    if (p905i_clock_render_rgb888(DISPLAY_PIXELS, 480, 854, 480,
                                  &test_time) != 0) {
        for (;;) {
            __asm__ volatile("b .");
        }
    }
    DISPLAY_REGS[0] = 480;
    DISPLAY_REGS[1] = 854;
    DISPLAY_REGS[2] = 480 * 4;
    DISPLAY_REGS[3] = 1; /* synthetic 0x00RRGGBB pixels */
    DISPLAY_REGS[4] = 1; /* synthetic frame commit */
    for (;;) {
        __asm__ volatile("b .");
    }
}
