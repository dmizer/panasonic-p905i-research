# Panasonic P905i — Research, Emulation and Preservation

*All I wanted was a clock.*

An independent technical research and digital preservation
project investigating the Panasonic P905i, a Japanese
NTT DoCoMo FOMA handset released in 2007.

Following the discontinuation of FOMA and i-mode services,
this project explores the possibility of returning the
handset to useful service as an independently programmable
offline device.

Research areas include:

- Panasonic UniPhier hardware architecture.
- Bootloader, firmware and flash organization.
- Embedded Linux kernel reverse engineering.
- USB communication and host-side tooling.
- Native ARMv6 application development.
- QEMU system emulation.
- DoJa/i-appli application storage and installation.

The original motivation was to repurpose the handset as a
standalone desk clock. What began as a seemingly modest
undertaking has since developed into a much broader effort
to document, understand and preserve the P905i computing
platform.

Contributions, additional hardware documentation and
collaboration with the Japanese feature-phone preservation
community are welcome.

## Latest breakthrough — December 3, 2026

### Verified MoapLTool backup compatibility

The Panasonic P905i has been successfully backed up
using unmodified upstream MoapLTool.

Analysis of the recovered stock firmware resolved two
previously outstanding compatibility questions:

- The correct CP model label is `P905i`, confirmed
  through static analysis of `libdtm.so`.
- The existing regular DTM archive profile is compatible
  with the handset's export format.

Both findings were subsequently validated through a
successful physical handset backup.

No modifications to MoapLTool or the handset firmware
were required.

### Backup results

| Measurement | Result |
|---|---|
| Total exported records | 1,404 |
| Recovered content | 72,666,382 bytes (69.3 MiB) |
| Filesystem records | 1,402 |
| Directories | 103 |
| Regular files | 769 |
| Symbolic links | 530 |
| Additional records | EEPROM and NO_CLEAR_BSS |
| Host backup validation | Passed |
| MoapLTool modifications | None |

The export includes internal user storage and the
existing Java application store, including ADF/JAR
pairs, ScratchPads, SDF files, and shared JAM
application-management records.

Comparison against previously reconstructed OneNAND
filesystem data produced the following results:

- All 62 Java-store entries matched by path and size.
- 55 of 56 file payloads were byte-identical.
- One ScratchPad differed for an unresolved reason.

These results provide independent physical validation
of the earlier XSR2 filesystem reconstruction.

The export also includes records from a second internal
RFS volume not represented in the previous XSR2 0b
filesystem listing.

### Significance

This establishes a practical logical backup capability
for the P905i without requiring raw flash extraction.

It also demonstrates that the stock DTM export
mechanism includes existing i-appli registration and
management data, providing a new source of evidence
for ongoing application-lifecycle research.

Credit goes to the MoapLTool developers for providing
the underlying software that made this possible.
Our contribution is the investigation and physical
validation of P905i compatibility.

### Known limitations

Although the host backup completed and validated,
the handset displayed a path-write error after showing
backup progress and subsequently rebooted. The host-side
archive was saved successfully. The handset-side path
associated with the error remains unidentified.

The following remain unresolved:

- The cause of the handset-side path-write error.
- Complete DTM restoration; two attempts stopped at the same partial write, with possible but unproven persistent effects.
- Offline installation of newly authored i-appli.
- Native application deployment.
- Custom firmware deployment.

No personal backup contents, raw USB captures,
application payloads, or private handset data are
distributed through this repository.

### Handset readiness and compatibility caveats

Successful P905i backup compatibility was established
only after investigating difficulties involving handset
readiness and session initialization.

Earlier unsuccessful attempts did not establish that
the handset was incompatible with MoapLTool. Five
standalone `ready` queries returned choice 3/status 0.
Source inspection shows backup instead uses a distinct
choice 12/13 preparation operation; it does not call or
gate on standalone `ready`. The handset accepted that
preparation and the backup completed. The host is not
interpreting one response two ways, and the reason for
the different operation-specific results is unknown.
Clock, UIM, lock, and accessory observations are
secondary, not established causes. See the
[readiness and preparation analysis](firmware-analysis/MOAPLTOOL_COMPATIBILITY.md#standalone-readiness-query-versus-backup-preparation).

## New finding — DTM restoration stops reproducibly

Two physical restoration attempts using the same unchanged Phase 37 source and upstream MoapLTool both accepted preparation and sent 1,275 complete records. Both stopped at fragment 20 of record 1276, play_log.dat: 320 of 2,037 bytes completed on bulk OUT endpoint 0x03 (64-byte max packet). The failed request was byte-identical. Phase 43 usbmon recorded 149,826 packets with zero drops and showed the USB link active through cleanup; disconnect/re-enumeration occurred later during reboot. Status -2 after 5.000188 seconds is consistent with timeout cancellation, not proof of a stall or physical disconnect. The handset remained operational after both reboots.

The post-restore backup is consistent with some earlier restore data having persisted, but does not prove full restore semantics. Forty-eight source records were absent from that export, all positioned after the failed write; absence from an export does not prove deletion. No corruption or truncation was demonstrated. Full restoration and cause remain unresolved; installing a new i-appli remains unresolved. See [the Phase 28–44 restoration report](P905I_DTM_RESTORATION_RESEARCH.md).

## Current status

- **Stock-firmware backup:** Physically validated compatibility with unmodified MoapLTool. The export recovered 1,404 records (72,666,382 content bytes, about 69.3 MiB), including internal RFS and existing Java application-management data. Host-side decoding and validation succeeded. Five standalone `ready` requests returned choice 3/status 0; backup uses a distinct choice 12/13 preparation and does not call or gate on `ready`. The handset accepted preparation and the export completed. Why those operation-specific results differed is unknown; observed clock/UIM/lock/accessory states are not established causes. The handset later displayed an unresolved path-write error. Two subsequent restores were accepted through preparation but stopped at an identical partial transfer; full restore remains unverified. See the [restoration report](P905I_DTM_RESTORATION_RESEARCH.md), [compatibility findings](firmware-analysis/MOAPLTOOL_COMPATIBILITY.md) and the [backup how-to](P905I_MOAPLTOOL_HOWTO.md).
- **Offline new i-appli installation:** no supported, repeatable fresh-install route has been verified. Stock microSD move/restore was demonstrated for an already-installed application; that does not establish an import route for a new package. The i-mode browser path encountered service/UIM gating. The detailed records retain observations and limits.
- **Firmware and kernel analysis:** the first-stage and resident IPLs, flash layout, update architecture, candidate Linux 2.4.20 payload, initialized RAM, and 325 exported kernel symbols have been analyzed. The kernel candidate's exact boundary and some mapping details remain provisional.
- **Native Linux execution:** no deployment route for an independently produced native application has been verified. The stock IPL emulator intentionally stops at the first unsupported MMIO read (`0xd41901e4`) rather than guessing a value.
- **QEMU:** QEMU 10.0.13 additions provide the strict `p905i` reference machine and separate experimental labs. USB, UART, GPIO, and framebuffer lab behavior is synthetic or evidence-bounded; passing a lab regression is not proof of corresponding handset behavior.
- **USB:** host USB transport v1 and the system-mode USB/IP/VHCI synthetic integration are frozen baselines. Owner-supplied physical communication-mode descriptor and benign modem-query observations are recorded separately from emulation results. No firmware update or flash write was performed.
- **Display clock:** an ARMv6 renderer produces deterministic `12:34:56 / 2026-12-02` framebuffer output. It does not use a verified P905i RTC, timer, or LCD driver path.

## Project history

### Historical origins — 2008

The author's involvement with the Panasonic P905i dates
back to 2008, when the handset was still in everyday use
and Linux support for Japanese mobile phones was limited.

Early research into the handset's USB capabilities resulted
in a contribution to the libmtp device database under the
username `dmizer`, identifying the Panasonic P905i's MTP
interface as USB vendor ID `04da`, product ID `2145`.

The original attribution survives in open-source code:

    // Reported by dmizer
    { "Panasonic", 0x04da, "P905i", 0x2145, DEVICE_FLAG_NONE },

The subsequent Panasonic P906i entry credits a contributor
named Taku, with whom the author recalls collaborating
through a Japanese-language technical community.

These contributions remain preserved in the source trees
of libmtp, libgphoto2 and Calibre, providing a surviving
record of early community-driven Linux support for
Japanese feature phones.

Historical references:

- [libmtp historical Debian source archive](https://sources.debian.org/src/libmtp/1.0.3-1%2Bsqueeze2/src/music-players.h)
- [libgphoto2 device database](https://github.com/gphoto/libgphoto2/blob/master/camlibs/ptp2/music-players.h)
- [Calibre MTP device database](https://github.com/kovidgoyal/calibre/blob/master/src/calibre/devices/mtp/unix/upstream/music-players.h)

The original community discussions have not been recovered.
The source-code attribution is independently verifiable;
the account of collaboration is based on the author's
firsthand recollection.

### Returning to the P905i — 2026

Eighteen years later, following the discontinuation of
FOMA and i-mode services, the author returned to the
same handset with a different objective.

Rather than making a contemporary Japanese mobile phone
compatible with Linux, the challenge was now to understand
and preserve an obsolete computing platform and explore
ways to give it a useful second life.

Research began with controlled ToruCa/card-content specimens to determine how the P905i browser handles `application/x-jam`, local URLs, and ordinary links. Those experiments isolated browser prompts and errors but did not demonstrate JAM execution, package retrieval, or local installation. An owner-performed microSD move/restore then established that the handset can export and restore an existing application; the handset-generated package and binding metadata are not treated as a supported developer import format.

The project next mapped the i-appli store and JAM lifecycle from recovered firmware, including factory application packages, registration structures, native launch paths, and prelinked libraries. Host-only parser checks and static traces narrowed the workflow, but no supported offline path for registering an independently authored application was found. The current i-appli feasibility reports preserve this unresolved result rather than treating package-format compatibility as installation eligibility.

Owner-provided firmware captures enabled offline IPL, flash, Linux-kernel, update, USB, and native userspace research. A candidate kernel executable span and its runtime references yielded 325 recovered exports, while the exact payload boundary remains unconfirmed. Recovered evidence also informed a QEMU system-mode board model. The strict board remains fail-stop at unsupported hardware; separate synthetic peripherals and a deterministic ARM clock renderer support isolated development without selecting stock boot paths by guessed register values.

The USB work produced a frozen host transport library and a synthetic USB/IP integration through the Linux VHCI/libusb stack. Physical USB transport observations were limited to documented, non-destructive communication-mode tests. The original flash captures and extracted proprietary binaries remain outside this repository.

A separate stock-firmware backup milestone followed: the upstream tool, unchanged, decoded and validated 1,404 P905i DTM records (72,666,382 bytes) using the CP label `P905i` and its existing regular profile. The exported Java application store matched the reconstructed OneNAND listing by path and size; one ScratchPad differed in content for an unresolved reason. The handset later showed a generic path-write error, whose destination is unknown. This establishes ordinary export capability, not restoration or an offline installation route.

## Evidence conventions

Reports separate: (1) direct binary or filesystem observations, (2) static reverse-engineering interpretations, (3) host emulation, (4) owner-supplied physical observations, and (5) unresolved hypotheses. Emulator peripherals are not physical-hardware claims unless the report explicitly cites corroborating register evidence. Negative results and uncertainty are intentionally retained. See `firmware-analysis/CHECKPOINT.md` for the latest checkpoint and links to the focused reports.

## Contents

- `firmware-analysis/` — IPL, flash, Linux kernel, USB, display/hinge, RTC/timer, native application, JAM and i-appli lifecycle research, including the [MoapLTool compatibility report](firmware-analysis/MOAPLTOOL_COMPATIBILITY.md).
- `P905I_MOAPLTOOL_HOWTO.md` — tested ordinary backup configuration, prerequisites and limits; not a restoration guide.
- `artifacts/moapltool/` — two sanitized, metadata-stripped handset-screen photographs with translated captions.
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

When libfdt is unpacked under a private prefix instead of installed system-wide, pass its paths to the same documented build script (the validation used this form):

```sh
FDT_PREFIX=/path/to/unpacked-libfdt
CFLAGS="-I$FDT_PREFIX/usr/include" \
LDFLAGS="-L$FDT_PREFIX/usr/lib/x86_64-linux-gnu" \
  ./qemu/configure-build.sh "$QEMU_SRC" "$QEMU_BUILD"
```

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

## Open research questions and collaboration

We welcome contributions from researchers, former developers,
hardware enthusiasts and Japanese feature-phone preservation
projects.

Areas of particular interest include:

- Offline installation of newly authored DoJa/i-appli applications.
- Restoration or emulation of i-mode services on original handsets.
- Panasonic Java application metadata and registration architecture.
- UniPhier SoC documentation and hardware specifications.
- Original GPL source releases for Panasonic handsets.
- Native Linux application development and execution.
- Physical hardware observations and peripheral documentation.
- Further development of the QEMU machine model.
- Preservation of historical i-mode development tools and documentation.

Researchers working on other Panasonic handsets or related
UniPhier-based devices are particularly encouraged to get in
touch. Findings from related models may help resolve outstanding
questions about the P905i.

Both successful and unsuccessful experiments are valuable.
Please distinguish direct observations, emulation results,
static analysis and unverified hypotheses when submitting
findings.

Historical documentation, technical references and firsthand
knowledge from former handset or application developers are
also welcome.

Please use GitHub Issues for research findings, technical
questions and proposed areas of collaboration. See
CONTRIBUTING.md for contribution guidelines.

The long-term goal is not simply to preserve the handset's
original software, but to better understand the P905i as a
computing platform and explore how it might remain useful
beyond the lifetime of its original network services.

## Licensing and provenance

QEMU board/device additions are provided as GPL-2.0-only, as selected for this project. Independent tools and tests are MIT-licensed. Research prose, curated inventories, and authored/generated demonstration images are CC-BY-4.0. Applicable source-file notices are retained; full license texts are in `LICENSES/`. The project does not relicense upstream dependencies or third-party material. Review `licensing/README.md` and the per-file manifest before redistribution. Extracted firmware binaries and Windows/Datalink payloads are withheld because exact redistribution rights, notices, or corresponding-source requirements were not established. Their hashes and provenance are listed separately.

## Exclusions

See `licensing/EXCLUSIONS.md` for the publication boundary. In summary: no NOR/OneNAND/OOB dump, reconstructed firmware filesystem, extracted handset executable/library/JAM/JAR, proprietary SDK, Windows driver payload, private card data, credentials, photos, USB captures, or access-control bypass artifacts are published. Use only lawfully obtained local inputs, and do not commit them.
