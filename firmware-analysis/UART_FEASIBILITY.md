# P905i application-CPU UART feasibility

The recovered kernel contains board-level setup for serial line 0 and a `ttyS` console implementation with a **9600 baud, 8N1 fallback**. That gives a useful offline decode setting if a waveform is captured. Neither the live line rate nor a retail-board pad and its voltage have been verified. The safest useful hardware milestone is one receive-only capture of a normal boot after the board and electrical prerequisites below are established. A diagnostic stream would prove output access. An authorized interactive route requires separate evidence.

## Recovered configuration

Addresses in the table are raw NOR offsets. The board's kernel virtual addresses used by literal pointers have an additional `0xe0000000` in this range. Each observation comes from the working copy.

| Location | Verified evidence and limits |
| --- | --- |
| `0x07b4d404` machine record and `0x07b43fc4` board fixup | The `UNIPHIER4M` machine record links the board fixup and the callback at `0x07b44080`. The fixup formats `root=/dev/null mem=%uK   rootflags=physaddr=0x%08x ramdisk_blocksize=4096` from `0x07d396a8`. This specific generated string contains no `console=` override. The generic kernel recognizes `console=` at `0x07d6a6a8`; its presence alone supplies no active boot selection. |
| `0x07b44080 → 0x07b43ffc → 0x07b493d0` | The board callback builds a serial registration record. The registration routine reads line number from offset 4, baud base from offset 28, IRQ from offset 12, and the I/O memory pointer from offset 44. In this record those are line **0**, baud base **3,000,000**, IRQ **20**, and mapped address **`0xf1110000`**. The error literal at `0x07b4407c` points to `Could not register ttyS0!`. The baud base is a divisor input. The mapped address is a software register address. |
| `0x07d5d73c` and `0x07c2db00` | The `ttyS` console record points to a write routine at `0x07c2d92c` and setup at `0x07c2db00`. Setup initializes 8 bits and parity `n` at `0x07c2db18–24`. With no options, it reaches the fallback word `0x00000c8d` at `0x07c2dcd8`. An explicitly parsed rate of 9600 takes the same branch. The fallback has no extra stop bit or requested hardware flow control. The parser also recognizes other rates, including the 115200 literal at `0x07c2dcd0`. This establishes a software fallback and selectable rates for a registered console. It leaves the console binding and live rate open. |
| `0x07d3fd04–0x07d3fd1c` and stock modules | The kernel serial type table names PXA UART, ACPU UART and UniPhier3M UART. These are driver type names. `UartDD.o` contains six COM interrupt handlers and `UartBT.o` imports its COM functions and contains Bluetooth-side control symbols. Linux also lists `/dev/ttyS0` through `ttyS2`, `/dev/Uart1D`, and `/dev/UartBT`. Multiple serial paths are present, so UART-shaped traffic alone cannot identify the ACPU Linux console. |
| Stock `etc/inittab`, `etc/rc`, `etc/init.d/chkconsole.sh` | BusyBox init starts `/etc/rc` and has a respawn entry for `/bin/sh` without a named tty in that entry. `/etc/rc` emits `RC start`. `chkconsole.sh` uses the status from `chkcon` to select logging behavior. It starts logging and alters printk verbosity on the selected branch. This does not establish where stdin is attached or who can access it. |

The pre-kernel NOR contains `IPL Error No %d` at `0x00014f10` and `0x000e803c`, and `UART E Framing` and `UART E Overrun` at `0x000e885a` and `0x000e886c`. An application-block diagnostic banner at `0x0014963a` names the P905i. A string at `0x0016b8f4` refers to normal serial mode and ACPU control. These are evidence of IPL and factory diagnostic strings. The corresponding output devices, mode entry, whether an ordinary boot calls these paths, and the IPL baud rate are unresolved. In a capture, the Linux version banner, `Kernel command line:` and `RC start` would identify later stages more strongly than printable characters alone. No serial output has yet been captured from this handset.

The period generic serial implementation also uses 9600 8N1 in its setup routine. The P905i disassembly above is the handset-specific basis. [Period Linux serial source](https://kernel.googlesource.com/pub/scm/linux/kernel/git/ralf/linux/%2B/213d64cbb1a7a54e3051630c601b435936a7bf29/drivers/char/serial.c) · Board record and stock files (referenced artifact excluded from this release) · [Earlier console research](NATIVE_DEPLOYMENT.md#deployment-and-programming-evidence)

## Physical evidence

- The UCE207002A regulatory filing identifies an exact-model Rev C sample, with separate APCU and CCPU firmware versions. The public exhibits inspected supply external and test-setup photos. They yielded neither a useful motherboard view nor a pad map. The project handset's board revision has not been confirmed. [FCC exhibit index](https://fccid.io/UCE207002A) · [Exact-model test report, p. 5](https://fccid.io/UCE207002A/Test-Report/Part-15-225-Test-Report-856149.pdf)
- The Japanese Kakaku photo index looked promising because several captions say “disassembled” or “board.” The original post shows a **Sharp KC-D50 air purifier** photographed using a P905i. That index offers no P905i board evidence. Japanese searches for `P905i 分解 基板`, `シリアル`, `テスト端子`, `回路図` and `保守` surfaced no usable exact-model motherboard photo or service pinout. P905iTV material describes a separate handset. [Misindexed photo and original model](https://bbs.kakaku.com/bbs/J0000010005/SortID%3D20804973/ImageID%3D2904152/) · [P905iTV developer interview](https://www.itmedia.co.jp/mobile/articles/0804/03/news128_3.html)
- Panasonic's product catalog identifies **UniPhier 4M** as **MN2CS0036**. No public pinout or pad electrical specification for that part and board was located. Mainline U-Boot UniPhier documentation describes later evaluation boards such as LD4, sLD8 and Pro4. Their pin assignments, strap combinations and levels supply no P905i test-point evidence. [Panasonic product catalog, p. 21](https://holdings.panasonic/global/corporate/sustainability/pdf/edb08e.pdf) · [Later UniPhier reference boards](https://qemu.googlesource.com/u-boot/%2B/refs/tags/v2025.07-rc3/doc/README.uniphier)

**Physical prerequisite.** Obtain an exact-model schematic or clear, oriented photographs of both faces of a matching board with its revision marks. Use those to nominate accessible pads with a specific basis, such as a silkscreen label or a trace toward the ACPU serial circuitry. Ground and signal level must still be checked on the unit under test. A visually plausible row of pads does not establish its function.

## Receive-only procedure for a later session

### Equipment

- Magnification or a macro camera, an ESD-safe nonconductive fixture, and fine insulated probe tips that can be held without bridging adjacent pads.
- Digital multimeter for verifying the ground reference with the handset unpowered. Use a high-impedance oscilloscope input with a compensated 10× probe and short ground return for the first powered measurement. Use instrument-approved isolated or differential measurement if the grounding arrangement cannot be established. Leave the oscilloscope protective earth connected. [Tektronix passive probe characteristics](https://www.tek.com/en/datasheet/passive-10x-voltage-probe-0)
- Optional logic analyzer with published input thresholds and limits for the **measured** rail, ideally with adjustable thresholds for low-voltage logic. For example, a 2.0 V minimum high threshold cannot reliably capture a 1.8 V signal. A compatible scope with waveform export can perform the whole receive-only test without a USB UART adapter. [Logic analyzer input threshold examples](https://www.saleae.com/support/specifications-hardware/electrical-characteristics/supported-voltages)

### Capture and stop conditions

1. Record the exact board marking, photograph and annotate the candidate pad and verified ground. With all cables and power removed, establish the intended ground reference against a known board ground such as battery negative. If safe, stable, non-permanent probe contact or a known ground cannot be established, stop. Leave undocumented connector pins, neighboring pads and boot straps untouched.
2. Use the handset battery as the only power source for an ordinary boot. Keep charger and USB cables disconnected. Connect the scope reference only to verified ground and the probe tip only to one candidate. Measure the idle and active extrema, including any overshoot. Stop if the contact slips, the handset resets unexpectedly or heats, the signal is outside instrument limits, or the ground arrangement is uncertain.
3. Record a boot waveform and measure short edge-to-edge intervals to estimate the bit time. Use an analyzer only after confirming its input limits and thresholds cover the measured signal, with a sample rate at least about ten times the estimated symbol rate. For the initial 9600–115200 range, 2–5 MS/s is a practical analyzer setting if memory permits. Attach only ground and the analyzer's high-impedance input. Leave handset RX, all external outputs, flow control, and power pins disconnected. The handset's logic voltage is unknown. RS-232, a fixed 5 V interface and an unverified 3.3 V adapter are unsuitable for this first connection.
4. Decode offline. Try 9600 8N1 where the waveform supports its roughly 104 µs bit time. Use measured timing for other rates, such as about 8.68 µs at 115200. Decode different boot phases separately if the rate changes. Save the original waveform, timestamps, pad photo, voltage and threshold settings, decoded bytes, and the text that identifies the boot stage. Garbled or absent output leaves the pad, timing, and console enablement unresolved. Stop rather than transmitting, shorting pads, or changing a boot or NVM setting to make output appear.
5. End the test after capture even if a prompt appears. Classify an IPL or Linux stream as **diagnostic output**. A prompt may indicate an input path, but still supplies no authorization or shell proof. A later interactive trial would need an established authorized access method. No serial input, login attempt, firmware write, or mode change is part of this procedure.

## Reproduction

Use the NOR working copy. The first file is a search window, spanning early NOR and the beginning of Cramfs. The second begins at the observed kernel boundary.

```bash
p905i_uart_work=$(mktemp -d)
dd if=firmware-analysis/raw/dump_nor.bin of="$p905i_uart_work/early.bin" \
  bs=1M count=12 status=none
dd if=firmware-analysis/raw/dump_nor.bin of="$p905i_uart_work/kernel.bin" \
  iflag=skip_bytes skip=$((0x07b40000)) status=none
sha256sum "$p905i_uart_work/"*.bin
strings -a -t x "$p905i_uart_work/early.bin" | rg 'IPL Error|UART E|ACPU control mode'
arm-none-eabi-objdump -D -b binary -m arm --adjust-vma=0x07b40000 \
  --start-address=0x07c2db00 --stop-address=0x07c2dce0 "$p905i_uart_work/kernel.bin"
```

The 12 MiB window hashes to `7ad565ed6971b8fbc2ea2b81976324661067297a43249e816e49ff265f8019db` and the kernel-tail slice to `711a24c72f6812d7d0ca26ceeafb1ec646e13bb64580bb51b8fc0575c33fc9ac`. For module inspection, the working Cramfs needs the project's [direct-page extractor](extract_nor_elf.py), imported as a library for `lib/modules/2.4.20/UartDD.o` and `UartBT.o`. Their hashes are `a15a1ee6d4610c92fc9b4c57b978a4d5bb20be8c463640f281bc93487a09b29b` and `90dd71abdbe4792f72efea5462671e383b9b82610c2f57d3a4765fc7bc993315`, respectively. The original NOR, OneNAND and OOB hashes matched. This pass made no handset connection or change. Original checksum manifest (referenced artifact excluded from this release)
