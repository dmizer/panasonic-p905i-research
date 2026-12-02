# JAM registration-index writer and caller trace

**Status:** targeted offline Ghidra trace of the existing `jam_app`, `libjamlib.so`, `libjcl.so`, and `libentry.so` programs on 2026-12-02. No handset access, firmware writes, or changes to the original images.

## Result

The 18,000-byte `cont2/javaap/entry` object remains a registration-index candidate, but this pass did **not** identify a confirmed writer for it or a complete call chain that commits a new DoJa application into it. The available static evidence instead separates three similarly named mechanisms:

1. A lowercase `entry` literal in `libjamlib.so` is referenced from a prelinked data-table slot and is adjacent to a pointer to `FUN_49fdac50`. The handler decompiles as a typed event/transfer dispatcher; it does not open, write, rename, or unlink the app-store index. The table association is consistent with an event key, not proof of a filename writer.
2. `libjcl.so` has a factory provisioning path that writes numbered ADF/JAR/ScratchPad/SDF component files from bundled preinstall files. The recovered path has no identified call to an `entry` writer and no `entry` file-path reference.
3. `libjcl.so` has a distinct `JavaSys` persistence path used after a two-record ordering swap. That operation persists application-list ordering/state; the called routine does not establish a write to lowercase `entry` or fresh-app registration.

Consequently, the static trace does not establish that the identified `entry` token is the disk object `cont2/javaap/entry`, nor whether the index is written by an unresolved prelinked service, a different native component, or a path not represented by a literal in these four ELFs.

## Evidence

### `libjamlib.so`

- The full application-store path strings in this ELF include `/home/moapl/contents2/javaap/JavaExe`, `/adf/`, `/jar/`, `/sdf/`, `/sp/`, `/cert/`, and `JavaMgr`. There is a separate lowercase `entry` literal at VA `0x49ff2874`.
- Ghidra found a data reference to that string from `0x49ffb930`. The adjacent GOT/data word at `0x49ffb934` contains `0x49fdac50`, the entry of `FUN_49fdac50`. This is a table-like association inferred from adjacent prelinked data; its exact record type is not recovered.
- `FUN_49fdac50` accepts an event-kind value and a structured payload. Its switch handles values 1–13, invokes callback/queue helpers, and has a data-chunk branch (`case 3`) that passes through `FUN_49fdb250`. It finishes through callback/event helpers. The decompilation has no visible filesystem open/write/rename/unlink operation and does not reference the full `.../entry` path.
- No ordinary code xref from the lowercase string to a writer was recovered. `jam_app`'s separate string `entry` at VA `0x000d8491` also has no code xref in the current Ghidra analysis. Names such as `jam_tab_setEntryCnt` and `jam_tab_setEntrySortTbl` are UI/table-state names; by themselves they are not evidence that those APIs serialize the disk index.

### `libjcl.so`

- `FUN_48025168` is the previously traced factory importer. It scans numbered preinstall package slots and emits numbered `adf/<slot>`, `jar/<slot>`, `sp/<slot>`, and `sdf/<slot>` files using file helper calls. The known startup callback reaches it after the app-store existence check fails. The importer trace shows no lowercase `entry` path or call to the `libjamlib` event handler. This confirms component provisioning, not registration-index commit.
- `FUN_4801e8a0` is reached through thunk `0x4801dc0c`. It opens the `/home/moapl/contents2/javaap/JavaSys` manager file through unresolved/prelinked helper calls and performs record reads/writes over the 100-slot range. Its identified direct code caller is `FUN_4802285c` at `0x48022990`.
- `FUN_4802285c` swaps two `0x1c`-byte records in a caller-supplied application-list structure, then invokes `FUN_4801e8a0` to persist the resulting ordering/state. This is a confirmed application-list persistence caller, not a fresh registration writer. The external file helper implementations remain unresolved in the ELF.
- The ELF contains other manager paths (`JavaExe`, `JavaAdl`, `JavaCom`) and per-slot component templates. Their existence does not identify the `entry` writer. A standalone lowercase `entry` string at `0x480189d0` has no code reference in the current analysis; no claim is made about its runtime use.
- `libentry.so` contains the differently capitalized path `/home/moapl/contents2/javaap/Entry`. Ghidra found no code xref to that path string in this pass. It is not evidence that it writes the lowercase `entry` object.

### Caller classification

| Operation | Caller evidence | What it establishes |
|---|---|---|
| Factory seeding | `jam_app` startup's failed store check dispatches to `libjcl.so:0x48025168` (from the preserved factory trace) | Writes bundled per-slot component files; no index update established. |
| Application-list reorder persistence | `FUN_4802285c` calls the `FUN_4801e8a0` JavaSys writer after swapping two records | Persists ordering/state, not evidence of app creation. |
| Lowercase `entry` dispatch | Prelinked data slot points to `"entry"`, adjacent to callback pointer `FUN_49fdac50` | Event/transfer dispatch is likely; not an index writer. |
| Network installation commit | Browser/JAM HTTP(S) branches reach lower retrieval helpers; external prelinked calls and the commit continuation remain unresolved | No file/index writer caller chain established. |
| microSD restoration | Handset-generated SB1/TKM round-trip is documented separately | Restores a pre-existing authorized app; no connection to this writer was found. |

## Confidence and boundary

- **High confidence:** the matched `FUN_4802285c` → `FUN_4801e8a0` path persists a record reorder through `JavaSys`; the factory importer writes the listed per-slot component files; `FUN_49fdac50` is not itself a visible local file writer.
- **Moderate confidence:** the lowercase `entry` data reference is part of an event-dispatch table rather than the disk index, based on the adjacent callback pointer and callback-style decompilation. The table's exact structure remains inferred.
- **Unresolved:** the true lowercase disk-index reader/writer, record schema and mutation rules; whether network install invokes an opaque helper that commits it; whether a restore or another native manager writes it; and whether a supported local caller exists.

This is a bounded trace, not proof that no writer exists anywhere in the firmware. The inspected binaries use prelinked/indirect external helper calls, and Ghidra does not recover every call target. No new offline installation avenue was found. The immediate feasibility assessment remains unchanged: no supported fresh offline DoJa registration path is verified.

## Reproduction

The persistent scripts are `ghidra-headless/JamRegistrationTrace.java` and `ghidra-headless/DecompileAddresses.java`. They were run with Ghidra 12.2 against the existing `P905iELF` project and `-noanalysis` on `libjamlib.so`, `libjcl.so`, `libentry.so`, and `jam_app`. The targeted `libjcl` addresses were `0x4801dc0c`, `0x4801e8a0`, `0x4801ea70`, and `0x48025168`. The Ghidra project was saved by the scripts; no imports or automatic analysis were repeated.

## Prelinked library map and inter-library call resolution (2026-12-02)

This follow-up resolves the major previously opaque calls used by the existing JAM and JavaSys traces. It reads the recovered Cramfs ELF files and uses the already analyzed `P905iELF` Ghidra project. Original NOR/OneNAND images and handset state were not changed.

### Reusable artifacts

- [JAM_LIBRARY_ADDRESS_MAP.tsv](derived/jam-library-analysis/JAM_LIBRARY_ADDRESS_MAP.tsv) records each recovered dependency's SONAME, ELF type, entry point, executable and load ranges, prelink flag, direct dependencies, dynamic-function count, standard relocation count, GNU prelink conflict-record count, and SHA-256.
- [JAM_PRELINKED_CALL_RESOLUTION.tsv](derived/jam-library-analysis/JAM_PRELINKED_CALL_RESOLUTION.tsv) maps traced fixed call targets to the ELF whose executable segment contains each target, then resolves an exact or containing dynamic `FUNC` symbol when available.
- [jam_prelink_inventory.py](jam_prelink_inventory.py) regenerates both inventories offline. `python3 firmware-analysis/jam_prelink_inventory.py --extract-providers` additionally preserves the small set of provider ELF copies and their hash manifest (referenced artifact excluded from this release) under `derived/jam-library-analysis/providers/`.
- `libres.so` was imported into the existing Ghidra `P905iELF` project for targeted analysis. The trace confirmed ordinary libc file-operation targets from `libres` wrappers; provider copies are byte-hash checked against the reconstructed filesystem.

### Layout and prelink evidence

The closure rooted at `jam_app`, `libjamlib.so`, `libjcl.so`, `libentry.so`, `libjamutil.so`, and `libjsl.so` contains 134 recovered ELF dependency entries; one NEEDED library, `libav_ec_sec.so`, is absent from the recovered filesystem. The map therefore covers the recovered closure, not every library a complete handset process might load.

The relevant fixed runtime ranges are:

| ELF | Executable range | Writable load range | NEEDED / dynamic evidence |
|---|---|---|---|
| `jam_app` | `0x00008000–0x000be938` | `0x000c6938–0x000d1af8`, `0x000d83b4–0x000de9d8` | ET_EXEC; 7 dynamic FUNC entries; 1,997 GNU conflict records |
| `libjcl.so` | `0x48018000–0x4802eb94` | `0x48037000–0x48037a94` | prelinked; NEEDED `libres.so`, `libelibif.so`, libc, pthread and UI/platform libraries; 2 dynamic FUNC entries (`_init`, `_fini` only) |
| `libjamlib.so` | `0x49fd0000–0x49ff287a` | `0x49ffb000–0x49ffbd84` | prelinked; NEEDED `libelibif.so`, `libres.so`, pthread, libc and browser/platform libraries; 2 dynamic FUNC entries (`_init`, `_fini` only) |
| `libres.so` | `0x415f0000–0x4167bcd8` | `0x41683cd8–0x4168ae84` | prelinked; NEEDED libc; 2 dynamic FUNC entries (`_init`, `_fini` only) |
| `libelibif.so` | `0x41e98000–0x41f642b4` | `0x41f6d000–0x41f76e3c` | prelinked; depends on `libres` and platform libraries; only `_init`/`_fini` dynamic FUNC entries |
| `libc.so.6` | `0x41248000–0x413edfc8` | `0x413f6000–0x413fb838` | SONAME maps to recovered `libc-2.3.2.so`; 1,238 dynamic FUNC entries |
| `libpthread.so.0` | `0x41768000–0x41776954` | `0x4177f000–0x417c1e08` | prelinked; 219 dynamic FUNC entries |

These fixed ranges and `DT_GNU_PRELINKED` metadata explain why calls are visible as fixed-address branches rather than ordinary named undefined-symbol relocations. The map separately records normal dynamic relocation entries and `.gnu.conflict` records: the latter are prelink bookkeeping, not evidence of package authentication. Sparse dynamic exports in `libjcl`, `libjamlib`, `libres`, and `libelibif` mean that many internal cross-library targets can be assigned to a provider ELF/range but cannot be given an exported function name.

### Resolved calls used by the application subsystem

| Caller and target | ELF/symbol resolution | What the evidence supports |
|---|---|---|
| `libjamlib.so: FUN_49fdac50` → `0x4176f1f8`, `0x4176f5ec` | `libpthread.so.0`: `__pthread_mutex_lock`, `__pthread_mutex_unlock` | Event callback/state path uses mutex synchronization. The caller's event semantics remain as documented above. |
| `libjamlib.so: FUN_49fe9518` → `0x41775d70`, `0x417751a0`, `0x41775300` | `libpthread.so.0` dynamic symbols: `__open`, `__write`, `__close` | POSIX file persistence. Ghidra shows this path handling the `cdf_cert` record, allocating/zeroing a buffer, writing the record and closing the descriptor. This is certificate/binding state, not the Java application index. Preserve it; no security behavior was changed. |
| `libjamlib.so: FUN_49fe9518` → `0x4125d2f8`, `0x41265e20`, `0x4125d6c0` | libc: `malloc`, `memset`, `__libc_free` | Buffer handling around the certificate-record operation. |
| `libjamlib.so: FUN_49fe8ecc` → `0x41ec0744`, `0x41ecf284`, `0x41ed7494` | `libelibif.so` executable range; no dynamic function names | The prior Ghidra trace associates these with session/state query, ADF/session validation, and request/session helpers. Provider ownership is confirmed by address; exact callee identities and underlying services remain unresolved. |
| `libjcl.so: FUN_48025168` → libc addresses `0x4127c2e8`, `0x41265f70`, `0x41264a10`, `0x41265e20`, `0x4129e7c8` | `getenv`, `strlen`, `sprintf`, `memset`, `snprintf` | Factory-seed path uses ordinary environment/string/buffer operations. This remains a component-file importer and is not a new registration mechanism. |
| `libjcl.so: FUN_4801e8a0` → `0x4160ba50`, `0x4160bb48`, `0x4160baac`, `0x4160b988`, `0x4160ba08` | `libres.so` executable range; internal names are absent from dynamic symbols | Ghidra shows a path-open helper, handle-based reads/writes, release/close and file-position operations. `FUN_4160ba08` delegates to libc `lseek`. The path and caller establish JavaSys manager-file persistence; these are internal resource/filesystem operations, not public application-management APIs. |
| `libres.so: FUN_4160c2f8` → `0x4125a5f0` | libc: `__open` / `open` | Internal open wrapper translates flags and performs path/handle setup before libc `open`. |
| `libres.so: FUN_4160de5c` → `0x4125a730` | libc: `__read` / `read` | Buffered read loop; it advances buffer and remaining length and retries when `errno == 4` (`EINTR`). |
| `libres.so: FUN_4160dec0` → `0x4125a7d0` | libc: `__write` / `write` | Corresponding buffered write loop, including the same `EINTR` retry pattern. |
| `libres.so: FUN_4160c58c` → `0x412d73d0`, `0x41259504` | libc: `__libc_fsync` / `fsync`, `__errno_location` | Handle finalization includes synchronization/close-state handling and errno propagation. The wrapper does not define a JAM registration transaction. |
| `libres.so: FUN_4160b460` → `0x412bf1a0` | libc: `mkdir` | Path helper first validates the path using internal `libres` predicates, then calls `mkdir`; exact policy/conditions are internal to the helper and are not a registration interface by themselves. |

The exact offsets, resolved provider and symbol string for each traced target are preserved in the TSV rather than duplicated in this narrative. The libc and pthread symbol names are corroborated by their ELF dynamic symbol tables; internal `libres`/`libelibif` functions are intentionally left unnamed where the ELF offers no corresponding export.

### Application-management boundary

Three layers must not be conflated:

1. **Ordinary filesystem/resource operations:** `libres` wraps libc `open/read/write/fsync`-class operations and handle validation. A caller passing `JavaSys` proves file access to that manager file, not a general import interface.
2. **Application metadata persistence:** the previously traced `libjcl` path uses `JavaSys` records to persist application-list ordering/state after a swap. The traced caller is a reorder operation. No call to a verified lowercase `entry` writer or registration commit was found in this chain.
3. **Lifecycle and installation management:** JAM/browser session handling and the factory importer remain separate paths. Factory import writes bundled per-slot ADF/JAR/SP/SDF component files. Browser/JAM download uses the existing HTTP(S)/session path. The preserved DoJa SDK documentation describes creating ADF/JAR/download content and delivering it through the handset browser; the stock application manager exposes user-facing list/order/launch/delete and microSD backup/restore behavior. This analysis identifies no documented local API or supported offline caller that registers a newly authored DoJa application.

The `cdf_cert` write is security/binding data and is not treated as an app-store operation. This investigation neither alters nor proposes bypassing certificate, session, package-integrity, or registration checks. Prelinked call resolution clarifies the library architecture but does not resolve the missing fresh-install index writer or create installation eligibility.

### Confidence and remaining gaps

- **High:** fixed load ranges, SONAME/dependency edges, prelink tags, dynamic symbols, standard relocation counts and artifact hashes come directly from ELF metadata; exact libc/pthread targets agree with dynamic FUNC entries.
- **High:** `libjamlib` mutex and certificate-file calls and the `libres` libc read/write/fsync wrappers follow from call-target addresses plus their caller/decompiler evidence.
- **Moderate:** the names “resource/file wrapper” and “handle finalization” describe internal `libres` call behavior from argument flow and decompilation; these are not Panasonic-exported API names.
- **Unresolved:** the missing `libav_ec_sec.so`; a number of `libelibif`/`libres` internal service routines with no dynamic names; the code/service that commits a fresh app registration index; and any supported local import caller.

### Reproduction

From the project root, run `python3 firmware-analysis/jam_prelink_inventory.py --extract-providers`. The utility reads the reconstructed NOR Cramfs and writes only derived TSVs and hash-checked provider copies. Ghidra evidence came from the existing `P905iELF` project with analysis disabled for targeted address decompilation; no ELF was reimported and no automatic analysis was rerun for this pass. The complete dependency/call output is in the TSV artifacts linked above.
