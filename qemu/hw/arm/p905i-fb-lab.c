/*
 * Generic, synthetic RAM-backed framebuffer sink.
 *
 * This is a test contract, not a model of a documented P905i LCD controller.
 * The register map is deliberately local to p905i-display-lab.
 * SPDX-License-Identifier: GPL-2.0-only
 */
#include "qemu/osdep.h"
#include "hw/arm/p905i-fb-lab.h"
#include "hw/qdev-properties.h"
#include "hw/qdev-properties-system.h"
#include "chardev/char-fe.h"
#include "qemu/bswap.h"
#include "qemu/error-report.h"
#include "qemu/module.h"

#define FB_REG_SIZE  0x1000
#define FB_VRAM_SIZE 0x200000
#define FB_MAX_WIDTH 480
#define FB_MAX_HEIGHT 854

struct P905IFBLabState {
    SysBusDevice parent_obj;
    MemoryRegion regs;
    MemoryRegion vram;
    CharBackend output;
    uint32_t width;
    uint32_t height;
    uint32_t stride;
    uint32_t format;
};

static G_NORETURN void fb_fail(const char *what, hwaddr offset,
                               unsigned size)
{
    error_report("p905i-fb-lab: unsupported %s offset=0x%" HWADDR_PRIx
                 " size=%u", what, offset, size);
    exit(EXIT_FAILURE);
}

static uint64_t fb_read(void *opaque, hwaddr offset, unsigned size)
{
    fb_fail("read", offset, size);
}

static void fb_emit(P905IFBLabState *s)
{
    uint8_t *pixels = memory_region_get_ram_ptr(&s->vram);
    GByteArray *ppm;
    char header[64];
    int header_len;
    uint64_t row_bytes, payload_bytes;

    if (!s->width || s->width > FB_MAX_WIDTH ||
        !s->height || s->height > FB_MAX_HEIGHT || s->format != 1 ||
        s->stride < s->width * 4) {
        error_report("p905i-fb-lab: invalid synthetic mode %ux%u stride=%u format=%u",
                     s->width, s->height, s->stride, s->format);
        exit(EXIT_FAILURE);
    }
    row_bytes = (uint64_t)s->width * 4;
    payload_bytes = (uint64_t)s->stride * (s->height - 1) + row_bytes;
    if (payload_bytes > FB_VRAM_SIZE ||
        !qemu_chr_fe_backend_connected(&s->output)) {
        error_report("p905i-fb-lab: framebuffer exceeds VRAM or PPM chardev is disconnected");
        exit(EXIT_FAILURE);
    }

    header_len = snprintf(header, sizeof(header), "P6\n%u %u\n255\n",
                          s->width, s->height);
    ppm = g_byte_array_sized_new(header_len + s->width * s->height * 3);
    g_byte_array_append(ppm, (const uint8_t *)header, header_len);
    for (uint32_t y = 0; y < s->height; y++) {
        for (uint32_t x = 0; x < s->width; x++) {
            uint32_t pixel = ldl_le_p(pixels + (uint64_t)y * s->stride + x * 4);
            uint8_t rgb[3] = { pixel >> 16, pixel >> 8, pixel };
            g_byte_array_append(ppm, rgb, sizeof(rgb));
        }
    }
    if (qemu_chr_fe_write_all(&s->output, ppm->data, ppm->len) < 0) {
        error_report("p905i-fb-lab: failed to emit PPM frame");
        exit(EXIT_FAILURE);
    }
    g_byte_array_unref(ppm);
}

static void fb_write(void *opaque, hwaddr offset, uint64_t value,
                     unsigned size)
{
    P905IFBLabState *s = opaque;

    if (size != 4 || (offset & 3)) {
        fb_fail("write-width", offset, size);
    }
    switch (offset) {
    case 0x00:
        s->width = value;
        break;
    case 0x04:
        s->height = value;
        break;
    case 0x08:
        s->stride = value;
        break;
    case 0x0c:
        s->format = value;
        break;
    case 0x10:
        if (value != 1) {
            fb_fail("commit-value", offset, size);
        }
        fb_emit(s);
        break;
    default:
        fb_fail("write", offset, size);
    }
}

static const MemoryRegionOps fb_ops = {
    .read = fb_read,
    .write = fb_write,
    .endianness = DEVICE_LITTLE_ENDIAN,
    .valid = { .min_access_size = 4, .max_access_size = 4,
               .unaligned = false },
    .impl = { .min_access_size = 4, .max_access_size = 4,
              .unaligned = false },
};

static void fb_realize(DeviceState *dev, Error **errp)
{
    P905IFBLabState *s = P905I_FB_LAB(dev);

    memory_region_init_io(&s->regs, OBJECT(s), &fb_ops, s,
                          "p905i-display-lab.registers", FB_REG_SIZE);
    memory_region_init_ram(&s->vram, OBJECT(s), "p905i-display-lab.vram",
                           FB_VRAM_SIZE, errp);
    if (*errp) {
        return;
    }
    sysbus_init_mmio(SYS_BUS_DEVICE(dev), &s->regs);
    sysbus_init_mmio(SYS_BUS_DEVICE(dev), &s->vram);
}

static const Property fb_properties[] = {
    DEFINE_PROP_CHR("output", P905IFBLabState, output),
};

static void fb_class_init(ObjectClass *klass, void *data)
{
    DeviceClass *dc = DEVICE_CLASS(klass);

    dc->realize = fb_realize;
    device_class_set_props(dc, fb_properties);
    dc->desc = "synthetic P905i framebuffer test sink (not stock hardware)";
    (void)data;
}

static const TypeInfo fb_type = {
    .name = TYPE_P905I_FB_LAB,
    .parent = TYPE_SYS_BUS_DEVICE,
    .instance_size = sizeof(P905IFBLabState),
    .class_init = fb_class_init,
};

static void fb_register_types(void)
{
    type_register_static(&fb_type);
}
type_init(fb_register_types)
