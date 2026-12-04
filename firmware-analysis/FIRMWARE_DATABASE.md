# P905i firmware analysis database

The [SQLite database](firmware.sqlite) records NOR and OneNAND ranges, findings, links between findings, unresolved questions, native binaries, and their dependencies. It reuses the [flash inventory](README.md), [native deployment trace](NATIVE_DEPLOYMENT.md), [serial trace](UART_FEASIBILITY.md), and [USB inventory](DEBUG_USB_RESEARCH.md). GPL archive searching is suspended. The [historical source leads](GPL_SOURCE_PRESERVATION.md) remain available.

The [stock console follow-up](STOCK_CONSOLE.md) supersedes the earlier open console-selector and syscall-table mapping questions. It adds the checked RAM copy, kernel tty callbacks and isolated stock BusyBox results.

The [MAW and WM follow-up](MAW_NATIVE_APPS.md) traces native graphical startup, registration, launch and local IPC. The database indexes the recovered WM tables, host loader and mode-5 parser results, the traced resource call, and the internal table provenance. The remaining WM question is how to deliver configuration through a supported interface.

The [stock USB follow-up](STOCK_USB_ARCHITECTURE.md) links the controller and device core to the stock native services. It records seven exact descriptor sets, including two variants whose selection remains unverified, and compares the Linux communications descriptor to a preserved binary usbmon capture. [ADL/AIRDELTA findings](STOCK_FIRMWARE_UPDATE.md) are preserved, with further updater work suspended pending new evidence.

The [flash programming follow-up](FLASH_PROGRAMMING_RECOVERY.md) indexes the early NOR erase/program backend, stock OneNAND callbacks, BML protections, captured reservoir metadata and the local provisioning script. The [IPL deployment follow-up](IPL_FLASH_DEPLOYMENT.md) adds the boot-time OneNAND environment and bounded reservoir-selector replay. The [service lifecycle trace](IPL_SERVICE_LIFECYCLE.md) maps the fixed NOR marker, admission gate, raw RAM transfer, resident USB patch path and separate carrier source. The missing deployment inputs are an authorized P905i host client or reference session and a stock-accepted service delta. MTP is deferred.

The [TESTMODE and RAM follow-up](IPL_TESTMODE_RAM.md) records the stock Linux boot edge, kernel, LCD and MAW mode checks, guarded serial facility, and the flag linking USB RAM transfer to pre-Linux execution. The original and working image hashes matched after the analysis.

The [OMF maintenance follow-up](OMF_OMTR_MAINTENANCE.md) indexes local routing, fixed diagnostic file transfer, NVM and flash maintenance, and the distinct authorization checks.

The [programming utility assessment](FLASH_UTILITY.md) records the capture verifier, regular-file NOR simulation, low-level NOR argument diagnostics and remaining prerequisites. The `host_sim` evidence type records host models independently of QEMU runs.

The [NOR follow-up](NOR_GEOMETRY.md) records the verified stock erase model, QEMU classifier checks, protected spans and the maintenance record/erase-span distinction. Physical geometry and exact chip identity remain open.

The [main Cramfs follow-up](MAIN_CRAMFS_DEPLOYMENT.md) records the direct-page filesystem format, deterministic reconstruction and the archived first modified stock prototype. The boot trace records the fixed physical root, lcramfs validation and metadata-inclusive simulated diff. The isolated WM replay records why the added entry is skipped during resident startup.

The [prototype programming follow-up](FLASH_UTILITY.md#prototype-001-programming-feasibility) records both resident NOR target profiles, internal selective write and full-length comparison, and the saved-snapshot verifier. The authorization and physical NOR questions remain open.

## Ekibox tool audit

| Tool | Observed on Ekibox | Use |
| --- | --- | --- |
| ARM GNU Binutils | `arm-linux-gnueabi-objdump` and `readelf`, 2.44 | Raw ARM code windows, ELF program headers, relocations, symbols and dynamic entries. |
| Compilers | Linux cross GCC 14.2.0 and GNU Arm Embedded GCC 14.2.1 | Embedded compiler reproduces the legacy-SWI smoke binary. The Linux compiler is available for separate freestanding tests. |
| QEMU | ARM user and system mode 10.0.13 | `arm1136` for isolated CPU and syscall tests. System mode lists generic RealView and Versatile machines, with no UniPhier 4M handset machine. |
| Extraction and indexing | 7-Zip 25.01, `file`, `strings`, Python 3 with SQLite 3.46.1 | 7-Zip handles compressed Cramfs files. The existing direct-page extractor handles stock ELF members such as BusyBox. Python supplies the database client. |
| Ghidra and Java | Ghidra 12.2 PUBLIC at `/opt/ghidra_12.2_PUBLIC` and OpenJDK 25.0.5.1 | Four ARM ELF analyses and a separately mapped NOR kernel window are saved. Run, evidence and limitations (referenced artifact excluded from this release) |
| Other analysis tools | `gdb-multiarch`, Rizin, radare2, Binwalk and the SQLite CLI were absent from PATH | The current workflow runs with the tools above. |

### Ghidra headless assessment

On the installed 12.2 release, the launcher used Java 25 and the ARMv6 APCS language. The ELF analysis and targeted raw NOR disassembly both completed. The BusyBox follow-up resolved the scheduler to the console record and `execve`. Unmapped prelinked relocations limit automatic external analysis. Headless projects, logs and results (referenced artifact excluded from this release)

1. Create a separate project and import the extracted `bin/busybox`, `chkcon`, `mtd_test`, and `mui_pmf_upd` through the ELF loader. Compare entry point, PT_LOAD ranges, interpreter, and imported names to GNU readelf before relying on disassembly. Check APCS function arguments at known callsites. For prelinked binaries, compare PLT/GOT and physical cross-references before accepting automatic external-call resolution.
2. Import a kernel working window with `-loader BinaryLoader`, a deliberate base address, `-processor ARM:LE:32:v6`, and `-cspec apcs`. Seed the known kernel entry, board callbacks, and syscall dispatch manually. The verified linked kernel examples use a raw NOR offset plus `0xe0000000`. Keep `0xc000b76c` as a separate runtime address until its initializer is identified.
3. Import early NOR separately at its raw offsets. Exclude Cramfs data from automatic code discovery. Map individual linked and relocated ranges only when pointers or code establish them. Mark ARM and Thumb state from verified control flow.
4. Preserve the Ghidra release, imports and hashes, address mapping, analyzer options, and logs. Check known ARM instructions and cross-references against GNU objdump as the first headless acceptance test. Importing ELF or carving NOR does not run the recovered programs.

## New static checks

- Cramfs resolves `/sbin/init` and `/bin/sh` to `/bin/busybox`. The recovered applet binary reports BusyBox **0.60.3** with ash. It has `e_flags=0x206`, entry VA `0xb50c`, interpreter `/lib/ld-linux.so.2` and `DT_NEEDED libc.so.6`. The interpreter symlink resolves to `ld-2.3.2.so`. BusyBox file offsets `0x59edc`, `0x59ee4`, `0x59fc0` and `0x5a428` hold `sysinit`, `respawn`, `/dev/console`, and `/etc/inittab`. In the first load segment these are file offsets plus `0x8000` as ELF VAs. Stock `inittab` requests a respawning shell. Its live console and access path remain unverified.
- Actual parser code at BusyBox VA `0x33c34` calls `fopen("/etc/inittab", "r")`. PLT `0xb380` reaches GOT `0x72ae0`, which contains `0x4125adf4`, the retained libc's `fopen`. The follow-up connected the configured `respawn` action through the scheduler and terminal open to BusyBox's `execve` callsite at `0x332a0`. The console selected at runtime remains open. Headless trace and GNU cross-check (referenced artifact excluded from this release)
- Re-extracted boot text shows `/etc/rc` mounting tmpfs and the stock storage, then launching `/home/rc2`. The latter loads runtime USB modules, starts secure helpers, and invokes `ipploader` on the fixed `ipp.rx` path. The target of `ipploader` and its accepted format remain open. The separate `chkconsole.sh` branch starts logging and sets printk on exit status 65. Its effect on the separate BusyBox shell action remains unresolved.
- In the ARM syscall handler, the literal read via the load at raw NOR `0x07b532c8` is at `0x07b53364` and contains **`0xc000b76c`**. This is the runtime table address used by the indexed jump at `0x07b532dc`. It falls outside the verified linked NOR mapping used for the code. An attempt to translate it using the NOR delta gave an out-of-range address. `execve` and the actual ELF acceptance predicates remain open.
- The [stock firmware update trace](STOCK_FIRMWARE_UPDATE.md) separates the McAfee PMF updater from ADL, then follows the latter through raw OneNAND staging, MAW reboot handling, early NOR delta processing and journaling. Authentication and physical target coverage remain open.

## QEMU smoke test

I reran the existing [exact build recipe](NATIVE_LINUX_CLOCK.md#host-only-smoke-test). An initial ad hoc build omitted the required `P905I_ARM_TEST` define, lacked `_start`, and failed under QEMU. The corrected build matched the reference SHA-256 `d82517242d174a7a62ca670b0fcf17ec5f74af2193e9542c33d47a9c1146e2f9` before execution. The bounded `qemu-arm -cpu arm1136 -strace` run printed `05:42:09`, matching host UTC before and after the run. Its trace showed successful `gettimeofday`, `write` of nine bytes, and `exit(0)`. This was an authored freestanding test under host syscall translation. A network-isolated Bubblewrap setup failed at namespace configuration, so recovered stock binaries were inspected statically. No stock kernel boot or retail ELF acceptance was verified.

## Querying and rebuilding

Open `firmware.sqlite` read-only. The normalized tables are `region` (half-open image ranges), `finding` (with explicit evidence kind and address space), `finding_assessment` (confidence and basis for checked findings), `relation`, `work_item`, `elf`, `dependency`, `nor_path`, `stock_text`, `native_config`, `native_app`, `usb_descriptor_set` and `usb_interface`. The USB tables preserve source offsets, wire comparisons, and endpoints by interface and alternate setting. The stored script and WM config text carry the raw member's SHA-256. `native_app` indexes source table rows by member and line, with fields for binary flags, executable path, task group, max instances and application ID. `dependency_candidates` matches declared interpreter and library names against listed main Cramfs paths. Name matches can be ambiguous and do not prove runtime resolution. Kernel-module undefined symbols are recorded independently of userspace dynamic dependencies.

From the project root, query the pending work without a separate SQLite CLI.

```bash
python3 - <<'PY'
import sqlite3
from pathlib import Path

uri = Path("firmware-analysis/firmware.sqlite").resolve().as_uri() + "?mode=ro"
with sqlite3.connect(uri, uri=True) as db:
    for row in db.execute("""
        SELECT w.priority, w.id, f.evidence, w.question
        FROM work_item AS w JOIN finding AS f ON f.id = w.finding_id
        ORDER BY w.priority
    """):
        print(*row, sep=" | ")
PY
```

Edit [firmware_database.sql](firmware_database.sql) when recording new findings and use [the builder](build_firmware_database.py) to generate a new database. It uses the existing layout metadata, scripts, WM tables and ELF extracts. It verifies selected ELF headers, reads dependency metadata, and checks SQLite integrity and relations. The builder refuses an existing destination. Schema version 6 has 138 findings and 57 IPL address annotations, 79 ELF records, 81 source application rows across three WM config files, seven USB descriptor sets and 29 USB interface or alternate-setting rows.

```bash
python3 -B firmware-analysis/build_firmware_database.py firmware-analysis/firmware-next.sqlite
```

The [stock VT follow-up](STOCK_VT.md) records Xfbdev graphics ownership and the remaining gap between ordinary handset keys and a visible shell VT. The separate kernel loader question starts at the mapped syscall slot-11 wrapper. No handset operations were performed.

The [IPL boot-stage map](IPL_BOOT_STAGES.md) links the address-keyed `ipl_annotation` table to existing evidence records where applicable. The table retains the owner's resident function labels and tracks corroboration separately.


## DTM export: verified host result and coverage boundary

The P905i completed a normal MoapLTool backup using interface 0/1, CP label `P905i`, and the existing regular profile. The physical run used upstream commit `2d593a2d85a2edec8e1f9be89576b584a2ebad55` unchanged. Aggregate result: 1,404 records and 72,666,382 content bytes validated on the host. The export covers internal RFS-backed logical trees and the Java application store, not raw flash or microSD. All 62 Java-store entries match the reconstructed OneNAND listing by path and size; 55/56 file payloads match byte-for-byte, with one ScratchPad difference unresolved. EEPROM and NO_CLEAR_BSS are present in the private evidence but their payloads are withheld. The handset's later path-write error is unresolved. Export is verified; restoration is not. Details: [`MOAPLTOOL_COMPATIBILITY.md`](MOAPLTOOL_COMPATIBILITY.md); compact claim/evidence/boundary index: [`MOAPLTOOL_EVIDENCE_INVENTORY.tsv`](MOAPLTOOL_EVIDENCE_INVENTORY.tsv).


### DTM readiness observations and backup flow distinction

Five standalone ready transactions returned choice 3/status 0. Pinned source shows `service_device(ready)` sends choice 2 and maps choice 3/status to `status_code == 1`; `backup_capture` instead calls `Session.prepare(0, identity)`, which sends choice 12 and expects choice 13/status 1 before separate identity/export requests. These are distinct operations and responses, not one response interpreted differently; backup does not call or gate on standalone ready. The handset accepted preparation and the host validated the completed export. The source and captures do not establish whether internal conditions overlap or why the responses differed. Clock, UIM, lock, and accessory observations are secondary, not causal evidence. The later handset path-write UI error remains separate and unresolved. Details: [`MOAPLTOOL_COMPATIBILITY.md`](MOAPLTOOL_COMPATIBILITY.md#standalone-readiness-query-versus-backup-preparation).


## DTM restoration: repeated transfer failure and possible partial effects

Phases 40 and 43 show accepted import preparation and the same 320/2,037-byte incomplete write at play_log.dat record 1276, fragment 20. Phase 43 usbmon independently recorded 149,826 packets with zero drops and USB active through cleanup. The Phase 41 host-valid export and Phase 42 comparison support possible partial persistence, not completed restoration. See [the consolidated Phases 28–44 report](../P905I_DTM_RESTORATION_RESEARCH.md) and aggregate findings dtm.restore-repeatable-failure and dtm.restore-partial-effects in firmware.sqlite.
