/*
 * Portable, freestanding desk-clock renderer.
 * No framebuffer mapping, system calls, RTC, or timer dependency lives here.
 */
#include "clock_renderer.h"

#define COLOR_BG    0x00101828u
#define COLOR_TIME  0x00f2eee3u
#define COLOR_DATE  0x006bcaffu

static void fill(uint32_t *pixels, unsigned width, unsigned height,
                 unsigned stride, int x, int y, int w, int h, uint32_t color)
{
    int x0 = x < 0 ? 0 : x;
    int y0 = y < 0 ? 0 : y;
    int x1 = x + w > (int)width ? (int)width : x + w;
    int y1 = y + h > (int)height ? (int)height : y + h;

    for (int yy = y0; yy < y1; yy++) {
        for (int xx = x0; xx < x1; xx++) {
            pixels[(unsigned)yy * stride + (unsigned)xx] = color;
        }
    }
}

enum {
    SEG_A = 1u << 0, SEG_B = 1u << 1, SEG_C = 1u << 2,
    SEG_D = 1u << 3, SEG_E = 1u << 4, SEG_F = 1u << 5,
    SEG_G = 1u << 6,
};

static void draw_digit(uint32_t *p, unsigned width, unsigned height,
                       unsigned stride, int x, int y, unsigned digit)
{
    static const uint8_t segments[10] = {
        SEG_A | SEG_B | SEG_C | SEG_D | SEG_E | SEG_F,
        SEG_B | SEG_C,
        SEG_A | SEG_B | SEG_G | SEG_E | SEG_D,
        SEG_A | SEG_B | SEG_C | SEG_D | SEG_G,
        SEG_F | SEG_G | SEG_B | SEG_C,
        SEG_A | SEG_F | SEG_G | SEG_C | SEG_D,
        SEG_A | SEG_F | SEG_G | SEG_E | SEG_C | SEG_D,
        SEG_A | SEG_B | SEG_C,
        SEG_A | SEG_B | SEG_C | SEG_D | SEG_E | SEG_F | SEG_G,
        SEG_A | SEG_B | SEG_C | SEG_D | SEG_F | SEG_G,
    };
    const int w = 60, h = 132, t = 13;
    const int vh = (h - 3 * t) / 2;
    uint8_t mask = segments[digit];

    if (mask & SEG_A) fill(p, width, height, stride, x + t, y, w - 2 * t, t, COLOR_TIME);
    if (mask & SEG_B) fill(p, width, height, stride, x + w - t, y + t, t, vh, COLOR_TIME);
    if (mask & SEG_C) fill(p, width, height, stride, x + w - t, y + 2 * t + vh, t, vh, COLOR_TIME);
    if (mask & SEG_D) fill(p, width, height, stride, x + t, y + h - t, w - 2 * t, t, COLOR_TIME);
    if (mask & SEG_E) fill(p, width, height, stride, x, y + 2 * t + vh, t, vh, COLOR_TIME);
    if (mask & SEG_F) fill(p, width, height, stride, x, y + t, t, vh, COLOR_TIME);
    if (mask & SEG_G) fill(p, width, height, stride, x + t, y + (h - t) / 2, w - 2 * t, t, COLOR_TIME);
}

static void draw_colon(uint32_t *p, unsigned width, unsigned height,
                       unsigned stride, int x, int y)
{
    fill(p, width, height, stride, x + 2, y + 38, 10, 14, COLOR_TIME);
    fill(p, width, height, stride, x + 2, y + 80, 10, 14, COLOR_TIME);
}

static const uint8_t digit_font[10][7] = {
    {14,17,19,21,25,17,14}, {4,12,4,4,4,4,14},
    {14,17,1,2,4,8,31}, {30,1,1,14,1,1,30},
    {2,6,10,18,31,2,2}, {31,16,16,30,1,1,30},
    {14,16,16,30,17,17,14}, {31,1,2,4,8,8,8},
    {14,17,17,14,17,17,14}, {14,17,17,15,1,1,14},
};

static void draw_date(uint32_t *p, unsigned width, unsigned height,
                      unsigned stride, const P905iClockTime *time)
{
    char text[10];
    unsigned values[8] = {
        time->year / 1000, (time->year / 100) % 10,
        (time->year / 10) % 10, time->year % 10,
        time->month / 10, time->month % 10,
        time->day / 10, time->day % 10,
    };
    unsigned n = 0, scale = 5;
    int x = ((int)width - (10 * 6 - 1) * (int)scale) / 2;
    int y = 560;

    for (unsigned i = 0; i < 8; i++) {
        text[n++] = (char)('0' + values[i]);
        if (i == 3 || i == 5) {
            text[n++] = '-';
        }
    }
    for (unsigned i = 0; i < 10; i++) {
        for (unsigned row = 0; row < 7; row++) {
            uint8_t bits = text[i] == '-' ? (row == 3 ? 14 : 0) :
                           digit_font[text[i] - '0'][row];
            for (unsigned col = 0; col < 5; col++) {
                if (bits & (1u << (4 - col))) {
                    fill(p, width, height, stride,
                         x + (int)col * scale, y + (int)row * scale,
                         scale, scale, COLOR_DATE);
                }
            }
        }
        x += 6 * scale;
    }
}

int p905i_clock_render_rgb888(uint32_t *pixels, unsigned width,
                              unsigned height, unsigned stride_pixels,
                              const P905iClockTime *time)
{
    unsigned hh[2], mm[2], ss[2];
    int x, y = 226;

    if (!pixels || !time || width < 460 || height < 600 ||
        stride_pixels < width || time->month < 1 || time->month > 12 ||
        time->day < 1 || time->day > 31 || time->hour > 23 ||
        time->minute > 59 || time->second > 59 || time->year > 9999) {
        return -1;
    }
    for (unsigned yy = 0; yy < height; yy++) {
        for (unsigned xx = 0; xx < width; xx++) {
            pixels[yy * stride_pixels + xx] = COLOR_BG;
        }
    }

    hh[0] = time->hour / 10; hh[1] = time->hour % 10;
    mm[0] = time->minute / 10; mm[1] = time->minute % 10;
    ss[0] = time->second / 10; ss[1] = time->second % 10;
    x = ((int)width - 460) / 2;
    for (unsigned i = 0; i < 6; i++) {
        unsigned digit;
        if (i == 2 || i == 4) {
            x += 8;
            draw_colon(pixels, width, height, stride_pixels, x, y);
            x += 22;
        }
        digit = i < 2 ? hh[i] : (i < 4 ? mm[i - 2] : ss[i - 4]);
        draw_digit(pixels, width, height, stride_pixels, x, y, digit);
        x += 68;
    }
    draw_date(pixels, width, height, stride_pixels, time);
    return 0;
}
