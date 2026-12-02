# Panasonic P905i offline research

This repository is a reproducible, evidence-led investigation of the Panasonic / NTT DoCoMo P905i and the feasibility of repurposing it as an offline device. The motivating end use is a standalone desk clock. The central application question remains open: can an independently authored DoJa/i-appli be installed without the discontinued cellular service? Native Linux deployment is a separate, still-unverified route.

The project preserves evidence, test code, and negative results so other researchers can reproduce the work and challenge its interpretations. It does not publish firmware dumps, extracted proprietary binaries, personal handset data, credentials, or material for bypassing access controls. Experimental QEMU devices demonstrate bounded synthetic behavior; they do not claim that the corresponding physical hardware has been fully modeled.

The research package contains analysis reports and utilities, a 325-entry recovered Linux-kernel export inventory, frozen USB transport source/tests, a QEMU 10.0.13 source overlay and synthetic ARM guest regressions, and deterministic framebuffer clock demonstrations. It does **not** contain firmware images or extracted Panasonic/DoCoMo executable payloads.

## Current status

- **Offline new i-appli installation:** no supported, repeatable fresh-install route has been verified. Stock microSD move/restore was demonstrated for an already-installed application; that does not establish an import route for a new package. The i-mode browser path encountered service/UIM gating. The detailed records retain observations and limits.
- **Firmware and kernel analysis:** the first-stage and resident IPLs, flash layout, update architecture, candidate Linux 2.4.20 payload, initialized RAM, and 325 exported kernel symbols have been analyzed. The kernel candidate's exact boundary and some mapping details remain provisional.
- **Native Linux execution:** no deployment route for an independently produced native application has been verified. The stock IPL emulator intentionally stops at the first unsupported MMIO read (`0xd41901e4`) rather than guessing a value.
- **QEMU:** QEMU 10.0.13 additions provide the strict `p905i` reference machine and separate experimental labs. USB, UART, GPIO, and framebuffer lab behavior is synthetic or evidence-bounded; passing a lab regression is not proof of corresponding handset behavior.
- **USB:** host USB transport v1 and the system-mode USB/IP/VHCI synthetic integration are frozen baselines. Owner-supplied physical communication-mode descriptor and benign modem-query observations are recorded separately from emulation results. No firmware update or flash write was performed.
- **Display clock:** an ARMv6 renderer produces deterministic `12:34:56 / 2026-12-02` framebuffer output. It does not use a verified P905i RTC, timer, or LCD driver path.

## Project history

Research began with controlled ToruCa/card-content specimens to determine how the P905i browser handles `application/x-jam`, local URLs, and ordinary links. Those experiments isolated browser prompts and errors but did not demonstrate JAM execution, package retrieval, or local installation. An owner-performed microSD move/restore then established that the handset can export and restore an existing application; the handset-generated package and binding metadata are not treated as a supported developer import format.

The project next mapped the i-appli store and JAM lifecycle from recovered firmware, including factory application packages, registration structures, native launch paths, and prelinked libraries. Host-only parser checks and static traces narrowed the workflow, but no supported offline path for registering an independently authored application was found. The current i-appli feasibility reports preserve this unresolved result rather than treating package-format compatibility as installation eligibility.

Owner-provided firmware captures enabled offline IPL, flash, Linux-kernel, update, USB, and native userspace research. A candidate kernel executable span and its runtime references yielded 325 recovered exports, while the exact payload boundary remains unconfirmed. Recovered evidence also informed a QEMU system-mode board model. The strict board remains fail-stop at unsupported hardware; separate synthetic peripherals and a deterministic ARM clock renderer support isolated development without selecting stock boot paths by guessed register values.

The USB work produced a frozen host transport library and a synthetic USB/IP integration through the Linux VHCI/libusb stack. Physical handset observations were limited to documented, non-destructive communication-mode checks. The original flash captures and extracted proprietary binaries remain outside this repository.

## Evidence conventions

Reports separate: (1) direct binary or filesystem observations, (2) static reverse-engineering interpretations, (3) host emulation, (4) owner-supplied physical observations, and (5) unresolved hypotheses. Emulator peripherals are not physical-hardware claims unless the report explicitly cites corroborating register evidence. Negative results and uncertainty are intentionally retained. See `firmware-analysis/CHECKPOINT.md` for the latest checkpoint and links to the focused reports.

## Contents

- `firmware-analysis/` — IPL, flash, Linux kernel, USB, display/hinge, RTC/timer, native application, JAM and i-appli lifecycle research.
- `firmware-analysis/derived/kernel-candidate/kernel-exports.tsv` — 325 recovered exports; candidate boundaries and mapping caveats are documented alongside it.
- `firmware-analysis/derived/jam-library-analysis/` — prelinked library address and call-resolution inventories.
- `baselines/usb-transport-v1/` — frozen transport API, synthetic virtual USB device and regression suite.
- `baselines/p905i-usb-system-v1/` — frozen synthetic USB/IP/VHCI/QEMU integration snapshot and owner-provided host result record.
- `qemu/` — authored QEMU 10.0.13 machine/device overlay, guest fixtures, and test runners.
- `artifacts/clock/clock-480x854.png` — deterministic desk-clock framebuffer preview.
- `artifacts/clock/framebuffer-pattern.png` — enlarged display of the 8×8 synthetic QEMU framebuffer capture; raw PPM is next to it.
- `licensing/PUBLICATION_MANIFEST.csv` — per-file bytes, SHA-256, license category, and inclusion notes.
- `licensing/EXTRACTED_BINARIES_WITHHELD.csv` — component-level extracted-binary inventory, hashes, provenance and withholding decision. No binary payloads are included.

### Clock-renderer preview

![Deterministic 480 by 854 ARMv6 clock renderer output](artifacts/clock/clock-480x854.png)

### Synthetic framebuffer regression capture

![Enlarged 8 by 8 QEMU framebuffer pattern capture](artifacts/clock/framebuffer-pattern.png)

## Reproducible QEMU build

The upstream QEMU source is not vendored. The overlay is tested against the official **QEMU 10.0.13** release. Install Python 3, Meson 1.5 or newer, Ninja, a C compiler, GLib development headers, and libfdt development headers (`libfdt-dev` on Debian). ARM guest tests require GNU ARM assembler/linker/objcopy tools; the clock renderer also requires `arm-linux-gnueabi-gcc`. Pillow is needed only to regenerate PNG previews. Linux USB/IP/VHCI tests have additional host-kernel and permission prerequisites described in `firmware-analysis/P905I_USBIP.md`.

On Debian, the primary build/test packages are available as `build-essential python3 python3-venv meson ninja-build libglib2.0-dev libfdt-dev gcc-arm-linux-gnueabi binutils-arm-linux-gnueabi`; install them with the system's normal package manager before building.

The release tarball and detached signature are available from [QEMU's official download site](https://www.qemu.org/download/). Verify the signing key fingerprint (`CEAC C9E1 5534 EBAB B82D 3FA0 3353 C9CE F108 B584`) against that page before trusting it. The commands below download and check the release, extract a clean source tree, apply only this repository's overlay, and configure a new build directory. They assume Debian-style host dependencies are installed and that no cross-compilation `PKG_CONFIG_*` overrides are required:

```sh
VALIDATION_ROOT=/tmp/p905i-qemu-build
mkdir -p "$VALIDATION_ROOT/download" "$VALIDATION_ROOT/source" "$VALIDATION_ROOT/build"
cd "$VALIDATION_ROOT/download"
curl -fLO https://download.qemu.org/qemu-10.0.13.tar.xz
curl -fLO https://download.qemu.org/qemu-10.0.13.tar.xz.sig
gpg --keyserver hkps://keys.openpgp.org --recv-keys CEACC9E15534EBABB82D3FA03353C9CEF108B584
gpg --fingerprint CEACC9E15534EBABB82D3FA03353C9CEF108B584
gpg --verify qemu-10.0.13.tar.xz.sig qemu-10.0.13.tar.xz
tar -xJf qemu-10.0.13.tar.xz -C "$VALIDATION_ROOT/source"
QEMU_SRC="$VALIDATION_ROOT/source/qemu-10.0.13"
QEMU_BUILD="$VALIDATION_ROOT/build"
cd /path/to/panasonic-p905i-research
unset PKG_CONFIG_PATH PKG_CONFIG_LIBDIR PKG_CONFIG_SYSROOT_DIR
./qemu/apply-p905i.sh "$QEMU_SRC"
./qemu/configure-build.sh "$QEMU_SRC" "$QEMU_BUILD"
QEMU="$QEMU_BUILD/qemu-system-arm"
"$QEMU" -M help | grep -E '^p905i(-display-lab|-gpio-lab)? '
```

`configure-build.sh` uses the ARM system-emulator configuration recorded in that script, enables TCG and FDT, and invokes Ninja. The build directory must be empty. If the host lacks `libfdt-dev`, install that development dependency or supply its headers and library through the compiler's normal include/library flags; the clean validation used an isolated Debian `libfdt-dev` 1.7.2 package because the host package was not installed. Do not leave unrelated `PKG_CONFIG_PATH`, `PKG_CONFIG_LIBDIR`, or `PKG_CONFIG_SYSROOT_DIR` values set when configuring against host libraries.

Do not point the test runners at a stock handset or real flash device. The strict board and most native-board regressions require a user-provided, independently acquired **complete 128 MiB raw NOR image**. The image is not distributed. Either set `P905I_NOR=/path/to/private/dump_nor.bin` or put a private copy at `firmware-analysis/raw/dump_nor.bin` (ignored by Git). The scripts make disposable copies and check the known digest; keep the source image read-only. Some build/test records in the historical reports use the original private workspace paths; the commands below use only files in this repository.

Run the self-contained synthetic-board regressions:

```sh
python3 -B qemu/tests/test_framebuffer_lab.py "$QEMU" --artifact /tmp/p905i-framebuffer.ppm
python3 -B qemu/tests/test_clock_render.py "$QEMU" --artifact /tmp/p905i-clock.ppm --preview-png /tmp/p905i-clock.png
```

Run board regressions when the private NOR is present:

```sh
export P905I_NOR=/path/to/private/dump_nor.bin
python3 -B qemu/tests/test_native.py "$QEMU"
python3 -B qemu/tests/test_gpio_lab.py "$QEMU"
python3 -B qemu/tests/test_uart_system.py "$QEMU"
python3 -B qemu/tests/test_usb_system.py "$QEMU"
```

Run USB host-library tests from their baseline directory (requires PyUSB and the listed Python dependencies):

```sh
cd baselines/usb-transport-v1
python3 -B -m unittest discover -s tests -p 'test_usb*.py' -v
```

The privileged native VHCI integration is optional and Linux-specific; use only the isolated local virtual device. Follow the setup/teardown procedure in `firmware-analysis/P905I_USBIP.md`. It is not required to run synthetic descriptor/transport unit tests. The owner-supplied success record is preserved as a result; it is not claimed that the present host has re-run privileged VHCI.

## Open research questions

- Is there a supported, repeatable offline installation route for a newly authored DoJa application, beyond moving/restoring an application already registered on the handset?
- What precise boot hardware behavior is represented by the unresolved reset-time access at `0xd41901e4`, and how far can ordinary stock Linux boot proceed once that behavior is established from evidence?
- Can the provisional kernel payload boundary and runtime mapping be confirmed independently, and can missing timer, RTC, hinge, display, and interrupt behavior be modeled from recovered evidence?
- Can a native P905i application be deployed through a supported interface, or will a different firmware path be needed? What minimum deployment and recovery requirements would then apply?

These are questions, not claims that a path exists. Track new evidence in the focused reports and checkpoint; retain uncertainty when the available artifacts do not settle an issue.

## Collaboration

Contributions that improve reproducibility, correct a finding, or add independently authored tests are welcome. Before opening an issue or pull request:

- State whether evidence is a direct artifact observation, static interpretation, host-emulation result, or owner-supplied physical observation.
- Include exact commands, tool versions, input hashes, and outputs needed to reproduce the result. Keep privately acquired firmware and handset captures outside the repository.
- Label assumptions and unresolved behavior. Do not present synthetic lab behavior as confirmed handset behavior.
- Preserve security checks and authorization behavior; do not submit bypass instructions, credentials, private user data, or proprietary firmware payloads.
- Review `CONTRIBUTING.md`, `licensing/EXCLUSIONS.md`, and the publication manifest before proposing files.

The repository remains private until the owner explicitly approves public release. A contribution is not permission to change that visibility.

## Licensing and provenance

QEMU board/device additions are provided as GPL-2.0-only, as selected for this project. Independent tools and tests are MIT-licensed. Research prose, curated inventories, and authored/generated demonstration images are CC-BY-4.0. Applicable source-file notices are retained; full license texts are in `LICENSES/`. The project does not relicense upstream dependencies or third-party material. Review `licensing/README.md` and the per-file manifest before redistribution. Extracted firmware binaries and Windows/Datalink payloads are withheld because exact redistribution rights, notices, or corresponding-source requirements were not established. Their hashes and provenance are listed separately.

## Exclusions

See `licensing/EXCLUSIONS.md` for the publication boundary. In summary: no NOR/OneNAND/OOB dump, reconstructed firmware filesystem, extracted handset executable/library/JAM/JAR, proprietary SDK, Windows driver payload, private card data, credentials, photos, USB captures, or access-control bypass artifacts are published. Use only lawfully obtained local inputs, and do not commit them.
