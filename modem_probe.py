"""Bounded identification and clock queries over the P905i modem bulk pipes."""
import argparse
from pathlib import Path
import os
import queue
import select
import signal
import struct
import subprocess
import tempfile
import threading
import time

from at_encapsulated_probe import PHONE, address, log, next_notification

CONTROL_MS = 1500
WINDOW_S = 3
COMMANDS = (b"AT\r", b"ATI1\r", b"AT+CCLK?\r")


def reader(endpoint, size, stopped, ready, events):
    import usb.core

    while not stopped.is_set():
        try:
            data = bytes(endpoint.read(size, timeout=250))
            log(f"IN 0x{endpoint.bEndpointAddress:02x} length={len(data)} "
                f"bytes={data.hex(' ')} {data!r}")
            events.put((time.monotonic(), data))
        except usb.core.USBTimeoutError:
            pass
        except Exception as error:
            log(f"IN 0x{endpoint.bEndpointAddress:02x} error={error!r}")
            events.put((time.monotonic(), error))
            return
        finally:
            ready.set()


def start_reader(endpoint, size, stopped, listeners):
    ready, events = threading.Event(), queue.Queue()
    listener = threading.Thread(target=reader, args=(endpoint, size, stopped, ready, events))
    listener.start()
    listeners.append(listener)
    if not ready.wait(1):
        raise TimeoutError(f"Reader for endpoint 0x{endpoint.bEndpointAddress:02x} did not start")
    return events


def vendor(device, events, request, value, payload):
    label = f"Vendor 0x{request:02x} value=0x{value:04x}"
    setup = struct.pack("<BBHHH", 0x41, request, value, 0, len(payload))
    log(f"{label} setup={setup.hex(' ')} payload={payload.hex(' ') or '(none)'}")
    since = time.monotonic()
    completed = device.ctrl_transfer(0x41, request, value, 0, payload, CONTROL_MS)
    log(f"{label} USB OUT completion length={completed}")
    if completed != len(payload):
        raise RuntimeError(f"{label}: short control write")
    notice = next_notification(events, since, time.monotonic() + WINDOW_S, 0x31)
    acknowledgment = int.from_bytes(notice[2:4], "little")
    if len(notice) < 4 or not acknowledgment:
        raise RuntimeError(f"{label}: handset rejected request, notification={notice.hex(' ')}")
    log(f"{label} acknowledged with wValue=0x{acknowledgment:04x}")


def query(output, incoming, command):
    label = command[:-1].decode("ascii")
    log(f"{label} OUT 0x03 bytes={command.hex(' ')}")
    since = time.monotonic()
    completed = output.write(command, timeout=CONTROL_MS)
    log(f"{label} USB OUT completion length={completed}")
    if completed != len(command):
        raise RuntimeError(f"{label}: short bulk write")
    deadline = time.monotonic() + WINDOW_S
    reply = bytearray()
    while (remaining := deadline - time.monotonic()) > 0:
        try:
            stamp, data = incoming.get(timeout=remaining)
        except queue.Empty:
            break
        if isinstance(data, Exception):
            raise data
        if stamp < since:
            continue
        reply.extend(data)
        lines = bytes(reply).splitlines()
        if not lines or not reply.endswith((b"\r", b"\n")):
            continue
        lines = [line for line in lines if line]
        if lines and (lines[-1] in (b"OK", b"ERROR") or
                      lines[-1].startswith((b"+CME ERROR:", b"+CMS ERROR:"))):
            echo = [line for line in lines[:-1] if line == command[:-1]]
            data = [line for line in lines[:-1] if line != command[:-1]]
            log(f"{label} echo={echo!r} data={data!r} final={lines[-1]!r} raw={bytes(reply)!r}")
            return lines[-1], data
    raise TimeoutError(f"{label}: no final result, received {bytes(reply)!r}")


def probe(device, expected, allow_detach):
    import usb.util

    cfg = device.get_active_configuration()
    control, data = cfg[(0, 0)], cfg[(1, 0)]
    endpoints = {
        ep.bEndpointAddress: ep
        for interface in (control, data) for ep in interface
    }
    if (cfg.bConfigurationValue != 1
        or (control.bInterfaceClass, control.bInterfaceSubClass, control.bInterfaceProtocol)
        != (2, 0x88, 1)
        or data.bInterfaceClass != 0x0a
        or {ep.bEndpointAddress: ep.bmAttributes & 3 for ep in control} != {0x81: 3}
        or {ep.bEndpointAddress: ep.bmAttributes & 3 for ep in data} != {0x03: 2, 0x82: 2}):
        raise RuntimeError("Live descriptors do not match the recovered P905i modem mapping")

    stopped, listeners, claimed = threading.Event(), [], []
    detached = activated = False
    try:
        if device.is_kernel_driver_active(0):
            driver = (PHONE.parent / f"{PHONE.name}:1.0" / "driver").resolve(strict=True).name
            if driver != "cdc_acm" or not allow_detach:
                raise RuntimeError(f"Interface 0 is bound to {driver}. Use --detach-cdc-acm only for cdc_acm.")
            for tty_node in (PHONE.parent / f"{PHONE.name}:1.0" / "tty").glob("ttyACM*"):
                result = subprocess.run(["fuser", "-v", f"/dev/{tty_node.name}"],
                                        capture_output=True, text=True)
                if result.returncode != 1 or result.stderr.strip() or result.stdout.strip():
                    raise RuntimeError(f"Cannot confirm {tty_node.name} is idle: "
                                       f"{result.stdout} {result.stderr}")
            device.detach_kernel_driver(0)
            detached = True
            log("Temporarily detached cdc_acm from modem control interface 0")
        for number in (0, 1):
            if device.is_kernel_driver_active(number):
                raise RuntimeError(f"Interface {number} still has an active kernel driver")
            usb.util.claim_interface(device, number)
            claimed.append(number)
            log(f"Claimed interface {number}")
        notices = start_reader(endpoints[0x81], 16, stopped, listeners)
        if address() != expected:
            raise RuntimeError("P905i USB address changed before initialization")
        vendor(device, notices, 0x62, 0, b"\x03\x01\xc0")
        vendor(device, notices, 0x60, 1, b"")
        activated = True
        log("Reset bulk IN pipe 0x82 via libusb clear_halt (Windows URB 0x001e)")
        device.clear_halt(0x82)
        log("Bulk IN pipe reset completed")
        incoming = start_reader(endpoints[0x82], 256, stopped, listeners)
        for command in COMMANDS:
            final, data_lines = query(endpoints[0x03], incoming, command)
            if command != COMMANDS[-1] and (final != b"OK" or (command == b"ATI1\r" and not data_lines)):
                raise RuntimeError(f"{command!r} did not verify the modem interpreter")
    except Exception as error:
        log(f"Modem sequence stopped: {error!r}")
        raise
    finally:
        try:
            if activated and address() == expected:
                vendor(device, notices, 0x60, 0, b"")
        finally:
            stopped.set()
            for listener in listeners:
                listener.join()
            try:
                for number in reversed(claimed):
                    usb.util.release_interface(device, number)
                    log(f"Released interface {number}")
            finally:
                if detached and address() == expected:
                    device.attach_kernel_driver(0)
                    log("Restored cdc_acm binding on interface 0")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--detach-cdc-acm", action="store_true",
                        help="temporarily detach the idle modem cdc_acm binding and restore it on exit")
    args = parser.parse_args()

    import usb.core
    import usb.util

    expected = address()
    bus, devnum = expected
    if bus != 1 or not Path("/dev/usbmon1").exists():
        raise RuntimeError("Expected the working binary usbmon1 interface")
    if not Path(f"/dev/bus/usb/{bus:03}/{devnum:03}").exists():
        raise RuntimeError("P905i USB device node is missing")
    fd, capture_path = tempfile.mkstemp(prefix="p905i-modem-", suffix=".pcap")
    os.close(fd)
    log(f"USB bus={bus} device={devnum} VID:PID=04da:2143 capture={capture_path}")
    with subprocess.Popen(
        ["tcpdump", "-Z", "root", "-i", "usbmon1", "-s", "0", "-U", "-w", capture_path],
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
                os.chown(capture_path, int(os.environ["SUDO_UID"]), int(os.environ["SUDO_GID"]))


if __name__ == "__main__":
    signal.signal(signal.SIGTERM, signal.default_int_handler)
    try:
        main()
    except (Exception, KeyboardInterrupt) as error:
        log(f"Probe failed: {error!r}")
        raise SystemExit(1)
