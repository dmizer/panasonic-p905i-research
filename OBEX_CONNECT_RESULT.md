# P905i default OBEX connection

2026-11-21 at 18:09 JST. P905i 04da:2143, USB bus 1, address 87.
Original Cable 02, Communication mode. The host ran the prepared
connection-only probe with temporary `cdc_acm` detachment. The
binary capture (referenced artifact excluded from this release) and
probe log (referenced artifact excluded from this release) are preserved in
the private capture directory and covered by its SHA-256 manifest.
The capture contains 144 packets, of which 64 match bus 1/address 87,
with zero reported kernel drops.

## Requests and outcomes verified in the capture

The completion status for each request and matching response in the table
was 0. Control requests went to the default control pipe. Vendor
notifications came from interrupt IN 0x86. OBEX requests went to bulk
OUT 0x08 and replies came from bulk IN 0x87.

| Step | Request bytes | Handset response bytes |
| --- | --- | --- |
| SET_LINK | Setup `41 62 00 00 02 00 03 00`, payload `03 60 c0` | `c1 31 01 00 02 00 00 00` |
| Activate mode 0x60 | Setup `41 60 60 00 02 00 00 00` | `c1 31 01 60 02 00 00 00` |
| Clear halt on bulk IN | Setup `02 01 00 00 87 00 00 00` | Successful USB control completion |
| Default CONNECT | `80 00 07 10 00 01 00` | `a0 00 07 10 00 20 00` |
| DISCONNECT | `81 00 03` | `a0 00 03` |
| Deactivate | Setup `41 60 00 00 02 00 00 00` | `c1 31 01 00 02 00 00 00` |
| CLEAR_LINK | Setup `41 63 00 00 02 00 00 00` | `c1 31 01 ff 02 00 00 00` |

CONNECT was accepted at the OBEX layer. The client advertised 256 bytes
and the handset advertised 8192 bytes as their respective receive
packet limits. Both used OBEX 1.0 and flags zero. The handset reply
had no headers, so there was no Connection ID or authentication
challenge. DISCONNECT followed and received its own OBEX success
reply. No object operation or credential was sent.

The probe released interfaces 3 and 2 and restored `cdc_acm` on
interface 2. Subsequent sysfs inspection showed it bound to both
interfaces. The capture's lone `-32` completion was a post-cleanup
CDC SET_LINE_CODING stall at 18:09:19.791 JST (setup
`21 20 00 00 02 00 07 00`), after both OBEX responses and the
CLEAR_LINK acknowledgment. The capture also contains canceled polling
reads (status `-2`).

The user supplied a handset photo showing 「データ通信」「中断されました」
(“Data communication was interrupted”). This is a status dialog with
an OK button. The photo supplies no timing for the display and the
capture cannot establish which local UI transition caused it. The wire
exchange confirms session acceptance and disconnection. Access to
objects and application installation remain untested.
