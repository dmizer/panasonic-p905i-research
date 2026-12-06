# P905i DTM restoration research — Phases 28–44

**Scope note (2026-12-06):** This report concerns DTM/PDTF restoration and its reproducible partial-transfer failure. Its older references to newly authored i-appli installation being unresolved are superseded by the separate Phase 88 native SD installation and launch result. HelloWorld success does not change the DTM restore findings. See [the P905i application-system reference](firmware-analysis/IAPPLI_APPLICATION_SYSTEM.md) and [Phase 88 chronology](firmware-analysis/PHASE88_HELLOWORLD_SUCCESS.md).


## Current conclusion

Ordinary P905i DTM export is verified with upstream MoapLTool. Restoration has been attempted twice using the same unchanged Phase 37 backup plan and upstream implementation. The handset accepted import preparation in both attempts and both attempts transmitted 1,275 complete records. Each stopped at fragment 20 of record 1276, play_log.dat, with a 2,037-byte bulk-OUT request returning 320 bytes. The failed frames were byte-identical. Phase 43's independent usbmon capture recorded 149,826 packets with zero drops and independently confirmed the submission and partial completion.

The same deterministic stopping point is strong evidence that the behavior is reproducible for this source and setup. It does not identify the cause. Status -2 is consistent with timeout cancellation; it does not prove an endpoint stall, physical disconnection, handset receipt, or persistent storage. The handset remained operational after both failures.

Phase 42's post-restore backup provides limited evidence consistent with partial persistent restoration: one record reverted to its Phase 37 source content and a previously absent record reappeared with source-identical content. This does not prove a completed restore, a general commit policy, or deletion/corruption. Complete DTM restoration and the cause of the repeated transfer failure remain unresolved. New i-appli installation is addressed separately by Phase 88 and does not depend on DTM restore success.

## Chronology and corrections

| Phase | Work and result |
|---|---|
| 28–30 | Read-only assessment of generic DTM restore support, stock import semantics, and cross-model evidence. Successful restoration on other Panasonic models was relevant precedent, not proof for P905i. No P905i restore was started. |
| 31 | Compared Ridge Racers sp/12: 1,660 bytes in both sources, with one differing byte at offset 0x13; the other 1,659 bytes matched. It was not treated as corruption and did not block planning. |
| 32–33 | Prepared safeguards and obtained a fresh, validated pre-restore backup/baseline. |
| 34–35 | Investigated Panasonic Sideloader and cross-generation app storage. No supported P905i new-app installation route was established. |
| 36–39 | Investigated the recurring handset-side path-write message, completion flow, UIM state, and independent USB observation. Phase 37 repeated the backup with a deactivated UIM inserted and recognized; the same handset-side error/reboot behavior remained. Phase 39's host archive validated at 1,403 records; it lacked one 24,960-byte record present in earlier exports. usbmon characterized host-visible traffic but cannot observe activity the host never polled. |
| 40 | First physical restore from the unchanged Phase 37 source. Import preparation was accepted; 1,275 records completed, then transfer stopped at the point described below. The handset progress display reached its end before an error and reboot. The owner later clarified that the physical cable was disconnected only after reboot had begun. |
| 41 | Post-restore ordinary backup validated on the host at 1,356 records / 72,485,942 content bytes. An earlier “about 80%” report was an interim observation delayed in delivery, not the failure point. Corrected sequence: progress completed, error appeared, then reboot. |
| 42 | Exact record-set and payload comparison found 48 Phase 37 records absent from Phase 41; all map after the failed transfer position. Two pre-failure records changed back to source-like values. This supports possible partial persistent writes but proves neither deletion nor complete restore semantics. |
| 43 | Second physical restore with unchanged plan/upstream code, PyUSB 1.3.1, passive usbmon and timestamped kernel logging. Same record, fragment, requested size and partial byte count recurred. usbmon captured 149,826 packets with zero drops. USB stayed active through cleanup; disconnect/re-enumeration occurred later during reboot. |
| 44 | Compared both attempts byte-for-byte and correlated the short transfer with usbmon. Request and adjacent choice-24 frames matched; no concrete framing mismatch or root cause was found. |

Physical UI reports are owner observations, not synchronized timestamps. The progress-complete, then error, then reboot sequence was directly observed in both restores. The earlier approximately-80% report was corrected, not silently replaced. The owner also reported Message R and Message F notification volumes muted, then set to level 1 before the second attempt. The earlier silent-icon state is uncertain. No evidence links these settings to DTM behavior.

No restoration-specific photographs were present in retained Phase 40/43 materials available for publication. The existing sanitized [backup progress screen](artifacts/moapltool/dtm-backup-progress.jpg) and [backup path-error screen](artifacts/moapltool/dtm-backup-path-error.jpg) document backup behavior only; they are not represented as restore evidence.

## Transfer failure, exactly measured

The unchanged Phase 37 plan contains 1,404 records and 72,666,382 logical content bytes. Both imports accepted preparation and transmitted 1,275 complete records before record 1276, play_log.dat (81,948 logical bytes; encoded CP content object 82,120 bytes).

| Quantity | Value at failure |
|---|---:|
| Choice-24 content fragment | 20th fragment for record 1276 |
| Request / USB completion | 2,037 bytes requested; 320 bytes completed |
| Endpoint | Bulk OUT 0x03, maximum packet size 64 bytes |
| Record-relative logical content | 38,124 bytes |
| Record-relative encoded CP offset | 38,292 bytes |
| Cumulative logical content | 69,456,704 bytes |
| Cumulative encoded content CP | 69,661,692 bytes |
| Cumulative CP bytes including metadata objects | 70,549,788 bytes |
| Cumulative completed choice-24 USB payload | 72,353,431 bytes |

The 320-byte completion is five times the endpoint's 64-byte maximum packet payload. That explains the packet-size multiple, not why the stop occurred. Offsets are not aligned to common 64-, 512-, 1,024-, 2,048- or 4,096-byte boundaries; the encoded offset is 292 bytes into the requested 2,000-byte CP fragment. No record, cipher, fragment, or storage boundary was identified.

Across the session, choice-24 frames requested 72,355,148 USB payload bytes and 72,353,431 completed. Total endpoint 0x03 bulk-OUT completions were 72,353,524 bytes, including 93 bytes from other DTM commands. These are URB payload counts, not electrical wire-byte counts.

The failed frame and final 22 choice-24 frames compared byte-for-byte across Phase 40 and 43. usbmon independently matches the Phase 43 submission. The second run used upstream-compliant PyUSB 1.3.1 and reproduced the behavior; this makes the earlier PyUSB discrepancy insufficient to explain this repeat, but does not rule out all host/device interactions.

## What usbmon establishes—and does not

Phase 43's host capture recorded 149,826 packets with zero drops. At the failed URB, usbmon showed status -2 (Linux -ENOENT) after 5.000188 seconds and 320 actual bytes. This is consistent with the configured 5-second timeout causing cancellation/unlink after partial progress. It establishes an incomplete host transfer and reported byte count. It does not establish a USB STALL, physical disconnection at that moment, handset application receipt, persistent storage, or why progress stopped.

The next 12-byte choice-22 cleanup write completed successfully. No DTM completion response followed; OMF deactivation/close-link cleanup succeeded. USB stayed active through cleanup. The handset disconnected/re-enumerated later as it rebooted. In Phase 40, the owner clarified they unplugged only after reboot had begun. The handset returned to normal operation after both attempts. usbmon records host-visible submissions/completions, not device activity for which the host never submitted a poll.

### Stock/upstream framing boundary

The pinned upstream regular serializer uses choice-24 fragments capped at 2,000 CP bytes. Recovered P905i evidence for the stock export serializer also shows choice-24 data segments up to 2,000 bytes, so no concrete framing mismatch was found in the reviewed structures. This is export-side stock evidence; the handset's host-to-phone import receiver and persistent-write path remain unidentified. Agreement with the export serializer does not establish import compatibility or explain the short write.

The progress bar is a handset UI indicator; its completion cannot be equated with completion of the host's DTM record stream. In both restores it reached completion before the error, while DTM import had not returned successful terminal completion to the host. Exact synchronization between UI and wire events remains unavailable.

## Phase 42: post-restore evidence

The Phase 41 backup was host-valid: 1,356 records / 72,485,942 content bytes; manifest complete and upstream inspection passed. Relative to Phase 37, 48 keys were absent (180,440 aggregate file bytes; directories contribute zero). They span music, CBS messaging, user profile, movie, input-method/FEP, synchronization, digital-TV certificates, recording, OCR, barcode, fingerprint, and one phonebook record. Their aggregate distribution is:

| Subsystem | Records | Aggregate file bytes | Phase 40 plan positions |
|---|---:|---:|---|
| Barcode reader | 6 | 0 | 1334–1339 |
| CBS messaging | 1 | 724 | 1292 |
| Digital TV certificates | 3 | 7,736 | 1321–1323 |
| Fingerprint | 4 | 39,768 | 1341–1344 |
| Input method/FEP | 5 | 54,867 | 1299–1304 |
| Movie | 1 | 42,720 | 1297 |
| Music | 6 | 28,700 | 1281–1288 |
| OCR | 8 | 257 | 1326–1333 |
| Other directory records | 4 | 0 | 1291–1340 |
| Phonebook | 1 | 4 | 1402 |
| Recording directory | 1 | 0 | 1324 |
| Synchronization | 6 | 2,534 | 1311–1316 |
| User profile | 2 | 3,130 | 1294–1295 |
| **Total** | **48** | **180,440** | — |

Every absent record's Phase 40 plan position is after 1276, so the host had not transmitted it. Some later-position records still appear in the export; this is not a simple export cutoff. Missing export entries do not establish handset deletion.

Phase 37→41 common-record changes comprised 144 metadata-only mode changes and 47 content-plus-checksum changes; no content-only changes or size changes were found. These include mutable/runtime data and cannot all be attributed to restoration. The owner also used the handset and played Ridge Racers after restore.

| Record | Comparison | Interpretation |
|---|---|---|
| chlist (plan position 90) | Phase 41 content equals Phase 37; Phase 39 differed | Consistent with source data restored or otherwise returned; not unique proof. |
| CPROGP00.DAT (position 86) | Present in Phases 26/33/37, absent in Phase 39, present in Phase 41 with source-identical content | Consistent with restoration, regeneration, or variable export coverage. |
| play_log.dat (position 1276) | Phase 41 matches Phase 37, Phase 39, and reconstructed OneNAND; same size/hash | No observed truncation or partial content; transient writes/atomicity remain unknown. |
| Java application store | Known ADF/JAR/ScratchPad/SDF and shared JAM records present with Phase 37 content | No demonstrated app-store damage. Identical files do not prove rewriting. |
| EEPROM | 117 bytes, identical across Phases 26, 33, 37, 39, 41 | No observed change. Payload withheld. |
| NO_CLEAR_BSS | 38,032 bytes each time; value differs across captures | Mutable/special state; contents private and changes unattributed. |

The chlist reversion and CPROGP00.DAT reappearance at positions 90 and 86 are indicators consistent with some persistent writes before failure. They do not prove each completed host write was committed. All absent Phase 41 records follow failure, but absence from export cannot be interpreted as deletion. No truncation or corruption was demonstrated. Evidence supports possible partial persistent restoration, not a completed restore or established import policy.

## Backup completion and separate handset path-write error

Earlier backup workflows produced complete, validated host exports while the handset later displayed a generic path-write error and rebooted. Investigations of DTM close, status 16, file services, progress UI, ALADIN context and usbmon did not establish destination or cause.

That backup-side path-write message is distinct from restore transport failure. Host records/archive validation describe acquisition; handset UI describes its own later operation. Likewise, restore UI progress completion did not mean host-side DTM import had completed. Neither outcome proves the other side's completion.

## Status and limitations

- Backup compatibility: verified with unchanged MoapLTool commit 2d593a2d85a2edec8e1f9be89576b584a2ebad55, CP label P905i, regular profile, interface pair 0/1, and default transfer identity.
- Import preparation: accepted in both physical restore attempts.
- Full restoration: unverified; both attempts failed at the identical partial transfer.
- Persistent effects: evidence consistent with possible partial writes; no demonstrated corruption, truncation, or deletion.
- Root cause: unresolved.
- Post-failure operation: owner reported normal handset function after both reboots.
- Newly authored i-appli installation is outside the DTM conclusion and was physically demonstrated through native SD restoration in Phase 88; this does not resolve DTM/PDTF restoration.

No restoration-specific photos or raw captures are included. Raw captures, private backup archives, application payloads, EEPROM/NO_CLEAR_BSS contents, and detailed personal records are excluded.
