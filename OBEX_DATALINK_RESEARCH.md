# P905i FOMA USB and DoCoMo keitai datalink

## Transport and service targets

DoCoMo's FOMA USB reference v1.1, §5.2.2.3 and Table 5.2-3,
specifies OBEX frames on the bulk data interface. The link-state
operations in §8 apply to the USB pipe group. The established USB
mode value `0x60` selects this transport and is independent of an
OBEX CONNECT Target header. These sections supply no list of P905i
OBEX targets, names or MIME types. [FOMA USB reference v1.1, published
by DoCoMo and mirrored by Manualzilla](https://manualzilla.com/doc/6533228/foma-usb-%E3%82%A4%E3%83%B3%E3%82%BF%E3%83%95%E3%82%A7%E3%83%BC%E3%82%B9%E3%82%92%E5%88%A9%E7%94%A8%E3%81%99%E3%82%8B%E3%81%9F%E3%82%81%E3%81%AE%E6%8A%80%E8%A1%93%E5%8F%82%E8%80%83%E8%B3%87%E6%96%99)

Local `xp/p905i_ob.inf.txt`, sections `[DCMMfg]` and
`[wusen.NT.Service_Inst]`, maps the P905i OBEX child to a Windows
Ports-class driver, `p905i_fn.sys`. An ASCII and UTF-16LE string
search in that binary and `p905i_ct.sys` for OBEX service and Java
markers turned up the child label `OBEX` in `p905i_ct.sys`.
This limited scan supplies no application-layer target or request
table. The captured default CONNECT with no Target returned
`a0 00 07 10 00 20 00` with no response headers. It confirms a
default session. Targeted services, folder listing and object types
remain untested. [Live result](OBEX_CONNECT_RESULT.md)

The P905i manual names datalink for USB OBEX on printed pp. 380 and
383. Its Bluetooth Object Push service for phonebook entries and
Serial Port service used by some iAppli are separate profiles.
Those descriptions do not specify USB targets. [P905i owner's
manual](https://www.docomo.ne.jp/english/binary/pdf/support/trouble/manual/download/p905i/P905i_E_All.pdf)

## Datalink object categories and identification

DoCoMo's launch announcement lists phonebook, mail, schedule,
bookmarks, My Picture, i-motion, Melody and My Documents. The
version 1.6 user guide also describes ToDo, text memos, ToruCa,
i-schedule and location-notification destinations. It distinguishes
bulk read from PC-to-phone write and documents model-dependent
categories, data and copy restrictions. These are product-level
categories, and the guide does not provide corresponding wire
Target bytes, Type strings, or object paths. Do not infer a full
P905i category list from a multi-model manual. [DoCoMo launch
announcement](https://www.docomo.ne.jp/info/news_release/page/20061004b.html)
· [Datalink v1.6 user guide, §2.2 and category chapters](https://manualzilla.com/doc/6692581/%E3%83%89%E3%82%B3%E3%83%A2%E3%82%B1%E3%83%BC%E3%82%BF%E3%82%A4datalink-%E5%8F%96%E6%89%B1%E8%AA%AC%E6%98%8E%E6%9B%B8-ver.1.6)

Datalink's handset-authentication settings display a connected
phone's model, phone number and manufacturing/serial number.
This is evidence of identification at the application UI. The
guide does not say which transport or commands obtained those
fields, what each firmware exposes, or whether the initial ID
step itself needs authentication. The UI's model-specific
enablement could also reflect a local model table. The user guide
documents authenticated read workflows. The model and displayed
capabilities are therefore insufficient to derive a safe,
metadata-only datalink request. [Datalink v1.6 guide, §§2.2,
15.6.2, 15.9 and user settings](https://manualzilla.com/doc/6692581/%E3%83%89%E3%82%B3%E3%83%A2%E3%82%B1%E3%83%BC%E3%82%BF%E3%82%A4datalink-%E5%8F%96%E6%89%B1%E8%AA%AC%E6%98%8E%E6%9B%B8-ver.1.6)

## Standard read-only candidate

IrDA OBEX 1.3 §§8.5.3 and 9.3.5 describe a GET with a Type header
of `x-obex/capability` after an untargeted CONNECT. If supported,
the returned capability XML can describe model/manufacturer,
optional firmware and identifiers, accepted object types and
advertised services. Services need not all be advertised. Another
standard Type, `x-obex/object-profile`, concerns a specific
object type and is secondary to capability discovery. The P905i
accepted the default CONNECT with OBEX 1.0. A subsequent
connection and standards-form capability GET returned OBEX
0xC0 (Bad Request) with no headers or body. The reply applies to
the tested session and gives no information about other services.
See [live result](OBEX_CAPABILITY_RESULT.md). [IrDA OBEX 1.3 specification, §§8.5.3,
9.3](https://www.irda.org/standards/pubs/OBEX13.pdf)

## iAppli and binary availability

The reviewed datalink categories and workflows document no
iAppli enumeration, package export, JAR/JAM import, ScratchPad
restore, registration, or installation operation. The P905i
manual documents iAppli microSD movement in a separate
handset workflow, including Move to phone on p. 298. This
leaves no verified datalink installation lead. [P905i data
management manual, pp. 293 and 298](https://www.docomo.ne.jp/binary/pdf/support/manual/p905i/P905i_J_16.pdf)

A Wayback URL points to the original-publisher installer
`datalink_setup_1.9.8.26.exe`. No installer was found in a
filename scan of the local workspace and reference files.
The archive URL was inaccessible through the browsing tool,
and the shell returned DNS error 6 for web.archive.org.
The binary was therefore unavailable for static inspection.
A verified copy would allow offline extraction of model profiles,
protocol modules, and help resources to check for actual Targets,
object headers and identification requests. The manufacturer
ended downloads in June 2015. [Installer archive lead](https://web.archive.org/web/20150416025238/http://datalink.nttdocomo.co.jp/data/datalink/datalink_setup_1.9.8.26.exe)
· [DoCoMo end-of-distribution notice](https://www.docomo.ne.jp/info/notice/page/150601_00_m.html)

The original documentation pass made no live requests or software installations.
