# Phase 88 — Physical HelloWorld installation and launch

**Date:** 6 December 2026
**Result:** The owner confirmed HelloWorld appeared in the P905i i-appli menu, launched through the normal menu, and displayed the expected “Hello, World!” output. This was a single P905i/firmware result, not a universal installer claim or a manufacturer-supported developer workflow.

This report preserves the real sequence of decisions, two ineffective attempts, the owner’s mid-test intervention, and the final configuration. The successful setup was not in place from the beginning.

## Sequence and evidence

| Run | Effective fixture evidence | Physical result | What it can establish |
|---|---|---|---|
| Attempt 1: initial HTTP candidate | Used the Phase 84 card-before-experiment snapshot. Its 2,131-byte Path_List did not name the candidate slot-11 ADF or JAR. JavaSys had a valid CRC. Candidate bytes on the card were outside the restore set. | Native restore and captures returned status `0000`; owner reported HelloWorld absent. The post-startup operation overwrote the earlier intermediate card state before it was separately acquired. | Not a URL or registration test: candidate paths were not restored and the rebuild condition was not present. |
| Attempt 2: intended Path_List correction, before the JavaSys instruction | Approved intent was to add Phase 84’s slot-11 paths. Preserved pre-exit and post-startup exports instead show the same 2,131-byte list with no slot-11 entries. JavaSys remained count 14 with a valid CRC. The HTTP ADF/JAR bytes appeared in the card tree but were unlisted. | Restore, pre-exit capture, post-startup capture, and native exit returned success; owner again reported HelloWorld absent. | Also not a candidate restoration/reconstruction or HTTP test. |
| Attempt 3: complete fixture after owner intervention | Used the complete Phase 77 fixture. The list named candidate ADF/JAR paths and JavaSys held a one-bit CRC mismatch: stored `0x3687ef7e`, recalculated `0x3687ef7f`. The candidate slot-11 ADF used the HTTP-form outer URL. | Restore status `0000` in 13.513 s; pre-exit contents2 capture status `0000` in 50.941 s; separate post-startup capture status `0000` in 50.931 s; normal `40/02` exits succeeded. Startup rebuilt JavaSys to a valid count-15 table including slot 11. Owner confirmed normal menu visibility, launch, and output. | Demonstrates this exact complete fixture working on this P905i through stock restoration and JAM checks. |

### Why Attempt 2 missed the approved path-list correction

The private run history and restaging script show that `restage_phase88.py` selected the `card-before-experiment` snapshot rather than the Phase 84 staged input list containing the slot-11 paths. This was a Codex staging error. The resulting handset-generated Path_Lists remained 2,131 bytes and omitted both candidate paths. The post-startup evidence is preserved; a separate complete raw card image immediately before Attempt 2 was not acquired.

### The owner’s mid-test JavaSys intervention

After Attempt 2 again produced no menu entry, the owner said: “In this restore, also include the bit change in Javasys. Since there are only 15 apps in the list now, but when we performed the bit change there were definitely 16.” The owner connected this intervention to Yuu’s developer-originated advice: “you can reverse the last bit of Javasys, then device will automaticlly rebuild java db.”

Codex had proposed the HTTP-form outer URL and a Path_List correction. **Codex had not proposed the JavaSys checksum trigger. The owner introduced that key step, citing Yuu.** The next staging used the preserved Phase 77 complete fixture with the CRC mismatch and candidate paths. This fixture selection also restored eleven SDF source values compared with Attempt 2’s post-startup state. Thus Attempt 2 versus Attempt 3 does not isolate the CRC bit as the only cause. The owner’s instruction was an intervention between failed Attempt 2 and successful Attempt 3, not an initial plan detail.

## Which changes contributed

The successful configuration combined three relevant conditions:

1. **The owner-directed JavaSys CRC mismatch** caused stock startup to enter its 100-slot reconstruction path. The stock scan rebuilt ordinary manager state and a valid checksum. This is database consistency recovery, not an authentication bypass.
2. **The candidate ADF/JAR were included in the effective Path_List.** Attempts 1 and 2 did not restore them from the staged set, regardless of bytes present elsewhere on the card.
3. **The candidate outer ADF used the stock-compatible HTTP form.** Phase 84 is a physical `file:///` control with the candidate paths and the same JavaSys reconstruction trigger. It omitted slot 11 after startup. Phase 88 Attempt 3 used the HTTP-form wrapper while holding the candidate JAR, paths, and reconstruction trigger constant; it retained slot 11 and launched. This supports the outer URL format as material for this fixture.

No single Phase 88 attempt varied only the CRC bit while also holding complete candidate paths and all other fixture data constant. The Attempt 2-to-3 comparison additionally changed the Path_List and eleven SDF records. The Phase 84/Phase 88 comparison is the valid physical URL comparison. Therefore the outcome must not be attributed exclusively to either the HTTP URL or JavaSys reconstruction in isolation.

The embedded `PackageURL`, JAR, candidate identity and ordinary package metadata remained unchanged for the URL comparison. No SDF was added for HelloWorld, and SD_BIND, TRUST, certificates, binding data and stock eligibility checks were not modified.

## Completion evidence

The corrected pre-exit and post-startup exports each contained 141 files and 32,518,807 content bytes. Both Path_Lists contained the candidate slot-11 ADF/JAR paths. The candidate files remained identical across those captures. JavaSys changed from count 14 with the deliberately mismatched CRC to count 15 with a valid CRC and slot 11 in the ordered list. The owner subsequently confirmed the normal menu entry, application launch, and expected screen output. Sanitized owner-provided photographs are included as `../artifacts/helloworld/hello-world-output.jpg` and `../artifacts/helloworld/application-menu.jpg`.

## Credit, scope and limits

Yuu, the MoapLTool developer, provided the key JavaSys rebuild guidance relayed by the owner. MoapLTool is credited for the native SD transfer and the preservation community for related storage-format research. The project performed the P905i firmware correlation, fixture validation, sequence correction, and physical verification. Upstream MoapLTool source was not modified.

The result demonstrates a working HelloWorld installation path for the tested P905i fixture. It does not establish a universal sideloading tool, support on other Panasonic models, complete DTM restore, or the meaning of every ADF/JavaSys/SDF field. It does establish that successful stock JavaSys reconstruction alone is not enough: the candidate files must actually be part of the restore set and pass stock processing. See [the application-system reference](IAPPLI_APPLICATION_SYSTEM.md) for the lifecycle and file-format context.
