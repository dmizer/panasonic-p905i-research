# Publication audit

Audit scope: the complete curated staging tree, not the original research workspace. Final validation date: 2026-12-04. This update is prepared for the already-public repository; no visibility change was made.

## Clean QEMU build and regressions

- Downloaded the official QEMU 10.0.13 source archive (`qemu-10.0.13.tar.xz`, 141,718,608 bytes; SHA-256 `4a59b74dac7ead8b162a7c4595dcbbeebe989b90c89cfe6bb4dec5447342f6fa`) and detached signature from `download.qemu.org`.
- Verified the signature successfully with the release key fingerprint `CEAC C9E1 5534 EBAB B82D 3FA0 3353 C9CE F108 B584`, matching the fingerprint published on QEMU's official download page. The local key's web-of-trust status was unknown; its fingerprint was independently checked against that page.
- Extracted a clean source tree under `/tmp/p905i-qemu-10.0.13-validation/src/qemu-10.0.13`, applied only `qemu/apply-p905i.sh`, and configured a new build with `qemu/configure-build.sh`. `PKG_CONFIG_PATH`, `PKG_CONFIG_LIBDIR`, and `PKG_CONFIG_SYSROOT_DIR` were unset. The documented ARM-only, TCG, FDT-enabled QEMU 10.0.13 configuration compiled into `qemu-system-arm`.
- The host lacked `libfdt-dev`; a single dependency audit identified this as the blocker. Debian libfdt 1.7.2 packages were downloaded and unpacked under the temporary validation directory, with local include/library flags for this build. No host package installation or original-workspace change occurred.
- The new binary listed all three machines: `p905i`, `p905i-display-lab`, and `p905i-gpio-lab`.
- Regressions passed on the clean-build binary: strict native board/reset, RAM initializer and enhanced fail-stop checks; synthetic GPIO bit operations/readback; UART host-log output; USB controller MMIO guest; exact 8×8 framebuffer output; and 480×854 deterministic clock rendering with expected PPM SHA-256.
- The frozen USB transport host-library suite passed: **17 tests**. The privileged Linux VHCI attachment was not rerun; its prior successful transcript remains owner-supplied integration evidence.
- Tests used the original 128 MiB NOR only as a read-only source; test runners copied it to disposable fixtures. Its SHA-256 remained `67a22598b537f60a336a743afbf2f77db581b43b5f2fe9ae2a6966da856c78f9`. No handset, cable, firmware write, update operation, or protected service was used.

The README build instructions now describe the tested release source, detached-signature check, overlay/configure scripts, host dependencies, and regression commands. For the clean validation, the same documented configure script was run with an isolated local libfdt package because the system package was not installed.

## Content, privacy, and payload checks

- Scanned staged text for owner-local home paths, card/mount identifiers, handset photo timestamps, and common GitHub/cloud/private-key credential patterns; no matches were found.
- Scanned the complete staged tree for firmware/executable payload extensions, SDK/application archives, personal photographs, raw USB/DTM captures, and decoded backup payloads. No protected payloads are present. Two owner-authorized screen evidence copies are included as JPEGs; they were visually reviewed, orientation-normalized, re-encoded without EXIF, and contain no personal backup contents. PNG/PPM clock and synthetic-framebuffer demonstrations remain intentional.
- Inspected the staged SQLite database read-only. It contains research metadata and small standard USB descriptor records only; it contains no firmware/image blobs.
- Checked local Markdown links outside exact baseline snapshots; none are broken.
- Reverified release-specific frozen USB baseline manifests and nested transport-v1 manifests; all entries match. Root `SHA256SUMS` and `licensing/PUBLICATION_MANIFEST.csv` are regenerated after final documentation changes.
- Reviewed `licensing/EXCLUSIONS.md`, `THIRD_PARTY_NOTICES.md`, `LICENSES/SCOPING.md`, and `licensing/EXTRACTED_BINARIES_WITHHELD.csv`. Firmware-derived and proprietary binaries remain in the separate local archive and are not staged for Git.

## Remaining limitations and rights

This is a publication-content audit, not a legal opinion or a guarantee of third-party rights. Component-level extracted-binary licensing remains unresolved; those payloads are withheld. The clean build validates this overlay against QEMU 10.0.13 on the current Debian host, not every platform. Full stock boot remains fail-stop at unsupported MMIO `0xd41901e4`. Synthetic device tests do not establish matching physical hardware behavior. No live handset test or privileged VHCI setup was repeated in this final validation.

The repository was already public during this update; publication only adds the audited research update. No visibility setting was changed.


## MoapLTool compatibility publication update (2026-12-04)

- Added a consolidated compatibility report, operator how-to, and two owner-authorized sanitized screen evidence JPEGs. Original photographs, raw DTM captures, decoded backup records, EEPROM/NO_CLEAR_BSS payloads, application package payloads, and proprietary firmware remain excluded.
- Added only aggregate backup counts and comparison results to documentation and the staged research database. No private source paths, serials, content hashes, or personal record contents were added.
- Upstream MoapLTool is linked and credited at the tested commit; its implementation was unchanged. No MoapLTool source or GPL-3.0 code was copied into this repository.
- The test and audit record below distinguishes the successful host-side export from the handset's later unresolved path-write message. Restore is expressly unverified.

## Final MoapLTool update validation (2026-12-04)

- Frozen USB transport host regression: **17/17 passed**. These are synthetic/offline tests; no physical USB node was accessed.
- Staged research SQLite: `PRAGMA integrity_check` returned `ok`; the five new DTM findings are aggregate-only and contain no payloads, owner-local paths, or content hashes.
- New JPEGs: visually reviewed source screens; publication copies are orientation-normalized, re-encoded, have zero EXIF entries and no EXIF APP1 marker. The source originals were not modified.
- Privacy scan: no owner-local filesystem paths, card/mount identifiers, original photo filenames, IMEI/IMSI/ICCID values, or common credential/private-key patterns occur in the new content. Standard firmware path strings such as `/home/moapl` are intentional handset filesystem documentation, not owner paths.
- Payload scan: no raw DTM capture, decoded backup, EEPROM/NO_CLEAR_BSS bytes, ADF/JAR/ScratchPad/SDF payload, firmware image, or proprietary executable was staged.
- Local Markdown target check: all internal file targets resolve after correcting one relative photo-report link. External links point to the upstream project and tested commit.
- Existing frozen USB manifests are preserved. Root publication manifest and checksum files are regenerated from the final staged tree after these changes.
- QEMU source/build/board regressions were not rerun: this update changes only research prose, sanitized screen images, and aggregate database rows. The clean upstream build and board regressions documented above remain the prior baseline; no new QEMU behavior is claimed. No handset operation, backup, restore, or firmware action occurred during this publication update.


## Supplementary readiness-history update (2026-12-04)

- Reviewed the five preserved Phase 10/22/23/24/25 ready-session logs. Published only response choices/status codes, JST response times, owner-reported test conditions, and cleanup outcomes; raw endpoint captures and service logs remain private. The report explicitly marks the final UIM state as unknown and does not assign a cause to status 0.
- Added a local, unsubmitted upstream feedback draft outside the publication tree. It contains no identifiers or raw captures and is not committed.
- Refreshed publication inventory and hashes after the text/database changes. The readiness update adds no software or firmware payload.
- Privacy, payload-extension, EXIF, database-integrity, licensing-classification, and internal-link checks were repeated for the final tree. QEMU and USB regression suites were not repeated for this supplementary prose/database-only change; the previous 17/17 USB result remains the most recent transport test. No handset operation was performed.

## Readiness/backup operation distinction (2026-12-04)

- Inspected pinned upstream source at commit `2d593a2d85a2edec8e1f9be89576b584a2ebad55`: standalone ready sends choice 2, waits for choice 3, and maps its status to a host Boolean. Backup uses separate operation-0 preparation (choice 12/13), followed by identity/export operations; it neither invokes nor gates on standalone ready.
- Updated the public report and local issue draft to foreground this distinction. The handset's internal predicates and the reason for the different responses remain unknown; clock/UIM/lock/accessory observations are explicitly secondary.
- No source change to MoapLTool, physical query, backup, or handset operation occurred. This is a documentation/database update; no QEMU or USB regressions were rerun. The existing handset path-write message remains a separate unresolved observation.
- Validation: root `SHA256SUMS` passed; all 195 publication-manifest entries matched file size and SHA-256; SQLite integrity check returned `ok`; 457 internal Markdown path links had zero missing targets; privacy scans found no owner-local paths or personal identifiers in updated docs; no firmware, executable, DTM capture, app-package, or personal-data payload was introduced; `git diff --check` passed. License classifications are unchanged and were regenerated for the changed files.


## Phases 28–44 restoration research publication update (2026-12-05)

- Added the aggregate-only restoration summary and updated the README, compatibility report, backup how-to, checkpoints, handset-testing history, firmware index, evidence inventory, and SQLite/SQL research records.
- Published the repeatable failure position and byte counts, Phase 42 record-set comparisons in aggregate by subsystem, and limited evidence consistent with partial persistent restoration. No full paths for personal records, payloads, individual content hashes, raw protocol frames, or per-record private inventories were added.
- The report corrects the earlier approximately-80%-failure account: the owner directly observed progress completion, then error, then reboot. Physical disconnection was later, after reboot began; Phase 43 usbmon shows the link active through cleanup. Owner-reported Message R/F volume observations are secondary and not assigned causality.
- The report does not claim a completed restore, deletion, corruption, or root cause. It distinguishes host transfer timeout/cancellation from endpoint stall, physical disconnect, application receipt, and persistent writes.
- No restoration-specific still photographs were present in retained Phase 40/43 material. Existing sanitized images are labeled as backup screens only. Raw usbmon, MoapLTool logs, backup archives, application payloads, EEPROM and NO_CLEAR_BSS contents, firmware, and personal handset data remain excluded.
- The staged SQLite database and a clean in-memory rebuild from firmware_database.sql both pass integrity_check and foreign_key_check (zero violations). The 196-entry per-file publication manifest matches all staged file sizes and SHA-256 digests; root SHA256SUMS verifies.
- Frozen USB transport unit regressions: 17/17 passed. QEMU regressions were not rerun because this update changes only research documentation, aggregate database records, and manifests. No handset operations were performed.


## Comprehensive i-appli system and Phase 88 release (2026-12-06)

- Added the consolidated application-system reference, corrected Phase 88 chronology, reconstructed source example, and an MIT offline native-ADF layout inspector/builder with synthetic unit tests. The tool documents observed fields only and does not create trust, binding, JavaSys registration, or installation state.
- Updated the README with the physical HelloWorld menu/launch result and two owner-authorized photos. Both source images were orientation normalized, resized, re-encoded, and checked to contain no EXIF entries. Visual inspection confirmed one shows “Hello, World!” and one shows “Local ADF Test” in the ordinary application list.
- Updated older lifecycle, JAM, offline-route, sideloader, checkpoint and DTM references with dated corrections. Historical pre-Phase-88 conclusions remain identified as historical; the DTM failure remains separate and unresolved.
- Corrected chronology preserves two ineffective early attempts, the omitted Path_List caused by a Codex staging error, the owner’s mid-test checksum-bit intervention citing Yuu, and the final combined successful fixture. The report does not attribute success exclusively to the URL or CRC condition.
- Public docs/database contain only aggregate findings and descriptive formats. Private Phase 46 recovery materials, app JARs and factory payloads, firmware, raw USB/DTM captures, complete handset/card snapshots, credentials, original photos, supplied third-party SD_BIND specimens/screenshots, and the private research database remain excluded.
- `tools/native_adf_layout.py` synthetic tests: 2/2 passed. The public SQLite database has 157 findings, 128 assessments, and 142 relations; its `integrity_check` returns `ok` and `foreign_key_check` has zero rows. A clean in-memory rebuild from `firmware_database.sql` produced the same finding IDs and those integrity checks also passed. Regenerated manifests contain 207 publication-manifest entries, 208 inventory entries, and 209 SHA256SUMS entries; all checksums verify. The internal Markdown link scan found zero missing targets. No QEMU or handset operation was performed for this publication update.

## Backup-method hierarchy correction (2026-12-06)

- Reorganized the README so native Panasonic SD `sdbackup`/`sdrestore` and `contents2` application recovery are the primary demonstrated P905i workflow. Added Phase 46/61 recovery, Phase 84 intermediate-capture, Phase 88 HelloWorld, recovery-scope, logging, and artifact-validation summaries with links to the detailed reports.
- Retained DTM/PDTF export and restoration research in a subordinate historical section. It now states that complete P905i PDTF restoration has not been demonstrated, records Yuu's recommendation against routine DTM/PDTF restoration, and labels emergency recovery as unverified.
- Updated both public checkpoints and the research database to record this documentation correction. No firmware, handset, backups, or private artifacts changed.
- Validation: SHA256SUMS, publication manifest, and inventory regenerated; links, payload/privacy scans, SQLite integrity/FK checks, and staged diff review repeated. The public database now contains 158 findings and 129 assessments, with `integrity_check=ok` and zero foreign-key violations. This is a documentation-only correction; no handset or QEMU operation was performed.
