"""Read one OBEX capability object from the P905i and capture the exchange."""
import argparse
from contextlib import ExitStack
import json
import math
import os
from pathlib import Path
import select
import signal
import struct
import subprocess
import tempfile
import threading
import time
import xml.etree.ElementTree as ET
from xml.parsers import expat

from modem_probe import start_reader
from obex_connect_probe import (
    CONNECT, CONTROL, DATA, PHONE, REPLY_WINDOW, TIMEOUT_MS, address,
    link_request, log,
)

TYPE = b"x-obex/capability\0"
TYPE_HEADER = struct.pack(">BH", 0x42, 3 + len(TYPE)) + TYPE
LOCAL_PACKET_LIMIT = int.from_bytes(CONNECT[5:7], "big")
MAX_RESPONSES = 16
MAX_RESPONSE_BYTES = MAX_RESPONSES * LOCAL_PACKET_LIMIT
GET_WINDOW = 12


def packet(opcode, headers=b""):
    return struct.pack(">BH", opcode, 3 + len(headers)) + headers


def headers(data):
    offset = 0
    while offset < len(data):
        kind = data[offset]
        family = kind >> 6
        if family in (0, 1):
            if len(data) - offset < 3:
                raise ValueError(f"Truncated OBEX header 0x{kind:02x}")
            size = int.from_bytes(data[offset + 1:offset + 3], "big")
            prefix = 3
        else:
            size = 2 if family == 2 else 5
            prefix = 1
        if size < prefix or offset + size > len(data):
            raise ValueError(f"Invalid length of OBEX header 0x{kind:02x}")
        yield kind, data[offset + prefix:offset + size]
        offset += size


def check_auth(code, fields):
    if code == 0xC1 or any(kind == 0x4D for kind, _ in fields):
        raise RuntimeError("OBEX requested authentication. Cancel any handset prompt; enter no credentials.")


class Session:
    def __init__(self, output, incoming, directory):
        self.output = output
        self.incoming = incoming
        self.directory = directory
        self.peer_limit = LOCAL_PACKET_LIMIT
        self.connection_id = b""
        self.can_disconnect = False

    def exchange(self, request, label, raw, deadline):
        if len(request) > self.peer_limit:
            raise ValueError("OBEX request exceeds the handset's receive limit")
        deadline = min(deadline, time.monotonic() + REPLY_WINDOW)

        def timeout(cap):
            left = deadline - time.monotonic()
            if left <= 0:
                raise TimeoutError(f"{label} deadline expired")
            return min(cap, math.ceil(left * 1000))

        # Connection IDs, if present, remain in the private capture and raw files.
        log(f"{label} OUT 0x08 opcode=0x{request[0]:02x} length={len(request)}")
        count = self.output.write(request, timeout=timeout(TIMEOUT_MS))
        log(f"{label} USB OUT completed length={count}")
        if count != len(request):
            raise RuntimeError(f"{label} short USB write")
        reply = bytearray()
        try:
            while len(reply) < LOCAL_PACKET_LIMIT:
                size = min(self.incoming.wMaxPacketSize, LOCAL_PACKET_LIMIT - len(reply))
                chunk = bytes(self.incoming.read(size, timeout=timeout(REPLY_WINDOW * 1000)))
                raw.write(chunk)
                reply.extend(chunk)
                log(f"{label} USB IN 0x87 completed length={len(chunk)}")
                if len(reply) < 3:
                    continue
                expected = int.from_bytes(reply[1:3], "big")
                if not 3 <= expected <= LOCAL_PACKET_LIMIT or len(reply) > expected:
                    raise ValueError(f"{label} invalid OBEX response length {expected}")
                if len(reply) == expected:
                    log(f"{label} response code=0x{reply[0]:02x} length={expected}")
                    return bytes(reply)
        except Exception:
            code = f"0x{reply[0]:02x}" if reply else "unavailable"
            log(f"{label} incomplete or invalid response, code={code}, bytes saved={len(reply)}")
            raise
        raise ValueError(f"{label} response exceeds the receive limit")

    def connect(self):
        with (self.directory / "connect-response.bin").open("wb") as raw:
            response = self.exchange(CONNECT, "CONNECT", raw, math.inf)
        if response[0] != 0xA0:
            check_auth(response[0], ())
            raise RuntimeError(f"Default CONNECT rejected, code=0x{response[0]:02x}")
        if len(response) < 7:
            raise ValueError("Successful CONNECT omitted its fixed fields")
        version, flags, limit = struct.unpack_from(">BBH", response, 3)
        fields = list(headers(response[7:]))
        ids = [value for kind, value in fields if kind == 0xCB]
        if len(ids) > 1 or ids == [b"\xff" * 4]:
            raise ValueError("Invalid CONNECT Connection ID")
        if ids:
            self.connection_id = b"\xcb" + ids[0]
        self.can_disconnect = True
        log(f"CONNECT peer version={version >> 4}.{version & 15} flags=0x{flags:02x} "
            f"receive limit={limit}; client receive limit={LOCAL_PACKET_LIMIT}")
        check_auth(response[0], fields)
        if version >> 4 != 1 or flags or limit < 255:
            raise ValueError("Unsupported CONNECT version, flags, or receive limit")
        self.peer_limit = limit

    def disconnect(self):
        if not self.can_disconnect:
            log("DISCONNECT skipped because there is no accepted idle OBEX session")
            return
        with (self.directory / "disconnect-response.bin").open("wb") as raw:
            response = self.exchange(packet(0x81, self.connection_id), "DISCONNECT", raw, math.inf)
        if response[0] != 0xA0:
            raise RuntimeError(f"DISCONNECT rejected, code=0x{response[0]:02x}")

    def capability(self):
        deadline = time.monotonic() + GET_WINDOW
        request = packet(0x83, self.connection_id + TYPE_HEADER)
        announced = None
        body = bytearray()
        complete = False
        log(f"GET Type header={TYPE_HEADER.hex(' ')} first packet length={len(request)}")
        try:
            with (self.directory / "capability-response.bin").open("wb") as raw:
                for index in range(1, MAX_RESPONSES + 1):
                    if time.monotonic() >= deadline:
                        raise TimeoutError("Capability response time limit reached")
                    self.can_disconnect = False
                    response = self.exchange(request, f"GET {index}", raw, deadline)
                    code = response[0]
                    # After Continue the same GET is still active. If it cannot
                    # finish, use FOMA link cleanup instead of another OBEX operation.
                    self.can_disconnect = code != 0x90 and bool(code & 0x80)
                    fields = list(headers(response[3:]))
                    check_auth(code, fields)
                    if code not in (0x90, 0xA0):
                        raise RuntimeError(f"Capability GET rejected, code=0x{code:02x}")
                    end = False
                    for field_index, (kind, value) in enumerate(fields):
                        if kind == 0x42 and value.lower() != TYPE:
                            raise ValueError("Capability reply advertised an unexpected Type")
                        if kind == 0xC3:
                            length = int.from_bytes(value, "big")
                            if length > MAX_RESPONSE_BYTES or announced not in (None, length):
                                raise ValueError("Invalid capability object Length")
                            announced = length
                        if kind in (0x48, 0x49):
                            end = kind == 0x49
                            if end and (code != 0xA0 or field_index != len(fields) - 1):
                                raise ValueError("Misplaced OBEX End-of-Body header")
                            body.extend(value)
                    if announced is not None and len(body) > announced:
                        raise ValueError("Capability body exceeds its advertised Length")
                    if code == 0xA0:
                        if not end or announced not in (None, len(body)):
                            raise ValueError("Incomplete capability body in final response")
                        complete = True
                        return bytes(body)
                    request = packet(0x83)
                raise RuntimeError("Capability response count limit reached")
        finally:
            (self.directory / "capability-body.bin").write_bytes(body)
            log(f"Capability body saved bytes={len(body)} complete={complete}")


def save_xml(body, directory):
    # The standard example uses an external DOCTYPE. Permit the declaration,
    # suppress all external loading, and reject internal entity definitions.
    validator = expat.ParserCreate()

    def check_doctype(_name, _system_id, _public_id, internal_subset):
        if internal_subset:
            raise ValueError("Capability XML includes an internal DTD subset")

    validator.StartDoctypeDeclHandler = check_doctype
    validator.ExternalEntityRefHandler = lambda *_: 0
    try:
        validator.Parse(body, True)
        root = ET.fromstring(body)
    except (expat.ExpatError, ET.ParseError, LookupError) as error:
        raise ValueError("Capability object is not well-formed XML") from error
    if root.tag != "Capability":
        raise ValueError("XML root is not the OBEX Capability element")
    ET.ElementTree(root).write(directory / "capability.xml", encoding="utf-8", xml_declaration=True)

    def object_types(element):
        return [
            {"type": obj.findtext("Type"), "extensions": [ext.text for ext in obj.findall("Name-Ext")]}
            for obj in element.findall("Object")
        ]

    inbox = root.find("Inbox")
    summary = {
        "manufacturer": root.findtext("General/Manufacturer"),
        "model": root.findtext("General/Model"),
        "inbox_objects": object_types(inbox) if inbox is not None else [],
        "services": [
            {
                "name": service.findtext("Name"),
                "uuid": service.findtext("UUID"),
                "targets": [target.text for target in service.findall("Access/Target")],
                "objects": object_types(service),
            }
            for service in root.findall("Service")
        ],
    }
    (directory / "capability-summary.json").write_text(json.dumps(summary, indent=2) + "\n")
    log("Saved decoded capability XML and capability-summary.json locally")


def probe(device, expected, allow_detach, directory):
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

    stop, listeners = threading.Event(), []

    def same_device():
        try:
            return address() == expected
        except (OSError, RuntimeError):
            return False

    def restore_driver():
        if not same_device():
            log("Driver restoration skipped because the handset address changed or disappeared")
            return
        device.attach_kernel_driver(CONTROL)
        log("Restored cdc_acm on interface 2")

    def release(number):
        usb.util.release_interface(device, number)
        log(f"Released interface {number}")

    def stop_reader():
        stop.set()
        for listener in listeners:
            listener.join()

    def cleanup_link(request):
        if not same_device():
            log(f"Link cleanup request 0x{request:02x} skipped because the handset address changed or disappeared")
            return
        try:
            link_request(device, notices, request)
        except Exception as error:
            log(f"Link cleanup request 0x{request:02x} failed: {error!r}")
            raise

    with ExitStack() as cleanup:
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
            cleanup.callback(restore_driver)
            log("Temporarily detached cdc_acm from interface 2")
        for number in (CONTROL, DATA):
            if device.is_kernel_driver_active(number):
                raise RuntimeError(f"Interface {number} has a kernel driver")
            usb.util.claim_interface(device, number)
            cleanup.callback(release, number)
            log(f"Claimed interface {number}")
        cleanup.callback(stop_reader)
        notices = start_reader(interrupt[0x86], 16, stop, listeners)
        if not same_device():
            raise RuntimeError("P905i USB address changed")
        link_request(device, notices, 0x62, payload=b"\x03\x60\xc0")
        cleanup.callback(cleanup_link, 0x63)
        cleanup.callback(cleanup_link, 0x60)
        link_request(device, notices, 0x60, 0x60)
        log("Clearing halt on bulk IN 0x87")
        device.clear_halt(0x87)
        log("Bulk IN 0x87 reset completed")

        session = Session(bulk[0x08], bulk[0x87], directory)
        cleanup.callback(session.disconnect)
        session.connect()
        body = session.capability()
        save_xml(body, directory)


def capture_probe(expected, allow_detach, directory):
    import usb.core
    import usb.util

    bus, devnum = expected
    capture_path = directory / "capture.pcap"
    log(f"USB bus={bus} device={devnum} VID:PID=04da:2143 capture={capture_path}")
    with subprocess.Popen(
        ["tcpdump", "-Z", "root", "-i", "usbmon1", "-s", "0", "-U", "-w", str(capture_path)],
        stderr=subprocess.PIPE,
    ) as capture:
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
                probe(device, expected, allow_detach, directory)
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


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--detach-cdc-acm", action="store_true",
                        help="temporarily detach and restore the idle OBEX cdc_acm binding")
    args = parser.parse_args()
    os.umask(0o077)

    expected = address()
    bus, devnum = expected
    log(f"Verified P905i 04da:2143 at bus={bus} device={devnum}")
    if bus != 1 or not Path("/dev/usbmon1").exists():
        raise RuntimeError("Binary usbmon1 device is unavailable")
    if not Path(f"/dev/bus/usb/{bus:03}/{devnum:03}").exists():
        raise RuntimeError("P905i USB device node is unavailable")

    directory = Path(tempfile.mkdtemp(prefix="p905i-obex-capability-"))
    log(f"Private output directory: {directory}")
    try:
        capture_probe(expected, args.detach_cdc_acm, directory)
    finally:
        if "SUDO_UID" in os.environ:
            uid, gid = int(os.environ["SUDO_UID"]), int(os.environ["SUDO_GID"])
            for path in directory.iterdir():
                os.chown(path, uid, gid)
            os.chown(directory, uid, gid)


if __name__ == "__main__":
    signal.signal(signal.SIGTERM, signal.default_int_handler)
    try:
        main()
    except (Exception, KeyboardInterrupt) as error:
        log(f"Probe stopped: {error!r}")
        raise SystemExit(1)
