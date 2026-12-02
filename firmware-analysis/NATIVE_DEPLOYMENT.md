# P905i native Linux deployment follow-up

The checksum-matched timestamp probe now runs on QEMU ARMv6. The recovered P905i kernel independently confirms the syscall encoding it uses. Native MTD maintenance code is present in the stock filesystem, but a supported way to start a custom process or program the handset from outside remains unverified. The next candidate to investigate is the stock application-CPU console.

## ARMv6 run on Ekibox

QEMU user and system mode both report Debian 10.0.13. The existing documented embedded-GCC recipe rebuilt the original 5,364-byte executable with SHA-256 `d82517242d174a7a62ca670b0fcf17ec5f74af2193e9542c33d47a9c1146e2f9`. The source was unchanged. [Build recipe](NATIVE_LINUX_CLOCK.md#host-only-smoke-test)

```text
Host UTC before                  04:52:28
qemu-arm -cpu arm1136 -strace clock.arm
  gettimeofday(..., NULL) = 0 (tv_sec=1795927948, tv_usec=552634)
  stdout                         04:52:28
  write(1, ..., 9) = 9
  exit(0)
Host UTC after                   04:52:28
arm1136-r2                       04:52:28
arm1176                          04:52:28
arm11mpcore                      04:52:28
```

A separate `arm-linux-gnueabi-gcc 14.2.0` build also ran on `arm1136` and exited zero with the same three syscalls. To reproduce, substitute the Linux cross-compiler in the original recipe and add `-no-pie`. Keep `-mabi=apcs-gnu -mfloat-abi=soft -static -nostdlib` and the source's explicit SWI instructions. The second ELF is separate, with entry `0x10160`, an additional `PT_GNU_STACK`, and SHA-256 `e6f116a949e82ed2074df051049663b7f69b2289d44ca33998886d22717cff9a`. Both are freestanding and require no dynamic loader. The original checksum-matched build remains the reference specimen.

User-mode QEMU translates the process syscalls to Ekibox. It tests instruction execution and syscall arguments, while the actual handset ELF parser, RTC and drivers require their own evidence. Installed system-mode QEMU lists ARM RealView and Versatile boards, with no P905i/UniPhier 4M target in the machine list. A generic boot would exercise a different kernel or board. [QEMU user-mode documentation](https://www.qemu.org/docs/master/user/main.html) · [QEMU RealView board documentation](https://www.qemu.org/docs/master/system/arm/realview.html)

## Compatibility with the retail kernel

Disassembling the NOR working copy confirms the recovered Linux 2.4.20 syscall path itself. Raw NOR offsets below use the kernel start at `0x07b40000`. The commands for cutting and disassembling that working copy are in the evidence appendix. [Working-copy recipe](native-clock-smoke/stock-evidence.md#inputs-and-extraction)

| Raw NOR address | Evidence |
| --- | --- |
| `0x07b53264–0x07b5326c` | Tests the saved Thumb-state bit. In ARM state reads the triggering instruction from `[lr-4]`. In Thumb state it adds the legacy base to the number in `r7`. |
| `0x07b532c0–0x07b532c4` | Clears the instruction's high byte and XORs `0x900000` to obtain the syscall index. The smoke probe enters in ARM state and uses this immediate convention. |
| `0x07b532d8–0x07b532dc` | For the in-range case, indexes the kernel dispatch table with the resulting number. |
| `0x412b78a0` in stock libc | The recovered glibc `gettimeofday` wrapper issues `svc 0x90004e`, exactly the same instruction as the probe. This address is a library ELF VA. |

Stock Xfbdev and `libc-2.3.2.so` carry a GNU Linux ABI note of **2.4.17**. The installed Debian armel glibc carries **3.2.0** and ships for the modern ARM EABI. Its default toolchain output and libraries are therefore unsuitable as drop-in dependencies for Linux 2.4.20. The freestanding probe deliberately links neither libc. It uses the legacy signed 32-bit time structure. The probe's ELF flags `0x600`, OSABI byte `0x61` and program header layout differ from the stock executables examined, which have flags `0x206` and OSABI byte zero. Retail loader acceptance, process permissions, and stdout availability remain to be tested. Keep dynamic development tied to a compatible sysroot and stock shared-library interfaces.

## Deployment and programming evidence

| Candidate | What the P905i evidence establishes | Remaining dependency and risk |
| --- | --- | --- |
| Stock Linux console | Cramfs `etc/inittab` starts `/etc/rc` and includes a respawn entry for `/bin/sh`. `/etc/rc` mounts `/tmp` and `/tmp2` as tmpfs from fstab. The raw kernel contains `ttyS`, `ACPU UART`, and serial console support strings, and the filesystem lists `/dev/ttyS0` through `ttyS2`. The fixed board command line recovered so far contains no explicit `console=` selection. The stock `chkconsole.sh` uses `chkcon`'s status to configure logging, and that binary contains NVM-device paths. | No PCB pin, voltage, selected console, owner-accessible login, or staging channel established. A documented or normally authorized console would allow a RAM-only launch under the stock kernel. Passive observation can test for console output before any input or device commands. |
| Native in-system flash maintenance | `usr/etc/bin/mtd_test` is a 30,588-byte ARM ELF in stock NOR Cramfs. Its usage includes device information, read, page and OOB operations, erase, and image copying. The device-info handler's call at VA `0xb890` uses the Linux MTD information ioctl value `0x80204d01` from `0xba48`. This is in-system maintenance code with a local file descriptor. | Requires stock-process execution and an independently verified mapping of device nodes and write permissions. The NAND-oriented help gives 512-byte page and 16-byte OOB assumptions, which should not be applied to the P905i's captured 2,048-byte data and 64-byte OOB per page. No successful programming, restore, bootable image specification, or host transport follows from the tool's presence. |
| Carrier firmware update | DoCoMo documents handset-side download, rewrite and reboot, SSL server validation, and repair-counter referral after failed rewrite. Recovered `adl_app` and `libairm.so` stage the download for the early-NOR AIRDELTA rewrite path. See [firmware update architecture](STOCK_FIRMWARE_UPDATE.md). | An authorized offline input, complete target region map, package authentication and independent recovery remain unverified. [Retail update bulletin](https://www.docomo.ne.jp/english/binary/pdf/info/notice/page/p905i_software_071206.pdf) · [Japanese manual, pp. 434–439](https://www.docomo.ne.jp/binary/pdf/support/manual/p905i/P905i_J_23.pdf) |
| Debug IPL and standard USB | Debug VID/PID `0a3c:000d` and raw acquisition are already confirmed. Retail USB supplies removable storage and communications in separate modes. | The P905i-specific supported native launch, programming and restore operations remain unknown. Later model eMMC workflows supply no evidence for this model's NOR and OneNAND devices. [Debug USB capability inventory](DEBUG_USB_RESEARCH.md) |
| Board UART, JTAG or external programmer | The Panasonic catalog identifies UniPhier 4M as MN2CS0036. The FCC filing identifies a Rev C test unit and includes external photos and regulatory documents. Searches for P905i UART/JTAG and Japanese repair or programming documentation surfaced no verified board pinout, P905i programmer, service schematic, or programming fixture documentation. The companion CD-ROM search remains with the owner. | Exact board revision, pinout, logic levels and flash package identification are required before connecting bench equipment. Neither JTAG access nor an external flash recovery workflow has been demonstrated. Incorrect electrical connections can damage the handset independently of flash contents. [Panasonic SoC listing, p. 21](https://holdings.panasonic/global/corporate/sustainability/pdf/edb08e.pdf) · [FCC filing index](https://fccid.io/UCE207002A) · [FCC test report, p. 5](https://fccid.io/UCE207002A/Test-Report/Part-15-225-Test-Report-856149.pdf) |

The direct-page extractor recovered the update and console ELF files from the NOR Cramfs working copy. Plain `7z e -so` recovered the boot scripts and `usr/etc/bin/mtd_test`. The `mtd_test` SHA-256 is `24f499887c3a0c07765ef722eff3ecfd48391abd9cbde979d7bbcd45a500f7e5`. Its information handler branches to PLT `0x86c8`, whose GOT slot `0x16a4c` contains `0x412635f0`, the recovered glibc `ioctl`. This confirms the interface and request argument statically. Device permissions and the driver response remain untested. Firmware executables were inspected statically. The OneNAND reconstruction gaps do not affect these NOR results.

## Next experiment

The [UART follow-up](UART_FEASIBILITY.md) identifies the stock line-0 registration and 9600 8N1 software fallback. It records the board evidence still needed and the receive-only equipment and stop conditions.

Use a single **receive-only capture of an ordinary stock boot** once the application-CPU UART output, ground and voltage are independently identified for the actual board. The success criterion is readable Linux boot text or a console prompt that can be associated with the stock boot scripts. This would establish a physical output path. It requires no transmitted input, flash operations, or modified debug cable. A silent capture leaves the selected port, logging state and accessible console unresolved. If it reveals a documented or normally authorized interactive console, the first execution test is the checksum-matched timestamp probe staged in tmpfs with stdout returned to that console.

Until the pad mapping is available, the immediate offline step is to correlate board revision and application-CPU serial hardware from a matching schematic, clear board photos and physical continuity evidence. Given an accepted risk of losing this handset, pursue experimental programming only when the exact flash target, input format, verification, and effect on the boot or recovery path are understood well enough to define a specific trial. In particular, boot-chain changes can also remove the interface expected to perform recovery.

No hardware operations were performed this session. All three source dumps and the matching OneNAND OOB passed verification against the original manifest (referenced artifact excluded from this release).
