# Datalink 1.9.8.26 P905i profile and OBEX trace

## P905i profile selection

The normal P905i read path uses per-connection authentication
(mode 2), which emits **no CONNECT Target**. The exact
`IRMC-SYNC` header below belongs to the automatic-authentication
branch (mode 3).

- `DLCctCtl.dll:0x10003795–0x10003822` looks up `IRMCSYNC`
  in the model-common table and returns the automatic-capable
  result for `T`. The exact `FOMA P905i` row is `F`.
  `DLCctCtl.dll:0x1000ab28–0x1000ac3a` uses this check
  to gate the `automatic` setting and can store `every`
  at index `0x12`. The read flow independently reads the
  model flag in `DLRwcMan.dll:0x10081cf5–0x10081d55`
  and checks it alongside the stored preference at
  `0x10082200–0x10082244`.
- `DLPfcSvr.dll:0x1002fdcd–0x1002fe09` maps `every`
  to mode 2 and `automatic` to mode 3. The first mode-2
  CONNECT carries `4d 00 15 00 10` followed by a 16-byte
  client nonce. Its parser expects the Unauthorized (`c1`)
  challenge exchange for authenticated modes and rejects a
  first-stage success (`a0`) there
  (`DLPtrTrn.dll:0x10003d0e–0x10003d2a`).
  The second mode-2 CONNECT carries `4e 00 15 00 10`
  followed by the response digest. It has neither a Target
  nor a fresh client challenge. The user-facing prerequisites
  documented for per-connection authentication are a four-character
  alphanumeric password chosen on the PC, the existing handset
  security code entered on the handset, and the matching password
  entered on the handset. The original client has not been run.
  [DoCoMo datalink manual, §2.2, p. 31](https://manualzilla.com/doc/6692581/%E3%83%89%E3%82%B3%E3%83%A2%E3%82%B1%E3%83%BC%E3%82%BF%E3%82%A4datalink-%E5%8F%96%E6%89%B1%E8%AA%AC%E6%98%8E%E6%9B%B8-ver.1.6)
- The category metadata helper calls the normal GET builder
  with an empty Type at `DLPtrTrn.dll:0x100049e7–0x100049f6`
  and parses a `Total-Records:` field at `0x100036f7`.
  The surrounding transfer also handles user data. No model-only
  OBEX identification object has surfaced.

## Decoding and preservation

The 17 DLObx, 18 DLDif, two DLExt and 11 DLInf resources
decode with RC2-CBC, a zero eight-byte IV, 128 effective bits,
and standard block padding. The cipher key is the first 16
bytes of SHA-1 of the UTF-16LE string `DnalsI` including its
two-byte NUL. This is the desktop application's bundled-table
format. These parameters have no demonstrated relation to handset
authentication or CPRM. In `DLPstMng.dll`, the bundled-file path at
`0x1000e394` passes the literal and length 14 into `0x1000f350`.
That helper calls the SHA-1 constructor/hash path at
`0x1000d745/0x1000d80f` and derives a CryptoAPI RC2 key at
`0x1000d917`. The code sets the RC2 effective length to 128
at `0x1000d9f5`. The decryption path calls CryptDecrypt at
`0x1000e046`. Successful decoding independently verifies these
parameters against the stored files.

The 37 DAT outputs have UTF-16LE BOMs and version-bearing CSV
headers. The 11 DLInf outputs declare Shift_JIS XML. The original
bytes are in `payload/`. The decoder (referenced artifact excluded from this release)
uses the OpenSSL legacy provider and preserves the decoded bytes
without transcoding. Decoder log (referenced artifact excluded from this release)
· SHA-256 manifest (referenced artifact excluded from this release)

Run from `datalink-1.9.8.26/` with a new destination directory.

```bash
python3 -B decode_profile_tables.py /tmp/p905i-datalink-decoded
iconv -f UTF-16 -t UTF-8 /tmp/p905i-datalink-decoded/109-DLObxCmn.dat | sed -n '1,2p'
```

The second line is `datalink,1.9.7.26,512,8,End!`.
The decrypted 596-byte `109-DLObxCmn.dat` SHA-256 is
`5dbd6559470554374ea8526414d0c992577ed7287de1edea24d8ff9daa4ca570`.
The profile data version and installed application version are
independent.

## Profile dispatch and defaults

- Decoded `089-DLDifCrl.dat` row `COMMONINFO` is a dispatch table from
  type IDs to filenames. Examples are `0x00000100 → DLDifCmn.dat`,
  `0x10000100 → DLObxCmn.dat`, `0x10000001 → DLObxPbk.dat`, and
  `0x10000010 → DLObxSwf.dat`. `DLPstMng.dll` constructs the
  `config\DLDifCrl.dat` path at `0x10031970–0x1003198a`.
  Its `GetPstSpecCellularData` export at `0x10039950` forwards
  table ID and string selectors to `0x1003c1d0`, which consults
  the control table and loads the selected file
  (`0x1003c478`, `0x1003c562`, `0x1003c6a1`). The row
  comparison loop calls the wide-string comparison helper at
  `0x1003d592`.
- `DLDifCmn.dat` line 193 has lookup key **`FOMA P905i`**, model
  `P905i`, maker `Panasonic`, product descriptor `FOMA P905i`,
  vendor descriptor `DoCoMo`, `IRMCSYNC=F`, and driver
  string `p905i_fn\p905i_ct` where configured. It is distinct from
  line 192 `FOMA P905iTV`. The model key agrees with the
  live product string and ATI1. `DLMpwWch.dll` imports
  `GetSpecCellular` through `0x10008e98` and uses a separate
  `OBEX` port match at `0x100072ee`. The transport is consistent
  with the preserved P905i INF and live descriptors.
- The generic object dispatcher at `DLPfcSvr.dll:0x1002f307` ORs
  the requested object category with `0x10000000` before the
  `HEADER_ID_*` lookups. `0x1002f18b` gets the model selector
  from settings index `0x0b`. In the lookup at `0x100e0380`,
  a nonempty model selector other than `0` passes to the
  `GetPstSpecCellularData` import at `0x100e0517`.
  The helper gets the model from the same settings index when
  given a missing or zero selector. It supplies `datalink`
  on the missing/empty setting branch at `0x100e044e`.
  This is a default **selector**. It does not establish that
  every empty model cell inherits a value. Here the `datalink`
  rows have blank Name/Type cells in the category tables, and
  the common OBEX table contains only its generic `datalink`
  row with 512 and 8 as local buffering values.
- The object tables each have a `FOMA P905i` row except the
  common table. The object-field export (referenced artifact excluded from this release)
  preserves L1, L2, information Name, and Type for the exact
  model and the generic row in every table. The Type field is
  blank for this model in every row. Agent memo and Nil rows
  have blank Names. The data includes media, contacts, mail,
  scheduling and other user data, with no iAppli category.

Examples of decoded values:

| Category | L1 | L2 | Info Name |
| --- | --- | --- | --- |
| Phonebook | `pb.vcf` | `telecom/pb.vcf` | `telecom/pb/info.log` |
| Calendar | `nec_cal.vcs` | `telecom/cal.vcs` | `telecom/cal/info.log` |
| Pictures | `mypic.vnt` | `telecom/mypic.vnt` | `telecom/nt/pic/info.log` |
| SWF | `myswf.vnt` | `telecom/myswf.vnt` | `telecom/nt/swf/info.log` |
| PDF | `mypdf.vnt` | `myddf.vnt` | empty |

## Packet builders

The addresses below are preferred PE VAs. Headers are described
as built by the inspected client code. There is no capture of
datalink itself on the P905i.

1. **Target bytes under mode 3.** `DLPfcSvr.dll:0x1002ee60` tests
   for the configuration string `3`. The branch at `0x1002eeec`
   supplies wide `IRMC-SYNC` to property 9. `DLPtrCmn.dll`
   subtracts one before indexing its property table
   (`0x10002524–0x10002531`). Property 9 therefore uses
   `0x10002609–0x10002623`, which calls the narrow-string
   converter at `0x10001540` (WideCharToMultiByte at
   `0x1000158d`) and stores the result in transfer property
   offset `0x24`. `DLPtrTrn.dll:0x10007cb2–0x10007cc9` passes
   that property to the session helper, which supplies it to
   the CONNECT builder at `0x1000527d–0x1000529d`. The latter
   gates the Target on mode 3, computes byte-string length
   excluding the NUL, inserts header ID `0x46` at `0x10004bf5`
   and serializes it at `0x10004c13`. The second CONNECT builder
   at `0x10004db7` constructs the same Target when its mode-3
   inputs are present. The exact header for this **branch** is:

   ```text
   46 00 0c 49 52 4d 43 2d 53 59 4e 43
   ```

   Nine ASCII data bytes, no NUL, UUID wrapper or UTF-16.
   Mode 2 builds CONNECT with the challenge but without this
   Target. The P905i's `IRMCSYNC=F` selects the normal
   per-connection workflow described above.
2. **GET Name and Type.** `DLPfcSvr.dll:0x1002f31c–0x1002f3da`
   selects L1 for mode 1 and L2 for modes 2 and 3. The latter
   path looks up both the information Name (`0x1002f459`)
   and Type (`0x1002f4d8`). In the GET builder
   `DLPtrTrn.dll:0x10002cc5–0x10002d64`, opcode is `83`,
   mode 3 inserts Connection ID `cb`, and the first-request
   branch inserts Name `01` where the Name is nonempty.
   `0x100056ec–0x10005719` converts the string to wide
   characters and swaps the byte order for the UTF-16BE Name
   with terminator. A nonempty Type becomes `42` at
   `0x10002d46`. For the P905i's empty Type cells the
   conditional branch omits it. The serializer at `0x10005880`
   emits header lengths and byte-sequence bodies.
3. **Application Parameters.** The inspected ordinary GET builder
   assembles Connection ID, Name and optional Type, with no
   `0x4c` Application Parameters header. The inspected mode-3
   CONNECT paths assemble their authentication headers and
   Target. Both mode-2 CONNECTs carry their respective authentication
   headers with no `0x4c`. `INFO_RULE_GET` and
   `INFO_RULE_PUT` table entries are local record conversion
   rules such as the `@FIND` expressions in the phonebook row.
   There is no evidence for required application-parameter TLVs
   in these paths. Other object-specific paths are outside
   that conclusion.
4. **Authentication and ordering.** The data-read dispatcher at
   `DLPfcSvr.dll:0x1002e9c1–0x1002ea42` resolves a setting via
   `0x1002fd30`, which reads local settings index `0x12`.
   It configures mode 2 or 3, then sets up objects; a read
   setup error prevents dispatch. The read entry at
   `DLPtrTrn.dll:0x100087a2` establishes the session before
   iterating its object array. Session setup builds the first CONNECT at
   `0x1000529d`, sends at `0x10005302`, and validates the
   first reply at `0x10005317`. The second CONNECT path is
   conditional on passing that validation and mode not being 1
   (`0x1000533d–0x100053a8`). The `0x4d` challenge builder
   at `0x100047f0` emits a tag-0, length-16 nonce. The
   `0x4e` response builder at `0x10004897` emits tag 0,
   length 16. Its digest helper at `0x100033ef` inserts a
   colon between nonce and secret input. Mode 3 can emit a
   fresh challenge in the second CONNECT
   (`0x10004dd4`) in addition to the response. The second
   exchange and result check are at
   `0x100053f0` and `0x10005411`. These byte structures and
   the control-flow order match the two challenge/response
   stages logged in `DLRwcMan.dll`. The exported Read All path
   and its precise mode-2 values are traced below.
   [DoCoMo datalink manual, §§2.2 and 15.9](https://manualzilla.com/doc/6692581/%E3%83%89%E3%82%B3%E3%83%A2%E3%82%B1%E3%83%BC%E3%82%BF%E3%82%A4datalink-%E5%8F%96%E6%89%B1%E8%AA%AC%E6%98%8E%E6%9B%B8-ver.1.6)

## Mode-2 Read All authentication

- `DLRwcMan.dll:0x1000206a` calls the `ReadAllData` import
  at `0x100acc8a`. The matching `DLPfcSvr.dll` export
  at `0x100181f0` calls `0x1002e990` at `0x10018284`.
  After selecting mode 2, `0x1002e9fb–0x1002ea07`
  passes wide `2` to the setup helper. In that helper,
  `0x1002ee0c–0x1002ee2c` sets property 5 to the fixed
  UTF-16LE literal `1111` at `0x10120f48`.
  `DLPtrCmn.dll:0x10002596–0x100025b0` converts property 5
  to a narrow string at transfer offset `0x18`.
  `DLPtrTrn.dll:0x10008791–0x100087a2` supplies it to
  session setup as the second argument. The mode-2 branch at
  `0x1000537c–0x100053a8` passes that argument on to the
  second CONNECT builder as the digest input. The writer
  `0x10004851–0x100048ba` uses its byte length, excluding
  NUL, and hashes the received 16-byte nonce, byte `3a`,
  then those bytes (`0x10003397–0x10003422`).
  `0x10001a80` initializes the four MD5 state words and the
  compression code at `0x100010a6` includes MD5 constant
  `242070db`. The digest is the 16-byte tag-0 value.
- The disassembled transfer property is distinct evidence from
  the password and handset security code described in DoCoMo's
  v1.6 UI instructions. Where the 1.9.8.26 client or handset
  handles the user-entered values, and how those values relate
  to this fixed input, remain unresolved. The literal is not a
  verified handset PIN or an authorization result.
  [DoCoMo datalink manual, §2.2, p. 31](https://manualzilla.com/doc/6692581/%E3%83%89%E3%82%B3%E3%83%A2%E3%82%B1%E3%83%BC%E3%82%BF%E3%82%A4datalink-%E5%8F%96%E6%89%B1%E8%AA%AC%E6%98%8E%E6%9B%B8-ver.1.6)
- In the first CONNECT reply, `DLPtrTrn.dll:0x10003c41–0x10003d2a`
  masks the final bit, rejects ordinary success in mode 2, requires
  flags zero and bounds the peer packet size by the offered size.
  It parses the reply headers after the seven-byte CONNECT preamble.
  `0x10003310–0x10003354` recognizes Auth Challenge `4d`
  and copies a tag-0 nonce when its declared length is 16.
  The client has a permissive path for a headerless Unauthorized
  reply. A review test should stop on an absent or malformed
  nonce rather than reuse the client's zero-initialized buffer.
- The second reply parser `0x10003e37–0x10003e86` treats
  Unauthorized as an authentication failure and accepts the Success
  code in mode 2 without entering the mode-3 digest verification
  branch. In particular, it does not require a peer Auth Response in
  the second reply as a condition of mode-2 success.

## When category metadata goes on the wire

The `HEADER_ID_NAME_INFO` lookup result moves into the descriptor
at `DLPfcSvr.dll:0x1002f4ce` and is passed with the ordinary
Name and Type via `0x1002fbca–0x1002fbdf`. In
`DLPtrCmn.dll:0x10002963–0x10002994`, the three descriptor
strings become narrow strings at offsets `0x14`, `0x18`
and `0x1c` of the 48-byte transfer record. The common wrapper
calls `GetMobileDataIF` at `0x10002c62`.

`DLPtrTrn.dll:0x100087a2` establishes the session before entering
the category loop. At `0x1000884b–0x1000888a`, it checks an
entry skip flag and whether the information Name at record offset
`0x18` is present and nonempty. For an eligible entry it
passes that Name to the information GET helper with an empty
Type. The response parser recognizes Continue (`90`), Success
(`a0`), Body (`48`), End of Body (`49`), and
`Total-Records:` (`0x100036f7–0x10003865`).
On the normal success path the client then passes the **ordinary**
Name and Type to a separate object GET at `0x10008937–0x1000894c`.
This establishes the order for an eligible category: metadata
first, then data. A blank information Name skips the metadata GET.

For example, on the phonebook path the first packet below encodes
the metadata Name `telecom/pb/info.log`. It has a 46-byte packet
length, a 43-byte Name header and a UTF-16BE terminator:

```text
83 00 2e 01 00 2b 00 74 00 65 00 6c 00 65 00 63 00 6f 00 6d 00 2f
00 70 00 62 00 2f 00 69 00 6e 00 66 00 6f 00 2e 00 6c 00 6f 00 67 00 00
```

This is a reconstruction from the table and builder. The
ordinary Name `telecom/pb.vcf` would read contact data.
The metadata format has at least a record-count field. Its
complete contents on the P905i remain unobserved.

## Identification and review sequence

No standalone OBEX device-identification Name or Type was found in
the decoded P905i tables. The `*/info.log` fields are category
metadata, potentially including user-data details, and do not
establish a model-only read. The smallest already demonstrated
model-identification command remains the separate serial/Command
Port `ATI1`, which returned `FOMA P905i`. The datalink watcher also
implements serial `AT+CGSN` and `AT+CNUM` for private identifiers
as documented in the [previous static pass](DATALINK_STATIC_ANALYSIS.md).

Review sequence for the recovered **P905i mode-2 branch**:

1. Use the confirmed FOMA USB link initialization and activation.
2. First CONNECT is `80 00 1c 10 00 7f ff 4d 00 15 00 10`
   followed by 16 bytes of client nonce. Property 3 in
   `DLPfcSvr.dll:0x1002ed63` is wide `32767`, copied
   via `DLPtrCmn.dll:0x1000256e` to `+0x14`
   and passed as the receive limit. Expect Unauthorized
   with a well-formed handset Auth Challenge and flags zero.
3. Second CONNECT is `80 00 1c 10 00 MM MM 4e 00 15 00 10`
   followed by the 16-byte response digest. `MM MM` is
   the big-endian minimum of the peer's advertised limit and the
   first client limit, copied by `0x10003d00–0x10003d0a`
   and serialized by `0x10004d77–0x10004d85`. Require Success.
   These templates describe the binary and leave the unresolved
   authorization prerequisites open.
4. Stop after session validation for a connection-only experiment.
   A separately authorized category metadata read could use the
   Name-only packet above, bounding the response and sending only
   `83 00 03` continuations while the same GET returns Continue.
   The mode-2 GET builder omits Type for these empty cells,
   Connection ID, and Application Parameters. There is no verified
   model-only OBEX object.
5. In an accepted mode-2 session the DISCONNECT packet is
   `81 00 03` (`0x10002634–0x10002671`). Then deactivate
   and CLEAR_LINK through the established USB sequence.
   This is a review sequence. No handset request was made.

An original datalink authentication trace could confirm the exact
handset prompts and handset response headers. The confirmed capability
GET rejection applies to the earlier unauthenticated default session.
[Capability result](OBEX_CAPABILITY_RESULT.md)
