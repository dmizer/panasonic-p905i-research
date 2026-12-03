# P905i and MoapLTool compatibility findings

Status: ordinary handset-to-host DTM export was completed and validated on the P905i. Restoration is unverified. No handset operation was performed during preparation of this publication update.

## Summary

The earlier compatibility blockers were uncertainty over the host-side CP model label and whether the P905i used MoapLTool's regular or vintage archive decoder. Stock firmware analysis resolved the model input, while stock record structure provided a profile hypothesis. The unchanged upstream tool then completed and validated a physical backup with those parameters. This demonstrates ordinary export compatibility for the tested handset and configuration; it does not establish restore support, fresh application installation, or a custom firmware deployment path.

## Device and USB configuration

The handset was identified in communication mode as USB VID:PID `04da:2143`. The successful exchange used interface pair 0/1, matching the previously recorded Panasonic OMF service transport. This differs from the P905i's other USB personalities, including debug and MTP modes. The USB product label and commercial handset name are not the CP model parameter.

## CP model input and session identity

MoapLTool's `--device` value is a host-side input used for CP derivation and archive decoding; source analysis showed it is not transmitted as a DTM command. Recovered stock `libdtm.so` contains the fixed model string `P905i`, consumed by `FUN_4bdb8934` in the CP derivation path. This is the authoritative source for the decoder label. Physical export decoding with `--device P905i` succeeded across the complete archive.

The DTM session identity is a separate protocol field. The tested upstream default was `KEITAIWORLD`. It is not the `--device` label and is not treated here as a secret or credential. The test used the upstream default and did not override it.

## DTM profile evidence

“Regular” and “vintage” are profile names defined by MoapLTool; available evidence does not establish that Panasonic used those names or that the pair exhausts all protocol generations. Stock analysis found an in-memory 525-byte record: two 260-byte string fields, a 32-bit mode field at offset 520, and a control byte at offset 524. This structure and its conditional control behavior strongly matched the upstream regular parser's expected record organization. That was structural evidence, not wire-level proof.

The completed physical export used the existing regular profile (the upstream `--vintage` option was omitted). The archive decoded, reached its end marker, passed upstream integrity/inspection checks, and contained the expected record and byte totals. This physically validates operational regular-profile compatibility for this P905i export. It does not show that vintage is unsupported or rule out another stock variant.

## Upstream revision and source changes

The tested upstream project is [MoapLTool](https://github.com/saga0324/MoapLTool), commit [`2d593a2d85a2edec8e1f9be89576b584a2ebad55`](https://github.com/saga0324/MoapLTool/commit/2d593a2d85a2edec8e1f9be89576b584a2ebad55). Its checkout was clean. No changes were made to its code, decoder, profiles, or protocol behavior; no P905i-specific profile was added. Credit and licensing remain with the upstream developers under that project's GPL-3.0 license. This research did not develop or modify MoapLTool.

## Completed backup result

The standard upstream DTM backup completed at the host and was validated offline:

- 1,404 records and 72,666,382 content bytes.
- The export terminator was received; host capture and decoded archive marked complete; ordinary session shutdown and resource cleanup were recorded.
- Inventory classified 103 directories, 769 regular files, 530 symlinks, and two special records.
- The export covered internal RFS-backed logical trees. No microSD volume was exported.
- The handset displayed `ユーザデータ退避処理中` (“Backing up user data”) and later `処理に失敗しました / 指定されたパスへの書込みに失敗しました` (“The operation failed / Failed to write to the specified path”), then rebooted. The exact path and whether this handset-side message refers to internal RFS, another handset destination, or a separate operation remain unknown. The host-side complete export and the handset's later UI error are both preserved as observations; neither is used to infer the other's cause.

The photographs in [`artifacts/moapltool/`](../artifacts/moapltool/README.md) are publication copies with metadata removed. Original photographs and all raw captures remain private.

## Storage coverage and OneNAND comparison

The DTM records expose internal paths under `/home/moapl`. Recovered stock symlinks and `fstab` map the main content/history/user-data/phonebook trees to internal RFS at `/dev/stl0/4`; `contents3` maps to a second internal RFS at `/dev/stl0/3`. The export is a logical filesystem backup, not a raw flash image.

The 1,330 exported records under the compared logical trees matched the reconstructed OneNAND listing by path and size. The backup included the complete known `cont2/javaap` store: 62 entries (56 files plus six directories); all matched the reconstructed listing by path and size. Of the 56 file payloads, 55 were byte-identical. One 1,660-byte ScratchPad (`sp/12`) differed despite equal length; its cause is unresolved. This is consistent with mutable application state as a possibility, not a conclusion.

The exported Java store included 14 ADFs, 14 JARs, 13 ScratchPads, 11 SDFs, and shared manager data (`entry`, `javasys`, `javaadl`, `javaexe`); the certificate directory was empty. These are installed application data and management-state candidates, not newly authored/importable JAM distribution packages. Their appearance in an export does not establish a supported restore or registration-edit operation.

The two DTM special records were named `EEPROM` and `NO_CLEAR_BSS`. Their contents and values are not published. The logical backup did not include raw NOR, raw OneNAND/OOB, ECC or bad-block/remap state, firmware partitions, free/deleted space, or a microSD volume tree.

## Capability boundary

**Verified:** the unchanged upstream tool can perform and decode an ordinary P905i DTM export using communication-mode interface pair 0/1, local CP label `P905i`, regular profile, and default session identity.

**Not verified:** DTM restore, re-import of modified records, firmware or raw-memory writes, fresh i-appli installation, custom native firmware deployment, or the meaning/cause of the handset's path-write error. No restore was attempted. Preserve access controls and handset readiness responses.

## Evidence references

A compact claim/status/evidence/limitation table is maintained in [`MOAPLTOOL_EVIDENCE_INVENTORY.tsv`](MOAPLTOOL_EVIDENCE_INVENTORY.tsv).

- [`P905I_MOAPLTOOL_HOWTO.md`](../P905I_MOAPLTOOL_HOWTO.md) — reproducible tested configuration and limits.
- [`firmware-analysis/FIRMWARE_DATABASE.md`](FIRMWARE_DATABASE.md) — sanitized aggregate findings indexed in the research database.
- [Upstream MoapLTool project](https://github.com/saga0324/MoapLTool) and [tested commit](https://github.com/saga0324/MoapLTool/commit/2d593a2d85a2edec8e1f9be89576b584a2ebad55).
