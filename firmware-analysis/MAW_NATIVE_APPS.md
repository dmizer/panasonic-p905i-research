# P905i native application environment

The recovered firmware uses **MAW to bring up the graphical environment and WM to register, launch and supervise native applications**. WM has an implemented preference for a registration table on internal OneNAND, with a NOR fallback. This is a stock launch mechanism. How a legitimate maintenance or development workflow would provision the internal table and executable is unresolved. The handset was disconnected throughout this pass.

## Architecture

```mermaid
flowchart TD
    Init["Stock init and /etc/mawexec"] --> MAW["maw"]
    MAW --> RC["mawrc and mawrc2"]
    RC --> Services["MSB initialization and platform services"]
    RC --> Xinit["xinit and xinitrc"]
    Xinit --> X["Xfbdev and framebuffer"]
    Xinit --> WM["wm and native lifecycle"]
    State["libmaw shared platform state"] --> WM
    Tables["Internal /home/etc table or NOR fallback"] --> WM
    WM -->|fork and execl| Apps["Registered native ELF processes"]
    Apps <-->|APC and MSB| WM
    Apps -->|X11 toolkit and drawing| X
```

### Startup and dependencies

- **Stock configuration and static code.** The effective boot scripts declare `/etc/rc` as `sysinit` and `/etc/mawexec` as `sysreboot`. The latter sources `/etc/profile` and executes `maw`. At ELF VA `0x15f90`, MAW calls `system` with `mawstnrc` if the low halfword of the function argument is 1 and `mawrc` otherwise. Both scripts are under `/usr/local/etc/maw/`. That script starts logging and platform services and runs `msbinit`. The graphical branch at `0xccec` calls `system` on `mawrc2`, which starts `atint`, `omtm` and `xinit` with Xfbdev. The X client script runs `fep`, then executes `/usr/local/bin/wm`. The reduced `mawstnrc` starts logging and several platform services. The conditions that produce selector value 1 at this callsite remain open. [Stock startup and framebuffer trace](STOCK_VT.md)
- **ELF metadata.** MAW requests `/lib/ld-linux.so.2` and imports the stock libc, POSIX time, pthread, state, resource, message tracing and platform libraries. Its direct dependencies include `libmaw.so`, `libstatelib.so`, `libres.so`, `libentry.so`, `libsyserrlib.so`, `libomtr.so`, `libasn1.so` and `libdtvtuner.so`. WM's direct imports include GTK/GDK 1.2, X11 libraries, `libapc.so`, `libmsb.so`, `libmsbgtk.so`, `libmaw.so` and the stock `libacc_*` components. The database retains the enumerated `DT_NEEDED` entries.
- **Mode selection.** WM calls through PLT `0x11670` at `0x351e8`. GOT `0xb4ee0` resolves to `libmaw.so:0x419aa42c`. That wrapper selects offset `0x70` from a shared state block attached via `shmget` and `shmat` (the stock libc targets are `0x412be9d0` and `0x412bea74`). The wrapper returns 5 on the shown attachment failure path. WM passes the returned value to the table parser at `0x35200` and retries once with literal 5 at `0x35210` if parsing fails. The writer of the mode field and the value selected during a retail boot remain unverified.

### Discovery and registration

WM parser `0x32c58` formats **`/home/etc/wm_%d.cnf`** and calls `__xstat`. The primary format string is at VA `0x5d95c` (GOT `0xb5100`). Any nonzero stat result makes it construct **`/usr/local/etc/wm/wm_<mode>.cnf`** from the prefix and suffix at `0x5653c` and `0x56554`. Both paths converge on `fopen(..., "r")` at `0x32cd4`. A primary table that exists but fails parsing goes to the caller's mode-5 retry path. The branch examined does not retry the NOR copy of the same mode purely because parsing failed.

The main NOR Cramfs inode for `/home/etc` is a symlink whose target bytes are `/mnt/data/home/etc`. Stock fstab maps `/mnt/data` to the internal RFS volume on `/dev/stl0/4`. The recovered RFS listing includes `home/etc`, with files such as `wresolv.cnf`, but it lists no `wm_*.cnf` override. Coverage is limited by missing OneNAND sectors and inconsistent FAT copies. The traced loader does not check a card directory and no stock control that creates the override was established.

The preserved NOR files carry EUC-JP comments and ASCII records. `wm_0.cnf` is 1,395 bytes of documentation, `wm_1.cnf` is a genuine zero-length inode, and `wm_5.cnf` is 4,993 bytes with 81 active rows, including 80 absolute executable paths under `/usr/local/bin` and one `-` placeholder. The format is:

```text
application flags (binary text):executable path:task group:max instances:application ID
```

The comments describe resident, multi-instance, default, idle, menu, power-event and ACC attributes. Code at `0x32d10` reads bounded lines and `0x33250` classifies comments and empty lines. The parser checks four delimiters, parses flags in base 2 with libc `__strtoll_internal` and IDs in decimal, bounds instances, and copies the executable field to offset `0x70` of a `0xb0`-byte runtime record. Other observed fields include IDs at `0x3c` and `0x40`, flags at `0x60`, and status at `0x82`. Mode 5 also calls `libres.so:0x4160536c` (Thumb) with resource ID `0x098a` and processes a bitmap and check byte. The backing resource and mismatch consequences beyond the immediate branch need a narrower trace. The database indexes the source rows, including leading zeros and the placeholder. It does not equate every row with a successfully admitted process.

Other retained files include `cont1/wmpm/wmdevc.dat`, `wmchkpt.dat`, and the OneNAND Cramfs `wmpm/dvcttmpl.dat` and `priv.dat`. These are filename-level leads. No link from them to the traced executable registry is established. Raw tables and checksums (referenced artifact excluded from this release) · Parser decompilation (referenced artifact excluded from this release)

### Lifecycle and IPC

| Evidence | Behavior |
| --- | --- |
| WM `0x31558`, `0x31bd0`, `0x324d0` | Loads the registration record's path at offset `0x70` and passes it to the process launcher. The paths are used as executable names, with no shell expansion at this boundary. |
| WM `0x31654`, `0x31694`, `0x31770`, `0x317a0` | Forks and calls stock libc `execl` in the child with the registered path and formatted arguments. The parent records the PID. Child-side failure has a separate reporting path. |
| WM `0x31a04`, `0x32060`, `0x320ac` | Reaps children with `waitpid`, finds bookkeeping records by PID and implements a conditional termination escalation. |
| `libmsb.so:0x4193c220`, `0x4193c270`, `0x4193c4a0`, `0x4193c554` | Creates and binds an AF_UNIX datagram socket, then uses `sendto` and `recvfrom`. WM also calls `recvfrom` at `0x32928` and `0x329a8`. |
| `libmsb.so:0x4193d240` | Opens the literal `/proc/` during a process-related scan. This scan supplies no evidence of filesystem application discovery. |
| `libapc.so` dependency and string evidence | Links MSB and contains lifecycle request labels including `APC_START_ACTIVE`, `APC_START_INACTIVE`, `APC_START_APL_FUNCTION` and `APC_IDLE_END_NOWAIT`. Exact message field layouts and sender checks are unverified. |

The WM launcher is separate from drawing through X11. The stock native client ABI has chipset-era ARM binaries, prelinked libraries and vendor IPC alongside X11 and GTK. There is no verified third-party native SDK or public MAW registration interface in the material examined. NOR also contains an AV media plugin registry, `/usr/local/etc/av_plugin/AvpiPluginDatabase.txt`, listing stock library names and factory symbols. That manifest is a separate extension surface for a media subsystem. Its loader and external search paths were outside the traced WM call chain. MSB decompilation (referenced artifact excluded from this release) · Ghidra imports (referenced artifact excluded from this release)

### Removable storage and deployment candidates

Stock app ID **1800** is the internal native executable `/usr/local/bin/wmui_sdpim`, which links APC/MSB. The handset's ability to open user data from microSD is already observed. The registered SD-facing executable and both traced WM table paths are internal. No stock step that imports a native registration table, ELF, shared object, or MAW UI resource from the card was identified. Runtime readers below the application and media-plugin layers were only sampled.

| Candidate | Evidence and feasibility | Risk and repeatability |
| --- | --- | --- |
| Stock internal WM table | Strongest. Lookup and launch are implemented. Availability of a legitimate stock writer for the OneNAND path, the executable source, and mode-5 metadata remain open. | Host parser experiment is reversible. Persisting changes could break startup or application management. Repeatable development depends on a verified way to stage and undo changes. |
| Native APC/MSB client | Existing applications link the client libraries. IPC supplies a lifecycle integration path once a compatible process is running. No independent process staging path is established. | Useful for compatibility testing on the host. Insufficient on its own for deploying a new executable. |
| AV media factory module | NOR contains a stock plugin manifest and matching factory libraries. A supported external module source or independent GUI application route is unverified. | A subsystem-specific lead with lower relevance than the WM table. |
| microSD native import | User-content viewing is established. This pass found no card path in the WM table lookup or card-driven code discovery. | Ordinary card viewing is low-risk. No runnable native candidate can presently be staged through it on the available evidence. |

## Host QEMU result

Recovered stock `ld-2.3.2.so` under `qemu-arm 10.0.13 -cpu arm1136` returned 0 for both `--verify` and `--list` on **MAW and WM**. WM initially failed dependency resolution in the reduced fixture. The completed fixture added `libav_ec_sec.so` and `libsclam.so` from the secondary NOR Cramfs at `0x07a00000`. The listing reported 20 library mappings for MAW and 88 for WM. These tests entered only the dynamic loader's inspection modes. MAW startup, WM parser/lifecycle, the X server, and hardware I/O were not exercised. The fixture co-locates recovered libraries under `/lib` and uses Bubblewrap read-only bindings and a seccomp socket filter. This validates the dependency graph in the fixture. Exact device mount order, original paths and runtime initialization remain separate questions.

The retained traces, exit codes, member provenance and fixture hashes are in derived/maw-analysis (referenced artifact excluded from this release). The primary Cramfs library source manifest lists staged dependencies. The pre-existing BusyBox fixture supplied the loader and libc from the retained handoff ELFs, and the fixture checksum list records the actual bytes used. A replay with a separately staged, checksum-verified fixture uses:

```bash
timeout 12s bwrap --unshare-user --unshare-pid --unshare-ipc --unshare-uts \
  --clearenv --new-session --die-with-parent \
  --ro-bind "$fixture/bin" /bin --ro-bind "$fixture/lib" /lib \
  --ro-bind /usr/bin/qemu-arm /qemu-arm --dev /dev --chdir / \
  --seccomp 3 -- /qemu-arm -cpu arm1136 -strace \
  /lib/ld-2.3.2.so --list /bin/wm 3<"$fixture/syscalls.bpf"
```

Use `--verify` for the format check and `/bin/maw` for MAW. No native graphical application was tested on the handset during this pass.

## Isolated mode-5 parser test

The parser investigation is closed. The checked stock input, replay, traces and snapshots are preserved below.

The byte-identical 4,993-byte NOR `wm_5.cnf` was mounted read-only at each lookup path in QEMU user mode on ARM1136. The fixture used the verified stock WM and prelinked libraries from the prior loader test. The temporary executable changes only the ELF entry point and extends the executable segment into unused padding for a small entry stub. The stock loader runs its initializers and the stub calls `wm:0x32c58` with mode 5, captures the parser return and one record, and exits. The parser and resource library instructions were unchanged. The normal WM entry, launch helper `0x31654`, and child process creation were not reached. Bubblewrap isolated the fixture's IPC and mounts, and seccomp disabled sockets.

| Fixture | Primary stat | Opened read-only | Parser return | Published process records |
| --- | --- | --- | --- | --- |
| Internal path only | Success | `/home/etc/wm_5.cnf` | 0 | 86 |
| NOR fallback only | ENOENT | `/usr/local/etc/wm/wm_5.cnf` | 0 | 86 |
| Both paths | Success | `/home/etc/wm_5.cnf` | 0 | 86 |

Each run read 4,096 + 897 bytes and reached EOF. The 86 process entries match the sum of the instance counts in the 81 source rows. The captured record for ID **1800** at VA `0xbf224` had ID 1800 at offsets `0x3c` and `0x40`, flags 0 at `0x60`, path pointer to `/usr/local/bin/wmui_sdpim` at `0x70`, status 1 at `0x82`, and task group 6 at `0xaf`. This is an in-memory registration record and the process was not launched.

### Resource 0x098a

The same resource branches ran in all three fixtures. At `0x33170` before opening the table, WM requested operation 1 for ID `0x098a`. After parsing, the comparison at `0x32db4` led to operations 0 at `0x32dc8` and `0x32dec`. Static code shows that these calls pass the bitmap and then its updated check byte. The selected resource wrapper at `libres.so:0x4160536c` dispatches through Thumb `0x4160a260` and supplies zero to WM after the call. The lower routines **did not report success** in the host fixture. Before their epilogues, operation 1 at `0x415fc804` and both operation 0 calls at `0x415fcc0a` held `-17` (`0xffffffef`) in R0. GNU Thumb disassembly traces that value to the provider's range-check failure branches at `0x415fc822` and `0x415fcc20`. The traces also contain failed initializer opens of `/dev/mtdnvm0`.

The wrapper's return behavior allowed the original table to register in the fixture. The test verifies the resource calls and the resulting parser admission under those conditions. The resource data, persistence, and behavior with the full retail boot resource environment remain unverified. No resource provider or return values were mocked. Ghidra callsites (referenced artifact excluded from this release) · Replay results and artifact checksums (referenced artifact excluded from this release)

To replay with the existing dependency fixture, supply its directory and a fresh output directory:

```bash
python3 -B firmware-analysis/derived/maw-parser/replay.py "$fixture" "$output"
```

The replay verifies all staged binary and library hashes before creating its temporary executable, and checks the resulting resource calls, lookup paths, record fields and absence of child launch. The original table hash is in the input manifest (referenced artifact excluded from this release).

## Internal table provenance

**WM is a confirmed reader. A stock creator or maintainer of the alternate WM table remains unidentified.** The traced WM parser uses `__xstat` and `fopen("r")` for the table. The separate resource operations do not open or modify the table. The root Cramfs symlink and fstab put its preferred path on the internal RFS volume. The following checks narrowed the possible producers.

| Component or image | Evidence |
| --- | --- |
| Stock storage initialization | `/etc/rc:25–37` mounts internal volumes, sources `/etc/init.d/nand.sh`, then runs `nn_check` and `nn_sync`. On first creation, `nand.sh:65–67` makes `/mnt/data/home/etc` and copies only `wresolv.cnf` into it. The script also stages an internal `preinsta/wmpm` symlink used by other WM-related data, with no WM registration table copy. The two `nn_*` binaries reference `/mnt/data/nvm`. A literal check found no WM table reference in either. |
| Recovered OneNAND | Both the unpadded and padded partition `0b` listings show `home/etc/wresolv.cnf`, `cyclog.cnf`, and `debugwm.dat`. No `wm_<mode>.cnf` appears in the retained `0a`, `0b`, or OneNAND Cramfs listings. The corresponding mode 0, 1 and 5 tables appear only in the main NOR Cramfs. The `0b` reconstruction has 348 missing sectors within its represented range and differing FAT copies. This is a file listing result with incomplete coverage. |
| `debugwm` maintenance utility | Its literal `/home/etc/debugwm.dat` (VA `0xb400`, GOT slot `0x142ec`) reaches `open(O_RDONLY)` at `0x9398`. On failure it tries `symlink` at `0xb014` with source `/usr/etc/bin/debugwm.dat` (VA `0xb87c`, GOT `0x143f8`) and then retries the diagnostic path at `0xb020`. The prelinked symlink target is stock libc `0x412c4a70`. The 24-byte RFS member at this path was recovered with SHA-256 `234e53d811158635fc580addfa78ec3cdfce13694dbcd3b5e5fa825ab3ec4512`. This utility has an implemented way to populate a different file in the same directory. No link from those callsites to the WM table was found. |
| Earlier PMF inspection | Exact-path and table-name checks on `mui_pmf_upd`, `libpmf.so`, `libpmf_abs.so`, `libpmf_abs_rom.so`, and `libpmf_eng.so` returned no direct reference. The separately invoked `ipploader` uses the fixed input `/usr/local/bin/ipp/ipp.rx` in `/home/rc2:80` and contains a `/dev/mem` path. No WM table reference was found there. The [update follow-up](STOCK_FIRMWARE_UPDATE.md) identifies PMF as the scanner updater and ADL as the system updater. The original literal checks did not cover a genuine system package. |

The distinction matters for the factory-service, regional, and ordinary-management hypotheses. The adjacent diagnostic file shows that a maintenance utility uses the directory, and its NOR `.jp` companion is a diagnostic data variant. Neither establishes a role for the WM table. The recovered startup script provisions the directory but does not seed the table. No update payload containing the table, documented servicing procedure for it, or ordinary application-management caller that writes it was identified. The alternative lookup is implemented, but its intended producer and a supported configuration deployment mechanism remain open. Maintenance member hashes (referenced artifact excluded from this release) · [OneNAND coverage](README.md#acquisition-and-integrity) · [Preserved carrier update evidence](NATIVE_DEPLOYMENT.md#deployment-and-programming-evidence)

**Next deployment evidence:** Inspect an intact P905i update or service payload manifest, if one becomes available, for the table and its destination mapping. The separately traced ADL and AIRDELTA components supersede the earlier PMF firmware attribution. [Stock firmware update trace](STOCK_FIRMWARE_UPDATE.md) Another mode-5 parser run with the same table would provide no additional provenance. No handset deployment action is justified by this host test alone.
