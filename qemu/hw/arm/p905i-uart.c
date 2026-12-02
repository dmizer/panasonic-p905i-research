/* SPDX-License-Identifier: GPL-2.0-only */
/* Evidence-bounded P905i diagnostic UART transmit path. */
#include "qemu/osdep.h"
#include "hw/sysbus.h"
#include "hw/qdev-properties-system.h"
#include "qemu/error-report.h"
#include "hw/qdev-properties.h"
#include "chardev/char-fe.h"
#include "system/system.h"
#include "qemu/log.h"
#include "qemu/module.h"
#include "target/arm/cpu.h"

#define TYPE_P905I_UART "p905i-uart"
OBJECT_DECLARE_SIMPLE_TYPE(P905IUARTState, P905I_UART)
#define UART_SIZE 0x100
struct P905IUARTState { SysBusDevice parent_obj; MemoryRegion mmio; CharBackend chr; };

static G_NORETURN void unsupported(hwaddr off, unsigned size, bool write)
{
    CPUState *cpu=current_cpu;
    error_report("p905i-uart: unsupported %s%u address=0x%08" HWADDR_PRIx " pc=0x%08" PRIx64,
      write?"write":"read",size*8,0xd5110000+off,
      cpu?(uint64_t)CPU_GET_CLASS(cpu)->get_pc(cpu):0);
    exit(EXIT_FAILURE);
}
static uint64_t uart_read(void *opaque, hwaddr off, unsigned size)
{
    if (off==0x14 && size==4) return 0x20; /* synthetic TX-ready bit; see project note */
    unsupported(off,size,false);
}
static void uart_write(void *opaque, hwaddr off, uint64_t value, unsigned size)
{
    P905IUARTState *s=opaque;
    if (off==0 && size==4) { uint8_t c=value; if(qemu_chr_fe_backend_connected(&s->chr)) qemu_chr_fe_write_all(&s->chr,&c,1); else qemu_log_mask(LOG_GUEST_ERROR,"p905i-uart TX (no host chardev): %02x\\n",c); return; }
    unsupported(off,size,true);
}
static const MemoryRegionOps ops={.read=uart_read,.write=uart_write,.endianness=DEVICE_LITTLE_ENDIAN,.valid={.min_access_size=4,.max_access_size=4,.unaligned=false},.impl={.min_access_size=4,.max_access_size=4,.unaligned=false}};
static void realize(DeviceState *dev, Error **errp) { P905IUARTState*s=P905I_UART(dev); memory_region_init_io(&s->mmio,OBJECT(s),&ops,s,"p905i.diagnostic-uart",UART_SIZE); sysbus_init_mmio(SYS_BUS_DEVICE(dev),&s->mmio); (void)errp; }
static const Property props[]={DEFINE_PROP_CHR("chardev",P905IUARTState,chr)};
static void class_init(ObjectClass*k,void*d){DeviceClass*dc=DEVICE_CLASS(k);dc->realize=realize;device_class_set_props(dc,props);(void)d;}
static const TypeInfo info={.name=TYPE_P905I_UART,.parent=TYPE_SYS_BUS_DEVICE,.instance_size=sizeof(P905IUARTState),.class_init=class_init};
static void register_types(void){type_register_static(&info);} type_init(register_types)
