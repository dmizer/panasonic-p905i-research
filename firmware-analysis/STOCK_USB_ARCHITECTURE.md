# Panasonic P905i stock USB architecture

The stock handset has **three Linux USB personalities** and a separate IPL/debug implementation. The Linux communications configuration matches the preserved wire capture byte-for-byte. The mass-storage personality has exposed the microSD user area as a disk. The MTP middleware is configured for a managed microSD media store. Supported access to selected internal user records goes through authenticated synchronization. The recovered interfaces do not establish a general internal filesystem export or a native software deployment facility.

## Linux controller and switching

```text
FOMA connector and board VBUS state
  -> udcd.o: USBCore hardware, endpoint transfers and interrupts
  -> usbd.o: EP0 setup, device state, descriptors and personality selection
     -> mcpc.o: FOMA communications -> udlfmdm / udlfobex / udlfat / udlfomf
     -> mass.o: USB mass storage   -> udlfmass
     -> mtp.o: USB media transport -> udlfmtp
  -> /dev/usbd/* queues and local controls -> stock userspace
```

- `/home/rc2` loads the stock power/interprocessor support and USB modules. `udcd.o:0x398c` is the relocatable controller init. It registers with `usbd`. `USBCore_hw_init` at `0x2cac` uses the board power/reset API and a controller register at `0xf8140220`. `USBCore_detect_usb` at `0x2d60` reads connector state through the PEGA path. At `0x1794` the EP0 setup handler calls `usbd_receive_setup`. The module also supplies endpoint initialization, interrupt handlers, URB queues, reset, suspend and resume. This is device-side support.
- `usbd.o:0x091c` routes setup requests. Its standard descriptor handler is `0x0e50`. Separate handlers implement address, configuration, interface and feature state. Each of MCPC, mass and MTP registers a device adaptation module through `usbd_register_udam`. Selectors at `0x1800` and `0x3184` handle PID configuration and node changes. `parse_mtp_capability` at `0x1d9c` and descriptor hooks mean stored templates and dynamically assembled replies must be distinguished.
- In userspace, `maw:0xb2c4–0xb2dc` opens the local `/dev/usbd/usbd` node and calls ioctl. MAW also has a `/dev/usbd/vbus` path. ELIB exports USB mode checks, status and mode-change requests through its UME interface. The native character nodes in NOR, including the function endpoints, have mode `0600`. They are local driver interfaces, with host access mediated by the active USB personality and service.
- Ghidra relocatable imports map `.text` at `0x10000`. Module addresses in this report are section-relative, while native ELF addresses are linked VAs. GNU relocations and the Ghidra imports agree on the EP0 handoff. Controller (referenced artifact excluded from this release) · USB core (referenced artifact excluded from this release) · MAW local control (referenced artifact excluded from this release)

## Linux MMIO address mapping

The stock kernel maps the virtual interval `0xec000000,0xfc000000)` to the physical interval `[0xd0000000,0xe0000000)` using 1 MiB ARM sections. Within this descriptor the translation is `physical = virtual - 0x1c000000`. All three owner-supplied driver ranges fall inside that descriptor.

| Linux virtual address | Physical address | Confidence and independent corroboration |
| --- | --- | --- |
| `0xf8140000–0xf8140220` | `0xdc140000–0xdc140220` | High. The kernel map gives the full range, and the IPL USB code has a physical base literal at raw NOR `0x13c38`. |
| `0xf0158000–0xf0158014` | `0xd4158000–0xd4158014` | High. The kernel map gives the full range. The separate IPL writes its physical base at `0x4a0c`, through the literal at `0x4ef4`. |
| `0xf0191300` | `0xd4191300` | High. The kernel map and the IPL store at `0x49d4` through literal `0x49ec` agree. |

The 16-byte descriptor at raw NOR `0x07d6a630` begins with the little-endian words `0xec000000, 0xd0000000, 0x10000000, 0x22`. It is in the list starting at raw NOR `0x07d6a5d0`, copied to RAM `0xc001fd18` by the startup loop at `0x07b400c0–0x07b400d8`. The board setup entry at `0x07b44080` reaches the call at `0x07b44110`, which supplies that RAM pointer. The list walker at `0x07b43a30` advances by 16 bytes and calls the map builder at `0x07b434c4`. The builder computes PA minus VA at `0x07b43588–0x07b4358c` and uses that delta and the virtual section index to install the descriptor at `0x07b436a8–0x07b436d8`. No other descriptor in that list covers the target addresses. All instruction addresses above are raw NOR offsets. The verified kernel NOR VA for the map builder is `0xe7b434c4`. [Kernel address and board record (referenced artifact excluded from this release) · Existing driver annotation export (referenced artifact excluded from this release)

The mapping is established statically. The controller base agrees with the physical address already used by the IPL component fixture. The mapping does not establish peripheral behavior or reset values. The 779 relocations and 35 scanner candidates are the owner's driver-analysis counts. This pass reused the resulting driver addresses without rerunning that inventory.

## Descriptor inventory

Each retained device descriptor declares one configuration. Endpoint numbers below are directional USB addresses. The inventory preserves alternate settings, class/vendor records and exact descriptor bytes. The capture parser retains only the targeted device and configuration records.

| Source | Identity and versions | Configuration |
| --- | --- | --- |
| Raw NOR `0x15e08` | `0a3c:000d`, `bcdUSB=0110`, `bcdDevice=0210` | 206 bytes, six interfaces. Prior IPL capture hash matches. |
| Raw NOR `0x0ea380`, `0x12d4a9` | `04da:2143`, `bcdUSB=0200`, `bcdDevice=0100` | 206 bytes, six interfaces. These pre-Linux tables use the same interface layout as the IPL descriptor. Their power fields differ. Runtime selection remains unverified. |
| Raw NOR `0x12d5dd` and `usbd.o:.rodata+0x171` | `04da:2144`, `0200/0100` | Byte-identical 32-byte configuration, interface 0 class `08/06/50`, bulk IN `82`, OUT `03`. Prior Linux mass-storage mode enumerated and exposed the card. |
| `usbd.o:.rodata+0x11` | `04da:2143`, `0200/0100` | 183 bytes, five interfaces. Both device and complete configuration match the saved Linux usbmon capture. |
| `usbd.o:.rodata+0x1a6` | `04da:2145`, `0200/0100` | 39-byte MTP template, interface 0 triplet `00/00/00`, interrupt IN `81`, bulk IN `82`, OUT `03`. Previous enumeration confirms the identity. It did not capture completed MTP object operations. The MTP adapter also contains an `MSFT100` string descriptor and USBD applies capability data. |

In Linux communications mode the first interface association groups **0/1** for modem, the next groups **2/3** for OBEX, and **4** is the Command Port. Control interfaces use `02/88/01`; the modem and OBEX data interfaces use `0a/00/00`. The saved capture supplies vendor descriptor records and both CDC unions. Linux has no alternate isochronous interface in this configuration.

The six-interface NOR layout keeps modem control/data at **0/1**, has **2 alt 0** empty and **2 alt 1** with 16-byte isochronous IN `84` and OUT `05`, moves the OBEX-shaped pair to **3/4**, and puts the Command Port-shaped interface at **5**. These are descriptor roles. Endpoint resemblance does not establish that the IPL implements the Linux services. The `0a3c:000d` path operates before the stock Linux modules and queues are present. Earlier preservation work obtained raw NOR and OneNAND/OOB through community tooling. No documented, authenticated manufacturer host workflow was established for IPL file browsing, native program launch or restore. [Exact inventory and capture comparison](derived/stock-usb/descriptors.json) · [IPL observation](DEBUG_USB_RESEARCH.md#firmware-correlation)

## Capability matrix

| Mode and endpoints | Implemented driver and service | Supported access and verification |
| --- | --- | --- |
| Linux communications modem, IF0 interrupt IN `81`; IF1 bulk IN `82`, OUT `03` | MCPC and `udlfmdm`. `atint` references `udlfmdm` and `udlfmdm_at`. The packet driver registers IMC at `0x311c` and sends IMC data at `0x3868`. The recovered transport handles modem control and packet forwarding to the communications side. | Previous AT and device identification replies are live-confirmed. This path supplies modem/packet communication and does not establish handset-side use of the host's LAN or native file access. |
| Linux communications Command Port, IF4 interrupt IN `89` plus control endpoint | MCPC and `udlfat`, which registers with MCPC at `0x2c`; `atint` loads the character-node path at `0x30310`. | Prior encapsulated AT and identity commands succeeded. Native launcher, internal-filesystem access and shell semantics are unverified. |
| Linux communications OBEX, IF2 interrupt IN `86`; IF3 bulk IN `87`, OUT `08` | MCPC function `0x60` and `udlfobex`. `wmui_memo:0xc494` opens the node and links `libobex` and `libpctclt`. The WM table starts `pctsvr`, also linked to `libpctclt`. The exact category-to-process handoff is partial. | Official P905i datalink dispatch supports synchronization of selected records and objects, including internal user data, with the stock authentication and category restrictions. Untargeted CONNECT/DISCONNECT succeeded earlier. The standard capability GET returned Bad Request. No authenticated data objects were queried for this pass. There is no general internal path-based file export in the traced service. |
| Linux communications OMF, shared FOMA pipe groups | The two captured FOMA group descriptors advertise `0xc0` beside their normal modes. `udlfomf` registers matching mode `0xc0` and has a separate native queue. Resident `omtr:0xa13c` opens the node and maps its buffer at `0xa166`. OMTR has local OMF socket paths and diagnostic/maintenance helpers, including challenge and response verification. These are distinct from its USB descriptor and queue. | Implemented native diagnostic transport. No prior OMF admission capture, documented host client, or verified mapping from an accepted retail host session to the maintenance helpers was found. Its presence alone does not establish accessible raw internal storage, a supported programmer or a native developer interface. |
| Linux microSD, `04da:2144`, IF0 bulk IN `82`, OUT `03` | `mass.o` implements the mass-storage class including Get Max LUN. `udlfmass` exposes request/response queues. The ELIB mass service opens the function node at `0xde730` and the SD devices at `0xdd210` and `0xdd224`. | The handset previously exposed the existing FAT microSD as a host disk. The observed LUN is the removable user area. No internal NAND/RFS disk export is evidenced. |
| Linux MTP, `04da:2145`, IF0 interrupt IN `81`, bulk IN `82`, OUT `03` | `mtp.o` and `udlfmtp` carry the transport. WM registers `mtpa`, which links `libwmp_mdl.so`. The middleware opens the transport at `0x44e2bc4c` and configures a media service and database. | Stock code favors the microSD media provider. Prior hardware evidence is enumeration only. Actual host-presented storage IDs remain unverified. |
| IPL/debug, `0a3c:000d` | Early NOR descriptor and pre-Linux USB implementation. No dependency on Linux controller or function modules. | Prior enumeration and raw acquisition preserved the firmware. The supported manufacturer access, file-level scope and recovery commands remain unverified. |

MCPC dispatch (referenced artifact excluded from this release) · OMTR open (referenced artifact excluded from this release) · [Datalink profile](../DATALINK_PROFILE_TRACE.md) · [OBEX results](../OBEX_CAPABILITY_RESULT.md) · [Prior microSD access](../IAPPLI_MOVE_20261127.md)

### MTP storage policy

In `libwmp_mdl.so`, ARM callsites `0x44e1c2d4–0x44e1c350` construct two filesystem-provider properties. GOT `0x45169234` and `0x45169238` resolve to `storage1/state` and `storage2/state`. The code writes **false** to storage1 and **true** to storage2 before invoking the property setter. At `0x44e2aa70`, GOT `0x45169394` supplies `storage2/path` in the configuration sequence. The media path `/mnt/sdcard/PRIVATE/DOCOMO/MMFILE/WM/` is supplied via GOT `0x451692f4` and used at `0x44e23220–0x44e23224`. The library also keeps internal WMP accounting and database state under `/home/moapl/contents1/wmpm`. Those internal paths establish service state. No evidence ties them to a host-visible stock storage ID. The initializer does not settle all later state transitions or what the host sees when no card is inserted.

## Native development and configuration

Supported card file copies and authenticated PIM/media synchronization have narrow object or storage scope. They provide no verified import contract for a native ELF, a WM table, a kernel module, or arbitrary internal configuration. The visible device modes offer neither an Ethernet gadget class nor a stock developer/debugger interface in the captured configuration. Early recovery and OMF are separate maintenance leads with unverified supported access and command scope. Existing [WM parser results](MAW_NATIVE_APPS.md#isolated-mode-5-parser-test) and [ADL updater research](STOCK_FIRMWARE_UPDATE.md) are preserved. Neither establishes a supported USB path to stage a native application.

**Next experiment, for a separate authorized handset session.** Use the original unmodified cable and stock MTP mode. Perform a bounded standard `GetDeviceInfo` and `GetStorageIDs` comparison with the test card present and absent, opening and closing a standard MTP session only if required. Record the response codes and storage ID presence, keep serial strings local, and stop before listing or fetching objects. A storage ID appearing only with the card would corroborate the traced provider. An ID persisting without the card would need further scope verification. This pass performed no handset connection, device requests or writes.

Reproduce the offline descriptor analysis from the project root with:

```bash
python3 -B firmware-analysis/derived/stock-usb/inventory.py > /tmp/p905i-stock-usb-inventory.json
cmp /tmp/p905i-stock-usb-inventory.json firmware-analysis/derived/stock-usb/descriptors.json
```
