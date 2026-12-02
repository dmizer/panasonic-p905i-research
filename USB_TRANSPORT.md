# Host USB transport

[usb_transport.py](usb_transport.py) is a synchronous Python 3.10+ transport using PyUSB's libusb backend. It separates descriptor discovery, interface ownership and USB transfers from application payloads. The test suite injects a virtual backend. It never selects the system USB backend.

## API

| Operation | Behavior |
| --- | --- |
| `discover(vendor_id=…, product_id=…)`, `describe(device)` | Returns matching devices and their configuration values, interface numbers, alternate settings and endpoint descriptors. Discovery does not claim interfaces or select a configuration. |
| `USBTransport(device, configuration=…, interfaces={number: alternate}, timeout_ms=…, require_active_configuration=False)` | Opens the handle, sets the requested configuration if needed, and claims the selected interfaces. Endpoint routing uses the selected alternate's type and address. Use as a context manager to release claims and close the handle. With `require_active_configuration=True`, opening fails if the requested configuration is inactive. The transport leaves the active configuration in place on close. |
| `control_in(..., length=…)`, `control_out(..., data=…)` | Sends caller-supplied setup fields and byte buffers through endpoint zero. Configuration and alternate settings are selected when opening the transport. |
| `read(endpoint, size)`, `write(endpoint, data)` | Dispatches bulk or interrupt transfers according to the selected descriptors. Read returns the bytes received, including short or empty replies. A short write raises an error and exposes the transferred count. |
| `read_exact(bulk_in_endpoint, size, timeout_ms=…)` | Collects a caller-defined byte count under one monotonic deadline. Interrupt reads retain their individual transfer boundary. A zero-length packet before completion reports a short read. Errors retain bytes accumulated by completed reads in `partial`. |

Transfers accept positive millisecond timeouts, with per-call overrides. Timeout, disconnect, endpoint stall and short transfer report distinct exceptions. Backend errors retain the native cause. Disconnect detection is based on a backend-reported removal and latches for that handle. The module has no automatic retries, driver detachment or reconnect logic. Callers define transfer lengths and choose read sizes appropriate for their device. Calls are synchronous and intended for serialized use.

## Verified in the virtual regression suite

From the project root, using the installed PyUSB package:

```sh
/usr/bin/python3 -B -m unittest discover -s tests -p test_usb_transport.py -v
```

The virtual device (referenced artifact excluded from this release) parses standard descriptor bytes and provides independent virtual endpoint queues, control responses and fault injection behind PyUSB's backend interface. The regressions (referenced artifact excluded from this release) verify control, bulk and interrupt round trips in both directions using inert data. They also check alternate-setting routing when two descriptors use the same endpoint address, a single buffering deadline, partial reads, short writes, stalls, disconnects and cleanup after an incomplete claim.

One discovery and selection test reuses the archived `0a3c:000d` descriptors. The P905i virtual fixture supplies controller-side evidence at a different boundary. Its QEMU endpoint/FIFO replay does not expose a host-facing USB bus and was unnecessary for these regressions. [Stock descriptor archive](firmware-analysis/derived/stock-usb/descriptors.json) · [Existing QEMU USB boundary](firmware-analysis/IPL_EMULATION.md#usb-controller-and-restricted-service-replay)

## Verification limits

The virtual suite verifies host logic and PyUSB backend dispatch. The physical results below cover the tested Linux communication personality and the unbound modem pair. They do not establish behavior under a bound kernel driver or under physical link faults.

## Descriptor-only check with the modified Cable 02

`p905i_usb_descriptor_probe.py` checks the existing connection in the mode it presents. The observed modes are IPL `0a3c:000d`, communications `04da:2143`, microSD `04da:2144` and MTP `04da:2145`. The probe uses transport discovery and reads interfaces and endpoints without opening an interface claim. Its separate device-level read issues at most three standard `GET_DESCRIPTOR` requests for the device, configuration header and complete configuration. It compares the complete bytes and the parsed interface and endpoint topology with the mode's archived references. If direct access fails, the probe attempts a separately labelled read of that device's Linux enumeration cache. A cache-only result exits 1 even when it matches.

```sh
cd <project-root>
/usr/bin/python3 -B p905i_usb_descriptor_probe.py
/usr/bin/python3 -B -m unittest discover -s tests -p 'test_usb*.py' -v
```

An already connected handset needs no mode change. If several matching devices are present, pass `--device BUS:ADDRESS` to select the observed one. The fixture tests all seven archived descriptor sets and verifies the exact three standard requests, the cache fallback and the mismatch report.

### Live result on 2026-12-02

The handset was already enumerated through the available modified cable as `04da:2143`, bus 1 address 10. The transport recognized the device and discovered configuration 1 with five interfaces. All alternate settings were 0. The live 18-byte device and 183-byte configuration descriptors from the sysfs enumeration cache matched the archived `linux-communication` reference byte for byte. The combined SHA-256 was `c701f6bd16386e0850b18c563f2fa49fc2bdb159a07d6b89fd816b0768efb413`. The device descriptor also matched both early communication references. Their configuration descriptors differed.

| Interface | Endpoints discovered |
| --- | --- |
| 0 | Interrupt IN `0x81` |
| 1 | Bulk IN `0x82`, OUT `0x03` |
| 2 | Interrupt IN `0x86` |
| 3 | Bulk IN `0x87`, OUT `0x08` |
| 4 | Interrupt IN `0x89` |

The normal sandbox had no libusb backend. The host-side run could enumerate, but opening the usbfs device for direct `GET_DESCRIPTOR` was denied with errno 13. Noninteractive sudo required a password. The live result verifies enumeration, descriptor equality through the cache, and the transport's parsed topology. Direct control transfers, interface claiming and alternate selection, bulk and interrupt transfers, buffering and error behavior remain unverified on the physical link. IPL mode was outside this run. The cable stayed connected, with no reset, driver detachment or application request.

### Direct descriptor and standard-status follow-up

The connection was still `04da:2143`, bus 1 address 10. The host node was `/dev/bus/usb/001/010`, owned by `root:root` with mode `0664` and a basic ACL. The ordinary user lacked the write permission libusb requires to open the USB control handle, even for IN transfers. Noninteractive sudo required a password.

The [temporary ACL helper](p905i_usb_permissions_probe.sh) verifies the selected node's identity and applies a named read/write ACL only for the invoking account on that node. It runs the probe as the ordinary user and restores the basic ACL on exit. No persistent udev rule or driver change is involved.

```sh
bash <project-root>/p905i_usb_permissions_probe.sh 1:10
```

The optional `--standard-status` path runs only after a direct, byte-for-byte reference match and matching discovered topology. It requests device-recipient `GET_CONFIGURATION` and `GET_STATUS`. Interface and endpoint recipient requests are outside this pass. The virtual regression verifies both request setup packets and their decoded reply lengths.

**Live result.** The operator ran the helper as the ordinary user on the existing `04da:2143` connection at bus 1, address 10. Direct standard `GET_DESCRIPTOR` returned the 18-byte device and 183-byte configuration descriptors. Both matched the archived `linux-communication` reference byte for byte, with combined SHA-256 `c701f6bd16386e0850b18c563f2fa49fc2bdb159a07d6b89fd816b0768efb413`. The transport discovered configuration 1, five interfaces and all seven reference endpoints. Device-recipient `GET_CONFIGURATION` returned `01` (configuration 1). Device-recipient `GET_STATUS` returned `01 00` (self-powered bit set, remote-wakeup bit clear). The helper confirmed removal of the temporary ACL from `/dev/bus/usb/001/010`. The operator's output supplies the live evidence. Interface claiming, alternate-setting selection, bulk and interrupt transfers, buffering, and error recovery remain unverified on this physical connection.

## Physical modem transport validation

The prior successful modem capture (referenced artifact excluded from this release) establishes the exact reference for the raw bulk path. It used interface 0 for modem setup and interrupt IN `0x81`, and interface 1 for bulk OUT `0x03` and IN `0x82`. Its AT write lengths were 3, 5 and 9 bytes. The expected responses are `OK`, `FOMA P905i` followed by `OK`, and the reference `ERROR` for the read-only clock query. A matching `ERROR` is a successful transfer with a modem-level negative result.

The [new modem probe](p905i_usb_modem_transport_probe.py) checks ownership and the modem descriptors, requires active configuration 1, and claims interfaces 0 and 1 through `USBTransport`. It uses the same captured modem link activation and deactivation. The old probe also cleared a bulk endpoint halt and could detach `cdc_acm`. This pass leaves those operations outside the test. It records control, interrupt and bulk completion lengths and raw bulk replies, then releases both claims. If either interface is kernel-owned it stops before sending. The ACL helper has a `--modem` mode for this probe.

```sh
bash <project-root>/p905i_usb_permissions_probe.sh 1:10 --modem
```

**Physical result.** The operator ran the probe against the existing `04da:2143` connection on bus 1, address 10, port `1-11`. Both modem interfaces were unbound at alternate 0 before the test. The transport claimed interfaces 0 and 1 and used the active configuration 1.

| Command | Bulk OUT `0x03` bytes | Bulk IN `0x82` completion lengths | Response |
| --- | --- | --- | --- |
| `AT` | 3 | 3 + 6 = 9 | Command echo, then `OK` |
| `ATI1` | 5 | 5 + 14 + 6 = 25 | Command echo, `FOMA P905i`, then `OK` |
| `AT+CCLK?` | 9 | 9 + 9 = 18 | Command echo, then `ERROR` |

All three raw replies and the individual bulk completion lengths matched the archived capture. The clock-query `ERROR` is the expected modem reply. It confirms receipt of the command and leaves the clock value unavailable.

On endpoint zero, SET_LINK completed with 3 data bytes. Activation and deactivation each completed with zero data bytes. Interrupt IN `0x81` returned the expected 8-byte acknowledgment for each of the three operations. A separate 10-byte status notification arrived before the deactivation acknowledgment.

Deactivation was acknowledged. The transport released interfaces 1 and 0, and sysfs showed both unbound at the same USB location afterward. The helper confirmed removal of the temporary ACL. This run verified interface claiming and release, control OUT, interrupt IN and bidirectional bulk transfers through the new transport. It also verified modem reply assembly across separate bulk reads. The scope of additional validation is recorded below. The test used the existing cable connection without detaching a driver, clearing an endpoint halt, resetting the device or changing modes.

## Frozen transport baseline v1

Baseline v1 is accepted as complete within its documented scope. Preserve the frozen implementation and regression tests. Further communication-mode tests require a separate project need.

[SHA-256 manifest](baselines/usb-transport-v1/SHA256SUMS) covers the unchanged transport module, descriptor and modem probes, ACL helper, archived descriptors, virtual tests and transport report as frozen before the exact-read experiment. The baseline uses the same relative paths as the working project. All hashes matched and all 17 virtual tests passed from the snapshot.

```sh
cd <project-root>/baselines/usb-transport-v1
sha256sum -c SHA256SUMS
/usr/bin/python3 -B -m unittest discover -s tests -p 'test_usb*.py'
```

### Communication-mode capability boundaries

The [descriptor archive](firmware-analysis/derived/stock-usb/descriptors.json) contains three `04da:2143` configurations. The Linux configuration is the one matched byte for byte on the handset.

| Descriptor reference | Interrupt OUT | Nonzero alternate setting |
| --- | --- | --- |
| `linux-communication`, live matched | None | None. All five interfaces have only alternate 0. |
| `early-communication-a` and `early-communication-b`, raw NOR | None | Interface 2 alternate 1 adds isochronous IN `0x84` and OUT `0x05` where alternate 0 has no endpoints. These configurations did not match the live connection. |

Interrupt OUT and alternate switching remain virtual transport coverage. Isochronous transfers are outside the API. The currently exposed modem pair supports control OUT, interrupt IN and bulk IN/OUT as physically verified above. Buffered bulk reads remain relevant when a caller knows the expected reply length. Timeout, short transfer, stall, disconnect and cleanup under failures stay in the synthetic suite. Compatibility with a bound driver and other communication interfaces remains outside the modem result.

### Focused exact-length modem read

The working ACL helper's `--modem-exact` option reuses the established modem setup and sends only `ATI1` after a successful setup. It calls the unchanged transport's `read_exact(0x82, 25, timeout_ms=3000)` and compares every byte with the previously observed reply. This selects a fixed-length diagnostic case. The API itself assumes that the caller knows the length and that its requested reads suit the device's transfer framing.

**Virtual result.** Using the archived Linux descriptors and queued reference completions, requests of 25, 20 and 6 bytes completed with 5, 14 and 6 bytes, respectively. The assembled 25-byte reply matched exactly and the handle closed after releasing both interfaces.

**Physical result, 2026-12-02.** On the existing connection at bus 1, address 10 and port `1-11`, interfaces 0 and 1 were initially unbound and were claimed. SET_LINK completed its 3-byte control OUT transfer. The 16-byte interrupt IN request completed with 8 bytes (`c1 31 00 00 00 00 00 00`), acknowledging `0x0000` instead of `0x0001`. The probe stopped before activation or the `ATI1` write. The error took the transport's context-manager cleanup path, and the log confirms ACL removal. The success-path ownership check did not run. No retry or reconnect was performed. Physical `read_exact` remains unverified because the modem setup stopped before bulk I/O. The completed control transfer and received interrupt reply establish an unresolved device-session behavior at SET_LINK. The cause of the zero acknowledgment remains unknown. The trace establishes no transport defect.

## Reuse in the remaining P905i work

| Component | What can reuse baseline v1 | Evidence and remaining boundary |
| --- | --- | --- |
| USB discovery and diagnostics | Use `discover`, `describe` and the read-only descriptor/status helpers unchanged. | Live validation covers the Linux communication personality. Archived descriptors also exercise topology parsing for IPL and other stock modes in the virtual suite. That suite does not establish a live control session in those modes. |
| IPLDELTA host transport | A separate client can use the existing discovery and control, bulk and interrupt primitives for descriptor-backed endpoints. | The archived IPL topology is covered virtually. The QEMU controller replay exercised stock IPL enumeration and inert receive with admission closed. It exposes MMIO/FIFO fixtures, so it has no host-facing bus for a direct baseline-v1 integration test. Physical IPL transfers through this module, authorized session admission and acceptance of an exact-model service package remain unverified. The IPL isochronous alternate is outside the transfer API. [IPL replay](firmware-analysis/IPL_EMULATION.md#usb-controller-and-restricted-service-replay) · [Independent host feasibility](firmware-analysis/IPLDELTA_PACKAGE.md#independent-host-feasibility) |
| OMF/OMTR, if revisited | The shared communication pipes are candidates for the same transfer primitives once an authorized client establishes their use. | Modem I/O demonstrates transfers on its selected interfaces. OMF service selection, authorized host admission and accessible operation scope remain unverified. [Stock USB architecture](firmware-analysis/STOCK_USB_ARCHITECTURE.md) |
| Deferred Command Port, OBEX and MTP | Their descriptor-backed control, bulk or interrupt primitives fit the existing API as applicable. | Earlier Command Port AT and OBEX CONNECT/DISCONNECT evidence came from separate probes. MTP evidence is enumeration only. No baseline-v1 application-protocol integration is demonstrated for these services, and they add no verified native deployment route. [Stock USB architecture](firmware-analysis/STOCK_USB_ARCHITECTURE.md) |
| Offline deployment and native runtime work | Reuse the baseline independently on the host side if an integration point emerges. | The sparse QEMU board model and controller replay, flash preflight, package validation and clock runtime have their own interfaces. microSD block access remains an OS storage operation. These tasks do not require a change to the USB transport. |
