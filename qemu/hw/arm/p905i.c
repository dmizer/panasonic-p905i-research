/*
 * Minimal Panasonic P905i board for QEMU.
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
#include "system/system.h"
#include "target/arm/cpu.h"

#define P905I_NOR_SIZE (128 * MiB)
#define P905I_USB_BASE 0xdc140000
#define P905I_DIAG_UART_BASE 0xd5110000

typedef struct P905iMemory {
    MemoryRegion nor;
    MemoryRegion early_sdram;
    MemoryRegion stack_ram;
    MemoryRegion unsupported;
} P905iMemory;

static G_NORETURN void stop_access(const char *region, const char *direction,
                                   hwaddr address, unsigned size)
{
    CPUState *cpu = current_cpu;

    if (cpu) {
        uint64_t pc = CPU_GET_CLASS(cpu)->get_pc(cpu);

        /* The P905i machine is ARM; get_pc is the failing instruction when
         * the regression harness uses one instruction per TCG block. */
        CPUARMState *env = &ARM_CPU(cpu)->env;
        uint32_t cpsr = cpsr_read(env);

        error_report("p905i: unsupported %s%u address=0x%08" HWADDR_PRIx
                     " pc=0x%08" PRIx64 " lr=0x%08" PRIx32
                     " cpsr=0x%08" PRIx32 " state=%s region=%s",
                     direction, size * 8, address, pc, env->regs[14], cpsr,
                     env->thumb ? "Thumb" : "ARM", region);
    } else {
        error_report("p905i: unsupported %s%u address=0x%08" HWADDR_PRIx
                     " pc=unavailable lr=unavailable cpsr=unavailable"
                     " state=unavailable region=%s",
                     direction, size * 8, address, region);
    }
    fflush(NULL);
    /* End the disposable run before a read value reaches the guest. */
    exit(EXIT_FAILURE);
}

static uint64_t unsupported_read(void *opaque, hwaddr address, unsigned size)
{
    stop_access(opaque, "read", address, size);
}

static void unsupported_write(void *opaque, hwaddr address, uint64_t value,
                              unsigned size)
{
    stop_access(opaque, "write", address, size);
}

static const MemoryRegionOps unsupported_ops = {
    .read = unsupported_read,
    .write = unsupported_write,
    .endianness = DEVICE_LITTLE_ENDIAN,
    .valid = { .min_access_size = 1, .max_access_size = 8, .unaligned = true },
    .impl = { .min_access_size = 1, .max_access_size = 8, .unaligned = true },
};

static void p905i_init(MachineState *machine)
{
    MemoryRegion *system = get_system_memory();
    P905iMemory *mem;
    ssize_t image_size;
    DeviceState *usb, *uart;

    if (!machine->firmware || machine->kernel_filename || machine->ram_size) {
        error_report("p905i requires -bios with a 128 MiB raw NOR and a fixed RAM map");
        exit(EXIT_FAILURE);
    }
    if (!cpu_create(machine->cpu_type)) {
        error_report("p905i: cannot create application CPU");
        exit(EXIT_FAILURE);
    }

    mem = g_new0(P905iMemory, 1);
    memory_region_init_io(&mem->unsupported, NULL, &unsupported_ops,
                          (void *)"unimplemented", "p905i.unimplemented", 4 * GiB);
    memory_region_add_subregion_overlap(system, 0, &mem->unsupported, -1);

    /*
     * Direct NOR array reads are implemented. Command, status and program
     * writes go to the failing callback until a device model is available.
     */
    memory_region_init_rom_device(&mem->nor, NULL, &unsupported_ops,
                                  (void *)"nor", "p905i.nor", P905I_NOR_SIZE,
                                  &error_fatal);
    memory_region_add_subregion(system, 0, &mem->nor);
    image_size = load_image_mr(machine->firmware, &mem->nor);
    if (image_size != P905I_NOR_SIZE) {
        error_report("p905i: expected a complete 128 MiB raw NOR image");
        exit(EXIT_FAILURE);
    }

    /* Page-rounded test windows from the IPL stacks and initializer ranges. */
    memory_region_init_ram(&mem->early_sdram, NULL, "p905i.early-ram",
                           0x23000, &error_fatal);
    memory_region_add_subregion(system, 0x8022b000, &mem->early_sdram);
    memory_region_init_ram(&mem->stack_ram, NULL, "p905i.stack-ram",
                           0x5000, &error_fatal);
    memory_region_add_subregion(system, 0xa0000000, &mem->stack_ram);

    /* The IPL USB fixture independently identifies this physical aperture.
     * IRQ routing is intentionally left open until the board IRQ controller
     * and the UDC interrupt number are established. */
    usb = qdev_new("p905i-usb");
    sysbus_realize_and_unref(SYS_BUS_DEVICE(usb), &error_fatal);
    sysbus_mmio_map(SYS_BUS_DEVICE(usb), 0, P905I_USB_BASE);

    uart = qdev_new("p905i-uart");
    qdev_prop_set_chr(uart, "chardev", serial_hd(0));
    sysbus_realize_and_unref(SYS_BUS_DEVICE(uart), &error_fatal);
    sysbus_mmio_map(SYS_BUS_DEVICE(uart), 0, P905I_DIAG_UART_BASE);
}

static void p905i_machine_init(MachineClass *mc)
{
    mc->desc = "Panasonic P905i (experimental IPL bring-up)";
    mc->init = p905i_init;
    mc->default_cpu_type = ARM_CPU_TYPE_NAME("arm1136");
    mc->max_cpus = 1;
    mc->default_ram_size = 0;
    mc->no_serial = false;
    mc->no_parallel = true;
    mc->no_floppy = true;
    mc->no_cdrom = true;
}

DEFINE_MACHINE("p905i", p905i_machine_init)
