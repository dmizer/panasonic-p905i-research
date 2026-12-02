# Publication audit

Audit scope: the complete curated staging tree, not the original research workspace. Audit date: 2026-12-02. The repository is intended to remain private until explicit owner approval for public release.

## Content checks

- Scanned staged text for owner-local home paths, card/mount identifiers, handset photo timestamps, and common GitHub/cloud/private-key credential patterns: no matches.
- Scanned the complete staged tree for firmware/executable payload extensions, SDK/application archives, personal photographs, and USB packet captures: none found. The intentional retained graphical artifacts are PNG/PPM clock and synthetic-framebuffer demonstrations.
- Inspected the staged SQLite database read-only. It contains research metadata and small standard USB descriptor records only; no full firmware/image blobs were present.
- Audited local Markdown links outside exact baseline snapshots: no unresolved internal links. Intentional references to withheld evidence are converted to explicit release-exclusion text.
- Verified every entry in the root `SHA256SUMS`, each release-specific frozen USB baseline manifest, and both nested transport-v1 manifests. All hashes matched at audit time. `PUBLICATION_MANIFEST.csv` provides file-level size, SHA-256, license category, and inclusion note.
- Reviewed `licensing/EXCLUSIONS.md`, `THIRD_PARTY_NOTICES.md`, `LICENSES/SCOPING.md`, and `EXTRACTED_BINARIES_WITHHELD.csv`. Firmware-derived and proprietary binaries remain in the separate private archive and are not staged for Git.

## Regression checks

Using the already-built QEMU 10.0.13 ARM system emulator and the original NOR as a read-only test input (test runners used disposable copies):

- Frozen USB transport regression suite: **17 tests passed**.
- USB transport and nested baseline SHA-256 manifests: **all entries passed**.
- Synthetic framebuffer regression: **8×8 output and all 64 pixels passed**.
- Deterministic clock renderer: **480×854 output and expected image SHA-256 passed**.
- Strict native board regression: **passed**, including the expected fail-stop at `0xd41901e4`, RAM initialization sentinels, CPU-state diagnostics, short-image rejection, and unchanged NOR hash.
- Synthetic GPIO, UART, and USB guest regressions: **passed**.

The QEMU binary was the existing verified local build; this audit did not rebuild upstream QEMU from a fresh source tree. The successful owner-supplied privileged VHCI/libusb integration transcript is preserved separately; this audit did not repeat privileged host integration. No handset, debug cable, firmware write, or protected service was used.

## Rights and limitations

This is a publication-content audit, not a legal opinion or a guarantee of third-party rights. Component-level extracted-binary licensing remains unresolved; those payloads are withheld. The local GitHub repository is private. Do not make it public until the owner explicitly approves.
