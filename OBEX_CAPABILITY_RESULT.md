# P905i default OBEX capability query

2026-11-21, 18:27 JST. Communication mode `04da:2143`, USB bus 1, device
87. Binary usbmon1 capture recorded 116 packets, 52 matching the handset,
with zero reported kernel drops. The capture and raw replies (referenced artifact excluded from this release)
are private and covered by the SHA-256 manifest (referenced artifact excluded from this release).

| Step | Request | Reply |
| --- | --- | --- |
| CONNECT | `80 00 07 10 00 01 00` | `a0 00 07 10 00 20 00` |
| Capability GET | `83 00 18 42 00 15 78 2d 6f 62 65 78 2f 63 61 70 61 62 69 6c 69 74 79 00` | `c0 00 03` |
| DISCONNECT | `81 00 03` | `a0 00 03` |

The three bulk OUTs and matching bulk INs all completed with USB status
0. Untargeted CONNECT succeeded with OBEX 1.0, flags zero, client receive
limit 256 bytes and handset receive limit 8192 bytes. No Connection ID
or authentication challenge was present.

The GET has opcode 0x83 (final GET), packet size 0x0018, and Type header
0x42 of size 0x0015 including the terminating NUL. The payload is
`x-obex/capability`. The handset answered with OBEX 0xC0 (Bad Request)
about 1.74 ms after USB OUT completion. The response was a complete
three-byte rejection, with no headers, explanation, authentication
challenge, Continue, or body. No continuation, alternative query,
or credential was sent. No capability XML or manufacturer/model,
object type or service fields were returned. This result establishes
rejection of this request in the default session. It does not
identify the handset's reason or characterize other services.

FOMA SET_LINK and activation succeeded before the exchange and
deactivation and CLEAR_LINK were acknowledged afterward. The probe
released interfaces 3 and 2, restored cdc_acm on interface 2, and
subsequent sysfs inspection showed both interfaces bound. The
post-cleanup CDC SET_LINE_CODING request stalled with status -32
(setup `21 20 00 00 02 00 07 00`). This happened after the GET
response, DISCONNECT and link cleanup.
