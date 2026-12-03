# P905i MoapLTool backup how-to

This guide records a tested ordinary handset-to-host backup. It is not a restore guide. The work used the upstream [MoapLTool project](https://github.com/saga0324/MoapLTool), tested at commit [`2d593a2d85a2edec8e1f9be89576b584a2ebad55`](https://github.com/saga0324/MoapLTool/commit/2d593a2d85a2edec8e1f9be89576b584a2ebad55). Credit for the utility belongs to its upstream developer(s). We did not write or modify MoapLTool.

## What was validated

A P905i in its ordinary USB communication mode (`04da:2143`) completed an upstream DTM backup over interface pair 0/1. Host-side archive decoding used CP label `P905i`, the existing regular profile, and the upstream default transfer identity `KEITAIWORLD`. The physical export reached its terminator and passed the utility's offline integrity/inspection checks: 1,404 records and 72,666,382 content bytes.

The handset displayed a backup progress screen, then later showed a generic Japanese path-write failure and rebooted. The host capture was complete; the cause of the handset message and exact path are unknown. See [sanitized screen captions](artifacts/moapltool/README.md).

## Why these parameters

- `--device P905i` is a host-side CP-decoder/model input. Stock `libdtm.so` analysis identifies the fixed `P905i` string in its CP derivation path. It is not sent as the handset's DTM session identity.
- The stock in-memory 525-byte metadata structure strongly matches MoapLTool's regular profile. The physical backup decoded successfully with the existing regular implementation. “Regular” and “vintage” are upstream profile labels, not proven Panasonic terminology or an exhaustive list.
- No `--vintage` option was used. No identity override was used; the tested run retained upstream's default `KEITAIWORLD` identity.
- VID:PID `04da:2143` and interface 0 identify the P905i communication-mode transport used in the successful run.

No source patch, profile adaptation, or P905i-specific MoapLTool implementation was necessary.

## Prerequisites

1. Obtain MoapLTool from its upstream repository and check out the tested commit above. Respect its GPL-3.0 license and dependencies.
2. Use a P905i connected in communication mode, with the standard USB interface available. The handset must itself accept the ordinary backup operation. Do not override a handset refusal, readiness result, or authorization check.
3. Install the upstream tool's documented Python and USB dependencies and provide ordinary access to only the handset's USB device node. Permission setup is host-specific; avoid broad/global permission changes.
4. Choose a private output directory with restrictive permissions. A backup can contain personal data and handset identifiers. Do not publish the archive, raw DTM log, or decoded records.

## Tested command shape

From the checked-out upstream project directory, with a private output directory prepared:

```sh
umask 077
python3 -B MoapLTool.py panasonic pdtf backup \
  --device P905i \
  --vid 0x04da --pid 0x2143 \
  --interface 0 --savelog \
  --output /private/path/to/backup-output
```

This is the ordinary upstream backup command shape used for the successful run. Omitting `--vintage` selected the existing regular profile. `--savelog` preserves raw received bytes before local decoding; keep that capture private as well. Replace the example output path with a private location on your own host. The exact original output path is intentionally not published.

Follow the upstream program's prompts and the handset's own screen. If the handset refuses, reports authorization/readiness failure, shows an unexpected state, or the tool returns an incompatible response, stop. Do not patch response checks or issue restore/write/update commands.

## Interpreting results and scope

A successful host-side result should be checked using the upstream offline inspection/validation operation for that revision. A complete host archive does not prove that the handset's UI completed without error; the tested P905i later showed `処理に失敗しました / 指定されたパスへの書込みに失敗しました` (“The operation failed / Failed to write to the specified path”). The destination and cause were not determined.

The completed export included internal RFS-backed files and the existing Java application store. It did not export a microSD volume. Comparison against the reconstructed OneNAND listing found all 62 Java-store entries at matching paths and sizes; 55 of 56 file payloads were byte-identical, with one ScratchPad difference of unresolved cause.

**Not covered:** restore, writing modified records, firmware updates, raw flash extraction, fresh i-appli installation, or custom firmware deployment. Restoration remains unverified and this guide gives no instructions for it.

For the evidence and uncertainty grading, read [the compatibility report](firmware-analysis/MOAPLTOOL_COMPATIBILITY.md).
