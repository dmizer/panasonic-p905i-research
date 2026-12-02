# P905i display and framebuffer lab

## Evidence and implementation boundary

The recovered stock software supports a framebuffer-facing display path, but the available evidence does not identify enough of the P905i LCD controller to model its physical register behavior.

Confirmed software evidence in `native-clock-smoke/stock-evidence.md`:

- Stock `Xfbdev` opens `/dev/fb0` read/write, performs standard framebuffer ioctls (`0x4600`, `0x4602`), mmaps the returned framebuffer length, and accesses `/dev/fb1` as a second framebuffer endpoint.
- It also issues vendor-specific LCD screen-mode ioctls (`0x4627`, `0x462c`); stock messages identify `FBIOPUT_LCD_SCREENMODE` for fb0 and fb1.
- Recovered `lcddrv.o` contains `p_lcd_disp_on`, `p_lcd_disp_off`, `p_lcd_ioctl`, rotation and backlight functions. The filesystem has framebuffer device entries `fb0`, `fb1`, `fb2`, plus `lcddrv` and `omaplcd` device names.

These observations establish a stock Linux framebuffer/LCD software interface. They do **not** establish the physical scanout controller, MMIO base/register map, pixel formats, DMA behavior, clocking, panel timing, or the relationship among fb0/fb1/fb2 and the two device names. The module's symbol names alone do not establish hardware register semantics. Therefore no real P905i LCD controller is claimed or emulated here.

## Synthetic QEMU demonstration

Added a separate `p905i-display-lab` machine and `p905i-fb-lab` SysBus fixture. The existing `p905i` machine's initialization and fail-stop MMIO behavior are unchanged. The lab machine has an ARM1136 CPU, 16 MiB synthetic RAM at `0x80000000`, and a test-only framebuffer device at `0x10000000`. The synthetic framebuffer supports the initial 480×854 mode with 2 MiB of pixel memory. These addresses and operations are chosen for the test and are not P905i hardware discoveries.

The fixture's explicit synthetic contract is:

| Address | Test-only meaning |
| --- | --- |
| `0x10000000 + 0x00` | 32-bit width |
| `0x10000000 + 0x04` | 32-bit height |
| `0x10000000 + 0x08` | 32-bit byte stride |
| `0x10000000 + 0x0c` | format `1`: little-endian 32-bit `0x00RRGGBB` pixels |
| `0x10000000 + 0x10` | write `1` to emit a frame |
| `0x10001000–0x10200fff` | 2 MiB synthetic framebuffer RAM |

The fixture accepts only aligned 32-bit register writes and bounded frame dimensions. Unsupported reads, offsets, access widths, formats, and commit values stop the QEMU run with a diagnostic. A commit emits a binary P6 PPM image through QEMU serial chardev 0; `-serial file:<path>` captures it as a host image. This output path is a simple reproducible graphical artifact, not emulated stock LCD scanout or Linux fbdev ABI.

`qemu-p905i/framebuffer_guest.S` independently generates an 8x8 RGB pattern on the emulated ARM CPU. `qemu-p905i/test_framebuffer_lab.py` assembles it with `arm-linux-gnueabi-as`, loads it through the generic loader, and compares the full PPM byte stream including all 64 pixels.

## Deterministic desk-clock renderer

`qemu-p905i/clock_renderer.c` is a freestanding C renderer with the reusable API in `clock_renderer.h`. It receives a timestamp structure and a caller-owned `0x00RRGGBB` pixel buffer; it does not read a clock, access a framebuffer device, or call OS services. The platform adapter in `clock_framebuffer_guest.c` supplies a fixed timestamp and the framebuffer pointer, then sets the fixture's mode and commits the frame. The renderer draws large seven-segment `HH:MM:SS` digits and a 5×7 date at 480×854.

The timestamp is deterministic: **12:34:56, 2026-12-02**. It deliberately does not use the P905i RTC or unresolved system timer. `test_clock_render.py` cross-compiles the C code for ARMv6, runs it in `p905i-display-lab`, captures the PPM and checks its dimensions, byte count, representative time/date/background pixels, and full-frame SHA-256. Pillow converts the verified capture to a PNG preview for desktop viewing.

## Reproduction and results

From the project root:

```sh
firmware-analysis/toolchains/p905i-qemu-working/scripts/build.sh
python3 -B firmware-analysis/qemu-p905i/test_framebuffer_lab.py \
  firmware-analysis/toolchains/p905i-qemu-working/build/qemu-system-arm
python3 -B firmware-analysis/qemu-p905i/test_framebuffer_lab.py \
  firmware-analysis/toolchains/p905i-qemu-working/build/qemu-system-arm \
  --artifact firmware-analysis/derived/qemu-p905i/framebuffer-pattern.ppm
python3 -B firmware-analysis/qemu-p905i/test_clock_render.py \
  firmware-analysis/toolchains/p905i-qemu-working/build/qemu-system-arm \
  --artifact firmware-analysis/derived/qemu-p905i/clock-480x854.ppm \
  --preview-png firmware-analysis/derived/qemu-p905i/clock-480x854.png
python3 -B firmware-analysis/qemu-p905i/test_native.py \
  firmware-analysis/toolchains/p905i-qemu-working/build/qemu-system-arm
firmware-analysis/toolchains/p905i-qemu-working/build/qemu-system-arm -M help | \
  grep -E '^p905i(-display-lab)? '
```

Verified: the 8×8 synthetic guest's PPM output matched the expected header and every pixel; its sample is `derived/qemu-p905i/framebuffer-pattern.ppm`. The C clock guest rendered 12:34:56 / 2026-12-02 at 480×854 into a 1,229,775-byte PPM with SHA-256 `f60409dd3bc8b93851f9613482a339b54b22642209212592defdb3ef619ea5bb`; the full frame and representative pixels passed. The host-viewable PNG is `derived/qemu-p905i/clock-480x854.png` (SHA-256 `ed9898c535447789ff5e550ac6140c07ef7087f424ef9d135c8f8ad7fcd7a839`). The strict `p905i` board regression passed with the expected stop at `0xd41901e4`, both tested IPL RAM initializers and the original NOR SHA-256 unchanged. QEMU lists both `p905i` and `p905i-display-lab`.

Timer investigation is preserved and deferred; this display work did not revisit timer behavior. No handset, debug cable, original firmware image, USB transport baseline, or stock framebuffer registration was changed.

## Next display milestone

Continue static analysis of the recovered `lcddrv.o` and the kernel fbdev implementation only far enough to determine whether any concrete pixel-buffer layout or display-controller MMIO behavior is recoverable. Promote the test fixture toward P905i emulation only when a physical controller address, access semantics and scanout relationship are independently supported. Until then, treat the lab as generic framebuffer plumbing useful for validating ARM-generated pixels and host rendering only.
