# USB transport baseline v1

Frozen host-side USB transport abstraction and independent virtual-device regression suite. The library separates enumeration/interface/endpoint discovery and standard control, bulk, and interrupt transfers from device-specific commands and authorization.

## Run the offline regressions

From this directory, install Python 3 and PyUSB (`pyusb`) from their upstream distributions, then run:

```sh
sha256sum -c SHA256SUMS
python3 -B -m unittest discover -s tests -p 'test_usb*.py' -v
```

The suite uses synthetic descriptor bytes, queues, and fault injection. It does not open a physical handset or send service commands. It covers bidirectional control/bulk/interrupt transfers, exact-length buffering, short transfers, timeouts, stalls, disconnect handling, interface cleanup, and archived P905i topology discovery.

## Physical evidence boundary

The detailed `USB_TRANSPORT.md` record documents read-only standard descriptor requests and owner-performed harmless communication-mode modem queries. A later SET_LINK response varied unexpectedly and remains unresolved device-session behavior; it was not classified as a transport defect. The transport library does not detach kernel drivers, change USB modes, reset the phone, or write firmware.
