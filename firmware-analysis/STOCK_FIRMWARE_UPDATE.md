# P905i stock firmware update architecture

The recovered firmware implements a **carrier ADL client, raw OneNAND staging, and a pre-Linux AIRDELTA rewrite stage**. The earlier PMF attribution was incorrect. The PMF modules update McAfee scanner data. This pass used recovered P905i images and preserved carrier references. No updater session or flash operation ran.

The [IPLDELTA follow-up](IPL_SERVICE_LIFECYCLE.md#resident-usb-programming-path) traces the resident updater's separate stock USB patch source through to NOR programming. The staging workflow documented below applies to carrier `AIRDELTA` mode.

## Architecture

```mermaid
flowchart TD
  WM["Stock WM app table"] --> ADL["adl_app and adlbl"]
  ADL <-->|Version, download, scheduling and status| Carrier["Carrier service via HTTP and SSL libraries"]
  ADL --> Lib["libairm staging and readback"]
  Lib --> BML["Internal OneNAND, BML partition 1"]
  ADL -. "Handoff partly traced" .-> OMF["omfn and MAW update state"]
  OMF --> R["NVM mode flag and update reboot"]
  R --> IPL["Early NOR AIRDELTA dispatcher"]
  BML --> IPL
  IPL --> Apply["Delta record processing and flash backend"]
  Apply --> Recovery["Progress records, media status and cleanup"]
```

ELF addresses are linked virtual addresses. NOR locations are raw offsets unless stated otherwise. The Ghidra window maps NOR `[0xab000,0xeb000)` at VA `0x801bb000`. Literal references confirm the `+0x80110000` mapping for this window, including the literal at raw `0xd88f0` pointing to the tag at `0xe9858`.

## Userspace lifecycle and validation

| Stage | Recovered implementation and limits |
| --- | --- |
| Startup and scheduling | WM registers `adl_app` and `adlbl` as IDs 4000 and 6900. The native client contains automatic menu, reservation, expiry, confirmation, battery notifications, write-wait and result paths. `adlbl` links the same `libairm.so` and GUI/IPC support. Exact companion callbacks remain open. OneNAND RFS contains 45-byte entries named `pbook/adl.dat` and `pbook/adl_auto.dat`. They are configuration leads with unverified schemas and consumers. |
| Download and compatibility | `adl_app` directly links `libhttpif.so` and `libsslhttp.so`. ELF file offsets `0x31d18–0x31d5c` name version check, download information, downloaded and updated reports, and cancel operations. The binary contains fields for current and new versions, total and per-file sizes, a version header, HTTP(S) URL handling, and SSL certificate errors. These support a server-controlled protocol. Exact compatibility predicates and trusted signer policy remain open. |
| Staging handoff | At `adl_app:0x2d816`, a direct status-checked call resolves via PLT/GOT to `libairm.so:0x46f73c98`, which finalizes staged data and writes a stage record. At `0x2dc68` the client calls staging readback validator `0x46f73e88` and branches on the return. The client also carries `application/octet-stream` and HTTP length and status handling. |
| Reboot | `omfn:0x3e854–0x3e85c` copies the `DELTA_RW` selector into a request to `libmaw.so:0x419ab8d0`. The provider opens `/dev/mtdnvm0` and submits the request through an ioctl at `0x419ab916`. MAW's update-specific branch at `0xece4` calls `0xebd0`, opens `/dev/adlrbt` at `0xebe4`, and issues a device request at `0xebfc`. The surrounding handler also calls libc `reboot` at `0xec84` and `0xecd4`. The exact ADL-to-reboot event and kernel-side `adlrbt` handling remain unverified. |
| Other update facilities | `libpmf_eng.so` names `mdo.sdb`, `mdo.xlm`, `ScanEnable`, and scanner-specific versions. `libpmf_abs_rom.so` contains McAfee identification and scanner defaults. Those signatures and transport references belong to the scanner updater. Stock `ccpu_swdl.o` implements PGDL and data download over DMA, with checksum and error handling. MAW contains the two driver paths and a local CCPU download socket. A retail ADL package-to-CCPU writer edge remains open. |

Preserved carrier documentation describes download, rewrite, reboot, SSL validation, and service referral after a failed rewrite. The recovered ADL client and pre-Linux stage corroborate that sequence. The path and scope of production package authentication remain unresolved. [Preserved carrier references](NATIVE_DEPLOYMENT.md#deployment-and-programming-evidence) · ADL callsites (referenced artifact excluded from this release) · MAW callsites (referenced artifact excluded from this release)

## Package and storage

- **Staging device.** In `libairm.so`, Thumb callsites `0x46f73ff8` and `0x46f74110` resolve to libc `open` on `/dev/bml0/1`. The stage write at `0x46f7403c` resolves to `pwrite` and the readback at `0x46f74130` to `pread`. Code bounds the partition envelope at `0x520000` bytes and uses `0x20000`-byte blocks. The BML node, XSR partition `0x08` size, and captured erase geometry agree. Staging aligns with OneNAND `[0,0x00520000)`. BML remaps may change physical placement. The write uses a block device instead of a mounted filesystem file.
- **Staging record.** `libairm.so:0x46f73c98` writes a 16-byte record separately from the payload at staging-relative `0x500000`. Readback routine `0x46f73e88` checks the `AIRDELTA` tag, bounds the reported payload to 4 MiB, reads back blocks, and compares a 16-bit accumulated checksum at `0x46f73f58`. This record is distinct from HTTP metadata and the boot journal.
- **Boot patch representation.** Early NOR code at `0xabacc` calls the journal reader at `0xd87f8`. Its dispatcher at `0xabc04` compares the shared tag with AIRDELTA, DELTA_RW and IPLDELTA variants. The mode-processing path calls `0xd8484` from `0xabfd4` and builds a per-section table through `0xd76fc`. At `0xd7508`, a 24-byte delta record routine checks bounds and a compression selector, then copies and pads or calls the inflater at `0xd9710`. The output length is checked at `0xd765c`. Nearby NOR contains zlib 1.2.3 and header/CRC diagnostics. A full wire-to-stage format, production signing envelope and section target dictionary remain unresolved.
- **Captured state.** OneNAND `[0,0x00500000)` and OOB for those 40 erase blocks are all `ff`. The block at `0x00500000` is predominantly zero and lacks the `AIRDELTA` tag. The retained image supplies no active staged package. [Flash inventory](README.md#flash-layout-and-filesystem-evidence) · Staging callsites (referenced artifact excluded from this release)

## Flash management and recovery

Boot code at `0xd88f4` reads two journal blocks into RAM. Routine `0xd89c4` walks 512-byte slots, excludes erased entries, validates an additive checksum over the first 508 bytes, and selects the newest valid sequence using the trailing words. A writer increments the sequence before calling the journal update at `0xd96f8`. Cleanup at `0xd9578` handles the first 38 device blocks through the media erase wrapper. Separate cleanup at `0xd8c58` handles the two journal blocks. An error path at `0xd8cb4` checks and updates a raw NOR status word through the flash backend. Early NOR includes low-battery, rewrite-success and rewrite-failure display resources. These observations establish status persistence, cleanup and failure handling. A/B selection, automatic rollback and a supported standalone restore procedure remain unverified.

Confirmed write scope covers raw OneNAND staging and boot-stage status and cleanup. The patch path at `0xd8484` dispatches per-section work. Routine `0xd5540` reaches block update routines and a compare. The complete section-to-physical-region map remains open. The dump independently contains the Linux NOR kernel, main and secure NOR Cramfs, raw OneNAND Cramfs and two XSR/RFS volumes. No checked production package ties those filesystem ranges to all update section identifiers or establishes which of them a normal update will rewrite. `mtd_test`, `fpart`, `ffdisk`, and `ferase` are separate local maintenance programs. No ADL call edge to those programs was identified. Mapped early NOR anchors (referenced artifact excluded from this release)

### Isolated QEMU result

An isolated ARM1136 fixture ran the eight stock ARM instructions at raw NOR `0xd8c38` against the first captured sector of the blank journal block. It returned `0xffffff81` for the first 508 bytes. The stored word was `0xffffffff`. The result matched an independent host calculation, and the stock scanner excludes an erased slot before checking the sum. The test exercised the arithmetic helper alone. The syscall trace contains an stdout write and exit. The stage loader, writers, carriers, and device paths were inspected statically. Fixture source, checksums and trace (referenced artifact excluded from this release)

To reproduce from the project root, use the retained working images. The binary rebuilt here is a host probe, separate from the firmware.

```bash
probe_dir=$(mktemp -d)
dd if=firmware-analysis/raw/dump_nor.bin of="$probe_dir/stock-sum.bin" \
  iflag=skip_bytes,count_bytes skip=$((0xd8c38)) count=32 status=none
dd if=firmware-analysis/raw/onenand.bin of="$probe_dir/sector.bin" \
  iflag=skip_bytes,count_bytes skip=$((0x4c0000)) count=512 status=none
cp firmware-analysis/derived/stock-update/checksum-probe.S "$probe_dir/"
(cd "$probe_dir" &&
  arm-linux-gnueabi-as -o checksum-probe.o checksum-probe.S &&
  arm-linux-gnueabi-ld -static -o checksum-probe checksum-probe.o)
timeout 5s bwrap --unshare-user --unshare-pid --unshare-ipc --unshare-uts \
  --clearenv --new-session --die-with-parent --dev /dev --chdir / \
  --ro-bind "$probe_dir/checksum-probe" /probe \
  --ro-bind /usr/bin/qemu-arm /qemu-arm --seccomp 3 -- \
  /qemu-arm -cpu arm1136 -strace /probe \
  3<firmware-analysis/derived/maw-analysis/qemu-syscalls.bpf >"$probe_dir/output.bin"
cmp "$probe_dir/output.bin" firmware-analysis/derived/stock-update/checksum-probe.stdout
```

## Offline source assessment

The stock route can continue a rewrite after reboot using the package already staged in internal BML. The traced client and staging operations establish no supported operator path to select a local file, microSD object, USB package or service payload. IPL recovery diagnostics identify a separate internal capability. Its authorized input, complete update format, and recovery guarantees remain open.

The next evidence needed is an intact, provenance-verified, exact-model ADL or service package. Its manifest and stock consumer could resolve production authentication, version policy, and affected regions without applying the package.

The 2026-12-02 read-only archival inventory found no intact staged AIRDELTA package or decoded update-history record in the saved dumps. It recorded version-like metadata and the empty/cleared state of the expected staging range, with reconstruction and extraction caveats. See [archival update-artifact inventory](UPDATE_ARTIFACT_INVENTORY.md).
