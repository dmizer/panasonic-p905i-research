# DoCoMo keitai datalink 1.9.8.26 acquisition

The original-domain download was subsequently supplied and verified. See
[static analysis and extraction](DATALINK_STATIC_ANALYSIS.md) for the current
status. The failed first acquisition attempts are documented below.

Checked 2026-11-21. The installer was not present in the readable local
workspace under the versioned name, or as a datalink-named EXE, ZIP,
or MSI. The preserved P905i Windows XP package contains the FOMA
drivers and the driver uninstaller. It is a separate package from
the datalink desktop application. The [P905i manual, pp. 380 and
383](https://www.docomo.ne.jp/english/binary/pdf/support/trouble/manual/download/p905i/P905i_E_All.pdf)
describes the CD as containing datalink information and directs users
to the website for the software itself.

## Provenance and acquisition status

| Source | Verifiable evidence and limit |
| --- | --- |
| [Wayback replay of the DoCoMo installer](https://web.archive.org/web/20150416025238/http://datalink.nttdocomo.co.jp/data/datalink/datalink_setup_1.9.8.26.exe) | Points to the original publisher domain and exact versioned filename. The browsing tool could not fetch the binary or the CDX/availability metadata. Shell curl returned error 6, `Could not resolve host: web.archive.org`. The requested replay timestamp has not been verified against a downloaded payload. |
| [BB-8's February 2026 post](https://note.com/dockingbay94/n/naac39300b232) and its [Box share](https://app.box.com/s/3k6jcp6mx751t3nj1mj1zvgd0j8arys8) | The author describes having used datalink and links a file under the exact installer name. The browsing tool loaded the Box JavaScript shell only. Shell curl returned error 6, `Could not resolve host: app.box.com`. This documents the mirror's source link and uploader context. Authenticity as original publisher bytes is unverified. |
| [DoCoMo end-of-distribution notice](https://www.docomo.ne.jp/info/notice/page/150601_00_m.html) | Official distribution and the datalink site ended on 2015-06-30. |

No executable bytes or publisher digest were obtained. There is no
installer SHA-256 or extraction manifest to report. Static extraction
is blocked on obtaining the file. A copy from the original-domain
archive is preferable. If only the mirror is available, record its
source, file size, hash, PE version resource and any Authenticode
signer/timestamp evidence. Compare with an independently sourced copy
if possible. A matching filename or a locally recorded digest by itself
does not establish publisher authenticity.

Once a copy is available, the installed `7z` tool can list the
container without executing it. Inspect the container type before
selecting the extractor. Record each nested container and each
extracted file in the SHA-256 manifest. The binary evidence sought is
the P905i model-table key or dispatch branch and the cross-references
to code building OBEX Target and Type headers, authentication messages,
or device-information reads. Document UI/resource strings independently
of code paths that actually transmit them.

## Current evidence

The [documentation review](OBEX_DATALINK_RESEARCH.md) identifies
documented user-data backup, transfer, and synchronization features.
It provides no evidence of a Java package installer or application
manager in datalink. The P905i USB INF explicitly identifies the OBEX
transport child. That driver evidence supplies no datalink Target,
Type, authentication sequence, or device-information request. Those
version-specific questions remain open pending the installer or an
existing extracted copy.

No installer was run and no handset requests were sent during this
acquisition pass.
