# P905i SEALS role in stock Linux

## Name and architectural role

The preserved Panasonic component references establish the UniPhier 4M platform. The reviewed references contain no SEALS acronym expansion or SEALS block specification. The recovered Matsushita module identifies itself as `SEALS-DD Ver.04.01.01.06 2007/10/19`. The manufacturer's comments in the stock `drivers/secure/sclam.txt` describe it as a definition file for secure applications, shared libraries and SEALS. They document separate entries for an SFW file, shared libraries and secure applications. The stock SFW entry names `seals.eax`. The secure application entries assign identifiers, priorities, I/O buffer sizes and shared-library dependencies.

Together with the documented configuration and the named firmware initialization, register and execution paths in `seals.o`, this establishes SEALS as the stock firmware and driver interface for a secure-application environment. The Linux driver mediates between Linux and the controller/context-switch interface mapped in the [IPL auxiliary report](IPL_AUXILIARY_SEALS.md#data-flow-and-receiver). The preserved hardware references leave the internal execution topology unresolved. See the [platform inventory](CUSTOM_FIRMWARE_FEASIBILITY.md) and [related handset references](RELATED_HANDSET_PLATFORMS.md).

## Normal Linux startup

| Stock evidence | Responsibility |
|---|---|
| Main Cramfs `etc/inittab:1`, `etc/rc:18,39`, `etc/fstab:16` | BusyBox init runs `/etc/rc`. It mounts the separate secure linear Cramfs from NOR offset `0x07a00000` at `/usr/local/secure` and invokes `/home/rc2`. |
| `/home/rc2:35–38`, stock `seals.o` and `sclamd` | Loads `seals.o` and `sedec.o` and starts `sclamd` followed by `tm_sv.d`. The main Cramfs contains `/dev/seals` and `/dev/sedec`. The recovered `sclamd` contains the `/dev/seals` path. |
| `drivers/secure/sclam.txt` | Configures the SEALS firmware file and shared libraries `SD_LIB.eax`, `SEDEC.eax` and `TmSlib.eax`. Declares secure applications for SD audio, binding, video and formatting, plus `ItgchkSap.eax` and `TmSap.eax`. This establishes the stock configuration and startup order. Individual application activation was not observed on hardware. |

## Integrity evidence and limits

The stock configuration assigns `ItgchkSap.eax` secure application ID 5. Its recovered bytes begin with `SAPP` and contain `ItgchkSap 07/09/11` at offset `0x8`. No vendor description of its integrity coverage was found in the preserved references. GNU ARM disassembly and the prelinked GOT give the following independent Linux-side evidence.

| `tm_sv.d` Thumb call site | `libitgchk.so` Thumb function address | Fixed input in `/usr/local/secure` |
|---|---|---|
| `0x957a` | `0x4c878f94` | `hashlist_init.bin` |
| `0x95d4` | `0x4c878fdc` | `hashlist_maw.bin` |
| `0x966a` | `0x4c879024` | `hashlist_bind.bin` |

The first call is on the daemon's startup path. The entry supplies Thumb main `0x92a0`, which calls `0x934c` at `0x92b8`. That helper calls `0x9560` at `0x9376`, reaching the init-list call at `0x957a`. The caller at `0x937a` checks its helper's returned status and branches before continuing daemon startup. The other two entries are static call sites. Their execution at boot was not established.

The wrappers converge at `libitgchk.so:0x4c87906c`. Its file-reading helper at `0x4c8793d8` checks that the leading length equals the file size and bounds the second word to 15 at `0x4c879474–0x4c87947c`. The common path marshals the result into indirect service calls at `0x4c8790ee`, `0x4c879148` and `0x4c879166`. The code establishes a Linux-time, file-based integrity path. Linking those indirect calls to the configured `ItgchkSap` is a reasonable interpretation pending endpoint identification. The list entries, covered files or ranges, and full failure handling remain unverified. In particular, these findings establish no whole-kernel or whole-Cramfs verification and no link between either image and the prior IPL transaction. The [Linux Cramfs mount checks](IPL_NORMAL_BOOT.md) are separate evidence.

## Auxiliary record classification

The stock configuration documents text directives and filenames. It supplies no format for the two preboot records. The named stock examples support these limited comparisons.

| Recovered object | Observed header or structure |
|---|---|
| IPL auxiliary records | Separate 4 KiB slots. Leading word pairs `(0x2b8, 0)` and `(0x108, 0)`, followed by opaque data. See the [existing record inventory](IPL_AUXILIARY_SEALS.md#stored-records). |
| Secure firmware `seals.eax` | 29,240 bytes, with initial little-endian words `0xb8, 0x7180, 0xa1000000, 4`. |
| Secure application `ItgchkSap.eax` | 5,920 bytes, with the `SAPP` prefix and embedded application identifier. |
| Linux hash-list files | The first words equal the file lengths of 1,416, 1,416 and 1,704 bytes. The second word is 3 in all three. |

None of the documented fields or named examples identifies the auxiliary record format. Their purpose, validation semantics and coverage remain unresolved.

## Relevance to the desk clock

Defer general SEALS investigation. The stock evidence establishes an integrity-related Linux service and gives a bounded follow-up if a deployment route becomes viable. Determine whether the proposed native binary or startup/configuration files are included in the active integrity checks and how the stock startup handles their results. Further analysis of the preboot records would be warranted if authoritative documentation or a direct code reference ties them to those deployment files or regions.
