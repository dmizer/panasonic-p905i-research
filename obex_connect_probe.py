"""Connect and disconnect once on the P905i OBEX child, with binary usbmon capture."""
import argparse
import os
from pathlib import Path
import queue
import select
import signal
import struct
import subprocess
import tempfile
import threading
import time

from at_encapsulated_probe import PHONE, address, log, next_notification
from modem_probe import start_reader

CONTROL = 2
DATA = 3
TIMEOUT_MS = 1500
ACK_WINDOW = 10
REPLY_WINDOW = 3
CONNECT = bytes.fromhex("80 00 07 10 00 01 00")


def link_request(device, notices, request, value=0, payload=b""):
    setup = struct.pack("<BBHHH", 0x41, request, value, CONTROL, len(payload))
    log(f"USB control setup={setup.hex(' ')} data={payload.hex(' ') or '(none)'}")
    since = time.monotonic()
    count = device.ctrl_transfer(0x41, request, value, CONTROL, payload, TIMEOUT_MS)
    log(f"USB control OUT completed length={count}")
    if count != len(payload):
        raise RuntimeError("Short FOMA link request")
    notice = next_notification(notices, since, time.monotonic() + ACK_WINDOW, 0x31)
    if (len(notice) != 8 or notice[:3] != b"\xc1\x31\x01"
        or notice[4:] != struct.pack("<HH", CONTROL, 0)
        or (request == 0x60 and notice[3] != value)):
        raise RuntimeError(f"Unexpected FOMA acknowledgment {notice.hex(' ')}")
    log(f"FOMA acknowledgment {notice.hex(' ')} current mode=0x{notice[3]:02x}")


def exchange(output, incoming, packet):
    since = time.monotonic()
    log(f"OBEX OUT 0x08 bytes={packet.hex(' ')}")
    count = output.write(packet, timeout=TIMEOUT_MS)
    log(f"OBEX USB OUT completed length={count}")
    if count != len(packet):
        raise RuntimeError("Short OBEX write")
    reply = bytearray()
    deadline = time.monotonic() + REPLY_WINDOW
    while (left := deadline - time.monotonic()) > 0:
        try:
            stamp, data = incoming.get(timeout=left)
        except queue.Empty:
            break
        if isinstance(data, Exception):
            raise data
        if stamp < since:
            continue
        reply.extend(data)
        if len(reply) >= 3:
            size = int.from_bytes(reply[1:3], "big")
            if not 3 <= size <= 256 or len(reply) > size:
                raise RuntimeError(f"Malformed or oversized OBEX response: {reply.hex(' ')}")
            if len(reply) == size:
                log(f"OBEX response code=0x{reply[0]:02x} bytes={reply.hex(' ')}")
                return bytes(reply)
    raise TimeoutError(f"No complete OBEX response; received {reply.hex(' ') or 'no bytes'}")


def parse_connect_headers(reply):
    # Rejected CONNECT packets can be common responses with no fixed fields.
    if len(reply) < 7:
        if reply[0] == 0xA0:
            raise RuntimeError("Successful CONNECT omitted mandatory fields")
        return b"", False
    connection_id = b""
    challenged = False
    offset = 7
    while offset < len(reply):
        kind = reply[offset]
        family = kind >> 6
        if family < 2:
            if offset + 3 > len(reply):
                raise RuntimeError("Truncated OBEX header length")
            size = int.from_bytes(reply[offset + 1:offset + 3], "big")
            if size < 3:
                raise RuntimeError("Invalid OBEX header length")
        else:
            size = 2 if family == 2 else 5
        if offset + size > len(reply):
            raise RuntimeError("Truncated OBEX header")
        if kind == 0xCB:
            connection_id = reply[offset:offset + size]
        if kind == 0x4D:
            challenged = True
        offset += size
    return connection_id, challenged


def probe(device, expected, allow_detach):
    import usb.util

    cfg = device.get_active_configuration()
    control, data = cfg[(CONTROL, 0)], cfg[(DATA, 0)]
    interrupt = {ep.bEndpointAddress: ep for ep in control}
    bulk = {ep.bEndpointAddress: ep for ep in data}
    if (cfg.bConfigurationValue != 1
        or (control.bInterfaceClass, control.bInterfaceSubClass, control.bInterfaceProtocol) != (2, 0x88, 1)
        or data.bInterfaceClass != 0x0A
        or {ep: desc.bmAttributes & 3 for ep, desc in interrupt.items()} != {0x86: 3}
        or {ep: desc.bmAttributes & 3 for ep, desc in bulk.items()} != {0x08: 2, 0x87: 2}):
        raise RuntimeError("Live descriptors do not match the recovered OBEX mapping")

    claimed, listeners, stop = [], [], threading.Event()
    detached = linked = active = False
    try:
        if device.is_kernel_driver_active(CONTROL):
            sys_interface = PHONE.parent / f"{PHONE.name}:1.{CONTROL}"
            driver = (sys_interface / "driver").resolve(strict=True).name
            if not allow_detach or driver != "cdc_acm":
                raise RuntimeError(f"Interface {CONTROL} is bound to {driver}")
            for tty in (sys_interface / "tty").glob("ttyACM*"):
                check = subprocess.run(["fuser", f"/dev/{tty.name}"], capture_output=True)
                if check.returncode != 1 or check.stdout or check.stderr:
                    raise RuntimeError(f"Cannot confirm {tty.name} is idle")
            device.detach_kernel_driver(CONTROL)
            detached = True
            log("Temporarily detached cdc_acm from interface 2")
        for number in (CONTROL, DATA):
            if device.is_kernel_driver_active(number):
                raise RuntimeError(f"Interface {number} has a kernel driver")
            usb.util.claim_interface(device, number)
            claimed.append(number)
            log(f"Claimed interface {number}")
        notices = start_reader(interrupt[0x86], 16, stop, listeners)
        if address() != expected:
            raise RuntimeError("P905i USB address changed")
        link_request(device, notices, 0x62, payload=b"\x03\x60\xc0")
        linked = True
        link_request(device, notices, 0x60, 0x60)
        active = True
        log("Resetting bulk IN pipe 0x87 (standard endpoint clear-halt)")
        device.clear_halt(0x87)
        log("Bulk IN 0x87 reset completed")
        incoming = start_reader(bulk[0x87], 256, stop, listeners)
        response = exchange(bulk[0x08], incoming, CONNECT)
        connection_id, challenged = parse_connect_headers(response)
        if response[0] == 0xC1 or challenged:
            log("Authentication requested or access denied. No credentials supplied.")
        if response[0] == 0xA0:
            disconnect = struct.pack(">BH", 0x81, 3 + len(connection_id)) + connection_id
            response = exchange(bulk[0x08], incoming, disconnect)
            if response[0] != 0xA0:
                raise RuntimeError("Handset did not acknowledge OBEX DISCONNECT")
        else:
            log("Default OBEX CONNECT was not accepted; no other target or object operation attempted")
    finally:
        try:
            try:
                if active and address() == expected:
                    link_request(device, notices, 0x60)
            finally:
                if linked and address() == expected:
                    link_request(device, notices, 0x63)
        finally:
            stop.set()
            for thread in listeners:
                thread.join()
            try:
                for number in reversed(claimed):
                    usb.util.release_interface(device, number)
                    log(f"Released interface {number}")
            finally:
                if detached and address() == expected:
                    device.attach_kernel_driver(CONTROL)
                    log("Restored cdc_acm on interface 2")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--detach-cdc-acm", action="store_true",
                        help="temporarily detach and restore the idle OBEX cdc_acm binding")
    args = parser.parse_args()
    import usb.core
    import usb.util

    expected = address()
    bus, devnum = expected
    if bus != 1 or not Path("/dev/usbmon1").exists():
        raise RuntimeError("Binary usbmon1 device is unavailable")
    if not Path(f"/dev/bus/usb/{bus:03}/{devnum:03}").exists():
        raise RuntimeError("P905i USB device node is unavailable")
    fd, path = tempfile.mkstemp(prefix="p905i-obex-connect-", suffix=".pcap")
    os.close(fd)
    log(f"USB bus={bus} device={devnum} VID:PID=04da:2143 capture={path}")
    with subprocess.Popen(["tcpdump", "-Z", "root", "-i", "usbmon1", "-s", "0",
                           "-U", "-w", path], stderr=subprocess.PIPE) as capture:
        try:
            if not select.select([capture.stderr], [], [], 5)[0]:
                raise RuntimeError("tcpdump did not report startup")
            startup = capture.stderr.readline().decode(errors="replace").strip()
            log(startup)
            if "listening on" not in startup:
                raise RuntimeError("tcpdump did not start")
            device = usb.core.find(idVendor=0x04DA, idProduct=0x2143, bus=bus, address=devnum)
            if device is None:
                raise RuntimeError("P905i USB device not found")
            try:
                probe(device, expected, args.detach_cdc_acm)
            finally:
                usb.util.dispose_resources(device)
        finally:
            if capture.poll() is None:
                capture.send_signal(signal.SIGINT)
            try:
                _, stats = capture.communicate(timeout=5)
            except subprocess.TimeoutExpired:
                capture.kill()
                _, stats = capture.communicate()
            log(stats.decode(errors="replace").strip())
            if "SUDO_UID" in os.environ:
                os.chown(path, int(os.environ["SUDO_UID"]), int(os.environ["SUDO_GID"]))


if __name__ == "__main__":
    signal.signal(signal.SIGTERM, signal.default_int_handler)
    try:
        main()
    except (Exception, KeyboardInterrupt) as error:
        log(f"Probe stopped: {error!r}")
        raise SystemExit(1)
