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

**Not covered by the backup procedure:** restore commands, writing modified records, firmware updates, raw flash extraction, fresh i-appli installation, or custom firmware deployment. Two ordinary restore attempts were later made and both failed at the same partial transfer; full restoration remains unverified. This page is not a restore guide. See [the separate restoration report](P905I_DTM_RESTORATION_RESEARCH.md) for results and evidence boundaries.

For the evidence and uncertainty grading, read [the compatibility report](firmware-analysis/MOAPLTOOL_COMPATIBILITY.md).


## Standalone readiness query versus backup preparation

The five standalone `ready` results and the successful backup are different protocol operations. A `NOT READY` result from the standalone command did not serve as a failed preflight for the backup, and the backup did not reinterpret or override that result. The preserved source and captures do not establish why the handset returned those different operation-specific responses.

### What the pinned source does

At upstream commit `2d593a2d85a2edec8e1f9be89576b584a2ebad55`, [`service_device`](https://github.com/saga0324/MoapLTool/blob/2d593a2d85a2edec8e1f9be89576b584a2ebad55/protocol/pdtf/panasonic.py#L269-L284) handles `ready` by sending DTM choice 2, waiting for choice 3, and setting its displayed Boolean to `status_code == 1`. This command does not call `Session.prepare`. The Panasonic codec accepts the observed choice 3/status 0 as a decoded response but assigns no P905i-specific reason to status 0.

The separate [`backup_capture`](https://github.com/saga0324/MoapLTool/blob/2d593a2d85a2edec8e1f9be89576b584a2ebad55/protocol/pdtf/panasonic.py#L188-L209) path calls [`Session.prepare`](https://github.com/saga0324/MoapLTool/blob/2d593a2d85a2edec8e1f9be89576b584a2ebad55/protocol/pdtf/panasonic.py#L99-L109) with operation 0. It sends choice 12 and waits for choice 13/status 1; it then sends the session identity with choice 14 and waits for choice 15/status 16. The backup path proceeds to choice 4/export-start and receives file records through choice 24. It neither calls the standalone `ready` command nor checks its Boolean. No source patch, status override, or response substitution was used.

This establishes different requests, response choices, and host-side acceptance rules: choice 3/status 0 made the standalone command print `not ready`, while choice 13/status 1 acknowledged the backup's operation-specific preparation. It is not evidence that the same status was interpreted differently. The source-level split supports treating them as distinct operations, but does not reveal whether the handset checks distinct internal conditions, overlapping conditions, or a broader state in each handler. The five ready responses and the accepted backup preparation cannot be used to infer those internal predicates or a causal state change.

### Preserved physical observations

All five separate `ready` invocations used the same upstream revision, P905i USB communication personality (`04da:2143`), interface pair 0/1, and ordinary ready-query flow. The query itself completed normally each time: session begin was acknowledged, the host sent DTM choice 2, and the handset returned choice 3/status 0. The pinned Panasonic CLI defines its Boolean `ready` as true only for status 1, so it printed `Migration status: not ready` / `ready = False`. The Panasonic decoder accepted the response. No timeout, malformed response, transport failure, or authorization-denial response was recorded. The exact handset-side meaning of status 0 remains unknown.

| Query response time (JST, 2026-12-03) | Condition recorded for that attempt | Result |
|---|---|---|
| 19:21:47 | Initial query. The system clock was unset; IC Card Lock was enabled. The UIM was present before the later deliberate removal test. | choice 3 / status 0; NOT READY |
| 22:11:28 | Repeated after the owner restarted the handset. Clock was still awaiting correction; IC Card Lock remained enabled. | choice 3 / status 0; NOT READY |
| 22:38:33 | Owner corrected the handset clock to within several seconds. UIM present; IC Card Lock enabled. | choice 3 / status 0; NOT READY |
| 22:46:07 | UIM physically removed; other stated parameters retained, including corrected clock and locked IC Card Lock. | choice 3 / status 0; NOT READY |
| 22:55:32 | Owner manually unlocked IC Card Lock using handset controls. UIM presence is not explicit in the preserved test record. | choice 3 / status 0; NOT READY |

Each command was a single query, not an automatic retry loop. The preserved records show the response within milliseconds of the choice-2 request. Each session then sent DTM close and received choice 23/status 16; OMF deactivation and close-link acknowledgements succeeded, interfaces were released, and cleanup reported no errors. The clock, UIM, and IC Card Lock observations are secondary experimental context: none changed the standalone result in these five attempts, and the sequence does not show that any of them enabled or prevented the later backup. The accessory icon was observed separately and is not established as a prerequisite.

### What led to the completed backup

At 23:18:30 JST the owner authorized the standard upstream `backup` operation with the same validated USB/model/profile parameters. The handset returned choice 13/status 1 to the backup's choice-12 operation-0 preparation request, accepted the subsequent export-start exchange, and supplied export records through the terminal record. The host reported a saved, complete backup of 1,404 records and 72,666,382 content bytes, and offline validation succeeded.

The confirmed sequence is: five standalone choice-2 queries returned choice 3/status 0; later, the owner ran the ordinary backup command directly; the handset accepted the distinct choice-12/13 preparation and export exchanges; the host completed and validated the export. There was no status override, response patch, authorization bypass, or source modification. The specific handset-side predicates for either response, and why the two responses differed, remain unknown. Clock correction, IC Card Lock, UIM presence, and the accessory indication are not established as causal or required; UIM state at backup time is not sufficiently documented.

This is one successful physical backup, not a repeated success series. The tested command/configuration is documented and can be reproduced as a procedure, but success under other handset states, units, or media configurations is not guaranteed. Owners should respect handset responses and use ordinary supported controls; do not force readiness or retry state-changing operations. A NOT READY result by itself did not predict incompatibility in this one P905i case.

### Separate handset-side path-write message

After progress, the handset displayed `処理に失敗しました / 指定されたパスへの書込みに失敗しました` (“The operation failed / Failed to write to the specified path”) and rebooted. This was a later handset UI observation, separate from the earlier readiness-query results. The exact destination and relationship to the completed host capture remain unknown. The host had received and validated a complete export. Neither fact explains the other.

### Diagnostic feedback for MoapLTool

The discrepancy is the useful compatibility report: the standalone operation yielded a valid choice 3/status 0, while the backup's distinct preparation yielded choice 13/status 1 and the backup completed. The implementation does not say that the first is a mandatory gate for the second, and the handset-side reason for the different outcomes is unknown. It may help to label `ready` explicitly as the result of that standalone query, show its choice and raw status, and distinguish a valid but semantically unmapped response from transport/session/authorization errors. Documentation could state that this query is not used as a backup preflight in this implementation. No Panasonic-specific cause or automatic retry should be inferred from this single case.


## Restoration status update

The export workflow described here is verified; it must not be read as evidence of restore compatibility. Two physical imports using an unchanged Phase 37 archive were accepted through preparation but stopped at the same 320/2,037-byte USB write in play_log.dat. The post-restore backup is host-valid and is consistent with some earlier records persisting, while complete restore and cause remain unknown. No restore procedure is provided here. See [P905I_DTM_RESTORATION_RESEARCH.md](P905I_DTM_RESTORATION_RESEARCH.md).
