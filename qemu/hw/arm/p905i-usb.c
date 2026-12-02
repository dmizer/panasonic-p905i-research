/* SPDX-License-Identifier: GPL-2.0-only */
/* Evidence-bounded P905i device-controller register fixture. */
#include "qemu/osdep.h"
#include "hw/sysbus.h"
#include "hw/qdev-properties.h"
#include "hw/qdev-properties-system.h"
#include "hw/irq.h"
#include "chardev/char-fe.h"
#include "qemu/log.h"
#include "qemu/module.h"

#define TYPE_P905I_USB "p905i-usb"
OBJECT_DECLARE_SIMPLE_TYPE(P905IUSBState, P905I_USB)
#define REG_SIZE 0x100
#define EP_COUNT 16

struct P905IUSBState {
    SysBusDevice parent_obj;
    MemoryRegion mmio;
    qemu_irq irq;
    CharBackend chr;
    uint32_t regs[REG_SIZE / 4];
    uint8_t rx[EP_COUNT][64], tx[EP_COUNT][64];
    uint8_t rx_count[EP_COUNT], rx_pos[EP_COUNT], tx_count[EP_COUNT];
    bool test_mode;
    uint8_t host_frame[66];
    unsigned host_used, host_need, expected_tx;
};

static unsigned ep_selected(P905IUSBState *s)
{
    return s->regs[0x2c / 4] & 15;
}

static void update_irq(P905IUSBState *s)
{
    /* Status and mask behavior follows the existing IPL fixture. The P905i
     * interrupt-controller routing/IRQ number is not modeled here. */
    qemu_set_irq(s->irq, !!(s->regs[0x18 / 4] & s->regs[0x08 / 4]));
}

static int host_can_read(void *opaque)
{
    return sizeof(((P905IUSBState *)opaque)->host_frame);
}

/* Test-only stream protocol: host writes [0, length, payload]. Guest code
 * receives it through the EP8 MMIO FIFO and returns an equal-length response
 * through EP7 TX FIFO. The chardev is optional and exists only for local tests. */
static void host_read(void *opaque, const uint8_t *buf, int size)
{
    P905IUSBState *s = opaque;
    for (int i = 0; i < size; i++) {
        if (s->host_used >= sizeof(s->host_frame)) {
            s->host_used = s->host_need = 0;
            qemu_log_mask(LOG_GUEST_ERROR, "p905i-usb invalid host frame\n");
            return;
        }
        s->host_frame[s->host_used++] = buf[i];
        if (s->host_used == 2) {
            if (s->host_frame[0] != 0 || !s->host_frame[1] ||
                s->host_frame[1] > 64) {
                s->host_used = s->host_need = 0;
                qemu_log_mask(LOG_GUEST_ERROR, "p905i-usb invalid OUT request\n");
                return;
            }
            s->host_need = 2 + s->host_frame[1];
        }
        if (s->host_need && s->host_used == s->host_need) {
            unsigned len = s->host_frame[1];
            if (s->rx_count[8]) {
                s->host_used = s->host_need = 0;
                qemu_log_mask(LOG_GUEST_ERROR, "p905i-usb OUT FIFO busy\n");
                return;
            }
            s->tx_count[7] = 0;
            memcpy(s->rx[8], s->host_frame + 2, len);
            s->rx_count[8] = len;
            s->rx_pos[8] = 0;
            s->regs[0x08 / 4] |= 1u << 8;
            s->expected_tx = len;
            update_irq(s);
            s->host_used = s->host_need = 0;
        }
    }
}

static uint64_t p905i_usb_read(void *opaque, hwaddr off, unsigned size)
{
    P905IUSBState *s = opaque;
    unsigned ep = ep_selected(s);

    if (off == 0x48 && size == 4) {
        return s->rx_count[ep] != 0;
    }
    if (off == 0x54 && size == 4) {
        return s->rx_count[ep] - s->rx_pos[ep];
    }
    if (off == 0x60 + 4 * ep && size == 1 && s->rx_pos[ep] < s->rx_count[ep]) {
        return s->rx[ep][s->rx_pos[ep]++];
    }
    if (size == 4 && off < 0x60 && !(off & 3)) {
        return s->regs[off / 4];
    }
    qemu_log_mask(LOG_GUEST_ERROR,
                  "p905i-usb unsupported read%u off=%#" HWADDR_PRIx "\n",
                  size * 8, off);
    return 0;
}

static void p905i_usb_write(void *opaque, hwaddr off, uint64_t value,
                            unsigned size)
{
    P905IUSBState *s = opaque;
    unsigned ep = ep_selected(s);

    if (size == 1 && off >= 0x60 && off < 0xa0 && !(off & 3)) {
        unsigned target = (off - 0x60) / 4;
        if (target != ep || s->tx_count[ep] >= sizeof(s->tx[ep])) {
            qemu_log_mask(LOG_GUEST_ERROR,
                          "p905i-usb unsupported tx FIFO ep=%u off=%#" HWADDR_PRIx "\n",
                          ep, off);
            return;
        }
        s->tx[ep][s->tx_count[ep]++] = value;
        if (ep == 7 && s->expected_tx && s->tx_count[ep] == s->expected_tx &&
            qemu_chr_fe_backend_connected(&s->chr)) {
            qemu_chr_fe_write_all(&s->chr, s->tx[ep], s->tx_count[ep]);
            s->tx_count[ep] = 0;
            s->expected_tx = 0;
        }
        if (s->test_mode) {
            qemu_log_mask(LOG_GUEST_ERROR,
                          "p905i-usb test tx ep=%u byte=%02x count=%u\n",
                          ep, (unsigned)value & 0xff, s->tx_count[ep]);
        }
        return;
    }
    if (size != 4 || off >= 0x60 || (off & 3)) {
        qemu_log_mask(LOG_GUEST_ERROR,
                      "p905i-usb unsupported write%u off=%#" HWADDR_PRIx "\n",
                      size * 8, off);
        return;
    }
    if (off == 0x48 && ep == 8 && value == 0 && s->rx_pos[ep] == s->rx_count[ep]) {
        unsigned received = s->rx_count[ep];
        s->rx_count[ep] = s->rx_pos[ep] = 0;
        s->regs[0x08 / 4] &= ~(1u << ep);
        if (received && qemu_chr_fe_backend_connected(&s->chr)) {
            const uint8_t ack = 'A';
            qemu_chr_fe_write_all(&s->chr, &ack, 1);
        }
    } else if (off == 0x08 || off == 0x14) {
        s->regs[off / 4] &= ~value;
    } else {
        s->regs[off / 4] = value;
    }
    update_irq(s);
}

static const MemoryRegionOps p905i_usb_ops = {
    .read = p905i_usb_read,
    .write = p905i_usb_write,
    .endianness = DEVICE_LITTLE_ENDIAN,
    .valid = { .min_access_size = 1, .max_access_size = 4, .unaligned = false },
    .impl = { .min_access_size = 1, .max_access_size = 4, .unaligned = false },
};

static void p905i_usb_reset(DeviceState *dev)
{
    P905IUSBState *s = P905I_USB(dev);
    memset(s->regs, 0, sizeof(s->regs));
    memset(s->rx_count, 0, sizeof(s->rx_count));
    memset(s->rx_pos, 0, sizeof(s->rx_pos));
    memset(s->tx_count, 0, sizeof(s->tx_count));
    s->host_used = s->host_need = s->expected_tx = 0;
    s->regs[0x14 / 4] = 4;
    if (s->test_mode) {
        static const uint8_t sample[] = { 0x11, 0x22, 0x33 };
        memcpy(s->rx[8], sample, sizeof(sample));
        s->rx_count[8] = sizeof(sample);
        s->regs[0x08 / 4] = 1u << 8;
        s->regs[0x18 / 4] = 1u << 8;
    }
    update_irq(s);
}

static void p905i_usb_realize(DeviceState *dev, Error **errp)
{
    P905IUSBState *s = P905I_USB(dev);
    memory_region_init_io(&s->mmio, OBJECT(s), &p905i_usb_ops, s,
                          "p905i.usb-controller", REG_SIZE);
    sysbus_init_mmio(SYS_BUS_DEVICE(dev), &s->mmio);
    sysbus_init_irq(SYS_BUS_DEVICE(dev), &s->irq);
    if (qemu_chr_fe_backend_connected(&s->chr)) {
        qemu_chr_fe_set_handlers(&s->chr, host_can_read, host_read, NULL, NULL,
                                 s, NULL, true);
    }
    (void)errp;
}

static const Property p905i_usb_properties[] = {
    DEFINE_PROP_BOOL("test-mode", P905IUSBState, test_mode, false),
    DEFINE_PROP_CHR("chardev", P905IUSBState, chr),
};

static void p905i_usb_class_init(ObjectClass *klass, void *data)
{
    DeviceClass *dc = DEVICE_CLASS(klass);
    dc->realize = p905i_usb_realize;
    device_class_set_legacy_reset(dc, p905i_usb_reset);
    device_class_set_props(dc, p905i_usb_properties);
    set_bit(DEVICE_CATEGORY_USB, dc->categories);
    (void)data;
}

static const TypeInfo p905i_usb_type = {
    .name = TYPE_P905I_USB,
    .parent = TYPE_SYS_BUS_DEVICE,
    .instance_size = sizeof(P905IUSBState),
    .class_init = p905i_usb_class_init,
};

static void p905i_usb_register_types(void)
{
    type_register_static(&p905i_usb_type);
}
type_init(p905i_usb_register_types)
