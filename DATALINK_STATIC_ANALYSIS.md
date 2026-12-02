# DoCoMo keitai datalink 1.9.8.26 static analysis

## Provenance and extraction

The supplied reference manifest passed all six checks. The installer is
27,405,664 bytes and has SHA-256
`714161b0eedba2e41cc51cfa44b4ac2452f7c00b97698dcf978710c41944c301`.
The recovered file's SHA-1 matches the Base32 SHA-1 in the archived
publisher-domain CDX record under timestamp 20150415130701. The acquisition
receipt records actual replay timestamp 20150416025328 after redirect.
The supplied inspection identifies an NTT DOCOMO certificate in the PE
signature container. The certificate subject and archive digest support
provenance. Full Authenticode trust and timestamp were outside this pass.
[Actual Wayback replay](https://web.archive.org/web/20150416025328id_/http://datalink.nttdocomo.co.jp/data/datalink/datalink_setup_1.9.8.26.exe)
· Acquisition receipt (referenced artifact excluded from this release)
· CDX record (referenced artifact excluded from this release)

7-Zip extracted the PE sections and resources. The 26,943,632-byte
overlay contained nine named length-prefixed records followed by a
preserved 2,057,333-byte remainder. The records include two InstallShield
cabinets and a file-table header. A local Python extractor read the
InstallShield file table and inflated length-prefixed raw DEFLATE chunks.
All **372 cabinet payloads** passed the original descriptor's expanded-size
and MD5 checks. The other 13 records are marked invalid or have no
cabinet offset, including references to separately preserved installer
files. Numbered prefixes retain the catalog order and distinguish
duplicate names. The nested MSI was opened statically as CFB streams
and its MSZip cabinet separately extracted. Its ten files are legacy
Windows runtimes. `076-DLVer.dll` explicitly reports FileVersion and
ProductVersion **1.9.8.26**. `029-datalink.exe` reports 1.9.8.0,
and the outer InstallShield stub reports 12.0.0.58855.
[InstallShield file-table reference](https://github.com/twogood/unshield/blob/main/lib/libunshield.c)
· [Cabinet file decoding reference](https://github.com/twogood/unshield/blob/main/lib/file.c)
· Extraction log (referenced artifact excluded from this release)
· Overlay offsets (referenced artifact excluded from this release)
· SHA-256 manifest (referenced artifact excluded from this release)

## Wire-protocol evidence and limits

Addresses below are preferred PE virtual addresses for the named
binary. File offsets are explicit where given.

| Area | Exact static evidence | What it establishes |
| --- | --- | --- |
| Transport selection | `DLMpwWch.dll` references UTF-16LE `OBEX` at file offset `0x14A2C`. Code at `0x100072EE` passes it to the helper at `0x10001A30` along with identifiers from the device lookup. Nearby strings include `OBC`, `OBX` and `MI_00`. The module imports SetupAPI enumeration and serial APIs. | A Windows port-selection path. These literals are not demonstrated OBEX Target headers. The separate P905i INF explicitly maps its OBEX child to a Ports-class driver. |
| Transfer layer | `DLPfcSvr.dll` at `0x1002E500` loads `DLPtrCmn.dll`. Dynamic lookups include `fnSetProperty` at `0x1002E532`, `fnGetObjectIF` at `0x1002E5DA`, `fnClearConnectionIF` at `0x1002E622`, and `fnCertificationIF` at `0x1002E63A`. The matching exports refer to `CPtrCommonIF` and `DLPtrTrn.dll` exposes `CPtrTransfer::GetMobileDataIF` at RVA `0x86E0`. | Executable cross-references establish the user-data transfer and certification layer. |
| Service candidate | `DLPfcSvr.dll` at `0x1002EEEC` references UTF-16LE `IRMC-SYNC` (file offset `0x120F58`) by passing it to an indirect setter with selector 9 on a configuration branch. | Concrete service candidate in transfer configuration. The byte encoding and placement in a P905i CONNECT Target remain unverified. |
| Per-object requests | `DLPfcSvr.dll` at `0x1002F348`, `0x1002F3DA`, `0x1002F459` and `0x1002F4D8` references `HEADER_ID_NAME_L1`, `HEADER_ID_NAME_L2`, `HEADER_ID_NAME_INFO` and `HEADER_ID_TYPE`. In this routine they route to the configuration helper at `0x100E0380`. Other keys include `INFO_RULE_GET` and `INFO_RULE_PUT`. | This is evidence of configuration-driven names, Type and information rules. It does not recover the actual P905i values. |
| Authentication | In `DLRwcMan.dll` a four-way dispatch at `0x1008040D` branches to `0x10080414`, `0x1008043C`, `0x10080450`, `0x10080464`. These load first challenge, first response, second challenge, and second response messages respectively. `DLPtrTrn.dll` exports `CertificationDemandIF` at RVA `0x7810`, which calls an internal routine at `0x10003AF0`. | The stages are supported by code references. The branch selected for P905i and the wire headers, values and ordering remain unresolved. |
| Device identifiers | `DLMpwWch.dll` pushes the CRLF-terminated `AT+CNUM` literal at `0x100065B7` and calls the serial writer at `0x100065CA`. It does the same for `AT+CGSN` at `0x10006792` and `0x100067A5`. The builder feeds `WriteFile` at `0x100010D9`, and its line reader uses `ReadFile`. Literal offsets are `0x149BC` and `0x14994`. | Datalink includes a serial read path for the telephone number and serial number. This explains why the UI identification fields alone do not establish an OBEX metadata request. This code was not shown to select the P905i specifically. |

The package contains 17 opaque `DLObx*.dat` files. Their names distinguish
common, phonebook, bookmark, event, picture, video, PDF and other data
categories. Each begins with the same 24 bytes
`4a f5 e0 2b 46 a0 1b 0a bb 37 d3 5e 91 53 ec b9 cc 94 ec c2 70 32 b3 f3`
and has a length divisible by eight. The 18 `DLDif*.dat` files and 11
`DLInf*.xml` resources also require format analysis. The XML-named files
do not contain plaintext XML at their start. `DLPstMng.dll` explicitly
references `DLDifCrl` at file offset `0x71984` from `0x10031975`;
its local CryptoAPI code passes `0x8004` (SHA-1) to CryptCreateHash at
`0x1000D745` and `0x6602` (RC2) to CryptDeriveKey at `0x1000D917`.
Those calls identify a local cryptography path. The linkage from that
path to these particular tables, key input, record format, and decoded
data are still open.

A case-insensitive byte search for `P905i`, `telecom/devinfo` and
`x-obex/capability` across the 372 payloads found no matches in ASCII or
UTF-16LE. The plaintext INIs contain configuration such as vendor IDs
and contact CSV mappings. A P905i-specific profile or dispatch branch
was not resolved. The included help HTML says full datalink help requires
an internet connection. No CHM or PDF user guide was found in the cabinet.
The separate [datalink v1.6 manual](https://manualzilla.com/doc/6692581/%E3%83%89%E3%82%B3%E3%83%A2%E3%82%B1%E3%83%BC%E3%82%BF%E3%82%A4datalink-%E5%8F%96%E6%89%B1%E8%AA%AC%E6%98%8E%E6%9B%B8-ver.1.6)
documents user-facing categories and authentication settings.

## Implication for iAppli installation

`DLRwcMan.dll` has read and write dispatches for contacts, mail,
schedules, ToruCa, pictures, PDF, and SWF among other categories.
For example its MySwf read diagnostic begins at file offset `0xD71B8`.
SWF here is a transferred data category. None of the inspected evidence
identifies an iAppli package write, application-manager registration,
or ScratchPad restore operation. The extraction and literal search
leave opaque tables and some transfer branches unresolved.

The next static step is to resolve the profile-table reader upstream of
the `HEADER_ID_*` lookups, identify its input table for P905i, and
cross-reference the resolved values into a packet-building path. No
installer or extracted Windows executable was run. No handset requests
were sent.

## Follow-up

The [decoded profile and packet trace](DATALINK_PROFILE_TRACE.md) resolves
the P905i's normal authentication branch, Name and Type selection, and
category metadata ordering. This earlier report preserves the original
extraction and cross-reference findings.

