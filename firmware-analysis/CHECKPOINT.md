
## RTC function analysis (2026-12-02)

- Used the existing `P905iKernel` analysis only (headless `-noanalysis`, no reimport). `get_rtc_time` (`0xe7c8e078`) and `rtc_get_time_and_adjust` (`0xe7c8f680`) both decompile successfully. The persistent output includes full decompilation, disassembly references and analysis notes at `firmware-analysis/derived/kernel-candidate/RTC_FUNCTION_ANALYSIS.txt`.
- Neither target function contains direct MMIO loads/stores. `get_rtc_time` performs RTC operations through kernel helpers at `0xe7b8438c`, `0xe7b8467c`, `0xe7b845a4`, `0xe7b844dc`, `0xe7b63078`, `0xe7b68ec4`, and conditional `0xe7ba119c`. The helper call chain appears to be an internal kernel service/driver path; exact peripheral and IPC semantics require tracing those callees.
- `get_rtc_time` fills seven 32-bit output words and applies month/year adjustments; fallback fields are explicitly initialized. A `struct tm`-like interpretation is plausible but not confirmed. `rtc_get_time_and_adjust` invokes it, tests bit 0 of `DAT_e7c8f6b4`, and conditionally calls `0xe7c8f6b8` on the returned structure.
- No hardware register address, access width, or direct RTC register operation can be attributed to these two functions. This does not rule out MMIO in their helper callees. Candidate image mapping/boundary remain provisional.


## MoapLTool compatibility and logical export (2026-12-04)

A standard DTM export from the P905i succeeded at the host using the upstream MoapLTool unchanged (commit `2d593a2d85a2edec8e1f9be89576b584a2ebad55`), `04da:2143`, interface pair 0/1, local CP label `P905i`, regular decoder profile, and the upstream default session identity. It validated 1,404 records / 72,666,382 bytes. The existing Java application store was included. All 62 entries matched the reconstructed OneNAND listing by path/size; 55/56 file payloads matched byte-for-byte. One ScratchPad differs for an unknown reason. Internal RFS was covered; no microSD volume was exported. EEPROM and NO_CLEAR_BSS payloads are withheld.

The handset later showed an unresolved generic path-write failure and rebooted although host export validation completed. Destination and relationship to host-side completion remain unknown. This establishes ordinary export only; restore and application installation remain unverified. See [`MOAPLTOOL_COMPATIBILITY.md`](MOAPLTOOL_COMPATIBILITY.md) and [`../P905I_MOAPLTOOL_HOWTO.md`](../P905I_MOAPLTOOL_HOWTO.md).


## DTM readiness retrospective (2026-12-04)

Five separate P905i `ready` queries on 2026-12-03 all returned the valid DTM response choice 3/status 0, which the pinned Panasonic CLI presents as NOT READY. The queries were made initially, after reboot, after clock correction, with the UIM removed, and after IC Card Lock was unlocked. Each session initialized, received a response within milliseconds, closed normally (choice 23/status 16), and released USB resources. There were no transport errors, retries, timeouts, or authorization denials. The semantic meaning of Panasonic status 0 is unknown.

Later, at 23:18 JST, the owner ran the standard backup command directly. Upstream backup code does not require the separate `ready` query; the handset accepted its own preparation response (choice 13/status 1) and export, and the host validated 1,404 records / 72,666,382 bytes. This establishes that NOT READY did not predict incompatibility for this P905i run; it does not identify the causal handset condition or guarantee repeat success. The subsequent generic handset path-write error is separate and unresolved. Readiness chronology and the proposed upstream diagnostics are in [`firmware-analysis/MOAPLTOOL_COMPATIBILITY.md`](MOAPLTOOL_COMPATIBILITY.md).
