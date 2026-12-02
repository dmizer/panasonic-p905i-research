# Third-party notices

This repository contains P905i-specific source additions and fixtures, not the upstream QEMU source tree or a compiled QEMU binary.

- **QEMU integration:** the authored board/device overlay is marked GPL-2.0-only. Source copyright headers and SPDX identifiers are retained. Build it against a separately obtained QEMU 10.0.13 source tree, which has its own upstream license and notice requirements; this repository does not alter that tree's terms.
- **Python and host tooling:** PyUSB, Pillow, GNU ARM binutils/GCC, Python, Meson, Ninja, and host USB/VHCI utilities are external build/runtime dependencies. They are not vendored here; follow their upstream licenses.
- **Research and reference data:** descriptor bytes, symbol inventories, format observations, and generated demonstrations are research records. Their evidence status and provenance are documented in adjacent reports. No third-party application or firmware payload is included.

Do not remove or change copyright/SPDX notices. If a contribution adds upstream code or other third-party material, preserve its notice and license, add it to the component review, and confirm redistribution obligations before publication.
