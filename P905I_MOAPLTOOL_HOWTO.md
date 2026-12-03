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


## Readiness history: five NOT READY replies, then a completed export

This sequence is included so another P905i owner does not mistake a decoded `NOT READY` status for proof of general MoapLTool incompatibility. It does not establish why the handset returned status 0.

### Preserved physical observations

All five separate `ready` invocations used the same upstream revision, P905i USB communication personality (`04da:2143`), interface pair 0/1, and ordinary ready-query flow. The query itself completed normally each time: session begin was acknowledged, the host sent DTM choice 2, and the handset returned choice 3/status 0. The pinned Panasonic CLI defines its Boolean `ready` as true only for status 1, so it printed `Migration status: not ready` / `ready = False`. The Panasonic decoder accepted the response. No timeout, malformed response, transport failure, or authorization-denial response was recorded. The exact handset-side meaning of status 0 remains unknown.

| Query response time (JST, 2026-12-03) | Condition recorded for that attempt | Result |
|---|---|---|
| 19:21:47 | Initial query. The system clock was unset; IC Card Lock was enabled. The UIM was present before the later deliberate removal test. | choice 3 / status 0; NOT READY |
| 22:11:28 | Repeated after the owner restarted the handset. Clock was still awaiting correction; IC Card Lock remained enabled. | choice 3 / status 0; NOT READY |
| 22:38:33 | Owner corrected the handset clock to within several seconds. UIM present; IC Card Lock enabled. | choice 3 / status 0; NOT READY |
| 22:46:07 | UIM physically removed; other stated parameters retained, including corrected clock and locked IC Card Lock. | choice 3 / status 0; NOT READY |
| 22:55:32 | Owner manually unlocked IC Card Lock using handset controls. UIM presence is not explicit in the preserved test record. | choice 3 / status 0; NOT READY |

Each command was a single query, not an automatic retry loop. The raw event records show the readiness response within milliseconds of the choice-2 request. Each session then sent DTM close and received choice 23/status 16; OMF deactivation and close-link acknowledgements succeeded, interfaces were released, and cleanup reported no errors. Restarting the phone, correcting its clock, removing the UIM, and unlocking IC Card Lock therefore did not change the observed ready status in these tests. These observations do not prove those conditions are irrelevant in every operating context.

### What led to the completed backup

At 23:18:30 JST the owner authorized the standard upstream `backup` operation with the same validated USB/model/profile parameters. That backup code path does not call the separate `ready` command or reject a status-0 ready result. It performed its normal session initialization and preparation; the handset returned choice 13/status 1 for the preparation response, followed by an accepted export-start response. The handset then supplied the export records through the terminal record. The host reported a saved, complete backup of 1,404 records and 72,666,382 content bytes, and offline validation succeeded.

Thus the confirmed sequence is: five separate advisory ready queries returned NOT READY; later, the owner ran the ordinary backup command directly; the device accepted that operation's own preparation/export exchanges; the host completed and validated the export. There was no status override, response patch, authorization bypass, or source modification. The exact handset condition that made the backup proceed is not established. The backup happened after the owner corrected the clock and unlocked IC Card Lock, and after a hands-free accessory icon had been observed, but no controlled comparison isolates any of those as causal. The UIM state at backup time is not sufficiently documented to claim a requirement.

This is one successful physical backup, not a repeated success series. The tested command/configuration is documented and can be reproduced as a procedure, but success under other handset states, units, or media configurations is not guaranteed. Owners should respect handset responses and use ordinary supported controls; do not force readiness or retry state-changing operations. A NOT READY result by itself did not predict incompatibility in this one P905i case.

### Separate handset-side path-write message

After progress, the handset displayed `処理に失敗しました / 指定されたパスへの書込みに失敗しました` (“The operation failed / Failed to write to the specified path”) and rebooted. This was a later handset UI observation, separate from the earlier readiness-query results. The exact destination and relationship to the completed host capture remain unknown. The host had received and validated a complete export. Neither fact explains the other.

### Diagnostic feedback for MoapLTool

At the tested commit, the Panasonic CLI presents a single `ready` Boolean based on `status_code == 1`; the codec accepts numeric status 0 but supplies no Panasonic-specific semantic label. That behavior is consistent with the implementation, not evidence of a confirmed defect. A helpful improvement would be to display the decoded choice and raw numeric status alongside the Boolean, say explicitly when a response was valid but its Panasonic-specific meaning is unmapped, and distinguish that case from session, timeout, framing, and authorization errors. A verbose mode could also show session/close cleanup success. It should not guess a reason for status 0, reinterpret it as authorization denial, or automatically retry. The ordinary backup path's preparation/export results should remain separately visible from the optional ready diagnostic.
