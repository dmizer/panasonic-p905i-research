# Panasonic handset GPL source preservation

The SoftBank and DoCoMo distribution URLs are independently documented in carrier manuals. The 2008 mirror and all three 920P filenames are documented by the person who reported obtaining them. This pass recovered no source archives, download URLs for the individual files, or original checksums. Access to several archive indexes was inconclusive.

## Provenance and model coverage

| Lead | What the surviving evidence establishes |
| --- | --- |
| Original 920P release | On 1 May 2008, the HowardForums thread pointed to the Features page under `http://mb.softbank.jp/mb/product/3G/920p/` and described an IMEI prompt. On 31 May, a 920P owner using the handle `ssssteve` listed the files below. Their 5 June post pointed to `http://920p.4shared.com/`. The public thread supplies no file IDs, lengths, or hashes. The 920P printed manual points to the GPL/LGPL readme on its companion disc. [First-person thread](https://www.howardforums.com/threads/lgpl-source-code-for-panasonic-920p-what.1365028/) · [SoftBank 920P manual](https://broadband.mb.softbank.jp/mb/support/3G/product/920p/920p_instruction.pdf) |
| Panasonic SoftBank distribution | The 930P leaflet documents `http://panasonic.jp/mobile/gpl-s/`. The SoftBank 301P notices independently document that URL and `http://panasonic.jp/mobile/gpl-s/english.html`, and publish `pmc-cs@gg.jp.panasonic.com` as the source contact. These notices establish those entry points for their respective models. The 920P's presence on either Panasonic index remains unverified. [930P source offer, p. 1](https://broadband.mb.softbank.jp/mb/support/3G/product/930p/930p_caution.pdf) · [301P Japanese notice](https://www.softbank.jp/mobile/set/data/support/product/301p/download/pdf/301p_caution.pdf) · [301P English guide, p. 9-17](https://www.softbank.jp/en/mobile/set/data/support/users-guide/shared/301p/301p_en_userguide.pdf) |
| Panasonic DoCoMo distribution | The DoCoMo P-07C guide documents `http://panasonic.jp/mobile/gpl/`. The later P-02E guides corroborate the Japanese URL and give `http://panasonic.jp/mobile/gpl/english.html` for English, with the same historical contact. The P-01H manual also gives the Japanese URL and contact for a later FOMA model. No surviving page listing the P905i, P905iTV, or P906i was located. [P-07C guide, p. 73](https://www.docomo.ne.jp/binary/pdf/support/manual/P-07C_J_All.pdf) · [P-02E Japanese guide, p. 101](https://www.docomo.ne.jp/binary/pdf/support/manual/P-02E_J_01.pdf) · [P-02E English guide, p. 347](https://www.docomo.ne.jp/english/binary/pdf/support/trouble/manual/download/P-02E_E_01.pdf) · [P-01H manual, p. 86](https://www.docomo.ne.jp/binary/pdf/support/manual/P-01H_J_01.pdf) |
| P905i-specific source instructions | DoCoMo's P905i manual directs owners to the Japanese `readme.txt` in the bundled GPL/LGPL folder. The Japanese manual renders the folder as `GPL・LGPL等について`. The on-disc text is still needed to establish the period P905i URL, offer terms, and package list. The P905iTV and P906i manuals identify their own bundled readmes. [P905i official English manual](https://www.docomo.ne.jp/english/binary/pdf/support/trouble/manual/download/p905i/P905i_E_All.pdf) · [Japanese manual mirror](https://manualzilla.com/doc/6588899/%E5%8F%96%E6%89%B1%E8%AA%AC%E6%98%8E%E6%9B%B8-foma-p905i-%E6%97%A5%E6%9C%AC%E8%AA%9E) · [P905iTV manual](https://www.docomo.ne.jp/binary/pdf/support/manual/p905itv/P905iTV_J_All.pdf) · [P906i manual](https://www.docomo.ne.jp/binary/pdf/support/manual/p906i/P906i_J_All.pdf) |

Exact archive names from the 31 May 2008 post

- `920p_linux-2.4.20.tgz`
- `920p_glibc-2.3.2.tgz`
- `920p_gtk+-1.2.10.tgz`

The contact address is historical. Its current availability and whether Panasonic can provide the older archives are unverified. No messages were sent.

## Search record

| Search | Observed result |
| --- | --- |
| All three quoted filenames, individually and together, plus the reported mirror hostname | The public indexed match was the HowardForums thread. Searches for direct 4shared links and looser 920P filename/version combinations yielded no recoverable payload. |
| Original SoftBank product URL, 4shared hostname, and both Panasonic directories and English pages | Browser fetches failed with cache-miss, inaccessible, or non-retryable responses. No directory listing, file links, or origin HTTP status were established. |
| Internet Archive | Tried item-catalog searches for Panasonic 920P and P905i disc/source terms, Wayback date and wildcard replay, the availability API, and CDX queries. Catalog queries yielded no indexed relevant item and the direct archive requests did not return usable index or capture data. The outstanding lookup prefixes are `920p.4shared.com/*`, `mb.softbank.jp/mb/product/3G/920p/*`, `panasonic.jp/mobile/gpl-s/*`, and `panasonic.jp/mobile/gpl/*`. Capture availability remains unresolved. |
| Other preservation indexes | Site-restricted public searches for GitHub, GitLab and Software Heritage surfaced no model-specific source. Direct GitHub, GitLab, grep.app and Software Heritage searches, Arquivo.pt URL history, and the Common Crawl 2014-52 index query returned no usable results in the browser. These direct checks could not establish repository or crawl coverage. |
| Local inputs | Project and Downloads filename search found no corresponding archive. Shell probes failed DNS resolution for archive, preservation, and vendor hosts. The browser did retrieve the published manuals and first-person report. |

Reproducible archive lookups recorded for a network that can reach the indexes. The Wayback CDX queries deliberately keep redirects, which could expose the old 4shared folder ID or a new download host.

- [Wayback CDX for the 4shared mirror](https://web.archive.org/cdx/search/cdx?url=920p.4shared.com%2F%2A&output=json)
- [Wayback availability near the 2008 SoftBank release](https://archive.org/wayback/available?url=mb.softbank.jp%2Fmb%2Fproduct%2F3G%2F920p%2F&timestamp=20080501)
- [Wayback CDX for Panasonic's SoftBank directory](https://web.archive.org/cdx/search/cdx?url=panasonic.jp%2Fmobile%2Fgpl-s%2F%2A&output=json)
- [Wayback CDX for Panasonic's DoCoMo directory](https://web.archive.org/cdx/search/cdx?url=panasonic.jp%2Fmobile%2Fgpl%2F%2A&output=json)
- [Wayback availability for the DoCoMo English URL](https://archive.org/wayback/available?url=http%3A%2F%2Fpanasonic.jp%2Fmobile%2Fgpl%2Fenglish.html)

## Firmware comparison baseline

The original NOR, OneNAND and OOB hashes passed again. A read of the working NOR copy confirmed the `UNIPHIER4M` name at `0x07d3973c`, the Linux 2.4.20 / MontaVista GCC 3.3.1-7.0.24.custom banner at `0x07d375b8`, and the Cramfs magic at `0x00b80000`. The existing static trace locates the machine descriptor at `0x07b4d404`, board fixup at `0x07b43fc4`, and the serial registration for line 0 with IRQ 20 and mapped registers at `0xf1110000`. These are comparison anchors for a recovered vendor tree. Original manifest (referenced artifact excluded from this release) · [Board evidence](CUSTOM_FIRMWARE_FEASIBILITY.md) · [Serial trace](UART_FEASIBILITY.md) · [Flash inventory](README.md)

When an archive becomes available, retain the downloaded bytes with the filename, URL or donor provenance, archived timestamp when applicable, byte length and SHA-256. Check the gzip stream and list tar members before unpacking a separate working copy. Compare board registration and fixups, serial setup, MTD declarations, and build configuration against the P905i anchors. Identify which files or patches differ from upstream. A Linux 2.4.20 version string alone cannot establish a board match. Package verification and source-level comparison remain pending an archive. The handset was untouched.
