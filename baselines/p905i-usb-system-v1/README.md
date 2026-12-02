# P905i system-mode USB integration baseline v1

This publication snapshot preserves the source overlay, polling guest, bridge/VHCI source, descriptor reference, configuration evidence, and owner-provided host result. The report and config command lines have local machine paths redacted; the source and test code are unchanged. Its release `SHA256SUMS` covers the sanitized snapshot. It omits the built QEMU executable, original firmware, and MAW-derived syscall filter. The source record preserves a verified result, but reproducing the entire privileged loopback/VHCI run requires those independently held inputs. It is not a physical handset test.

## Result provenance

The owner supplied the successful Ekibox transcript in `reference/ekibox-vhci-system-mode-results.md`: Linux VHCI attached the virtual P905i, standard enumeration and libusb descriptor access matched the test reference, synthetic bidirectional bulk transfers completed, and teardown removed the virtual device. This is virtual-host integration evidence; protected service dispatch and firmware update paths were not involved.

## Reproducible included regressions

Build QEMU as described in the root `README.md`, and supply a privately acquired complete NOR image at `firmware-analysis/raw/dump_nor.bin` or set `P905I_NOR`. Then run the UDC guest fixture and the frozen socket/transport unit tests:

```sh
python3 -B qemu/tests/test_usb_system.py "$QEMU"
cd baselines/usb-transport-v1
sha256sum -c SHA256SUMS
python3 -B -m unittest discover -s tests -p 'test_usb*.py' -v
```

`test_usb_system.py` drives the QEMU MMIO/FIFO fixture with synthetic ARM code. The transport unit tests use an independent virtual USB device. These regressions do not require privileged VHCI access. Exact host packages and the owner-supplied VHCI result are described in `firmware-analysis/P905I_USBIP.md`.

## Limits

Stock IPL EP0, protected sessions, firmware installation, and real handset hardware are outside the synthetic system-mode path. The guest polls because the board interrupt controller/UDC IRQ route is not modeled. The bridge source is retained for analysis, but the omitted syscall policy and firmware inputs mean the privileged end-to-end result should not be claimed reproducible from this repository alone.
