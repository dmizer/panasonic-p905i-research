# P905i USB/IP controller bridge

The loopback bridge connects frozen USB transport baseline v1 to the existing P905i USB component model over USB/IP. Ekibox verified the native Linux path through VHCI, usbfs and the default PyUSB/libusb backend. The bundled socket client remains a regression option without VHCI. The `--serve` mode exports one session on an ephemeral loopback TCP port.

```text
Frozen USB transport API → PyUSB/libusb → usbfs → Linux VHCI
  → USB/IP over loopback → bounded exporter → pipe → sandboxed QEMU ARM worker
  → modeled controller, stock IPL EP0 handlers and synthetic bulk endpoints
```

[Linux USB/IP protocol specification](https://docs.kernel.org/usb/usbip_protocol.html)

## Verified behavior

- USB/IP device-list and import exchanges succeeded. The unmodified baseline discovered `0a3c:000d`, one configuration and seven interface/alternate entries across six interface numbers. Its direct `GET_DESCRIPTOR` diagnostic received stock bytes through QEMU after the modeled stock reset and address setup. The 18-byte device and 206-byte configuration descriptors matched the archive byte for byte. Their combined SHA-256 is `e5d316b223fd468eb617e07ee739cb3d08403dafd32709f78dce1d8dc4d50a8f`.
- Stock EP0 handled `SET_CONFIGURATION(1)` and enabled bulk OUT EP8. The adapter's `GET_CONFIGURATION` reports the resulting modeled stock state. Interface claim and release are local bookkeeping in the test adapter. An unsupported `GET_INTERFACE` stalled, and the next supported transfers succeeded.
- Baseline bulk OUT `0x08` sent eight bytes. The synthetic IN `0x87` response completed with eight bytes from a 64-byte request. It was `5a 4b 78 69 1e 0f 3c a5` for input `00 11 22 33 44 55 66 ff`. A second round trip completed with 64 bytes in each direction. A standard descriptor request between bulk OUT and IN left the queued synthetic reply intact.
- The worker reuses the EP8 FIFO read and acknowledgment and models the IN FIFO fill with a synthetic XOR test function. The protected service entry is excluded from the bridge build. Synthetic bytes stay within the test worker and never reach the stock service parser.
- The bundled smoke test and standalone exporter exercised from a separate process both passed. The legacy fixture compiled with its original entry point. The disposable read-only snapshot retained SHA-256 `67a22598b537f60a336a743afbf2f77db581b43b5f2fe9ae2a6966da856c78f9`. The frozen baseline manifest and all three original firmware checksums also passed. No handset or USB cable was used.

Controller worker (referenced artifact excluded from this release) · Loopback exporter and smoke test (referenced artifact excluded from this release) · [Descriptor reference](derived/stock-usb/descriptors.json)

## Boundaries and prerequisites

- The existing reference remains a QEMU user-mode component integration. A new test-only path routes USB/IP bulk requests to the `-M p905i` UDC fixture and independently authored polling guest. EP0 descriptors and enumeration still come from the proven user-mode IPL worker; no protected service entry is used.
- The socket regression uses an explicit PyUSB backend. The native probe uses the same frozen API with its default libusb backend and requires the Linux VHCI port and usbfs node described below.
- The export handles one bounded import session, serialized submits, standard descriptor requests, limited configuration handling and the synthetic bulk pair. It handles late UNLINK replies after synchronous completion. Asynchronous URBs, cancellation of an in-flight transfer, full USB reset/disconnect semantics, interrupt and isochronous I/O, arbitrary alternate settings and complete EP0 coverage remain outside the model. No protected session behavior or firmware package behavior is inferred from this test.

## Permanent system-mode QEMU build and UDC MMIO fixture

The permanent QEMU 10.0.13 source, build and helper dependencies are under `toolchains/p905i-qemu-working/`. The original `/tmp/p905i-qemu-native-*` tree is retained separately as an archival snapshot. The fresh configure uses system GLib 2.84.4 via `/usr/bin/pkg-config`; no inherited `PKG_CONFIG_PATH`, `PKG_CONFIG_LIBDIR` or sysroot setting interfered. Rebuild with:

```sh
firmware-analysis/toolchains/p905i-qemu-working/scripts/build.sh
python3 -B firmware-analysis/qemu-p905i/test_native.py \
  firmware-analysis/toolchains/p905i-qemu-working/build/qemu-system-arm
python3 -B firmware-analysis/qemu-p905i/test_usb_system.py \
  firmware-analysis/toolchains/p905i-qemu-working/build/qemu-system-arm
```

The working binary reports `p905i` in `-M help`. The full existing board regression passes: reset still stops at the evidence-backed first unsupported read `0xd41901e4`, both exact IPL RAM initializers pass with boundary sentinels, unsupported transactions stop, the incomplete NOR is rejected, and the disposable NOR digest remains `67a22598b537f60a336a743afbf2f77db581b43b5f2fe9ae2a6966da856c78f9`. The frozen USB transport manifest verifies and all 17 v1 regressions pass. The build output is about 40 MB and links to system GLib/zlib/runtime libraries; it does not need the old temporary build directory.

The system board now instantiates `p905i-usb` at physical aperture `0xdc140000`, independently present in the recovered IPL USB fixture. The model implements the fixture's selected-endpoint register, OUT receive status/count/FIFO read and acknowledgement behavior, IN FIFO writes, and a QEMU IRQ output signal. No P905i interrupt-controller model or confirmed IRQ route exists, so the signal is deliberately left unconnected; guest polling is used in this regression. The Linux driver’s virtual USB range maps to this physical base in the board’s recovered section map; the system-mode guest test uses the physical aperture directly.

`test_usb_system.py` remains the focused CPU-to-MMIO regression: with explicit `test-mode`, the device seeds EP8 with `11 22 33`, and the guest checks, acknowledges, and writes `5a` to EP7. The RX seed is synthetic and disabled by default.

The USB/IP exporter now also accepts `--system-mode-qemu <path>`. It starts the system emulator with a local Unix chardev and the independently authored polling guest. The host-facing bridge handles only synthetic bulk EP8 OUT and EP7 IN in this route. OUT bytes enter the modeled EP8 FIFO and status; the guest reads and acknowledges them, transforms each byte with XOR `0x5a`, and writes EP7. The completion response returns through the chardev and USB/IP. EP0 descriptor requests remain on the existing user-mode IPL worker, so this is an isolated hybrid test fixture, not a complete P905i boot or stock gadget stack.

Run the unprivileged USB/IP protocol regression:

```sh
python3 -B firmware-analysis/p905i_usbip_lab.py \
  --system-mode-qemu firmware-analysis/toolchains/p905i-qemu-working/build/qemu-system-arm
```

It verifies the archived 18+206-byte descriptor hash, an 8-byte round trip (`00 11 22 33 44 55 66 ff` → `5a 4b 78 69 1e 0f 3c a5`), and a 64-byte round trip with exact completion lengths. It also checks that the disposable NOR digest is unchanged and tears down the system QEMU process, chardev socket, worker, exporter and temporary directory.

The native VHCI/libusb system-mode variant is available with:

```sh
bash firmware-analysis/p905i_vhci_check.sh --system-mode
```

The owner subsequently ran this on Ekibox and supplied successful terminal results. Native Linux VHCI attached the virtual P905i, standard Linux enumeration and the unmodified libusb transport completed descriptor and bidirectional synthetic bulk checks, and teardown removed the attachment. This closes the host-kernel integration gap for the test-only system-mode route. The earlier attempt from the restricted Codex environment remains a separate failed attempt: its `sudo -v` prerequisite was blocked by `no new privileges`, `/etc/sudo.conf` was not root-owned, and `/dev/vhci` was absent. These observations describe environment restrictions, not a test failure on Ekibox.

### Completion and remaining emulator gaps

The synthetic USB transport workstream is complete at baseline v1. Do not add transport features absent a specific requirement. The reproducible frozen artifact is [baselines/p905i-usb-system-v1](../baselines/p905i-usb-system-v1/README.md), with a SHA-256 manifest covering its QEMU overlay, guest programs, bridge, scripts, config evidence, binary and frozen transport-v1 dependency. The test exercises polling guest software and synthetic bulk traffic only. Remaining limitations include UDC reset/timing behavior, the unrouted interrupt output, full stock firmware boot to USB initialization, arbitrary control requests, interrupt/isochronous endpoints, asynchronous URBs/cancellation, and protected update services.

The next full-system board milestone is to resolve `0xd41901e4` reset semantics from independent evidence, implement only the supported behavior, and rerun reset until the next trapped access. Continue through memory/clock initialization and the normal IPL handoff before attempting kernel entry. Native application execution depends on reaching Linux kernel startup, mounting the recovered Cramfs, and reproducing stock userspace initialization; the synthetic USB baseline is not a prerequisite or deployment proof.

[Native board status](P905I_QEMU_MODEL.md#native-sparse-machine)

## Reproduce

From the project root, with Python 3.11+ and PyUSB, `qemu-arm`, the ARM cross-compiler, Bubblewrap, the existing seccomp policy and the verified NOR image:

```sh
/usr/bin/python3 -B firmware-analysis/p905i_usbip_lab.py
```

The command creates and cleans up its own temporary build and read-only QEMU snapshot. `--serve` prints the loopback address and bus ID for a separate test client. It serves one import and exits when that client disconnects.

## Linux VHCI and default libusb

VHCI assigns the Linux USB address locally. An attached client can remain idle between commands. The bridge keeps the connection open while idle and bounds reads once a request starts. The socket regression covers 2-byte and 255-byte string requests and a late UNLINK reply. Stock EP0 still supplies descriptor bytes. [Linux VHCI control routing](https://github.com/torvalds/linux/blob/v6.12/drivers/usb/usbip/vhci_hcd.c) · [Linux USB/IP command-line options](https://github.com/torvalds/linux/blob/v6.12/tools/usb/usbip/src/usbip.c)

### Manual Ekibox setup and teardown

Use the normal Ekibox terminal. This needs the Debian `usbip`, `usbutils` and `acl` packages and a kernel with `vhci_hcd`, in addition to the controller regression dependencies above. Install missing packages manually.

```sh
sudo apt install usbip usbutils acl
cd <project-root>
bash firmware-analysis/p905i_vhci_check.sh
```

The helper loads `vhci_hcd` only if needed, starts the loopback exporter as the ordinary user, and runs standard `usbip list` and `usbip attach`. It matches the local port to the exact loopback URL via `sudo usbip port`, because Debian stores the port records in root-only `/run/vhci_hcd`. It verifies that the selected ID resolves under a VHCI controller before supplying its bus/address to `lsusb` or opening it with libusb. It uses a temporary ACL only if the virtual usbfs node needs one. PyUSB runs as the ordinary user.

The exit handler restores any temporary ACL, detaches the port matched to this export, checks that its sysfs and usbfs entries disappeared and waits for the exporter to exit. It leaves the VHCI module loaded. If the terminal is forcibly killed and an import persists, use `sudo /usr/sbin/usbip port` to match the exact `usbip://127.0.0.1:<port>/1-1` entry before running `sudo /usr/sbin/usbip detach -p <vhci-port>`. When no other imports use the module, it can optionally be removed with `sudo /usr/sbin/modprobe -r vhci_hcd`. No persistent ACL, udev rule or listener is needed.

The owner-supplied Ekibox native test covers `lsusb`, default-backend discovery, direct descriptor equality, 8-byte and 64-byte synthetic bulk round trips and interface cleanup. The helper's final status includes removal and exporter exit. The socket and frozen transport regressions can also run without loading VHCI.

```sh
/usr/bin/python3 -B firmware-analysis/p905i_usbip_lab.py
(
  cd baselines/usb-transport-v1
  sha256sum -c SHA256SUMS
  /usr/bin/python3 -B -m unittest discover -s tests -p 'test_usb*.py'
)
```

Manual VHCI runner (referenced artifact excluded from this release) · Virtual-device-only libusb probe (referenced artifact excluded from this release)

### Ekibox evidence

Debian's independent `usbip list` discovered the loopback export as remote bus ID `1-1`, identity `0a3c:000d`. The first manual run reached kernel port inspection but the unprivileged `usbip port` invocation could not read the root-only port record. The operator interrupted that run. Read-only inspection after its exporter exited showed the VHCI ports empty. The helper now uses the narrow privileged lookup and the absolute Debian tool paths. The corrected run passed on Ekibox. The operator transcript and exporter trace supply the following results.

| Test | Observed outcome |
| --- | --- |
| Kernel attachment and `lsusb` | VHCI port 0 attached remote ID `1-1` as local `5-1`. `lsusb` reported bus 005, device 003, `0a3c:000d`, FOMA P905i. |
| Default PyUSB/libusb discovery and direct EP0 | Baseline v1 discovered the matching bus/address via its default backend. Standard `GET_DESCRIPTOR` returned the exact 18-byte device and 206-byte configuration references. The combined SHA-256 was `e5d316b223fd468eb617e07ee739cb3d08403dafd32709f78dce1d8dc4d50a8f`. The exporter also recorded kernel descriptor and string requests and `SET_CONFIGURATION(1)`. |
| Synthetic bulk transfers | Baseline v1 claimed interface 4. Bulk `0x08` OUT and `0x87` IN returned exact synthetic matches at both 8 and 64 bytes. Both IN requests asked for 64 bytes. |
| Teardown | The probe released interface 4 and closed its libusb handle. The temporary ACL was restored. USB/IP detached port 0, and the helper confirmed removal of local `5-1` and `/dev/bus/usb/005/003`. A later read-only status check showed port 0 empty. |
| Isolation and integrity | The exporter closed cleanly after detach. Its disposable NOR SHA-256 matched stock. The frozen baseline hashes and all original image hashes matched, and all 17 frozen regressions passed. Protected service authorization and the physical handset were outside the test. |

The native VHCI pass verifies kernel enumeration and stock EP0 traffic for the user-mode virtual component and synthetic bulk endpoints. The owner-supplied Ekibox result now also verifies the system-mode hybrid path: synthetic bulk traffic traverses the UDC fixture and polling guest, while EP0 remains served by the user-mode IPL worker. The earlier restricted-container attempt could not run because of the container privilege boundary; the subsequent Ekibox run passed. The extended socket regression covers late UNLINK because the clean native detach did not exercise in-flight cancellation.
