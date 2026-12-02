# P905i NOR identification and main Cramfs deployment

The first modified stock prototype preserves the captured main-Cramfs format and extent. It adds the existing timestamp probe and one WM registration. The prototype satisfies the recovered kernel's root-mount header checks and the host Cramfs CRC check. The stock WM parser admitted the registration under QEMU, and the resident startup scan skipped it. Any outer boot or package validation and an authorized NOR programming workflow remain unverified. [Preserved prototype](derived/main-cramfs-prototype-001/README.md)

## Physical NOR identification

The pinned ktdumper checkout is `112a9a9228a8aabe7e4989c9dc2ce993cf2dde24`. Its P905i device entry at `ktdumper/devices.py:739–745` exposes a NOR memory dump, OneNAND identification and OneNAND acquisition. The identically named `probe_nor` action in other profiles uses `CommonNorProbe.execute` in `dump/common/common_nor_probe.py`. It samples ordinary mapped bytes around candidate capacity boundaries. It does not query chip identification or erase geometry. The preserved `P905i-firmware.7z` in the acquisition checkout contains three images and no identification transcript.

The stock IPL trace establishes frame checking, authenticated session admission, and a memory read path. No reviewed command returns a NOR manufacturer/device ID or enters a documented flash identification mode. Reading a mapped NOR window supplies array contents. The in-system `mtd_test` information operation at ELF `0xb890` uses a local Linux MTD descriptor and could report the exposed device type and geometry if the correct driver and permissions were established. It has no verified debug USB route and no proven physical part-number result. [Stock IPL lifecycle](IPL_SERVICE_LIFECYCLE.md) · [Linux MTD evidence](NATIVE_DEPLOYMENT.md#deployment-and-programming-evidence)

An authorized cable test would require an exact-model service operation, its stock session prerequisites, and documented chip-ID or geometry fields and completion behavior. No such operation has been established. The earlier community acquisition admission is unsuitable under the requirement to preserve authentication. No handset test is proposed.

## Format and space

- The main Cramfs occupies raw NOR `0x00b80000,0x07a00000)`. Its little-endian superblock reports `0x06e80000` bytes, flags `0x3`, and 1,122 filesystem nodes. The CRC with its field zeroed is `0x823a6ed2`.
- The stock kernel's inode path at raw `0x07bf9cfc–0x07bf9d08` tests mode bit `0x0200` on regular files. The reader at `0x07bfa454–0x07bfa51c` follows that bit to a page-pointer lookup and a 4,096-byte copy. The other branch uses compressed block endpoints. The tree census found 443 nonempty direct-page files and 381 nonempty compressed regular files or symlinks. Direct page pointers may be shared or out of file order. File permissions alone or the common superblock flags cannot tell a stock image from a standard rebuild. [Stock kernel Ghidra evidence (referenced artifact excluded from this release)
- An interval walk over directories, pointer tables, compressed streams, and direct data pages found 22,510,456 unreferenced zero bytes inside the existing image. The largest interval is Cramfs-relative `[0x7534a5,0x1cc6000)`. That is filesystem-level slack in this captured image. Its treatment by any outer authenticated image or update procedure is unknown.
- A standard `mkfs.cramfs` sample with the same probe and sticky-bit mode produced flags `0x3` and mode `0x83ed`, but emitted compressed end pointers `191,852`, rather than aligned direct data pointers. Standard full uncompression passes on that ordinary sample and fails on both stock Panasonic and the reconstructed fixture with `data block too large`. The default host structural/CRC check passes on both Panasonic-format images.

## Disposable reconstruction and execution

[The fixture builder](cramfs_lab.py) takes the existing timestamp probe and a new output filename. It pins the original Cramfs digest, copies the image, and adds one probe and an unused WM ID in the existing zero interval. It relocates the `usr/local/bin` inode table and the compressed `wm_5.cnf` data. It keeps all existing direct page addresses and all other inode metadata, preserves the superblock edition, and updates the filesystem's file/block counts and CRC. The mode-5 row uses stock format with flags 0, task group 6 and one instance. No startup script, kernel, security module or secure filesystem was changed.

| Test | Result |
| --- | --- |
| Repeated reconstruction | Two builds from the checksum-matched 5,364-byte probe produced identical 115,867,648-byte files. Cramfs SHA-256 `918a9bfd38f04faee6a521de1f242463738fa5fe64b398a7e37f5b7d47daae77`. |
| Stock preservation and round trip | The 827 original regular-file/symlink payloads other than `wm_5.cnf` matched after decoding. The probe extracted from the new direct pages matched original SHA-256 `d82517242d174a7a62ca670b0fcf17ec5f74af2193e9542c33d47a9c1146e2f9` and ran under QEMU ARM1136. The table grew from 4,993 to 5,040 bytes. |
| Full disposable NOR comparison | Overlaying the reconstructed Cramfs onto a disposable NOR copy changed only modeled blocks `[0x00b80000,0x00ba0000)` and `[0x012c0000,0x012e0000)`. Both simulated readback hashes matched. Physical programming readiness remains unverified. |
| Stock WM parser | Rebuilt and verified all 99 component files from the earlier WM fixture manifest. The original parser at `0x32c58` read the reconstructed table from the NOR fallback path, returned zero and published 87 records. The added record had ID 1799, path `/usr/local/bin/p905i_probe`, flags 0, status 1, and task group 6. The isolated entry stub stopped before child launch. Resource `0x098a` reached the stock provider with the same three `-17` returns as the previous host run. [Stock fixture and resource limitation](MAW_NATIVE_APPS.md#isolated-mode-5-parser-test) |

To repeat the filesystem portion, rebuild the checksum-matched probe with [the original recipe](NATIVE_LINUX_CLOCK.md#host-only-smoke-test), then run from the project root:

```sh
python3 -B firmware-analysis/cramfs_lab.py "$probe_path" "$new_fixture_image"
/usr/sbin/fsck.cramfs -v "$new_fixture_image"
```

## Boot-time validation

Addresses below are raw NOR offsets. The Ghidra kernel window uses the corresponding `0xe7……` virtual addresses. GNU ARM disassembly cross-checked the literal values and conditional branches.

| Stage | Recovered behavior |
| --- | --- |
| IPL to Linux | The ordinary branch at `0xd1a4` calls `0xe3ac`. The fixed jump at `0xe410` enters `0x00100000`, which branches via `0x1010ac` to `0x100040`. The continuation initializes its data and hardware, then `0x10244c` calls the veneer at `0x102460` with kernel entry `0x07b40000` in its literal pool. The traced handoff has no branch gating Linux on a main-Cramfs digest or signature. |
| Kernel root selection | The `UNIPHIER4M` board fixup at `0x07b43fc4` generates `root=/dev/null mem=%uK   rootflags=physaddr=0x%08x ramdisk_blocksize=4096` with physical address `0x00b80000`. The zero-root-device branch at `0x07b415dc` calls `0x07b40b98`. That routine passes source `/dev/root`, mountpoint `/root`, type `lcramfs` and the root option pointer to the mount call at `0x07b40bc8`. Its success path prints `VFS: Mounted root (linear cramfs filesystem).` The later init path attempts `/sbin/init` inside the mounted root. |
| lcramfs mount | Entry `0x07bf9d94` parses a nonzero page-aligned `physaddr`, maps a page, and looks for little-endian magic `0x28cd3d45` at offset 0 with a fallback to 512. The checks from `0x07bf9f08` mask out allowed flags `0x0fff`, require a directory root and, for a nonempty unshifted root, require offset 76 or 588. The version-2 FSID branch reads the size, block count and file count. The final mapping uses the recorded size. The traced mount routine neither compares the FSID CRC nor calls a signature verifier. |
| Filesystem compatibility | Stock and prototype both use a page-aligned image at the same extent, flags `0x3`, edition 0, root mode `0x41fd` and root offset 76. The prototype preserves Panasonic's regular-file direct-page encoding and stock compressed-file layout. Host structural fsck passed. The direct-page-aware reader recovered the exact ARM probe and the modified WM table. Mount-time checks were evaluated from recovered code and image bytes. A full stock-kernel boot was outside the host replay. |

No main-Cramfs signature or outer checksum reference has been identified on the traced boot path. The stock capture's CRC, extent and size also have no aligned direct-word match in the examined early NOR window `0,0x001a0000)`. That bounded check leaves encoded or indirect metadata, hardware behavior and separate programming or update admission unresolved. Secure Cramfs, kernel-adjacent boot data and the kernel all remain byte-identical in the simulated overlay. [Kernel root trace (referenced artifact excluded from this release) · Direct-page trace (referenced artifact excluded from this release) · [Stock init](STOCK_CONSOLE.md#effective-startup-configuration)

## WM startup eligibility

WM calls its mode parser at VA `0x35200`, retries mode 5 at `0x35210` after failure, and enters the resident startup scan at `0x35238 → 0x3133c`. For ID 1799 the parsed record has status 1, flags 0 and a single instance. The scan follows the status-1 branch to `0x31618` and reads flags at record offset `+0x60`. It skips the row at `0x313d8` with both resident bit 0 and ACC bit 6 clear. The stock table comments identify bit 0 as resident. The later launch call at `0x31568 → 0x31654` is outside that row's path.

An isolated QEMU ARM1136 replay reused the verified 99-file dependency fixture and the exact archived mode-5 table. The replacement host entry ran the stock parser and entered the stock startup scan only after confirming ID 1799 was the final record, with status 1 and flags 0. Record index 86 took the skip branch. The scan returned zero, emitted the same parser record as before, and reached neither the launcher nor a child-process syscall. **The archived row is ineligible for automatic resident startup.** Retail mode, an internal table override, full resource-store behavior, explicit launch and handset ELF execution remain unverified. WM Ghidra trace (referenced artifact excluded from this release) · [QEMU replay evidence](derived/main-cramfs-prototype-001/README.md#startup-evidence) · [WM configuration and loading](MAW_NATIVE_APPS.md)

## Simulated modification scope

An independent CRC calculation cleared the four-byte CRC field and covered the complete declared `0x06e80000` extent. The matched CRC changes from `0x823a6ed2` to `0x8c560c42`. The two other changed superblock words are the block count, from 26,188 to 26,190, and the file count, from 1,122 to 1,123. These three words at Cramfs offsets `0x20`, `0x28` and `0x2c` are all in the first changed block.

The complete disposable NOR overlay, including those words, still differs in exactly two modeled 128 KiB blocks, `0x00b80000,0x00ba0000)` and `[0x012c0000,0x012e0000)`. The whole-overlay hash and both simulated readback hashes match the archived preflight result, and every byte outside main Cramfs matches stock. Two modeled blocks suffice for the prototype and all identified filesystem metadata. Physical write scope and any separately authenticated metadata remain unverified. [Archived simulation (referenced artifact excluded from this release)
