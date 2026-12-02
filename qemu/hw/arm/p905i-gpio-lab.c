/*
 * Isolated synthetic GPIO register bank for ARM guest regressions.
 * This is not a P905i GPIO implementation or address map.
 * SPDX-License-Identifier: GPL-2.0-only
 */
#include "qemu/osdep.h"
#include "qemu/error-report.h"
#include "qemu/units.h"
#include "qapi/error.h"
#include "exec/address-spaces.h"
#include "hw/boards.h"
#include "hw/core/cpu.h"
#include "hw/loader.h"
#include "hw/sysbus.h"
#include "hw/qdev-properties.h"
#include "target/arm/cpu.h"

#define GPIO_LAB_BASE 0x10000000
#define GPIO_LAB_SIZE 0x1000
#define GPIO_LAB_RAM_BASE 0x80000000
#define GPIO_LAB_RAM_SIZE (16 * MiB)

typedef struct P905IGPIOLab {
    SysBusDevice parent_obj;
    MemoryRegion regs;
    uint32_t initial0;
    uint32_t initial1;
    uint32_t values[2];
} P905IGPIOLab;

#define TYPE_P905I_GPIO_LAB "p905i-gpio"
OBJECT_DECLARE_SIMPLE_TYPE(P905IGPIOLab, P905I_GPIO_LAB)

static G_NORETURN void gpio_lab_fail(const char *region, const char *direction,
                                     hwaddr address, unsigned size)
{
    CPUState *cpu = current_cpu;

    if (cpu) {
        CPUARMState *env = &ARM_CPU(cpu)->env;
        error_report("p905i: unsupported %s%u address=0x%08" HWADDR_PRIx
                     " pc=0x%08" PRIx64 " lr=0x%08" PRIx32
                     " cpsr=0x%08" PRIx32 " state=%s region=%s",
                     direction, size * 8, address,
                     (uint64_t)CPU_GET_CLASS(cpu)->get_pc(cpu), env->regs[14],
                     cpsr_read(env), env->thumb ? "Thumb" : "ARM", region);
    } else {
        error_report("p905i: unsupported %s%u address=0x%08" HWADDR_PRIx
                     " pc=unavailable lr=unavailable cpsr=unavailable"
                     " state=unavailable region=%s",
                     direction, size * 8, address, region);
    }
    fflush(NULL);
    exit(EXIT_FAILURE);
}

static uint64_t gpio_lab_read(void *opaque, hwaddr offset, unsigned size)
{
    P905IGPIOLab *s = opaque;

    if (size != 4 || (offset & 3) || offset > 4) {
        gpio_lab_fail("p905i-gpio-lab", "read", GPIO_LAB_BASE + offset, size);
    }
    return s->values[offset / 4];
}

static void gpio_lab_write(void *opaque, hwaddr offset, uint64_t value,
                           unsigned size)
{
    P905IGPIOLab *s = opaque;

    if (size != 4 || (offset & 3) || offset > 4) {
        gpio_lab_fail("p905i-gpio-lab", "write", GPIO_LAB_BASE + offset, size);
    }
    s->values[offset / 4] = value;
}

static const MemoryRegionOps gpio_lab_ops = {
    .read = gpio_lab_read,
    .write = gpio_lab_write,
    .endianness = DEVICE_LITTLE_ENDIAN,
    .valid = { .min_access_size = 1, .max_access_size = 4, .unaligned = true },
    .impl = { .min_access_size = 1, .max_access_size = 4, .unaligned = true },
};

static void gpio_lab_realize(DeviceState *dev, Error **errp)
{
    P905IGPIOLab *s = P905I_GPIO_LAB(dev);

    s->values[0] = s->initial0;
    s->values[1] = s->initial1;
    memory_region_init_io(&s->regs, OBJECT(s), &gpio_lab_ops, s,
                          "p905i-gpio-lab.registers", GPIO_LAB_SIZE);
    sysbus_init_mmio(SYS_BUS_DEVICE(dev), &s->regs);
    (void)errp;
}

static const Property gpio_lab_properties[] = {
    DEFINE_PROP_UINT32("initial0", P905IGPIOLab, initial0, 0),
    DEFINE_PROP_UINT32("initial1", P905IGPIOLab, initial1, 0),
};

static void gpio_lab_class_init(ObjectClass *klass, void *data)
{
    DeviceClass *dc = DEVICE_CLASS(klass);

    dc->realize = gpio_lab_realize;
    device_class_set_props(dc, gpio_lab_properties);
    dc->desc = "synthetic GPIO registers for independent P905i emulator tests";
    (void)data;
}

static const TypeInfo gpio_lab_type = {
    .name = TYPE_P905I_GPIO_LAB,
    .parent = TYPE_SYS_BUS_DEVICE,
    .instance_size = sizeof(P905IGPIOLab),
    .class_init = gpio_lab_class_init,
};

static void gpio_lab_register_types(void)
{
    type_register_static(&gpio_lab_type);
}
type_init(gpio_lab_register_types)

static uint64_t unsupported_read(void *opaque, hwaddr address, unsigned size)
{
    gpio_lab_fail(opaque, "read", address, size);
}

static G_NORETURN void unsupported_write(void *opaque, hwaddr address,
                                         uint64_t value, unsigned size)
{
    gpio_lab_fail(opaque, "write", address, size);
}

static const MemoryRegionOps unsupported_ops = {
    .read = unsupported_read,
    .write = unsupported_write,
    .endianness = DEVICE_LITTLE_ENDIAN,
    .valid = { .min_access_size = 1, .max_access_size = 8, .unaligned = true },
    .impl = { .min_access_size = 1, .max_access_size = 8, .unaligned = true },
};

static void p905i_gpio_lab_init(MachineState *machine)
{
    MemoryRegion *system = get_system_memory();
    MemoryRegion *trap = g_new0(MemoryRegion, 1);
    MemoryRegion *ram = g_new0(MemoryRegion, 1);
    DeviceState *gpio;

    if (machine->firmware || machine->kernel_filename || machine->ram_size) {
        error_report("p905i-gpio-lab uses a synthetic guest and fixed 16 MiB RAM");
        exit(EXIT_FAILURE);
    }
    if (!cpu_create(machine->cpu_type)) {
        error_report("p905i-gpio-lab: cannot create ARM CPU");
        exit(EXIT_FAILURE);
    }

    memory_region_init_io(trap, NULL, &unsupported_ops,
                          (void *)"unimplemented", "p905i-gpio-lab.unimplemented",
                          4 * GiB);
    memory_region_add_subregion_overlap(system, 0, trap, -1);
    memory_region_init_ram(ram, NULL, "p905i-gpio-lab.ram",
                           GPIO_LAB_RAM_SIZE, &error_fatal);
    memory_region_add_subregion(system, GPIO_LAB_RAM_BASE, ram);

    gpio = qdev_new(TYPE_P905I_GPIO_LAB);
    sysbus_realize_and_unref(SYS_BUS_DEVICE(gpio), &error_fatal);
    sysbus_mmio_map(SYS_BUS_DEVICE(gpio), 0, GPIO_LAB_BASE);
}

static void p905i_gpio_lab_machine_init(MachineClass *mc)
{
    mc->desc = "P905i synthetic GPIO lab (not a physical GPIO model)";
    mc->init = p905i_gpio_lab_init;
    mc->default_cpu_type = ARM_CPU_TYPE_NAME("arm1136");
    mc->max_cpus = 1;
    mc->default_ram_size = 0;
    mc->no_serial = true;
    mc->no_parallel = true;
    mc->no_floppy = true;
    mc->no_cdrom = true;
}

DEFINE_MACHINE("p905i-gpio-lab", p905i_gpio_lab_machine_init)
