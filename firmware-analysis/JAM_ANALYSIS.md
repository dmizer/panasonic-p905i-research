# P905i JAM and application storage

This pass inspected private working images and the saved microSD snapshots. No hardware was accessed. The package chosen for an eventual installation test is the existing HelloWorld build.

## Installed store

The first FAT copy in reconstructed XSR2 partition `0b` yielded the following tree. The firmware refers to the app store as `/home/moapl/contents2/javaap` in `libjamlib.so`, while the recovered filesystem lists `cont2/javaap`. The exact runtime alias has not been traced. Slot and metadata correlation (referenced artifact excluded from this release)

| Entry | Observed contents and apparent purpose |
|---|---|
| `adf/<slot>` | 14 binary-wrapped application descriptors with readable ADF key/value fields. Their prefixes and metadata are distinct from the factory text JAM. |
| `jar/<slot>` | 14 runnable-format Java archives. Every ADF's `AppSize` matches its JAR byte count, every `AppClass` names an existing class member, and every ZIP member passed its CRC. Execution was not tested during this pass. |
| `sp/<slot>` | 13 app-specific scratchpad files. Slot 0 has 409,600 bytes, matching its ADF `SPsize`. |
| `sdf/<slot>` | 11 supplemental per-app objects. Factory SDF is text and can contain `PackageURL`. Installed samples have binary headers. Exact field definitions and when JAM requires the file remain open. |
| `cert/` | Present and empty in the captured directory. Firmware path and name point to certificate storage. Its use was not traced. |
| `entry` | 18,000-byte binary. `libjamlib.so` has an `entry` literal and `jam_app` has entry-count and entry-sort diagnostic names. This is a candidate registration index. Record format and authority remain unverified. |
| `javasys` | 231,924-byte binary. `jam_app` has named getters and setters for JavaSysInfo state. The persistent layout and update rules remain open. |
| `javaadl` | One byte, `01`. Meaning unverified. |
| `javaexe` | 4,620-byte binary. `libjamlib.so` contains its full runtime path. Exact execution-state semantics remain open. |

Slots observed are 0–7, 9–10, and 12–15. A 512-byte coverage bitmap from the same XSR2 reconstruction was checked over the root, `cont2`, `javaap`, its five subdirectories, and all 56 listed files. No checked directory, first-FAT link, or file-content sector fell in a reconstructed hole or the padded tail. The FAT mirrors disagree on links, including those traversed here. These findings use the first FAT plus the ADF/JAR and CRC cross-checks. Deleted records, filesystem-wide completeness, and differences that could require RFS replay are outside this result. Sector coverage per path (referenced artifact excluded from this release) · Coverage bitmap checksums (referenced artifact excluded from this release)

## Factory, installed, and microSD copy

The [factory provisioning trace](FACTORY_PROVISIONING.md) identifies the retail startup caller, the NOR source links, and the routines that build the native wrappers. It also checks HelloWorld against the observed reader limits.

The NOR factory tree has 13 numbered JAR/JAM pairs. Its companion extensions include `.inf` for factory metadata, `.scr` for initial scratchpad content, and `.sdf`. Comparing by `AppClass`, 11 factory JARs were byte-identical to an installed JAR. Factory slot 0 and installed slot 0 share class `dcmxdefault.A` but have different JAR lengths, 119,858 and 114,347 bytes. This shows that a factory descriptor cannot always stand in for the installed metadata. Factory slot 8's main class was absent from the recovered installed ADFs.

The same app exists in all three representations:

| Representation | Puyo evidence |
|---|---|
| Factory | `usr/local/share/javaap/11.jam` declares `P905ipuyo_col1` and 990,551 JAR bytes. `11.jar` is byte-identical to installed `jar/15`. |
| Installed | Slot 15 names `[user application title omitted]`; ADF 2,892 bytes, JAR 990,551, ScratchPad 2,048, SDF 212. |
| Moved on microSD | The same title is readable in the 997,547-byte SB1 header. Neither the whole installed components nor any of their first 64 bytes occur as a contiguous match in the SB1. These observations fit the documented packaged, encrypted move format. They leave its exact transformation and protected records unresolved. The original handset restored this SB1 and launched the app. |

Factory Cramfs inventory (referenced artifact excluded from this release) · Installed slot correlation (referenced artifact excluded from this release) · [Handset move and restore evidence](../IAPPLI_MOVE_20261127.md)

## JAM binaries and workflow evidence

The Cramfs entries for selected executables use 4 KiB aligned **direct page start pointers** in directory inode data. The first pointer targets ELF magic, and following pointers can jump or reuse a zero-filled page. Concatenating those pages and truncating to the inode length yields ELF files whose headers, program sections, dynamic dependencies and ARM code parse with standard tools. This explains why treating the pointers as ordinary compressed-block boundaries failed for these files. Other Cramfs entries, such as the factory JAR, still use zlib blocks. [Selective extractor](extract_nor_elf.py) · Recovered ELF hashes (referenced artifact excluded from this release)

| Component | Verified offline |
|---|---|
| `jam_app` | Stripped ARM little-endian ELF32 executable, entry `0x15060`, interpreter `/lib/ld-linux.so.2`. Dynamic dependencies include `libjamlib.so`, `libjamutil.so`, `libentry.so`, `libjcl.so`, `libjsl.so`, `libbrwapi.so`, `libhttpif.so`, and `libsslhttp.so`. |
| `libjamlib.so` | ARM ELF32 library with HTTP/SSL event names, application file paths and app-list fields. The `adf/`, `jar/`, `sdf/`, `sp/`, and `cert/` path strings are at file offsets `0x22348–0x223d8`. |
| `libjamutil.so` | ARM ELF32 library with ADF key literals and `_jblend_*` symbols. Evidence for JBlend-related code. Precise VM build remains unverified. |
| `libsdfil.so` | ARM ELF32 library with a `/dev/sdf` literal. Its exact role in the app move workflow remains unverified. |
| `browser` | ARM ELF32 executable. Thumb code at `0x77f08` loads the `application/x-jam` MIME literal via the pool at `0x77f5c` and branches on the matching helper's result. Full browser-to-JAM dispatch remains to be traced. |

The JAM download state includes source URL, ADF URL, JAR URL, and UIM fields in named diagnostic strings. At `0x26d00` code reads the inferred ADF request URL field, then compares its prefix against `https://`. A separate helper starting near `0x27244` recognizes the HTTP and HTTPS prefixes and returns zero when neither matches. These are active scheme checks, not only strings. The registration-index writer and download commit path remain unresolved after the targeted trace; see [JAM registration-index writer and callers](JAM_REGISTRATION_TRACE.md). No local-file writer route was established. ARM and Thumb snippets (referenced artifact excluded from this release) · [Browser installation research](../BROWSER_INSTALL_HANDOFF.md)

**Historical status (before 2026-12-06): fresh offline installation was unverified.** The handset's earlier microSD move and restore concerned an existing registered app. Later Phase 88 work physically installed and launched project-authored HelloWorld on this P905i through native SD restoration and stock JavaSys reconstruction. See the [consolidated application-system reference](IAPPLI_APPLICATION_SYSTEM.md) and [Phase 88 chronology](PHASE88_HELLOWORLD_SUCCESS.md). The one-device result does not validate later-model sideloader assumptions or universal compatibility. [Datalink research](../DATALINK_PROFILE_TRACE.md) · [SD restore research](../SD_RESTORE_RESEARCH.md) · [Later-model sideloading](../SIDELOADING_RESEARCH.md)

## HelloWorld compatibility

`LOCAL.JAM` contains the required DoJa descriptor fields. Its relative `PackageURL` names `HELLO.JAR`, the declared 726-byte size matches, and the ZIP CRCs pass. The declared `AppClass` matches `HelloWorld.class`. Both classes use version 46.0. The entry point inherits `com.nttdocomo.ui.IApplication` and uses `Display.setCurrent(Frame)`. The canvas inherits `Canvas` and draws through `Graphics.drawString(String,int,int)`. Its constant pool shows no network, scratchpad, FeliCa, or optional API references. The requirements are compatible with the preserved DoJa 5.1 reference. **Handset verification and registration were pending at the time of this original analysis; Phase 88 later confirmed menu registration, launch, and expected output on the tested P905i.**

HelloWorld has a distribution JAR and textual JAM, which correspond in form to the factory package's two core files. The installed slots also have native ADF wrappers and manager state, and the moved sample is an SB1 with a separate index. This historical pass prepared no fabricated registration record or card package. The later physical Phase 88 test used a stock-compatible outer wrapper, complete restore list and stock JavaSys reconstruction; it left eligibility and trust checks intact. [HelloWorld files and provenance](../toruca-reference/local-adf-test/README.md#specimen-and-payload)

## Phase 88 update (2026-12-06)

The prior statement that handset verification and registration remained pending is historical. The owner later confirmed the physical HelloWorld menu entry, launch, and expected display. The source example is labeled as a reconstruction because the original `.java` was not retained. See [Phase 88](PHASE88_HELLOWORLD_SUCCESS.md).
