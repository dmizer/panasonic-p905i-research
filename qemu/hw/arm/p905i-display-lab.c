/*
 * Minimal ARM machine for isolated generic framebuffer regressions.
 * No P905i NOR, IPL, security, or physical display behavior is implied.
 * SPDX-License-Identifier: GPL-2.0-only
 */
#include "qemu/osdep.h"
#include "qapi/error.h"
#include "qemu/error-report.h"
#include "qemu/units.h"
#include "chardev/char.h"
#include "exec/address-spaces.h"
#include "hw/boards.h"
#include "hw/core/cpu.h"
#include "hw/loader.h"
#include "hw/sysbus.h"
#include "hw/qdev-properties-system.h"
#include "system/system.h"
#include "hw/arm/p905i-fb-lab.h"
#include "target/arm/cpu.h"

#define LAB_RAM_BASE 0x80000000
#define LAB_RAM_SIZE (16 * MiB)
#define LAB_FB_BASE  0x10000000

static void p905i_display_lab_init(MachineState *machine)
{
    MemoryRegion *ram = g_new0(MemoryRegion, 1);
    DeviceState *fb;

    if (machine->firmware || machine->kernel_filename || machine->ram_size) {
        error_report("p905i-display-lab uses a synthetic loader guest and fixed 16 MiB RAM");
        exit(EXIT_FAILURE);
    }
    if (!cpu_create(machine->cpu_type)) {
        error_report("p905i-display-lab: cannot create ARM CPU");
        exit(EXIT_FAILURE);
    }
    memory_region_init_ram(ram, NULL, "p905i-display-lab.ram",
                           LAB_RAM_SIZE, &error_fatal);
    memory_region_add_subregion(get_system_memory(), LAB_RAM_BASE, ram);

    fb = qdev_new(TYPE_P905I_FB_LAB);
    qdev_prop_set_chr(fb, "output", serial_hd(0));
    sysbus_realize_and_unref(SYS_BUS_DEVICE(fb), &error_fatal);
    sysbus_mmio_map(SYS_BUS_DEVICE(fb), 0, LAB_FB_BASE);
    sysbus_mmio_map(SYS_BUS_DEVICE(fb), 1, LAB_FB_BASE + 0x1000);
}

static void p905i_display_lab_machine_init(MachineClass *mc)
{
    mc->desc = "P905i generic synthetic framebuffer lab (not a P905i LCD model)";
    mc->init = p905i_display_lab_init;
    mc->default_cpu_type = ARM_CPU_TYPE_NAME("arm1136");
    mc->max_cpus = 1;
    mc->default_ram_size = 0;
    mc->no_serial = false;
    mc->no_parallel = true;
    mc->no_floppy = true;
    mc->no_cdrom = true;
}

DEFINE_MACHINE("p905i-display-lab", p905i_display_lab_machine_init)
