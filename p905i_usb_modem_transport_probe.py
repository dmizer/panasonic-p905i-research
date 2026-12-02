#!/usr/bin/env python3
"""Replay three previously verified read-only P905i modem AT queries."""

import argparse
import json
import math
from pathlib import Path
import sys
from time import monotonic

from usb_transport import TransportError, TransferTimeout, USBTransport, describe, discover


SYSFS = Path("/sys/bus/usb/devices")
COMMANDS = (
    (b"AT\r", (b"OK",)),
    (b"ATI1\r", (b"FOMA P905i", b"OK")),
    (b"AT+CCLK?\r", (b"ERROR",)),
)
FINAL = (b"OK", b"ERROR")
IDENTIFICATION_REPLY = b"ATI1\r\r\nFOMA P905i\r\n\r\nOK\r\n"


def log(event, **details):
    print(json.dumps({"event": event, **details}), flush=True)


def read_attribute(node, name):
    return (node / name).read_text().strip()


def snapshot(bus, address):
    for node in SYSFS.iterdir():
        try:
            vid_pid = read_attribute(node, "idVendor"), read_attribute(node, "idProduct")
            location = int(read_attribute(node, "busnum")), int(read_attribute(node, "devnum"))
        except (FileNotFoundError, NotADirectoryError):
            continue
        if vid_pid != ("04da", "2143") or location != (bus, address):
            continue
        drivers = {}
        for number in (0, 1):
            interface = node.with_name(f"{node.name}:1.{number}")
            if int(read_attribute(interface, "bInterfaceNumber"), 16) != number:
                raise RuntimeError("modem interface identity changed")
            if int(read_attribute(interface, "bAlternateSetting")) != 0:
                raise RuntimeError("modem interface is outside alternate setting zero")
            driver = interface / "driver"
            drivers[number] = driver.readlink().name if driver.is_symlink() else None
        return {"path": node.name, "drivers": drivers}
    raise RuntimeError("expected communication-mode P905i is absent")


def verify_layout(device):
    config, = describe(device)
    interfaces = {intf.number: intf for intf in config.interfaces if intf.alternate == 0}
    expected = {
        0: ((2, 0x88, 1), {0x81: ("interrupt", 16)}),
        1: ((0x0a, 0, 0), {0x03: ("bulk", 64), 0x82: ("bulk", 64)}),
    }
    if config.value != 1:
        raise RuntimeError("unexpected configuration")
    for number, (class_code, endpoints) in expected.items():
        intf = interfaces[number]
        observed = {ep.address: (ep.kind, ep.max_packet_size) for ep in intf.endpoints}
        if intf.class_code != class_code or observed != endpoints:
            raise RuntimeError(f"modem descriptor mismatch for interface {number}")


def receive(link, address, length, deadline):
    timeout = math.ceil((deadline - monotonic()) * 1000)
    if timeout <= 0:
        raise TransferTimeout(f"read {address:#04x}", "response deadline")
    data = link.read(address, length, timeout_ms=timeout)
    log("in", endpoint=f"{address:#04x}", requested=length, bytes=len(data), hex=data.hex(" "))
    return data


def modem_control(link, name, request, value, payload, acknowledgment):
    result = link.control_out(0x41, request, value, index=0, data=payload, timeout_ms=1500)
    log("control-out", operation=name, request=f"{request:#04x}", value=value,
        bytes=result, hex=payload.hex(" "))
    deadline = monotonic() + 3
    while True:
        notice = receive(link, 0x81, 16, deadline)
        if len(notice) >= 4 and notice[:2] == b"\xc1\x31":
            actual = int.from_bytes(notice[2:4], "little")
            if actual != acknowledgment:
                raise RuntimeError(f"{name} returned acknowledgment {actual:#06x}")
            log("modem-ack", operation=name, value=f"{actual:#06x}")
            return


def query(link, command, expected):
    name = command[:-1].decode("ascii")
    sent = link.write(0x03, command, timeout_ms=1500)
    log("bulk-out", command=name, endpoint="0x03", bytes=sent, hex=command.hex(" "))
    deadline = monotonic() + 3
    reply = bytearray()
    while len(reply) < 4096:
        packet = receive(link, 0x82, 64, deadline)
        reply.extend(packet)
        lines = tuple(line for line in bytes(reply).splitlines()
                      if line and line != command[:-1])
        if reply.endswith((b"\r", b"\n")) and lines and lines[-1] in FINAL:
            consistent = lines == expected
            log("response", command=name, bytes=len(reply), hex=reply.hex(" "),
                lines=[line.decode("ascii", errors="replace") for line in lines], matches=consistent)
            if not consistent:
                raise RuntimeError(f"{name} differs from the archived response")
            return
    raise RuntimeError(f"{name} exceeded the response buffer")


class ExactReadTransport(USBTransport):
    def read(self, address, size, *, timeout_ms=None):
        data = super().read(address, size, timeout_ms=timeout_ms)
        if address == 0x82:
            log("buffered-in", endpoint="0x82", requested=size, bytes=len(data),
                hex=data.hex(" "))
        return data


def query_exact(link):
    command = b"ATI1\r"
    sent = link.write(0x03, command, timeout_ms=1500)
    log("bulk-out", command="ATI1", endpoint="0x03", bytes=sent, hex=command.hex(" "))
    reply = link.read_exact(0x82, len(IDENTIFICATION_REPLY), timeout_ms=3000)
    matches = reply == IDENTIFICATION_REPLY
    log("exact-response", command="ATI1", expected=len(IDENTIFICATION_REPLY),
        bytes=len(reply), hex=reply.hex(" "), matches=matches)
    if not matches:
        raise RuntimeError("ATI1 exact read differs from the archived reply")


def query_reference_set(link):
    for command, expected in COMMANDS:
        query(link, command, expected)


def exchange(link, run_queries=query_reference_set):
    modem_control(link, "SET_LINK", 0x62, 0, b"\x03\x01\xc0", 0x0001)
    try:
        modem_control(link, "activate", 0x60, 1, b"", 0x0101)
        run_queries(link)
    finally:
        # A completed activation can take effect even if its acknowledgment is lost.
        if not link.disconnected:
            modem_control(link, "deactivate", 0x60, 0, b"", 0x0001)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--device", metavar="BUS:ADDRESS", required=True)
    parser.add_argument("--exact", action="store_true",
                        help="run one fixed-length ATI1 read")
    args = parser.parse_args()
    bus, address = map(int, args.device.split(":"))
    before = snapshot(bus, address)
    log("ownership-before", **before)
    if any(before["drivers"].values()):
        raise RuntimeError("modem interfaces are kernel-owned; stopped before claiming or sending")
    devices = [dev for dev in discover(vendor_id=0x04da, product_id=0x2143)
               if (dev.bus, dev.address) == (bus, address)]
    if len(devices) != 1:
        raise RuntimeError("matching P905i is not visible to the transport")
    verify_layout(devices[0])
    transport = ExactReadTransport if args.exact else USBTransport
    run_queries = query_exact if args.exact else query_reference_set
    with transport(devices[0], configuration=1, interfaces={0: 0, 1: 0},
                   require_active_configuration=True) as link:
        log("claimed", interfaces=[0, 1])
        exchange(link, run_queries)
    log("released", interfaces=[1, 0])
    after = snapshot(bus, address)
    log("ownership-after", **after)
    if before != after:
        raise RuntimeError("USB ownership or location changed during probe")
    log("complete", queries=1 if args.exact else len(COMMANDS))


if __name__ == "__main__":
    try:
        main()
    except TransportError as error:
        log("error", message=str(error), partial=error.partial.hex(" "))
        sys.exit(1)
    except (OSError, RuntimeError, ValueError, KeyError) as error:
        log("error", message=str(error))
        sys.exit(1)
