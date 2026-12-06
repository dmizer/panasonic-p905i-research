# Panasonic P905i i-mode / i-appli application system

**Research status:** consolidated from recovered stock-firmware analysis, reconstructed application-store metadata, handset-generated native SD backups, ordinary application moves, and physical restoration experiments through 6 December 2026. This document describes one P905i handset and its recovered firmware generation; it is not a universal Panasonic installer specification.

Phase 88 establishes technical feasibility on the tested handset. It does not establish that DoCoMo or Panasonic documented or endorsed native SD restoration as a developer installation workflow.

## Scope and evidence labels

The project distinguishes direct file/byte observations, static firmware interpretation, host-side validation, physical handset behavior, and inference. Values marked *unknown* remain unknown; descriptive metadata is not interchangeable with trust, binding, or eligibility data. No credentials, protected payloads, commercial application binaries, firmware executables, or raw communication captures are included here.

This reference supersedes early statements in [JAM_ANALYSIS.md](JAM_ANALYSIS.md), [IAPPLI_LIFECYCLE_INVENTORY.md](IAPPLI_LIFECYCLE_INVENTORY.md), and [OFFLINE_INSTALL_ROUTES.md](OFFLINE_INSTALL_ROUTES.md) that said a new offline application had never been installed. Those reports remain useful historical records of what was known at the time. The Phase 88 result is now the first demonstrated P905i installation and launch of a project-authored application through the stock native SD restore and JAM reconstruction path.

## System overview

```mermaid
flowchart TD
  subgraph sources[Application sources]
    NOR[NOR factory preinstall: JAM / INF / JAR / optional SCR and SDF]
    SD[Removable-card OMT_USER tree + Path_List / Link_List]
    Browser[Legacy i-mode browser delivery]
  end
  subgraph store[Internal contents2 Java store]
    ADF[adf/slot: native wrapper + embedded JAM]
    JAR[jar/slot: Java application archive]
    SP[sp/slot: persistent ScratchPad]
    SDF[sdf/slot: conditional auxiliary descriptor state]
    CERT[cert/slot: per-app certificate area]
    JS[JavaSys: count, slot order, per-slot manager rows, CRC]
    ENTRY[entry: shared index-like object; schema/writer unresolved]
    AUX[javaadl / javaexe and other manager state]
  end
  NOR -->|first-store provisioning| ADF
  NOR --> JAR
  NOR --> SP
  NOR --> SDF
  Browser -->|documented delivery path; full commit path opaque| ADF
  Browser --> JAR
  SD -->|OMFn 52/08 file restoration| ADF
  SD --> JAR
  SD --> JS
  ADF -->|CRC recovery scan parses slots 0..99| JS
  JS -->|manager enumeration/order| JAM[JAM / jam_app]
  ADF --> JAM
  JAR -->|selected only after manager/eligibility gates| JAM
  SDF -. conditional branch .-> JAM
  SP -. runtime persistence .-> JAM
  CERT -. separate security state .-> JAM
```

The data-transfer service, JAM inventory, and executable loader are related but separate stages. A file can be present on the microSD, named in the restore list, copied to the internal store, accepted into JavaSys, shown in the menu, and launched; each is a distinct observation. Phase 88 recorded all of these for HelloWorld. Earlier experiments showed that success at one stage does not imply success at the next.

## Native components and responsibilities

| Component | Evidence-supported role | Boundary |
|---|---|---|
| `jam_app` | Retail JAM manager/application process. Uses the DoJa runtime and calls native libraries for parsing, manager state, launch/update operations and event handling. | Not a standalone package installer interface. Some helper calls are prelinked or indirect. |
| `libjamlib.so` | JAM-facing APIs, native ADF parsing/getters, URL/session helpers, application-store paths, and predicates used by the manager. | Presence of a path literal or API name alone does not prove a complete install or trust decision. |
| `libjcl.so` | JavaSys validation, persistence, per-slot row writing, ordering state, factory provisioning helpers, and indexed application-file access. | It does not replace the application eligibility and trust paths. |
| `libjamutil.so` | ADF key strings and JBlend-related functions; associated with runtime/package utility work. | Exact VM build and every caller remain unverified. |
| `libentry.so` | Contains an `Entry` path and manager support code. | The exact relationship between capitalized `Entry` and the lowercase 18,000-byte `entry` store object is unresolved. |
| `libsdfil.so` | Contains `/dev/sdf` and SD-related file-service support. | Exact connection to every app move/restore action is not fully traced. |
| `libelibif.so` | Reads SD_BIND sidecars through file-service abstractions; includes fixed-size INF and TKM-family reads. | Its existence does not make SD_BIND a JAM package registration requirement. |
| `libav_ec_file.so` | Provider for open/read/close-like file helpers called by SD_BIND consumers. | The provider wrappers do not expose field semantics or a demonstrated mandatory checksum/signature check. Other layers may validate data. |
| `omfn` | Routes OMF native SD operations, including 52/08 restoration, through `/dev/sdf` and filesystem helpers. | The handler is a file-oriented user-space restore, not a raw OneNAND/partition writer or a direct JAM registration commit. |
| `browser` / HTTP libraries | Recognizes i-appli MIME/ADF flows and contains HTTP(S) session/retrieval paths. | Original carrier service is no longer a usable general provisioning route in these experiments. The complete network installation commit chain remains partly opaque. |

Static traces and component notes: [JAM registration trace](JAM_REGISTRATION_TRACE.md), [ADF I/O trace](JAM_ADF_IO.md), [factory provisioning](FACTORY_PROVISIONING.md), and the [native SD restore report](../SD_RESTORE_RESEARCH.md). Extracted ELFs/Ghidra databases are withheld.

## Internal application store

Recovered P905i files place the application store at `contents2/javaap` (firmware literals use `/home/moapl/contents2/javaap`; the exact filesystem alias is not needed for the format findings).

| Path/object | Observed role | Evidence and limits |
|---|---|---|
| `adf/<slot>` | Native binary wrapper containing outer provisioning metadata and a distribution JAM descriptor. | Fourteen installed examples were reconstructed and correlated with descriptors. |
| `jar/<slot>` | Application ZIP/JAR. | For the reconstructed installed set, declared AppSize, main-class membership, and ZIP CRCs were checked. This is host validation, not a trust decision. |
| `sp/<slot>` | Per-application persistent ScratchPad. | ADF `SPsize` correlates with reserved ScratchPad sizes. Runtime content can differ between acquisitions. |
| `sdf/<slot>` | Per-application auxiliary descriptor/state object. | Eleven of fourteen captured active applications had SDFs. It is conditional, not universal. |
| `cert/<slot>` | Per-app certificate path used by manager cleanup/handling. | Separate from ordinary display fields; the precise security protocol is not published here. |
| `JavaSys` / `javasys` | JAM manager data: ordered slot identifiers, per-slot rows, count/state and integrity checksum. | Strongly validated by static code and handset-generated differential snapshots. |
| `entry` | Shared index-like 18,000-byte binary. | Exact schema, authority, and writer remain unresolved. Do not equate it with JavaSys or infer it is a mandatory rebuild input. |
| `javaadl`, `javaexe` | Additional manager/runtime state objects. | Their full roles and update lifecycle remain only partly established. |

Factory storage is distinct: the NOR Cramfs contains numbered `preinstall` package materials, including distribution JAM, `.inf`, JAR, and in some slots `.scr`/`.sdf`. Static analysis traced a stock first-store provisioning path that converts factory inputs into the installed per-slot representation. It is a factory seeding path, not evidence of a user-callable local installer. Factory slot 8 (Countdown Train-P) was found in factory materials but not in the captured installed store; the owner recalls deleting it in the handset's original use. That recollection is attributed as owner history, not binary proof of the deletion event. Factory and installed slot numbers may diverge: factory slot 11 maps to installed Puyo slot 15 in the compared samples.

The Phase 46 native SD export exposed the existing Java-store data. Against the earlier OneNAND reconstruction, 62 Java-store entries matched by path and size; 55 of 56 compared payloads were byte-identical. One 1,660-byte ScratchPad (`sp/12`) differed; the cause was unresolved and no truncation/corruption finding was established. The export covers internal user storage, not a microSD volume.

## Native ADF wrapper and embedded descriptor

The installed `adf/<slot>` is not simply the text JAM file. The wrapper is a little-endian binary prefix followed by the distribution JAM bytes. An independently authored parser/serializer reproduced an installed factory-derived positive control (slot 12) byte for byte. The known factory-style layout is:

| Offset | Size | Observed interpretation | Confidence / caveat |
|---:|---:|---|---|
| `+0x000` | 4 | APTYPE result, little-endian unsigned word. Factory importer defaults to 1 if omitted. | Field and endian established; APTYPE meaning remains unknown. Do not interpret it as trust state. |
| `+0x004` | `0x304` | NUL-terminated outer ADFURL buffer. | Matched factory `.inf` and installed wrapper samples. |
| `+0x308` | `0x304` | NUL-terminated outer LOCURL buffer. | Matched factory `.inf` and installed wrapper samples. |
| `+0x60c` | `0x304` | Optional third URL-like buffer. | Byte-layout observation only; purpose unresolved. |
| `+0x910..+0x91f` | 16 | Wrapper/metadata region varies among installed examples. | Some later-slot values remain unknown; no trust meaning established. |
| `+0x920` | 4 | Embedded JAM length, little-endian. | Exact match in positive control. |
| `+0x924` | 4 | Zero in the factory positive control. | Factory-style observed value; broad semantics unknown. |
| `+0x928` | variable | Some wrappers contain `i-mode.docomo.ne.jp`. | A string at a fixed offset; not established as a credential or authentication token. |
| `+0x9b4` | 4 | Factory importer writes little-endian 1; another installed sample has 2. | Separate from APTYPE; purpose unresolved. |
| `+0x9b8` | variable | Distribution JAM bytes begin here. | Confirmed boundary. |

The ordinary JAM descriptor is CP932 text with CRLF line endings, embedded at `+0x9b8`. Its common fields include `AppName`, `AppClass`, `AppSize`, `PackageURL`, `LastModified`, `SPsize`, `UseNetwork`, optional `UseStorage`, and optional `TrustedAPID`. Factory `.inf` provisioning inputs (`#ADFURL`, `#LOCURL`, `#APTYPE`) are not the same thing as the embedded distribution descriptor.

Physical comparison establishes an outer-URL compatibility result for the tested package: the `file:///` wrapper in the Phase 84 control did not survive stock reconstruction; the HTTP-form wrapper in Phase 88 did. Both compared fixtures used the candidate paths and JavaSys reconstruction trigger. The `PackageURL` inside the JAM and JAR were unchanged, and the `.invalid` host was metadata only; no network fetch occurred. This does not establish a universal URL grammar or test live retrieval.

The public [ADF layout utility](../tools/README.md) inspects or builds an offline format fixture. It is not an installer and does not create registration or security records. The exact factory positive-control firmware/app payload and the Phase 88 JAR/ADF binaries are withheld.

## JavaSys: inventory, menu order, and recovery

### Observed binary organization

The captured JavaSys is **231,924 bytes (`0x389f4`)**. The stock checksum routine covers the first `0x389f0` bytes and stores a 32-bit CRC in the final four bytes at `+0x389f0`, little-endian. The CRC is ordinary consistency/integrity bookkeeping; it is not an application signature, authorization grant, trust token, or eligibility result.

| Area | Offset/size | Evidence-supported interpretation |
|---|---:|---|
| Slot-order region | Begins at `+0x18c`; manager operations manipulate `0x1c`-byte list records. | A stock consumer reads JavaSys count and ordered slot IDs for per-slot processing and menu/manager behavior. Exact first-record/count field offsets are not assigned here where code evidence did not settle them. |
| Per-slot manager rows | Base `+0x320`; stride `0x614`; slots 0–99. | `libjcl` writer computes `base + 0x320 + slot * 0x614`; copies title and ordinary fields, updates count/order state. Most of each row remains opaque. |
| Row presentation field | Row `+0x08` | CP932 title matches embedded ADF `AppName` in the Phase 71 handset-move positive control. |
| Row wrapper correlation | Row `+0x40..+0x4d` (observed) | Bytes correlate with ADF wrapper values in the tested reintegration. Their full semantics are not all known. |
| SDF-correlated value | Row-relative `+0x594` in tested moved slot | Equals SDF bytes `+0x04..+0x07` for some samples, but is not universal and remains opaque. Earlier `+0x194` wording was an arithmetic error. |
| CRC | `+0x389f0`, 4 bytes | Stored checksum after covered bytes `0..0x389ef`; LE. |

The ordinary menu sequence is explained by JavaSys slot ordering. A native app move changed the list and populated a 64-byte per-slot manager record containing the expected app title. In Phase 49, a complete native restore changed menu order in the way predicted by the restored JavaSys list. `entry` was not shown to be the source of that order.

### Stock CRC-mismatch reconstruction

The owner relayed Yuu’s developer guidance: “you can reverse the last bit of Javasys, then device will automaticlly rebuild java db.” Stock code corroborates the automatic rebuild: `jam_app` asks `libjcl` to validate JavaSys; a CRC mismatch returns a distinct mismatch result and dispatches a 100-slot scan. The scan tries native ADFs at `adf/<slot>`, parses ordinary metadata, evaluates additional stock gates, and writes accepted manager rows/order with the `libjcl` JavaSys writer. The ordinary path recomputes and persists the CRC. This is inventory reconstruction, not a redundant-copy restore or a reset to factory defaults.

The reconstruction is **selective**. A slot is included only if its ADF parsing and additional stock checks pass. Branch-specific SDF reads are conditional; failed slots can take a predicate-gated cleanup path over app components. That cleanup path is not established as harmless and was not used to bypass eligibility. The exact meaning of every predicate remains unknown. An empty JavaSys with a valid CRC does not automatically select the CRC-mismatch scan.

### Physical evidence

- Phase 61: an abbreviated restore produced a valid-CRC empty inventory; full Phase 46 native contents2 recovery restored the application inventory and Puyo launched. This does not demonstrate the CRC-mismatch path.
- Phase 77: with a deliberate one-bit stored CRC mismatch, stock startup rebuilt a valid JavaSys from existing app state; the candidate HelloWorld was still omitted. The test established that the rebuild runs, not that it accepts every descriptor.
- Phase 88: after a corrected complete fixture, JavaSys rebuilt to count 15 with HelloWorld slot 11. The post-startup capture retained its ADF/JAR and Path_List entries; the owner confirmed menu visibility and launch.

## SDF and application metadata

Factory SDF examples can be text; installed SDF examples are binary. Compared installed samples support a 24-byte header followed by payload; the little-endian word at `+0x10` matches payload length in the examined samples. Bytes `+0x04..+0x07` changed during a stock app move and correlate with a JavaSys row value in some apps, but their function is unresolved. Do not copy those values between applications.

All 11 active reconstructed apps that had `TrustedAPID` also had SDF in the compared snapshot; three active applications without `TrustedAPID` had no SDF. Static reconstruction trace conditionally reads SDF when the ADF-derived getter for this field is populated. This is a strong correlation, not proof that SDF is universally required or that the unknown SDF word authenticates an app. HelloWorld did not declare `TrustedAPID`, received no SDF, appeared, and launched in the Phase 88 experiment. Trust, certificates, binding, and all other stock gates remained intact.

## ScratchPad and ordinary application storage

`sp/<slot>` is the application’s persistent ScratchPad, separate from its JAR and menu identity. Package declarations (including `SPsize`) and observed per-slot storage correlate with this region. The Phase 31 comparison found a same-size 1,660-byte slot-12 ScratchPad that differed between OneNAND reconstruction and DTM export; extraction validation did not establish truncation or corruption. Later owner-reported Ridge Racers use changed runtime state, reinforcing that a ScratchPad is mutable app data. No app payload was published.

The handset’s normal microSD move/restore of an already-installed app is a supported application-storage operation, not a fresh package installer. Moving Puyo changed handset-generated SB1/TKM data and JavaSys presentation/order state; `SD_BIND.INF` remained unchanged. The card export contained application backup material under OMT_USER and separate SD_BIND sidecars. The handset did not execute the app directly from the card in the observed trial.

## SD_BIND.INF / SD_BIND.TKM: known structure and limits

SD_BIND is handset-managed file inventory/binding metadata used by DoJa storage services and app movement. It is distinct from JAM’s per-slot ADF/JAR/JavaSys registration. The following format summary is derived from P905i captures, handset move deltas, native readers, and owner-supplied format/reference evidence. Third-party INF/TKM specimens and screenshots are not redistributed.

### TKM

Observed TKM objects support a big-endian 8-byte header and 128-byte records. A 136-byte P905i one-record object is exactly `8 + 128`; the multi-entry reference validates the stride and shows that physical allocation order can differ from linked-list order.

| Record-relative offset | Width | Field / status |
|---:|---:|---|
| `+0x00` | 2 | flags; `0x0010` observed, meaning unresolved |
| `+0x02` | 2 | flags2; `0x0100` P905i and `0x0108` in a reference variant; meaning unresolved |
| `+0x04` | 2 | fileID; observed IDs begin at 1 |
| `+0x06` | 2 | nextFileID; zero observed as no link |
| `+0x08` | 2 | prevFileID; zero observed as no link |
| `+0x0a` | 2 | padding/unknown |
| `+0x0c` | 2 | keyID selector; zero is identified by supplied format guidance as unencrypted; nonzero values are selectors, not the key itself |
| `+0x0e` | `0x72` | path bytes; total record length `0x80` |

The four big-endian header words are consistent with allocated record count, active record count, first linked ID, and last linked ID. A multi-entry specimen had 16 allocated rows, 15 populated rows, one zeroed row, and link order different from physical order. The first two count interpretations are well supported; all header semantics are not independently traced in stock code. `keyID=0` records demonstrate that nonzero per-file encryption IDs are not universal.

### INF

Observed INF objects use a `0x80`-byte header followed by `0x80`-byte directory/service records. P905i’s single-row INF is 256 bytes. A multi-row third-party specimen supports the allocation/count model, but that reference binary is withheld.

| Record-relative offset | Width | Observed content / confidence |
|---:|---:|---|
| `+0x00` | 2 | flag-like BE word; `0x0010` observed |
| `+0x02` | 2 | variant-sensitive BE word; `0x0100` P905i, `0x0108` in a reference sample |
| `+0x04` | 8 | ASCII directory identifier; matches TKM path directory component in observed references |
| `+0x0c` | `0x40` | CP932 NUL-terminated display/service-like name; exact user of label unknown |
| `+0x4c` | 16 | fixed field; all zero in the P905i active record; nonzero in separate third-party samples; semantics unknown |
| `+0x5c` | 2 | BE word; P905i `0x0001`; likely record/index-like in sample, not proven |
| `+0x5e` | 2 | BE word; P905i `0x88da`; meaning unknown |
| `+0x60` | `0x20` | CP932 text region; P905i includes `移行可能`; full meaning unknown |

The native P905i INF reader obtains a fixed `0x100` bytes. A TKM-family helper obtains `0x88` bytes (136), consistent with one header plus one record. These readers do not visibly calculate a checksum or signature over the INF/TKM bytes. That bounded observation does not prove no other layer validates them. Several INF bytes remain documentation gaps; no unknown INF field has been demonstrated as a requirement for HelloWorld’s JAM registration or launch.

### Storage API versus installation

DoJa’s `StorageDevice`, `DoJaStorageService`, `DoJaAccessToken`, `Folder`, `File`, `FileAttribute`, and encryption attributes manage application-associated storage. ADF `UseStorage` declarations and access tokens control API access; `EncryptionAttribute` can select file storage encryption. Community screenshots show app bytecode invoking these APIs and a reference TKM contains an unencrypted (`keyID=0`) item. Those examples concern app data files, not executable package installation. Native storage may generate authentic directory/file sidecars for storage operations; that does not create a JAM slot or establish trust/eligibility. No evidence shows SD_BIND as a prerequisite to the HelloWorld route used in Phase 88.

## Native SD backup/restore, DTM and path lists

Three workflows must remain separate:

| Workflow | Observed function | What it does not prove |
|---|---|---|
| Native handset application move | Stock menu moves an existing app between internal store and microSD; observed Puyo move/move-back changed card binding files and ordinary manager data. | Does not establish import of a new, unaffiliated app. |
| Native SD contents2 backup/restore | OMF `52/09` exports; `52/08` restores a card-side OMT_USER tree through OMFn and `/dev/sdf`. Owner staged contents2 and the handset accepted restores with status `0000`. | A successful protocol response does not guarantee every file is copied, JAM registers it, or it launches. |
| DTM/PDTF host backup/restore | Unmodified MoapLTool with profile `regular`, interfaces 0/1, and CP label `P905i` produced a validated backup. | DTM export is not native SD restore; complete DTM restoration is not established. PDTF full restoration remains unverified. |

The 52/08 implementation is file-oriented: it reads `OMT_USER/Path_List.txt` and `Link_List.txt`, traverses listed files and writes corresponding contents under the internal user-data tree. It rejects `.`/`..` components and performs POSIX path/type checks. The Path_List defines the proposed restore set; it is not a JAM inventory or authorization file. A candidate file’s presence on the card alone is insufficient if it is omitted from the list. Conversely, a file being present in a post-startup export does not by itself prove its menu registration or launchability.

The P905i produced a recurring handset-side path-write error after DTM backup progress completed, while host exports validated. Two DTM restoration attempts stopped reproducibly during import; later export comparisons were consistent with possible partial persistent changes but did not prove full restore semantics, deletion, or corruption. See [DTM restoration research](../P905I_DTM_RESTORATION_RESEARCH.md). These DTM outcomes are separate from the successful native SD application installation experiment.

## Phase 88: HelloWorld installation and launch

On 6 December 2026 the owner confirmed the authored HelloWorld application appeared in the P905i i-appli menu, launched from the normal menu, and showed the expected “Hello, World!” output. Existing stock trust, binding, and eligibility checks were preserved. The successful input used an ordinary native ADF/JAR package, the candidate paths in a complete Path_List, and stock JavaSys CRC-reconstruction behavior. It did not synthesize TRUST, certificate, binding, or application authorization data.

The complete chronology and causal assessment are in [Phase 88 physical validation](PHASE88_HELLOWORLD_SUCCESS.md). In brief:

1. Two early Phase 88 attempts did not actually list the candidate ADF/JAR paths. In Attempt 2, Codex’s staging script selected the pre-experiment card snapshot instead of the approved staged input list. Both runs had valid JavaSys CRCs; neither was a valid HelloWorld reconstruction test.
2. After Attempt 2, the owner invoked Yuu’s guidance to reverse JavaSys’s last bit so stock firmware would rebuild the Java database. Codex had proposed the URL and path-list corrections; the CRC-trigger instruction came from the owner.
3. The next stage used the complete Phase 77 fixture, with slot-11 paths and a one-bit stored-CRC mismatch; relative to that source, the candidate outer ADF used HTTP-form URLs. Startup rebuilt JavaSys and the owner confirmed menu visibility, launch, and output.
4. Phase 84 was the corresponding physical `file:///` control with the candidate paths and same reconstruction trigger. It omitted slot 11 after startup; the Phase 88 HTTP-form counterpart retained and launched it. This is evidence that the outer URL difference mattered for this tested fixture, not that URL change alone explains the overall success or forms a universal installer.

The supplied sanitized photographs show the application output and the menu listing. They are owner-provided and are not raw research captures. The preserved original files remain private.

## QEMU and what is not emulated

The project has a QEMU 10.0.13 P905i machine overlay, strict fail-stop stock path, and separate experimental display/GPIO labs. Host regressions cover synthetic ARM guests, USB controller MMIO observations, UART logging, GPIO fixtures, framebuffer rendering and deterministic clock rendering. These tests validate bounded components and the authored model. They do not boot a complete stock P905i userspace or execute JAM against its full service stack. The strict stock path deliberately stops at unsupported MMIO instead of guessing. QEMU has not reproduced the native contents2 restore + JAM inventory lifecycle; no emulator result is being used to claim HelloWorld compatibility.

## Findings and remaining boundaries

### Demonstrated

- Physical P905i native contents2 backup and restoration of existing app state.
- Physical JavaSys CRC-mismatch reconstruction scanning 100 slots.
- Physical menu order changing in accordance with restored JavaSys order.
- SDF is not universal; the HelloWorld fixture had no SDF and launched.
- Native ADF wrapper factory-style layout; exact slot-12 positive-control reproduction.
- HTTP-form outer ADF URL is materially compatible in the tested Phase 84/88 fixture comparison.
- Ordinary i-appli installation/registration/launch of the project-authored HelloWorld using the Phase 88 stock path.
- TKM records are structured linked inventory, and INF is structured directory/service metadata; neither is an opaque single ciphertext blob.
- SD_BIND file encryption is not universal; `keyID=0` is observed in external reference records and is consistent with unencrypted storage guidance.

### Not established or still unresolved

- A universal installer, arbitrary-package acceptance, or compatibility on other handsets/firmware.
- The complete writer/schema for lowercase `entry`, many JavaSys fields, APTYPE semantics, most SDF fields, and INF opaque/status fields.
- Whether all ordinary ADF wrapper tails are needed across other package profiles.
- A universal native SD restore merge/replacement guarantee; no selective restore facility is demonstrated.
- Full successful DTM/PDTF restoration.
- The DTM handset-side path-write error cause.
- Full stock operating-system or JAM emulation in QEMU.

No evidence shows that a missing `entry` field, SDF, or SD_BIND row made HelloWorld fail. Earlier failures instead provide a concrete staged sequence: invalid effective Path_List, valid JavaSys CRC that did not select rebuild, then owner-directed CRC mismatch plus complete restore-list inputs; the matched file-URL/HTTP comparison further isolated an outer ADF difference. Keep all mechanisms distinct unless new evidence links them.

## Primary and community references

- [DoCoMo P905i manual](https://www.docomo.ne.jp/english/binary/pdf/support/manual/P905i_E_01.pdf) and [DoJa 5.x guide](https://www.docomo.ne.jp/english/binary/pdf/service/developer/make/content/iappli/technical_data/doja/jguidefordoja5_x_en_080527.pdf).
- [MoapLTool upstream](https://github.com/saga0324/MoapLTool), tested at commit [`2d593a2d85a2edec8e1f9be89576b584a2ebad55`](https://github.com/saga0324/MoapLTool/commit/2d593a2d85a2edec8e1f9be89576b584a2ebad55); no upstream source modification was required for backup compatibility.
- [Panasonic sideloader project](https://github.com/ktdumper/panasonic-sideloader) and [community SD-Binding research](https://sdjjpn.seesaa.net/article/200803article_3.html). Later-model sideloading assumptions are not automatically applicable to the P905i.
- Yuu, MoapLTool developer: direct guidance on the P905i JavaSys reconstruction trigger, relayed by the owner and corroborated by the recovered stock code. Credit is limited to that guidance; Phase 88’s staging, measurement and physical validation are project work.
- For the firmware, native SD and application research index, see [firmware analysis](README.md) and [the project checkpoint](CHECKPOINT.md).

## Licensing and privacy

This authored research text is CC-BY-4.0. The independent wrapper utility/tests are MIT. The HelloWorld source example is project-authored source-level reconstruction from the class behavior, MIT; the original `.java` file was not present in the retained package directory. The two publication photographs were supplied by the handset owner and included with authorization; the public copies were re-encoded with camera metadata removed. No firmware, factory or commercial app JAR, private application payload, card data, raw USB/DTM capture, or SQLite private research database is distributed.
