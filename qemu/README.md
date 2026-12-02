# P905i QEMU source additions

This directory contains the locally authored QEMU 10.0.13 board/device sources, device config, guest test programs and runners. The upstream QEMU tree and compiled emulator are deliberately not vendored. The strict `p905i` machine remains fail-stop for unsupported MMIO. UART, USB, framebuffer and GPIO laboratories have synthetic or evidence-bounded behavior as described in `firmware-analysis/P905I_QEMU_MODEL.md`; no experimental values are asserted as verified handset behavior.

To reproduce, obtain and verify a clean QEMU 10.0.13 source tree, apply with `./qemu/apply-p905i.sh QEMU_SOURCE`, then run `./qemu/configure-build.sh QEMU_SOURCE EMPTY_BUILD_DIRECTORY`. This builds ARM system emulation with system dependencies. Use disposable guest/storage fixtures. The host USB/IP tests are opt-in and require Linux VHCI/libusb; they do not call protected firmware services.
