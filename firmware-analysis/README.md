# P905i firmware inventory

For a read-only search for retained official update packages, version tokens, and history records, see the [archival update-artifact inventory](UPDATE_ARTIFACT_INVENTORY.md).

The follow-up recovered the JAM and browser ARM ELF binaries and mapped the installed application slots against the factory tree and the saved microSD move. The later [application-system reference](IAPPLI_APPLICATION_SYSTEM.md) consolidates the resulting store, metadata, lifecycle and physical HelloWorld findings.

The [offline installation routes](OFFLINE_INSTALL_ROUTES.md) preserves the earlier browser/JAM route analysis and marks its pre-Phase-88 conclusion as superseded. The successful one-device result and its corrected chronology are in [Phase 88](PHASE88_HELLOWORLD_SUCCESS.md).

2026-11-28. Inputs are user-supplied dumps from their P905i. All firmware inspection used private local working copies. The handset and its USB connection were untouched.

## Acquisition and integrity

| Original path relative to project | Bytes | SHA-256 |
|---|---:|---|
| `p905i_dump_nand/onenand.bin` | 268,435,456 | `334af94dfc0d61abdb7c22ebd42211625bc4ca5aad1b67098dbeaf3a4a319515` |
| `p905i_dump_nand/onenand.oob` | 8,388,608 | `1dd66dd958658c6a47b3479c9799089b4067ea845a81617bf7b0c01e039dadb2` |
| `p905i_dump_nor/dump_nor.bin` | 134,217,728 | `67a22598b537f60a336a743afbf2f77db581b43b5f2fe9ae2a6966da856c78f9` |

The three read-only working copies match these hashes. The OneNAND and OOB sizes pair at 32:1 and both cover 2,048 physical erase-block positions at 128 KiB of data and 4 KiB of OOB per block. The XSR2 structures and matching spare tags support a page geometry of 2,048 data bytes plus 64 spare bytes, with 64 pages per block. The NOR length matches the 128 MiB size in the ktdumper model table. These are size and cross-file structure checks. A separate reread or acquisition log would be needed to verify the capture history and completeness independently. The original paths and file contents are preserved. Original checksums (referenced artifact excluded from this release) · Working checksums (referenced artifact excluded from this release) · [P905i NOR profile](https://github.com/ktdumper/ktdumper/blob/main/ktdumper/devices.py#L646-L652)

## Flash layout and filesystem evidence

Two identical `XSRPARTI` copies occur at physical OneNAND offsets `0x0ffe0400` and `0x0ffe0600`. The raw ranges below are half-open and come directly from the table. The tail containing the tables is outside those listed ranges.

| ID | Raw byte range | Finding |
|---|---|---|
| `08` | `0x00000000–0x00520000` | No aligned XSR2 metadata or filesystem identified in this pass. |
| `09` | `0x00520000–0x02b20000` | Raw Cramfs at the range start. The carved filesystem is 31,268,864 bytes. |
| `0a` | `0x02b20000–0x048e0000` | XSR2 records reconstruct to a FAT16-compatible RFS candidate. |
| `0b` | `0x048e0000–0x0f9c0000` | XSR2 records reconstruct to the FAT16-compatible RFS candidate containing `cont2/javaap`. |
| `0c` | `0x0f9c0000–0x0fa40000` | No aligned XSR2 metadata or filesystem identified in this pass. |

NOR contains an 115,867,648-byte Cramfs image at `0x00b80000` and a 1,302,528-byte Cramfs image at `0x07a00000`. All three Cramfs carves passed the default read-only structural check. The large NOR image contains `etc/fstab`, which maps `/dev/stl0/4` to `/mnt/data` and `/dev/stl0/3` to `/mnt/data3` as RFS. It maps `/dev/bml0/2` to `/mnt/data2` as Cramfs and identifies the second NOR Cramfs address as a secure mount. The image also lists `lib/modules/2.4.20/rfs.o` and `xsr.o`. A NOR kernel version string identifies Linux 2.4.20 with a MontaVista compiler. The `cont2/javaap` image and the fstab together support `/mnt/data/cont2/javaap` as the live user-store path. The exact runtime mapping is inferred. Partition and reconstruction inventory (referenced artifact excluded from this release) · Derived image checksums (referenced artifact excluded from this release)

The reconstruction script reads only `raw/`. It reassembles logical sectors using the XSR2 headers and matching OOB tags. The resulting `0a` and `0b` images stop at their highest represented sector. Separate inspection copies append `0xff` to their FAT boot sector's stated volume size, 30,318,592 and 182,181,888 bytes respectively. These tails are synthetic. `layout.json` counts missing selected sectors within the reconstructed ranges, including 348 for `0b`. Both padded images listed with 7-Zip. A read-only FAT check reported differing FAT copies. The images are useful for file-level evidence, and completeness of the reconstructed filesystems remains unresolved. [Inventory script](inventory_flash.py) · [Published XSR2 mapping reference](https://github.com/irdkwia/various-keitai-assemble/blob/main/assemble_xsr2.py)

## DoJa files and registration evidence

- `0b` contains `cont2/javaap/{adf,jar,sp,sdf,cert}/` and the manager files `entry`, `javaadl`, `javasys`, and `javaexe`. All 14 recovered numbered JARs matched their listed byte sizes and passed every ZIP member's CRC. The inspected slots use separate directories and a shared numeric slot name, such as `adf/0`, `jar/0`, `sdf/0`, and `sp/0`. The slot 0 ADF contains a binary prefix and recognizable `AppName`, `AppClass`, `PackageURL`, `AppSize`, and `LastModified` fields. Its 18,000-byte `entry` and 231,924-byte `javasys` are binary. Their structure and update semantics are open. JAR verification (referenced artifact excluded from this release) · Selected sample inventory (referenced artifact excluded from this release)
- The main NOR Cramfs lists `usr/local/bin/jam_app`, `usr/local/bin/browser`, `libjamlib.so`, `libjamutil.so`, and `libsdfil.so`. It also has a factory application tree at `usr/local/share/javaap` with numbered `.inf`, `.jam`, `.jar`, `.sdf`, and optional `.scr` files. Factory slot 0 yielded a textual JAM and a JAR with valid member CRCs. `jam_app` and the selected libraries remain listing-level evidence. 7-Zip returned “Unsupported Method” for these files and full host Cramfs decompression failed. Their code and registration behavior still require an offline decoder that handles the handset's image. NOR file listing (referenced artifact excluded from this release) · Decompression check (referenced artifact excluded from this release)
- The later Panasonic sideloader expects per-app numbered directories and attempts to remove shared manager files. The P905i has shared names such as `entry` and `javasys`, but its actual layout is organized by file type. There is no evidence that the later binary templates or registration behavior transfer. The originals, read-only copies, and derived images were not used as installation targets. [Later-model research](../SIDELOADING_RESEARCH.md)

## Offline installation and clock status

The standard USB investigation established synchronization categories, including ToruCa, but found no documented USB iAppli install operation. A genuine previously installed app moved to microSD as an SB1 plus TKM and launched after restoration. This document's earlier uncertainty about fresh registration predates Phase 88: the later native SD restore plus stock JavaSys reconstruction physically installed and launched HelloWorld on the tested handset. ToruCa can present an i-mode destination selection, while prior local URL experiments did not establish a browser-local installation route. [Application-system reference](IAPPLI_APPLICATION_SYSTEM.md) · [Phase 88 chronology](PHASE88_HELLOWORLD_SUCCESS.md) · [Datalink profile](../DATALINK_PROFILE_TRACE.md) · [microSD round trip](../IAPPLI_MOVE_20261127.md)

For the clock, the preserved DoJa reference supports reading the handset clock through Java time APIs. Landscape drawing, hiding soft labels and backlight control have model-aware API leads. Power-saving and inactive standby rules limit backlight control. Standby behavior and the infrared remote-control API need their own model and runtime checks. The staged DoJa JAR/JAM pair verified in this project is the HelloWorld installation probe. A runnable build of the custom clock was not located during this pass. DoJa reference clock notes (referenced artifact excluded from this release) · [HelloWorld probe](../toruca-reference/local-adf-test/README.md#specimen-and-payload)

The Phase 88 experiment has demonstrated a physical install and launch on the tested handset. Follow-up should focus on reproducibility, portability and the remaining metadata semantics identified in the application-system reference, rather than repeating that experiment unchanged.


## MoapLTool backup compatibility

The [sanitized compatibility report](MOAPLTOOL_COMPATIBILITY.md) records a completed, host-validated ordinary P905i DTM export using upstream MoapLTool unchanged. It documents the local CP label, profile evidence, record totals, internal RFS and Java-store coverage, OneNAND comparison, the handset's unresolved path-write message, and the boundary between verified export and unverified restore. The practical command and safety scope are in [`../P905I_MOAPLTOOL_HOWTO.md`](../P905I_MOAPLTOOL_HOWTO.md). Raw DTM captures, decoded backup data, private records, and firmware payloads are not included.


## DTM restore research

The P905i has verified DTM backup compatibility, but not a completed restore. Two unchanged upstream restores failed at the same partial transfer, and a later host-valid backup suggests possible partial persistent effects. The complete Phases 28–44 summary, offsets, evidence, and limitations are in [P905I_DTM_RESTORATION_RESEARCH.md](../P905I_DTM_RESTORATION_RESEARCH.md).
