
**Application-system update (2026-12-06):** The earlier offline-install status below predates Phase 88. The owner confirmed physical HelloWorld menu registration and launch on this P905i after a corrected native SD restore and stock JavaSys reconstruction workflow. See [the application-system reference](IAPPLI_APPLICATION_SYSTEM.md) and [Phase 88 chronology](PHASE88_HELLOWORLD_SUCCESS.md).

## RTC function analysis (2026-12-02)

- Used the existing `P905iKernel` analysis only (headless `-noanalysis`, no reimport). `get_rtc_time` (`0xe7c8e078`) and `rtc_get_time_and_adjust` (`0xe7c8f680`) both decompile successfully. The persistent output includes full decompilation, disassembly references and analysis notes at `firmware-analysis/derived/kernel-candidate/RTC_FUNCTION_ANALYSIS.txt`.
- Neither target function contains direct MMIO loads/stores. `get_rtc_time` performs RTC operations through kernel helpers at `0xe7b8438c`, `0xe7b8467c`, `0xe7b845a4`, `0xe7b844dc`, `0xe7b63078`, `0xe7b68ec4`, and conditional `0xe7ba119c`. The helper call chain appears to be an internal kernel service/driver path; exact peripheral and IPC semantics require tracing those callees.
- `get_rtc_time` fills seven 32-bit output words and applies month/year adjustments; fallback fields are explicitly initialized. A `struct tm`-like interpretation is plausible but not confirmed. `rtc_get_time_and_adjust` invokes it, tests bit 0 of `DAT_e7c8f6b4`, and conditionally calls `0xe7c8f6b8` on the returned structure.
- No hardware register address, access width, or direct RTC register operation can be attributed to these two functions. This does not rule out MMIO in their helper callees. Candidate image mapping/boundary remain provisional.


## MoapLTool compatibility and logical export (2026-12-04)

A standard DTM export from the P905i succeeded at the host using the upstream MoapLTool unchanged (commit `2d593a2d85a2edec8e1f9be89576b584a2ebad55`), `04da:2143`, interface pair 0/1, local CP label `P905i`, regular decoder profile, and the upstream default session identity. It validated 1,404 records / 72,666,382 bytes. The existing Java application store was included. All 62 entries matched the reconstructed OneNAND listing by path/size; 55/56 file payloads matched byte-for-byte. One ScratchPad differs for an unknown reason. Internal RFS was covered; no microSD volume was exported. EEPROM and NO_CLEAR_BSS payloads are withheld.

The handset later showed an unresolved generic path-write failure and rebooted although host export validation completed. Destination and relationship to host-side completion remain unknown. This establishes ordinary export only; restore and application installation remain unverified. See [`MOAPLTOOL_COMPATIBILITY.md`](MOAPLTOOL_COMPATIBILITY.md) and [`../P905I_MOAPLTOOL_HOWTO.md`](../P905I_MOAPLTOOL_HOWTO.md).


## DTM readiness retrospective (2026-12-04)

Five separate P905i `ready` queries on 2026-12-03 all returned valid choice 3/status 0, which the pinned Panasonic CLI presents as NOT READY. Each session initialized, received a response within milliseconds, closed normally (choice 23/status 16), and released USB resources. There were no transport errors, retries, timeouts, or authorization denials. Clock/UIM/lock observations varied secondarily but are not established causes.

Later, at 23:18 JST, the owner ran the standard backup command directly. Pinned source shows different protocol paths: `ready` sends choice 2 and evaluates choice 3/status; backup calls `Session.prepare(0, identity)` (choice 12/13), followed by distinct identity/export requests. Backup neither calls nor gates on the standalone query. The handset accepted preparation with choice 13/status 1 and the host validated 1,404 records / 72,666,382 bytes. The host is not interpreting one response two ways. Whether the handset conditions overlap, and why results differed, are unknown. The later handset path-write error is separate and unresolved. See [`firmware-analysis/MOAPLTOOL_COMPATIBILITY.md`](MOAPLTOOL_COMPATIBILITY.md#standalone-readiness-query-versus-backup-preparation).


## Native SD, application, and DTM status updates

### Native SD recovery and method priority (2026-12-06)

The public README now leads with MoapLTool native `sdbackup`/`sdrestore` and the project's demonstrated `contents2` application-store recovery. Phase 46 is the preserved complete recovery source; Phase 61 restored the original inventory and Puyo launched. Phase 84 compared pre-exit and post-startup captures; Phase 88 achieved HelloWorld menu registration and launch through native restoration and normal stock processing. This logical application/user-data recovery does not recover complete firmware. DTM/PDTF export remains valuable research, but complete restoration is unverified; Yuu recommended against routine DTM/PDTF restoration and its emergency-fallback role is also unverified. Logging and artifact verification guidance is in the README.

### P905i application-system reference and Phase 88 (2026-12-06)

The consolidated [i-appli application-system reference](IAPPLI_APPLICATION_SYSTEM.md) covers JAM libraries and lifecycle, store layout, native ADF/JAM, JavaSys reconstruction, SDF/TrustedAPID, ScratchPad, SD_BIND INF/TKM, native SD restoration, DTM limits, community references, and QEMU scope. The owner physically confirmed the first project-authored HelloWorld menu registration and successful launch on this P905i. The corrected [Phase 88 chronology](PHASE88_HELLOWORLD_SUCCESS.md) records two ineffective initial attempts, Codex's Path_List staging error, and the owner's mid-experiment checksum-bit instruction citing Yuu. The successful configuration combined a complete path list, stock reconstruction, and HTTP-form outer ADF; causal attribution is bounded to the report's comparisons. Trust, binding and eligibility records remained untouched. No cross-model compatibility or general-purpose installer is claimed.

### DTM restoration findings — Phases 28–44 (2026-12-05)

Backup compatibility remains verified. Two physical restore attempts with unchanged upstream MoapLTool accepted import preparation and transmitted 1,275 complete records, then both stopped at fragment 20 of record 1276 (play_log.dat) with 320/2,037 bytes completed. Phase 43 usbmon recorded 149,826 packets and zero drops; USB remained active through cleanup and disconnected later during reboot. Both attempts ended with normal handset operation after reboot. Phase 42 provides evidence consistent with possible partial persistent writes (chlist source-value reversion and CPROGP00.DAT source-identical reappearance), but not a completed restore, proven deletion, or corruption. Forty-eight Phase 37 records are absent from the Phase 41 export, all after failure; this is not proof of deletion. The DTM restore cause remains unresolved; this DTM result is separate from the Phase 88 native SD application installation. See [../P905I_DTM_RESTORATION_RESEARCH.md](../P905I_DTM_RESTORATION_RESEARCH.md).
