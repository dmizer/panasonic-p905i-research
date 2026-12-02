# P905i native factory provisioning

The retail firmware contains a factory importer on the normal `jam_app` startup path. It is conditional on a failed lookup of the internal application-store path. The recovered startup configuration connects its source to the NOR factory package tree and its destination to the OneNAND user store. No documented user-facing import or non-destructive installer entry point was found. Disassembly, cross-references and boot configuration (referenced artifact excluded from this release)

## Caller and operating condition

1. `jam_app` ELF entry `0x15060` passes `0x41870` as main to `__libc_start_main` at `0x15084`. Main calls `0x41e04` from `0x4198c` on its initialization path.
2. `0x41e04` reads `HOME`, formats `%s/contents2/javaap`, and calls `__xstat` at `0x41e5c`. A successful lookup returns immediately. A failure calls PLT `0x1305c` at `0x41e70` with argument zero. Prelinked GOT `0xc78e4` resolves that call to `libjcl.so:0x48025168`. An unset `HOME` or an excessive path length also exits before provisioning. The test is on the store path itself. An empty existing directory, missing individual app, or missing app index is a different condition.
3. The importer looks up `HOME` again, prepares the store subdirectories, and walks factory file numbers 0 through 99. At `0x48025424`, failure to open the numbered JAM advances the loop. A successful open leads to the metadata wrapper and the companion-file reads. A word-aligned exact-address scan across 433 direct-page NOR ELF files found the importer address in `jam_app` and in `libjcl.so`'s own GOT. This scan does not exclude callers through indirect tables, compressed firmware members, or other partitions.

This establishes executable code reached during ordinary process startup when the store lookup fails. Creation of the initial store on a fresh data volume fits that condition. The trace does not require a special boot mode or a command from the initial-settings UI. DoCoMo's retail reset documentation, printed p. 354, says that deleted preinstalled iAppli do not return after `端末初期化`. Reset can delete data inside retained factory iAppli. It therefore supplies no documented trigger for repopulating deleted apps or importing a new one. [DoCoMo P905i manual, 端末初期化](https://www.docomo.ne.jp/binary/pdf/support/manual/p905i/P905i_J_18.pdf)

## Source and destination

- The recovered `/etc/profile` sets `HOME=/home/moapl`. The NOR symlink `/home/moapl/preinstall` points to `/mnt/data/preinsta`. The startup script `/etc/rc` mounts the data volumes and sources `/etc/init.d/nand.sh`. Lines 24–26 of that script link `/mnt/data/preinsta/javaap` to `/usr/local/share/javaap`. The reconstructed OneNAND `0b` listing and its 23-byte `preinsta/javaap` link data match that target. The package bytes are in the main NOR Cramfs, including all five slot 11 components.
- The NOR symlink `/home/moapl/contents2` points to `/mnt/data/cont2`. The startup mount table maps `/mnt/data` to the RFS device `/dev/stl0/4`. The reconstructed `0b` volume contains the corresponding `cont2/javaap` tree. The importer formats destination paths for the numbered ADF, JAR, ScratchPad and SDF files in this tree. A NAND link leads to the source package tree. The packages themselves come from NOR in the recovered setup.

Boot and link evidence (referenced artifact excluded from this release) · [Flash inventory and reconstruction limits](README.md#flash-layout-and-filesystem-evidence)

## Package format and host tests

| Component | Native reader or observed comparison |
| --- | --- |
| Numbered `.jam` | `0x480254b0` reads up to 10 KiB into a buffer. The code uses the returned byte count in its internal record and copies the raw descriptor into the wrapped output. In the positive control, all 404 bytes of `11.jam` appear at offset `0x9b8` of installed slot 15's ADF. |
| Numbered `.inf` | The helper at `0x48028604` opens this companion and scans for `#ADFURL`, `#LOCURL` and `#APTYPE`, using the table at `0x48037014`. The tags are matched at line starts and require a space or tab before their value. The function has URL and type defaults if the companion or fields are absent. The factory `#ADFURL` matches the installed ADF source URL at offset `+4`. Factory `#APTYPE` is 1 and the captured installed ADF's first word is 2. Those values describe different snapshots and do not establish when or why the field changed. |
| Numbered `.jar` | The importer formats the source filename from the factory slot number, independent of the distribution JAM's `PackageURL` filename. It reads the JAR into a 1 MiB buffer for copying. Factory slot 11 and installed slot 15 have byte-identical 990,551-byte JARs. |
| Numbered `.scr` and `.sdf` | The importer has separate branches for the initial ScratchPad and supplemental descriptor. The mode reached from `jam_app` attempts the companion reads and has paths that skip absent files. Factory slot 11's ScratchPad is 2,048 zero bytes. The installed one has the same length and contains nonzero bytes. Its installed SDF is a 24-byte header followed by the identical 188-byte factory SDF. |

The matched records establish content identity and show the native wrappers. The importer constructs its initial destination number from the source slot. The current slot 15 match does not show how factory slot 11 came to be registered there. The prior coverage check found no missing sectors in the installed slot 15 file chains used for these comparisons, using the first FAT. Fixture sizes, hashes and comparison results (referenced artifact excluded from this release) · Installed file coverage (referenced artifact excluded from this release)

**HelloWorld passes the checks applicable to its distribution files.** The 130-byte `LOCAL.JAM` decodes as CP932, uses CRLF, and has the five required distribution fields. Its declared 726-byte size and main class match `HELLO.JAR`, whose ZIP entries pass CRC checks. Both inputs fit the native reader's observed byte bounds. The supplied pair uses distribution names and carries no factory INF, SCR or SDF. The INF reader's default path means its absence alone does not prove rejection. Conversely, matching text and JAR formats gives no evidence that HelloWorld would receive a valid native registration or launch. These were host-side checks and a reimplementation of the observed INF token recognition. The ARM importer was not executed.

## Practical assessment

The importer explains how retail firmware can seed a new internal app store from bundled factory content. The established caller only reaches it after a failed lookup of that store, and the established source is the NOR package tree. No supported non-destructive file, USB, or microSD import interface using this routine was identified. In the recovered setup, **factory provisioning is not a practical installation avenue for HelloWorld**. It remains a reference for interpreting native package wrappers. The handset, original images, and registration records were untouched.

Investigation closed for this project. The fixture and parser evidence remain the reference for native app-store records. The [physical-handset testing review](HANDSET_TESTING_HISTORY.md) follows the separate AppTrace and Aplix TCK leads.
