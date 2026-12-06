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

**Backup and recovery:** the primary physically demonstrated
P905i method is native Panasonic SD backup/restoration through
MoapLTool `sdbackup` and `sdrestore`. See
[the method, evidence, and limits](#p905i-backup-and-recovery-methods).

## Breakthrough — offline HelloWorld on the P905i (December 6, 2026)

We have now installed and launched a project-authored DoJa
HelloWorld application on the physical P905i without an
i-mode connection. The application appeared in the ordinary
i-appli menu after stock JavaSys reconstruction and launched
through that menu, displaying **“Hello, World!”**. This is a
single-device, single-firmware-generation result, not a
universal installer or a claim of compatibility with other
Panasonic handsets.

The tested route used the handset's native microSD restoration
operation and unmodified JAM processing. It preserved native
eligibility and trust checks; no TRUST, certificate, binding,
SD_BIND, or SDF data was fabricated or transplanted. The
resulting menu registration and launch were observed on the
handset. The independent technical account, including the
corrected chronology and evidence limits, is in the
[application-system reference](firmware-analysis/IAPPLI_APPLICATION_SYSTEM.md)
and the [Phase 88 report](firmware-analysis/PHASE88_HELLOWORLD_SUCCESS.md).

![P905i displaying the HelloWorld output](artifacts/helloworld/hello-world-output.jpg)

*Owner-provided handset photograph; orientation normalized and
metadata removed for publication.*

![P905i i-appli list showing Local ADF Test](artifacts/helloworld/application-menu.jpg)

*Owner-provided handset photograph showing the application in
the handset's ordinary i-appli menu.*

The experiment was iterative. Two earlier attempts did not
restore the candidate because its ADF/JAR paths were absent from
the effective Path_List. After those failures, the owner
intervened with guidance from Yuu, MoapLTool's developer, to
trigger the stock JavaSys reconstruction behavior by reversing
the stored checksum's final bit. The final working fixture also
used the complete path list and an HTTP-form outer ADF URL. The
Phase 84 `file:///` comparison and Phase 88 HTTP comparison
support the URL form as material for this fixture, while the
combined successful run does not isolate the checksum trigger
as its sole cause. See the Phase 88 chronology before drawing
causal conclusions.

The application source shown in the project is a source-level
reconstruction from the preserved class behavior; the original
`.java` file was not retained. No application JAR or proprietary
handset payload is distributed.

## P905i backup and recovery methods

For P905i application and user-data recovery, **native Panasonic SD backup and restoration is the primary method demonstrated by this project**. MoapLTool exposes this native path as `sdbackup` and `sdrestore`; its documented backup scopes include `contents2`. The commands operate on the handset's native SD backup tree and Path_List/Link_List, not on a raw firmware image. See the upstream [MoapLTool README, section 7](https://github.com/saga0324/MoapLTool#readme), the project [SD restore research](SD_RESTORE_RESEARCH.md), [SD card restore summary](SD_CARD_RESTORE_SUMMARY.md), and the [application-system reference](firmware-analysis/IAPPLI_APPLICATION_SYSTEM.md).

### Native SD: demonstrated P905i application recovery

The project used a `contents2` backup to preserve the internal user/application-store state. The exported OMT_USER tree and its path lists describe which files a later restore will process; files merely present elsewhere on the card but omitted from Path_List are not part of that restore set. `contents2` is a logical user-data/application-store scope. It is **not** a full firmware, bootloader, raw flash, or whole-device image.

The key demonstrated steps are:

1. **Phase 46:** acquired the first standard native `contents2` backup with upstream MoapLTool. The preserved OMT_USER tree became the known-good application recovery source.
2. **Phases 48, 49 and 61:** native `sdrestore` returned successfully. In Phase 61, restoring the complete, unmodified Phase 46 tree recovered the original application inventory after an abbreviated restore had left the visible list empty; the owner confirmed Puyo launched. This demonstrated application-store/inventory recovery, not firmware recovery.
3. **Phase 84:** performed an intermediate contents2 capture after native restoration but before the normal test-mode exit/startup, then compared it with a separate post-startup capture. The candidate files were visible in the pre-exit export but absent from the later active path list and JavaSys inventory. This separated file restoration from subsequent JAM inventory processing; it was diagnostic, not a successful installation.
4. **Phase 88:** the corrected native SD fixture included HelloWorld in the effective Path_List and used the owner-directed JavaSys reconstruction trigger, based on Yuu's advice, plus an HTTP-form outer ADF URL. After stock processing, HelloWorld appeared in the ordinary menu and launched with the expected output. The detailed chronology records two ineffective attempts and the Path_List staging error; the result is one physical P905i demonstration, not a universal installer.

Native SD restoration copies the selected listed data through the handset's file-oriented service. A successful protocol status alone does not guarantee that JAM registers a package or that it launches. Application-store recovery is a logical recovery capability; it cannot restore damaged firmware, boot code, or an entire flash image. Preserve the original backup unchanged, stage only a verified copy, inspect Path_List/Link_List, and compare manifests and SHA-256 hashes before and after operations.

For physical operations, preserve complete MoapLTool logs using `-savelog` and verbose logging where supported. When a harness calls upstream protocol functions directly instead of the CLI, initialize the upstream logging configuration explicitly and confirm that the persistent log was actually produced. Retain operation responses, elapsed times, handset observations, before/after manifests, and separate diagnostic captures. Safely unmount the card before switching USB modes; do not infer registration from progress bars or a success status alone. The private Phase 46 recovery materials and raw logs are not distributed.

### DTM/PDTF: valuable export research; restoration unverified

DTM/PDTF work remains useful for understanding and exporting handset state. The project physically completed and validated one DTM export with unmodified MoapLTool: 1,404 records and 72,666,382 content bytes, including internal RFS and Java application-management data. Against the OneNAND reconstruction, 62 Java-store entries matched by path and size and 55 of 56 compared payloads were byte-identical; one ScratchPad differed for an unresolved reason. See the [MoapLTool compatibility report](firmware-analysis/MOAPLTOOL_COMPATIBILITY.md) and the [backup how-to](P905I_MOAPLTOOL_HOWTO.md). The how-to documents DTM export only; it is not a restoration guide.

Yuu, MoapLTool's developer, recommended against routine DTM/PDTF restoration. The project retains this route as a possible **emergency fallback only**, and that role remains unverified on the P905i. Two physical DTM restoration attempts accepted preparation but stopped at the same partial write: 320 of 2,037 bytes at fragment 20 of record 1276. usbmon status `-2` after five seconds is consistent with timeout cancellation; it does not prove a stall, disconnection at that point, or persistent receipt. Complete PDTF restoration has **not** been physically demonstrated on this P905i. No one should treat the export result as proof of restore capability. Full details are in the [Phase 28–44 restoration report](P905I_DTM_RESTORATION_RESEARCH.md).

## Current status

- **Native SD application recovery:** physically demonstrated, including recovery of the original application inventory from the complete Phase 46 `contents2` set. This is the primary demonstrated P905i application recovery method.
- **Offline HelloWorld installation and execution:** demonstrated once on this P905i through native SD restoration and unmodified stock JAM processing. See the [system reference](firmware-analysis/IAPPLI_APPLICATION_SYSTEM.md) and [Phase 88 chronology](firmware-analysis/PHASE88_HELLOWORLD_SUCCESS.md). Repeatability on other devices or firmware revisions is unverified.
- **DTM/PDTF export:** one complete host-validated export. **Complete DTM/PDTF restoration:** unverified; two restore attempts stopped reproducibly. Yuu advised against routine use; emergency-recovery value remains untested.
- **Complete firmware recovery:** not demonstrated by contents2 recovery or by the incomplete DTM/PDTF attempts. No full firmware restore has been performed.
- **Native Linux execution:** no deployment route for an independently produced native application has been verified. The stock IPL emulator intentionally stops at the first unsupported MMIO read (`0xd41901e4`) rather than guessing a value.
- **QEMU:** QEMU 10.0.13 additions provide the strict `p905i` reference machine and separate experimental labs. USB, UART, GPIO, and framebuffer lab behavior is synthetic or evidence-bounded; they do not emulate the complete stock handset/JAM environment.
- **USB and display:** the host USB transport and synthetic USB/IP/VHCI integration are frozen baselines. The ARMv6 clock renderer produces deterministic framebuffer output but does not use a verified P905i RTC, timer, or LCD driver path.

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

Research began with controlled ToruCa/card-content specimens to determine how the P905i browser handles `application/x-jam`, local URLs, and ordinary links. Those experiments isolated browser prompts and errors but did not demonstrate JAM execution, package retrieval, or local installation. Later firmware and store analysis, native SD experiments, and owner-directed JavaSys recovery work culminated in the Phase 88 HelloWorld result. The earlier microSD move/restore findings remain relevant to existing-app storage, but are not by themselves the demonstrated new-app route.

The project next mapped the i-appli store and JAM lifecycle from recovered firmware, including factory application packages, JavaSys registration/order state, native ADF wrappers, launch paths, and prelinked libraries. Experiments distinguished restoration, file presence, menu registration and execution. The Phase 88 experiment then demonstrated HelloWorld registration and execution on the physical P905i while leaving stock eligibility and trust checks in place. The remaining reports document the single-device scope and unresolved portability details.

Owner-provided firmware captures enabled offline IPL, flash, Linux-kernel, update, USB, and native userspace research. A candidate kernel executable span and its runtime references yielded 325 recovered exports, while the exact payload boundary remains unconfirmed. Recovered evidence also informed a QEMU system-mode board model. The strict board remains fail-stop at unsupported hardware; separate synthetic peripherals and a deterministic ARM clock renderer support isolated development without selecting stock boot paths by guessed register values.

The USB work produced a frozen host transport library and a synthetic USB/IP integration through the Linux VHCI/libusb stack. Physical USB transport observations were limited to documented, non-destructive communication-mode tests. The original flash captures and extracted proprietary binaries remain outside this repository.

A separate stock-firmware backup milestone followed: the upstream tool, unchanged, decoded and validated 1,404 P905i DTM records (72,666,382 bytes) using the CP label `P905i` and its existing regular profile. The exported Java application store matched the reconstructed OneNAND listing by path and size; one ScratchPad differed in content for an unresolved reason. The handset later showed a generic path-write error, whose destination is unknown. This establishes ordinary export capability, not restoration or an offline installation route.

## Evidence conventions

Reports separate: (1) direct binary or filesystem observations, (2) static reverse-engineering interpretations, (3) host emulation, (4) owner-supplied physical observations, and (5) unresolved hypotheses. Emulator peripherals are not physical-hardware claims unless the report explicitly cites corroborating register evidence. Negative results and uncertainty are intentionally retained. See `firmware-analysis/CHECKPOINT.md` for the latest checkpoint and links to the focused reports.

## Contents

- `firmware-analysis/` — IPL, flash, Linux kernel, USB, display/hinge, RTC/timer, native application, JAM and i-appli lifecycle research, including the [MoapLTool compatibility report](firmware-analysis/MOAPLTOOL_COMPATIBILITY.md).
- `examples/helloworld/` — source-level reconstruction of the small DoJa program used to verify physical execution; the original Java source was not retained.
- `tools/native_adf_layout.py` — offline inspector/builder for the documented native ADF wrapper fields; it does not install apps or supply trust or binding data.
- [P905i i-appli application-system reference](firmware-analysis/IAPPLI_APPLICATION_SYSTEM.md) — consolidated architecture, storage formats, management lifecycle and evidence limits.
- [Phase 88 HelloWorld success and chronology](firmware-analysis/PHASE88_HELLOWORLD_SUCCESS.md) — physical result, earlier failed attempts, owner intervention and causal limits.
- [Native SD restore research](SD_RESTORE_RESEARCH.md) and [card restore summary](SD_CARD_RESTORE_SUMMARY.md) — native restore path, Path_List behavior and recovery evidence.
- [DTM/PDTF restoration research](P905I_DTM_RESTORATION_RESEARCH.md) — historical export/restore analysis; complete P905i restoration remains unverified.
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

- Reproducing and independently verifying the Phase 88 method on additional P905i handsets or firmware revisions.
- Documenting the remaining unknown ADF, SDF and INF fields where they affect compatibility.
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
