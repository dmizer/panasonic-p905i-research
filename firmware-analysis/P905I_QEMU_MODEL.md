# P905i QEMU board bring-up

## What runs today

The new [system-mode harness](p905i_qemu.py) runs the unmodified first-stage IPL with QEMU 10.0.13's ARM1136 CPU and TCG. ARM1136 is a working approximation for the recovered kernel's ARMv6 CPU class. The exact handset core and stepping are open. These initial tests used QEMU's empty ARM machine. The native target and its latest results are below.

| Test | Virtual map and starting state | Checked result |
| --- | --- | --- |
| Reset | A verified 128 MiB disposable NOR snapshot is a read-only QEMU ROM at `[0,0x08000000)`. The CPU starts at reset PC 0. High RAM and peripheral addresses are absent. | Five original instructions execute. The PC sequence is `0 → 0x7dc0 → 0x63b4 → 0x63fc → 0x6400 → 0x6404`. The guest's base and index identify the next 32-bit read as `0xd41901e4`. The harness stops before the transfer and reports the PC, width, direction and address. |
| IPL RAM copy and clear | A separate QEMU invocation loads the exact first-stage slice at zero in a disposable, contiguous anonymous address space. It enters each stock initializer with a return breakpoint and prefilled destination and boundary bytes. The broad temporary address map allows both high-memory test windows. Its size and layout do not describe physical handset RAM. | Stock `0x6578` copied 60 bytes to `0xa0004000` and cleared 287. Stock `0x65b8` copied 576 bytes to `0x8022c000` and cleared 137,712. The host compared the complete ranges and two boundary sentinels per routine. |

These results verify the low NOR software view and execution of the exact initializer bytes. They establish the initial RAM use at `[0xa0004000,0xa000415b)` and `[0x8022c000,0x8024dc30)`. Separate CPU-mode stacks, the resident destination and later workspace addresses come from static traces. The reset path reaches a board-control read before either RAM initializer. The result therefore establishes neither the physical SRAM/SDRAM aliases nor the reset values. The harness enables QEMU's unimplemented and guest-error logging and stops if its known reset instruction sequence diverges. The native machine described below now supplies a general MMIO trap. [IPL map and MMIO anchors](IPL_BOOT_STAGES.md) · [Hardware inventory](CUSTOM_FIRMWARE_FEASIBILITY.md)

## SEALS execution dependency

| Confidence | Evidence and implication |
| --- | --- |
| Confirmed host CPU participation | IPL `0x14a70` and its continuation save and restore banked ARM state and CP15 registers. They submit to the `0xd4080000` aperture. Linux `seals.o:.text+0xe68` copies four chunks of ARM switch code from `.rodata` into execution workspace. Its switch routine later branches indirectly at `.text+0xcb0`. This establishes application-CPU code participating in the hardware transition. |
| Confirmed hardware coordination | The IPL accesses the SEALS aperture, writes a continuation address at `0x14b4c`, and polls board-control register `0xd410005c` around a CP15 wait-for-interrupt instruction at `0x14c90`. The preboot input first goes through the separate `0xd6800000` memory mover. An accurate implementation needs memory visibility, reset/interrupt and completion semantics in addition to ARM execution. |
| Unresolved receiver | These paths are consistent with an alternate execution context on the application CPU coordinated by dedicated hardware. The code also permits an auxiliary execution engine participating in the exchange. There is no identified second SEALS processor, reset vector or instruction set. The handset's separate cellular processor is independent evidence, with no demonstrated SEALS role. The ARM state handling alone does not establish whether it executes the secure payload. |
| Unresolved secure firmware loading | The stock configuration offers `seals.eax`, three shared EAX libraries and six secure applications. The application and library prefixes are `SAPP` and `SLIB`. The firmware container contains the address-like header word `0xa1000000`, and the bytes at the candidate payload offset `0xb8` did not yield a corroborated ARM entry or vector table. The field's meaning, container loader, payload ISA, hardware-protected memory and any required ROM or device state remain open. |

The Linux-side inventory also includes `seals.o`, `sedec.o`, `sclamd`, `tm_sv.d`, `libsclam.so`, `libav_ec_sec.so`, `libitgchk.so` and the three integrity lists. Configuration and EAX files are stored in main Cramfs; kernel modules, Linux services and hash lists are in secure Cramfs. The manifest enumerates 21 exact stock files and hashes. The existing 8 KiB preboot input is separately identified by SHA-256 `600db45e0a76de69a0d6b65566803700f33a38b93e9a61c424043d2c373abfb3`. Its relationship to the Linux-loaded secure firmware is unverified. SEALS inventory (referenced artifact excluded from this release) · [Linux startup trace](SEALS_STOCK_ROLE.md) · [IPL auxiliary transaction](IPL_AUXILIARY_SEALS.md)

Faithful SEALS execution has no verified route from the recovered artifacts yet. The reset tests stop earlier, at a board read outside the identified SEALS aperture. SEALS is a later normal-boot dependency. Address aliases, receiver entry and execution context, protected memory and MMIO/IRQ semantics need independent evidence before executing the secure payload or interpreting a response. The harness generates no SEALS responses.

## Worklist and regression tests

Run from the project root.

```sh
python3 -B firmware-analysis/p905i_qemu.py --case reset
python3 -B firmware-analysis/p905i_qemu.py --case ram
python3 -B firmware-analysis/p905i_qemu.py --case seals | diff -u firmware-analysis/derived/seals-inventory.tsv -
```

| Order | Development task | Acceptance test |
| --- | --- | --- |
| 1 | Resolve the cold reset state of the identified GPIO idle-control word at `0xd41901e4`. Model its reset semantics only when established. Establish CP15 `c15,c2,4` behavior against the related reset and context paths. | Reset still follows the recorded branch and access sequence to the first boundary. After implementing the register, verify execution until the next unimplemented access, with the returned hardware value supported by evidence. |
| 2 | Use the implemented native sparse map and extend only where the stock code establishes additional address windows. | Verify vector fetch, guest RAM writes and unchanged ROM with the existing tests. Report unmapped accesses with address, size, direction and PC. Then run the initializers from reset. |
| 3 | Defer until stock execution reaches SEALS or needs it. Then trace the preboot receiver and the stock EAX loading boundary. Identify the actual execution context and distinguish peripheral DMA, memory protection and CPU/IRQ effects. | Reproduce the original request, wait on real modeled completion and compare against a corroborated response or stop at the first unsupported dependency. |
| 4 | Reuse the read-only NOR array and the verified behavior from the existing USB and NOR component fixtures as test references. Port controller and storage mechanics only after their registers are grounded. | The existing `replay_ipl_lab.py --usb-service` still leaves the stock gate closed for inert traffic. Its default run retains the snapshot and fault regressions. A positive deployment replay requires authorized artifacts and stock package checks. |
| 5 | Compare original NOR and prototype 001 once the board can reach Linux through the original path. | Obtain the stock `lcramfs` mount, init and integrity outcomes on both disposable images, with differences attributed to observed checks. |

The saved reset and RAM test output (referenced artifact excluded from this release) records the starting baseline. No physical device or debug cable was used.

## Native sparse machine

The project now builds a native `-M p905i` target for QEMU 10.0.13 with a single ARM1136 CPU and a fixed sparse map. The stock reset starts at PC zero. The read-only array serves the complete stock 128 MiB NOR. The two anonymous RAM windows are rounded outward to pages for the verified early workspaces, stack neighborhoods and regression sentinels. They are model bounds. Physical memory capacity, aliases and other usable ranges remain open.

| Physical interval | Implemented behavior |
| --- | --- |
| `0x00000000,0x08000000)` | Direct boot NOR array reads from an exact-size raw snapshot. A guest write stops with a NOR diagnostic. Flash command and polling behavior are deferred. |
| `[0x8022b000,0x8024e000)` | Writable early IPL RAM. Covers the verified stock copy/clear range and one preceding page for the lower boundary test. |
| `[0xa0000000,0xa0005000)` | Writable stack and initializer RAM. Includes the stock stack tops and `[0xa0004000,0xa000415b)` initializer range. |
| `[0xdc140000,0xdc140100)` | P905i device-controller MMIO fixture. The physical base is present in the recovered IPL USB transaction fixture. Implements the tested selected-EP, status/count, EP8 RX FIFO/acknowledgement and EP7 TX FIFO paths. The board IRQ line is not routed because the interrupt controller and UDC source number remain unmodeled. |
| `[0xd5110000,0xd5110100)` | IPL diagnostic UART transmit fixture. A 32-bit write at offset `0` emits its low byte to the QEMU serial chardev (`-serial stdio` or `-serial file:<path>`). A 32-bit read at offset `0x14` returns `0x20` solely to satisfy the observed transmitter poll for bit 5; this is a documented synthetic-ready assumption, not a measured reset value. Every other access fails with an address/PC diagnostic. No UART input, baud timing, interrupt, or full register behavior is modeled. |
| All other 32-bit addresses | A low-priority trap intercepts unimplemented transactions. It reports access width, direction, address and the active CPU's PC, then terminates the run with error before a value reaches the guest. The trace tests use one guest instruction per TCG translation block. |

The original IPL ran from reset to the same first board read. This time the stock instruction at `0x6404` issued the read and the native memory-region callback received it. It terminated at `0xd41901e4` without returning a value. The IPL made no further progress through reset-time hardware setup. Both original copy/clear routines separately completed on the actual sparse map with full output and sentinel checks. The regression also compared NOR bytes at both ends of the mapped array, rejected a byte write in an unmapped gap and a word write into NOR, and rejected an incomplete image. The disposable NOR digest matched stock after the tests. See the [native test log (referenced artifact excluded from this release).

### Fail-stop MMIO CPU-state diagnostics

Unsupported accesses now report direction and width, the absolute address in the P905i physical system map, PC, LR, architectural CPSR, ARM/Thumb state, and region. The catch-all MMIO aperture is rooted at physical address zero, so its `hwaddr` callback value is the absolute address; the regression also exercises the NOR subregion and preserves its separate region label. CPU state comes from the permanent QEMU 10.0.13 ARM API (`CPU_GET_CLASS(cpu)->get_pc`, `ARM_CPU(cpu)->env.regs[14]`, `cpsr_read`, and `env.thumb`). The report is flushed with `fflush(NULL)` before the existing process exit. An absent current CPU is printed as unavailable. This changes diagnostics only: unsupported reads still terminate before returning a value, writes still terminate, and the stock execution path/register semantics are unchanged.

`firmware-analysis/qemu-p905i/test_native.py` now runs an independent ARM guest sequence that sets LR to `0x5a`, sets the CPSR C and Z flags with `CMP r0,r0`, then reads the unsupported word at `0x81000000`. It verifies the reported faulting PC (`0xa000000c`), LR, ARM state, region, direction/width, and CPSR flag bits. The observed report was `PC=0xa000000c LR=0x0000005a CPSR=0x600001d3 ARM`. The same board regression retains stock reset fail-stop at `0xd41901e4`, both RAM initializer checks, NOR write protection, unmapped access checks and short-image rejection; the disposable NOR SHA-256 remained unchanged. Re-run with:

```sh
firmware-analysis/toolchains/p905i-qemu-working/scripts/build.sh
python3 -B firmware-analysis/qemu-p905i/test_native.py \
  firmware-analysis/toolchains/p905i-qemu-working/build/qemu-system-arm
```

### First reset register

The evidence associates physical `0xd41901e4` with **GPIO handling around idle and restart**. The exact register name, cold-reset value, retention and field definition remain unknown. The board model therefore continues to fail-stop here. Returning either branch value would select real GPIO side effects without evidence for the reset state.

| Source | Evidence |
| --- | --- |
| First-stage IPL `0x63fc–0x6434` | Reads base `0xd4190000` plus `0x1e4`. Exactly 1 selects clearing bit 5 at `0xd4152010` and `0xd415401c`. |
| Separate NOR boot continuation `0x100060–0x100098` | Repeats the same address, comparison and bit clears. |
| Stock Linux `lib/modules/2.4.20/idle.o` | `ppm_idle1_gpio` at `.text+0x2e94` and the idle-3 path at `.text+0x35cc` compare `0xf01901e4` to 1 before setting bit 5 at `0xf0152010`, or at both `0xf0152010` and `0xf015401c`. The matching offset, compare and companion addresses corroborate the Linux alias. |
| Linux driver initialization | `Hcm_romdata_read_knl` at `.text+0x48` populates `gppm_nvm_data` from selector `0x61c`. Bit 0 of byte 6 selects the write of 0 at `.text+0x1a8` or 1 at `.text+0x430` to the same Linux address. The companion GPIO configuration changes on both branches. These post-boot writes explain the software use. They leave the cold reset state unverified. |

This is enough to classify the register by its implemented role, but it gives no basis to choose a cold-reset value. Linux reads the same field after applying a configuration-dependent initialization; those later writes cannot establish its earlier IPL value. In particular, neither hardcoding `0` nor `1` is justified: the IPL compares exactly against `1`, and that branch clears bit 5 in two other GPIO-related registers. No peripheral model was added in this pass, so the existing board regressions remain the acceptance baseline. Next evidence should establish the pre-Linux reset/retention source for this word (or a model-matched stock reset trace); until then execution correctly stops at the access. [Original reset evidence](IPL_BOOT_STAGES.md) · Linux module provenance (referenced artifact excluded from this release)

The focused cross-check of all five Stage 1 GPIO-related addresses (`0xd41901e4`, `0xd4152004`, `0xd4152008`, `0xd4152010`, and `0xd415401c`) against `idle.o`, `ccpu_swdl.o`, and the kernel candidate is recorded in [GPIO_HARDWARE_ANALYSIS.md](GPIO_HARDWARE_ANALYSIS.md). It confirms 32-bit word operations and conditional bit-5 control sequences, but no pin direction/configuration semantics or reset values. The strict machine remains unchanged.

### Build and run

From the project root, the saved Ekibox binary and its build/test inputs can be verified and replayed with the following commands.

```sh
(cd firmware-analysis/derived/qemu-p905i && sha256sum -c SHA256SUMS)
python3 -B firmware-analysis/qemu-p905i/test_native.py \
  firmware-analysis/derived/qemu-p905i/qemu-system-arm
```

To rebuild, supply a disposable unpacked QEMU 10.0.13 source tree and a separate empty build directory. The script adds the board source and target configuration to that tree. GCC, Python with venv, Meson, Ninja, pkg-config, and GLib, zlib and libfdt development files must be visible. The tested source was Debian `1:10.0.13+ds-0+deb13u1`. Its upstream source archive SHA-256 was `6a0888e806c2ffc0c5f0733e974f9aea55491950d3c47c98669c8b236dde59ae`. QEMU and its build dependencies were unpacked into a disposable directory. No system packages were installed. The Debian build omits unrelated firmware blobs.

```sh
sh firmware-analysis/qemu-p905i/build.sh /path/to/disposable/qemu-source /path/to/empty-build
python3 -B firmware-analysis/qemu-p905i/test_native.py /path/to/empty-build/qemu-system-arm
```

The native implementation covers CPU reset, direct NOR reads, two RAM windows, the bounded UDC MMIO/FIFO fixture and transaction diagnostics. A test-only Unix chardev path now injects USB/IP bulk OUT traffic into the system-mode UDC for an independently authored polling guest and routes its EP7 response back to USB/IP. Routed UDC interrupts, controller reset/timing behavior, NOR programming and all SEALS behavior remain unimplemented. EP0 enumeration in this hybrid test still uses the separate user-mode stock IPL worker. It is not evidence that the retail USB driver initializes or communicates successfully under full system boot. Further SEALS investigation is deferred until stock execution reaches it or another concrete implementation dependency appears.

The permanent QEMU 10.0.13 build adds `p905i-usb` at `0xdc140000`. `firmware-analysis/qemu-p905i/test_usb_system.py` tests the register/FIFO fixture. `firmware-analysis/p905i_usbip_lab.py --system-mode-qemu <binary>` runs the polling guest through the test-only chardev adapter and checks 8- and 64-byte USB/IP bulk round trips. The owner reports the native VHCI/libusb system-mode variant passed on Ekibox, including enumeration, descriptor access, bidirectional synthetic transfers and clean removal. This supersedes only the earlier restricted-container blocker; the guest/polling and hardware-model limits remain. The complete test environment is frozen at `baselines/p905i-usb-system-v1/`. Build and test details are in [the USB/IP report](P905I_USBIP.md#permanent-system-mode-qemu-build-and-udc-mmio-fixture).

### IPL diagnostic UART fixture

The separate `p905i-uart` SysBus device maps the diagnostic backend observed in the NOR at `0xd5110000`. The factory diagnostic writer is mode-gated and polls offset `+0x14` for bit 5 before writing a character to offset `+0`. The mapped Linux serial line is separately recorded at `0xf1110000`; the current evidence does not equate the two paths or establish an external connector route. This is an output fixture, not a complete serial controller. Unsupported offsets and access widths stop the emulated run rather than returning fabricated data.

`firmware-analysis/qemu-p905i/uart_mmio_guest.S` and `test_uart_system.py` independently exercise the MMIO path. The synthetic ARM guest emitted `P905I UART GUEST OK\r\n`; the host log matched byte-for-byte. The existing `test_native.py` board suite also passed after integration, including expected fail-stop at the unresolved reset read `0xd41901e4`, both RAM initializer cases, unmapped/NOR write checks, and the short-image rejection. The regular stock boot therefore remains blocked before it can reach the diagnostic UART; no stock IPL UART output is claimed.


## Stock-kernel timer and RTC evidence inventory (2026-12-02)

The current extracted kernel evidence does **not** establish a system-timer MMIO block. Searches of the preserved board evidence, kernel headless notes, and P905i source inventory produced no timer initialization routine, timer IRQ registration, timer register address, access width, or timer diagnostic string. The firmware banner identifies Linux 2.4.20/MontaVista on UNIPHIER4M, but architecture-family references alone cannot supply handset-specific timer semantics. No timer model or guessed clock rate was added.

The RTC is better evidenced but is not itself proof of the periodic system tick. Raw NOR export records map `get_rtc_time` to kernel address `0xe7c8e078` and `rtc_get_time_and_adjust` to `0xe7c8f680`. An init-like routine at raw offset `0x07b4aec0` calls the former, conditionally calls the latter, and registers `driver/rtc`. The recovered inventory also names `/dev/rtc` and `RTC_counter`; the direct device ABI, RTC MMIO registers, access widths, clock source, and relationship to scheduler ticks remain unresolved. See `native-clock-smoke/stock-evidence.md` §RTC initialization evidence.

**Next evidence needed:** recover the stock ARM kernel architecture timer setup code (including timer interrupt handler registration and clock-rate source) and identify its concrete platform callback and MMIO references. Until then, ordinary timer hardware inventory remains incomplete and must not be emulated from generic ARM conventions.

## Synthetic framebuffer display lab (2026-12-02)

Stock software provides the best-supported display target at the fbdev interface: `Xfbdev` opens `/dev/fb0`, obtains framebuffer metadata with standard fbdev ioctls, mmaps the buffer, accesses `/dev/fb1`, and uses vendor LCD screen-mode ioctls. `lcddrv.o` exposes display on/off, ioctl, rotation, and backlight functions. This evidence does not identify the actual LCD controller registers or prove the fbdev memory layout and scanout path. See [the focused display report](P905I_DISPLAY_LAB.md).

For independent guest testing, added `p905i-display-lab` and `p905i-fb-lab` in the permanent QEMU source tree. It is a separate minimal ARM1136 machine; the existing strict `p905i` machine is unchanged. The lab uses test-only addresses `0x10000000` (registers), `0x10001000` (2 MiB framebuffer RAM), and `0x80000000` (guest RAM). It accepts width/height/stride plus a synthetic RGB888-in-32-bit format and commit operation, then emits P6 PPM over the serial chardev. The current maximum mode is 480×854. These are lab semantics, not inferred P905i hardware semantics. Reads and unsupported writes fail-stop.

`qemu-p905i/framebuffer_guest.S` creates an 8x8 test pattern. `test_framebuffer_lab.py` checks every output byte and pixel. A separate freestanding ARMv6 C renderer in `clock_renderer.c` receives caller-supplied time and pixel-buffer inputs; `clock_framebuffer_guest.c` supplies deterministic `12:34:56 / 2026-12-02` and commits the rendered 480×854 image. Its PPM passes the full-frame checksum and representative pixel checks; a PNG preview is preserved. The existing `test_native.py` suite also passed, including the expected strict-board fail-stop at `0xd41901e4`, the two RAM initializer checks, and the unchanged NOR digest. Machine listing reports both `p905i` and `p905i-display-lab`. Reproduction and the remaining display evidence needed before modeling real P905i scanout are in `P905I_DISPLAY_LAB.md`.

Timer findings remain preserved and deferred. No timer implementation or renewed timer research was part of the display work.

## Synthetic GPIO register lab (2026-12-02)

Added the independent `p905i-gpio-lab` machine and `p905i-gpio` SysBus device in the permanent QEMU working source at `toolchains/p905i-qemu-working/qemu-source/hw/arm/p905i-gpio-lab.c`. It has a synthetic two-register bank at lab-only address `0x10000000` (offsets 0 and 4). Both registers support aligned 32-bit reads/writes and retain their values. The device has configurable `initial0` and `initial1` properties; the regression sets them with QEMU `-global p905i-gpio.initial0=...` and `initial1=...`. These semantics and address are solely a test fixture. They do not model or identify P905i GPIO hardware, and the strict `p905i` machine and its cold-reset behavior are unchanged.

The independently authored ARMv6 guest in `qemu-p905i/gpio_mmio_guest.S` clears bit 1 of register 0 and sets bit 1 of register 1 using read-modify-write sequences. Starting from `0xa5a55a5a` and `0x12345678`, the guest read back `0xa5a55a58` and `0x1234567a`; a host-side GDB read of the guest mailbox verified both final values and the guest success flag. `test_gpio_lab.py` also checks that a byte access to the GPIO register, a word read at unsupported register offset `+8`, and an unmapped word read at `0x20000000` fail with the enhanced address/direction/width/PC/LR/CPSR/state/region diagnostic. No invalid access returns synthetic data.

Rebuild and run the GPIO and preserved baseline regressions from the project root:

```sh
firmware-analysis/toolchains/p905i-qemu-working/scripts/build.sh
python3 -B firmware-analysis/qemu-p905i/test_gpio_lab.py \
  firmware-analysis/toolchains/p905i-qemu-working/build/qemu-system-arm
python3 -B firmware-analysis/qemu-p905i/test_native.py \
  firmware-analysis/toolchains/p905i-qemu-working/build/qemu-system-arm
python3 -B firmware-analysis/qemu-p905i/test_framebuffer_lab.py \
  firmware-analysis/toolchains/p905i-qemu-working/build/qemu-system-arm
python3 -B firmware-analysis/qemu-p905i/test_uart_system.py \
  firmware-analysis/toolchains/p905i-qemu-working/build/qemu-system-arm
```

All four regressions passed. Strict `p905i` still stops at `0xd41901e4`; the original NOR hash remained unchanged. The framebuffer image checks and UART byte-for-byte output checks still pass. This lab demonstrates ordinary GPIO-style register RMW test plumbing only; no physical GPIO reset values, timing, interrupts, pin behavior, or Linux compatibility are claimed.
