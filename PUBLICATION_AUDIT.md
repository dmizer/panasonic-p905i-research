# Publication audit

Audit scope: the complete curated staging tree, not the original research workspace. Final validation date: 2026-12-03. The GitHub repository is private and must remain so until the owner explicitly approves public release.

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
- Scanned the complete staged tree for firmware/executable payload extensions, SDK/application archives, personal photographs, and USB packet captures; none were present. PNG/PPM clock and synthetic-framebuffer demonstrations are intentional.
- Inspected the staged SQLite database read-only. It contains research metadata and small standard USB descriptor records only; it contains no firmware/image blobs.
- Checked local Markdown links outside exact baseline snapshots; none are broken.
- Reverified release-specific frozen USB baseline manifests and nested transport-v1 manifests; all entries match. Root `SHA256SUMS` and `licensing/PUBLICATION_MANIFEST.csv` are regenerated after final documentation changes.
- Reviewed `licensing/EXCLUSIONS.md`, `THIRD_PARTY_NOTICES.md`, `LICENSES/SCOPING.md`, and `licensing/EXTRACTED_BINARIES_WITHHELD.csv`. Firmware-derived and proprietary binaries remain in the separate local archive and are not staged for Git.

## Remaining limitations and rights

This is a publication-content audit, not a legal opinion or a guarantee of third-party rights. Component-level extracted-binary licensing remains unresolved; those payloads are withheld. The clean build validates this overlay against QEMU 10.0.13 on the current Debian host, not every platform. Full stock boot remains fail-stop at unsupported MMIO `0xd41901e4`. Synthetic device tests do not establish matching physical hardware behavior. No live handset test or privileged VHCI setup was repeated in this final validation.

The repository is private. Do not change visibility until the owner explicitly approves public release.
