# P905i datalink ToruCa vNote serialization

The datalink ToruCa class has its own vNote writer. It supplies `X-DOCOMO-TRCV` and does not create `SUMMARY` or `X-DOCOMO-FILENAME`. The earlier `SUMMARY` cross-reference was to the category 9 writer. On 2026-11-21 the P905i opened the reconstructed wrapped SNIP directly from microSD. The exact tested file is preserved as the working baseline below.

## Selected profile and serializer

- Decoded `121-DLObxTrc.dat`, line 193, explicitly names `FOMA P905i`. The object Names are `mytoruca.vnt` and `telecom/mytoruca.vnt`, with a blank OBEX Type field. `VFORMAT_WORD=VNOTE`, `PROGRESS_KEYWORD=END:VNOTE`, and `ENCODE_NO=5`. This encoder setting is independent of the OBEX CONNECT mode. `101-DLDifTrc.dat`, line 193, allows `SNIP;CARD`, versions `1.X;2.X`, and caps the two forms at 1,024 and 102,400 bytes. Its P905i UI warning says a ToruCa title sometimes cannot be obtained. Decoded Names (referenced artifact excluded from this release) · [Profile selection and OBEX headers](DATALINK_PROFILE_TRACE.md)
- The `CDLPfcMytorucaObject` writer is `364-DLPfcSvr.dll:0x1007e5f0`. Its two callers at `0x1007c2fa` and `0x1007c730` send the result to `DLPstMng.EditMaster` with category `0x0e` at `0x1007c357` and `0x1007c785`. That category is `CMPDTTAG=14` in `166-09_DLInfTrc.xml`. The other writer at `0x1005ec90` passes category `0x09` at `0x1005cc07` and `0x1005d035`. Its `SUMMARY` and filename are outside the ToruCa path.
- `0x1007f120` writes internal records named `@MOB`, `@TAG`, `@PRM`, and `@VAL`, with flags and counted UTF-16LE strings. These are desktop intermediate records. The shared export path calls `DLPtrChg.ChangeFromDeriToVObj` through `064-DLPtrCmn.dll:0x10001977` and `0x10001f05`. The P905i profile's `ENCODE_NO` is read at `364-DLPfcSvr.dll:0x1002f768` into the conversion descriptor at `[ebp-0x80]`, eight bytes past the descriptor passed at `0x1002fbbf`. `064-DLPtrCmn.dll:0x10002a68–0x10002a7b` parses the conversion field at offset `+8` into change-info offset `+0xc`. `063-DLPtrChg.dll:0x100012cb–0x100012d4` copies it into the active serializer flags at `+0x14`.

## Envelope order and value provenance

All addresses are preferred VAs. These are the ToruCa writer's properties in order. Literal field names are established. Values taken from a datalink record depend on its contents.

| Serialized line | Builder address | Value source |
|---|---|---|
| `BEGIN:VNOTE` | `0x1007e66d` | `@MOB` with literal `VNOTE`; final writer adds `BEGIN:`. |
| `VERSION:1.1` | `0x1007e699`, `0x1007e6c5` | Literal envelope version. |
| `X-IRMC-STATUS:<status>` | `0x1007e6f1`, `0x1007e71d` | Object field `+0xe88`. |
| `X-DOCOMO-TYPE:<type>` | `0x1007e753`, `0x1007e77f` | Object field `+0xe8c`. This is a vNote property, distinct from the blank OBEX Type header. |
| `X-DOCOMO-TRCV:<version>` | `0x1007e7b3`, `0x1007e7df` | Object field `+0xe90`. |
| `X-DOCOMO-FILESIZE:<size>` | `0x1007e813`, `0x1007e83f` | Object field `+0xe94`. The P905i profile's `INFO_RULE_GET` strips `byte` and the complementary `INFO_RULE_PUT` adds `byte` for this property. The candidate uses the P905i-oriented spelling. |
| `X-DOCOMO-BODY;ENCODING=BASE64:<data>` | `0x1007e873`, `0x1007e89f` | Body from object field `+0xe98`. `0x1007e8cb` selects the stored binary form for object mode 2. Other modes pass it through `0x1007e969` with flag `0x100`, conditionally ORed with `0x08`. |
| `X-NEC-FNO:<folder number>` | `0x1007ea28` | Field `+0xe9c`; writer supplies `0` when empty at `0x1007e983–0x1007e997`. |
| `X-NEC-FN;CHARSET=SHIFT_JIS:<folder name>` | `0x1007ea8a`, `0x1007eab6` | Field `+0xea0`; default-folder handling can clear the name at `0x1007e9c9–0x1007ea1f`. |
| `X-DCM-DATALINKID:<id>` | `0x1007eb15` | Field `+0xeac`. |
| `END:VNOTE` | final writer `063-DLPtrChg.dll:0x100083d4–0x1000841f` | `END:` and the same `@MOB` name. |

The category writer also records `DTLK_CAT`, `DTLK_GENRENO`, `DTLK_URL`, `DTLK_DATA1`, `DTLK_DATA2`, `DTLK_DATA3`, `DTLK_IP_ID`, `DTLK_EXPIRES`, `DTLK_SORT_ID`, `DTLK_DIST`, `DTLK_DATE`, `DTLKTEMP`, and `DTLKTEMP_FNO` from `0x1007eb74` to `0x1007f05a`. Their `@TAG` flag is `0x04`. The text writer tests that flag at `0x100074a8–0x100074ce` and consumes the associated record without writing a property line. `DTLK_DATA1` is desktop title metadata. It does not create a vNote `SUMMARY`.

## Byte framing and body encoding

- `063-DLPtrChg.dll:0x10008023–0x10008088` writes `BEGIN:` then the record name. Property emission writes CRLF at `0x10007518`, `;` before the parameter at `0x1000766a`, and `:` before the value at `0x100076f4`. The count passed into the body encoder includes the property name, parameter and colon. There is no space after the colon. The closing path writes CRLF before `END:` at `0x10008398`. The selected object's ASCII fields require no byte-order mark or UTF-16 representation on disk.
- The serializer ORs the conversion flags with the result of recognizing `ENCODING=BASE64` at `0x100076a0–0x100076b9`; `0x1000673b–0x10006757` supplies bit `0x02`. The file-body branch at `0x10007baa–0x10007bc9` passes these combined flags (`0x07`) separately from the original profile flags (`0x05`). `0x100064ad–0x100064b6` uses the combined flags to select Base64. `0x10006559–0x10006577` passes the original flags to the encoder at `0x10008a20`. The alphabet and `=` padding are at `0x10008690–0x10008719`. The fold limit is `0x4c` (76 columns including the first property prefix). The original flags set bit `0x01` for CRLF; bit `0x02`, which would insert a continuation space, is clear in those flags. See `0x10008a9e–0x10008ab8`. Bit `0x04` adds CRLF after the final encoded quartet at `0x10008b70–0x10008b85`. The leading CRLF of the next property then creates a blank line after the body. The body is the Base64 of all inner SNIP bytes, including its ending CRLFs.
- On import, the ToruCa class reads `X-IRMC-STATUS`, `X-DOCOMO-TYPE`, `X-DOCOMO-TRCV` and `X-DOCOMO-FILESIZE` from the incoming record at `0x1007df2d–0x1007e004`. The body is materialized as a `.trc` at `0x1007e009–0x1007e0cc` on the stored-binary path, then passed to the ToruCa analyzer from `0x1007f529`. This explains why wrapping and content parsing are independent stages. It gives no evidence that the P905i microSD viewer uses the datalink serializer's format.

## Known-working SNIP baseline

The operator reported a visible filename and a successful open. The handset photo (referenced artifact excluded from this release) shows the microSD viewer in `TRC003`, item `1/1`, rendering `data1` as the title, `data2` as the description and `data3` as the place/index. It shows the open card view. The filename visibility is from the operator's account of the preceding list.

The original [425-byte `TORUC001.TRC`](toruca-reference/wrapped-snip-candidate/PRIVATE/DOCOMO/TORUCA/TRC003/TORUC001.TRC) is the canonical tested specimen. Its SHA-256 is `812639dbe837880553d221200faef417bd7b9eb4919a70dbeb14a91b7d13655f`. It uses `X-IRMC-STATUS:0`, `X-DOCOMO-TYPE:SNIP`, `X-DOCOMO-TRCV:1.0`, `X-DOCOMO-FILESIZE:151byte`, folder number `0`, and empty folder name and datalink ID. The ASCII Base64 property starts at zero-based offset 109, with a 30-byte prefix. Its 204 encoded characters occupy chunks of 46, 76, 76 and 6 characters with CRLF and no continuation spaces. A blank line follows the encoded body. The file ends with `END:VNOTE\r\n`. The decoded body matches the rejected 151-byte SNIP byte-for-byte, including the reserved `.invalid` URL. The compound change to the file content was the vNote envelope. The card folder also changed from `TRC002` to `TRC003` to avoid overwriting the earlier specimen. This strongly supports a missing wrapper as the reason the raw SNIP failed. It does not isolate which envelope properties are mandatory, establish the cause of the earlier raw 2.0 CARD failure, or test Details rendering, `ijam`, or ADF fetch.

The [baseline generator](toruca-reference/make_wrapped_snip_baseline.py) checks both the input and output SHA-256 and writes only to a new path. A generated copy was compared with the preserved specimen using `cmp`. The file, generator, source SNIP and photo are covered by the manifest (referenced artifact excluded from this release). To reproduce offline, run from `toruca-reference/`:

```sh
scratch=$(mktemp -d /tmp/p905i-wrapped-baseline.XXXXXX)
python3 make_wrapped_snip_baseline.py "$scratch/TORUC001.TRC"
cmp "$scratch/TORUC001.TRC" wrapped-snip-candidate/PRIVATE/DOCOMO/TORUCA/TRC003/TORUC001.TRC
sha256sum -c SHA256SUMS
```
