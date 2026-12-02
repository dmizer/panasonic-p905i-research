# P905i embedded ToruCa Details viewing test

## Handset result

On 2026-11-22 the operator's photo (referenced artifact excluded from this release) shows `TRC004`, item `1/1`, open in the P905i microSD viewer. It displays `data1`, `data3`, the category icon, and the embedded HTML text `DETAILS BODY OK - 表示確認`, with the final `認` wrapped onto the next line. This confirms local rendering of the embedded Shift-JIS Details MIME part. The test file contains no installer link. Installer dispatch and ADF fetch remain untested. The specimen and photo verify against SHA256SUMS (referenced artifact excluded from this release).

## Construction and copy

The [single test file](PRIVATE/DOCOMO/TORUCA/TRC004/TORUC001.TRC) is 801 bytes. Its SHA-256 is `5ec53f16124d30fa3e13678c9899b186dcc2ebc11b39d1ba9497299e046ac804`. The decoded ToruCa is 427 bytes with SHA-256 `2d36a4a63d894c54386a1ac11e1d2c4c67057f262e1e14d9203a47cdb62dc8d7`. The exact working SNIP, its generator, and its manifest are preserved at their original paths. [Working SNIP construction](../../TORUCA_VNOTE_TRACE.md#known-working-snip-baseline)

The [generator](../make_wrapped_details.py) uses the working vNote 1.1 envelope with `X-DOCOMO-TYPE:CARD`, `X-DOCOMO-TRCV:2.0`, and `X-DOCOMO-FILESIZE:427byte`. The decoded header switches to `Version: 2.0` and `Type: CARD`. The base metadata stays byte-identical, including the reserved `.invalid` placeholder URL and `data1`, `data2`, and `data3`. A single `multipart/related` MIME entity follows the metadata. Its sole part is `text/html; charset=Shift_JIS` with `8bit` transfer encoding, and its sole visible text is `DETAILS BODY OK - 表示確認`. No HTML link, script, external resource, or installer content is present. The generator verifies strict Base64 decoding, 76-column framing, CRLF, the closing MIME boundary, and the exact Shift-JIS HTML. Preserved SDK User Guide, §§12.15 and 12.46 (referenced artifact excluded from this release)

During setup the session had no readable Panasonic USB descriptor in sysfs, no `/dev/bus/usb`, and no handset FAT mount. The copy helper stopped at USB identification in that session. The operator later supplied the handset result above. The mode for the file copy is `設定 → その他 → USBモード設定 → microSDモード`. [P905i manual, p. 300](https://www.docomo.ne.jp/binary/pdf/support/manual/p905i/P905i_J_16.pdf#page=30)

From an Ekibox terminal with the card mounted read/write, run:

```sh
/usr/bin/python3 <project-root>/toruca-reference/copy_details_render_test.py
```

The helper reports the detected Panasonic VID/PID and device address, requires `04da:2144` with a mass-storage interface, identifies the FAT mount through that USB parent, and checks the existing `TRC003` file against the working hash. It creates an entirely new `TRC004` folder and exclusively creates the one test file. An existing `TRC004` stops the command. After writing, it reads the file back and prints its checksum.

After the command succeeds, eject the card volume from Ekibox and leave USB card access. On the P905i, open `MENU → おサイフケータイ → トルカ → microSD → TRC004`. Open the single item, whose base title is `data1`. Look for `DETAILS BODY OK - 表示確認` in the open view. If only the base card appears or the phone asks to connect or download, stop and report the screen or decline the prompt. Leave `詳細` download, `トルカ更新`, and `本体へコピー` untouched. [P905i manual, pp. 226–229](https://www.docomo.ne.jp/binary/pdf/support/manual/p905i/P905i_J_12.pdf#page=4)
