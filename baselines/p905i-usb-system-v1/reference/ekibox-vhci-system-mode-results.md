# Ekibox VHCI system-mode result record

Evidence provenance: owner-supplied terminal output and confirmation, 2026-12-02. This is a virtual device attached to Ekibox's Linux host, not a USB session with the physical handset.

| Check | Recorded result |
| --- | --- |
| USB/IP export and Linux attach | Export `127.0.0.1`, bus ID `1-1`, identity `0a3c:000d`; attached on VHCI port 0 as local `5-1`. |
| Kernel enumeration | `lsusb` reported bus 005, device 003, `0a3c:000d`, NTT DoCoMo, FOMA P905i. |
| Default libusb descriptors | Direct libusb returned the 18-byte device and 206-byte configuration descriptors. Combined SHA-256: `e5d316b223fd468eb617e07ee739cb3d08403dafd32709f78dce1d8dc4d50a8f`. |
| Synthetic bidirectional transfers | Bulk OUT `0x08` / IN `0x87` passed with 8-byte and 64-byte test payloads. The owner identifies this run as the system-mode path, where the bulk exchange traverses the polling ARM guest and QEMU UDC fixture. |
| Cleanup | Interface 4 was released, libusb handle closed, temporary ACL restored, VHCI port detached, and local sysfs/usbfs device nodes disappeared. |
| Firmware isolation | Disposable NOR snapshot SHA-256 remained `67a22598b537f60a336a743afbf2f77db581b43b5f2fe9ae2a6966da856c78f9`. No protected dispatcher, flash writer, physical handset, or debug cable was used. |

The terminal evidence verifies host-kernel enumeration and libusb interoperability for the test adapter. EP0 remains answered by the user-mode IPL worker; only synthetic bulk traffic uses the system-mode UDC guest. It does not establish stock USB stack boot, service authorization, or firmware-update behavior.
