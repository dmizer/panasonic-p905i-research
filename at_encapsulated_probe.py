"""One read-only query over the P905i Command Port, with a binary usbmon capture."""
import argparse
import datetime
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

PHONE = Path("/sys/bus/usb/devices/1-12")
INTERFACE = 4
INTERRUPT = 0x89
CONTROL_TIMEOUT_MS = 1500
INTERRUPT_TIMEOUT_MS = 250
RESPONSE_TIMEOUT_S = 3


def log(message):
    stamp = datetime.datetime.now().astimezone().isoformat(timespec="microseconds")
    print(f"{stamp} {message}", flush=True)


def address():
    vendor = (PHONE / "idVendor").read_text().strip()
    product = (PHONE / "idProduct").read_text().strip()
    if (vendor, product) != ("04da", "2143"):
        raise RuntimeError("Expected P905i 04da:2143 in Communication mode at 1-12")
    return tuple(int((PHONE / name).read_text()) for name in ("busnum", "devnum"))


def control(device, label, request_type, request, value, data, timeout=CONTROL_TIMEOUT_MS):
    size = data if isinstance(data, int) else len(data)
    setup = struct.pack("<BBHHH", request_type, request, value, INTERFACE, size)
    payload = (data.hex(" ") or "(none)") if isinstance(data, bytes) else "(IN)"
    log(f"{label} setup={setup.hex(' ')} payload={payload} timeout={timeout}ms")
    try:
        result = device.ctrl_transfer(request_type, request, value, INTERFACE, data, timeout)
    except Exception as error:
        log(f"{label} USB control error: {error!r}")
        raise
    if isinstance(data, bytes):
        log(f"{label} USB OUT completion length={result}")
        if result != size:
            raise RuntimeError(f"{label}: short USB OUT completion")
        return
    result = bytes(result)
    log(f"{label} USB IN completion length={len(result)} bytes={result.hex(' ')} {result!r}")
    return result


def poll_interrupt(endpoint, stop, ready, events):
    import usb.core

    while not stop.is_set():
        try:
            data = bytes(endpoint.read(16, timeout=INTERRUPT_TIMEOUT_MS))
            log(f"Interrupt IN 0x89 bytes={data.hex(' ')}")
            events.put((time.monotonic(), data))
        except usb.core.USBTimeoutError:
            log("Interrupt IN 0x89 poll timed out")
        except Exception as error:
            log(f"Interrupt IN 0x89 error: {error!r}")
            events.put((time.monotonic(), error))
            return
        finally:
            ready.set()


def next_notification(events, since, deadline, code):
    while (remaining := deadline - time.monotonic()) > 0:
        try:
            stamp, data = events.get(timeout=remaining)
        except queue.Empty:
            break
        if isinstance(data, Exception):
            raise data
        if stamp >= since and len(data) >= 2 and data[1] == code:
            return data
    raise TimeoutError(f"No interrupt notification 0x{code:02x} within the response window")


def vendor(device, events, label, request, value, payload):
    since = time.monotonic()
    control(device, label, 0x41, request, value, payload)
    notification = next_notification(events, since, time.monotonic() + RESPONSE_TIMEOUT_S, 0x31)
    if len(notification) < 4 or not int.from_bytes(notification[2:4], "little"):
        raise RuntimeError(f"{label}: vendor notification did not indicate success")
    log(f"{label} vendor acknowledgment wValue=0x{int.from_bytes(notification[2:4], 'little'):04x}")


def run_command(device, events, command):
    since = time.monotonic()
    control(device, f"Send {command[:-1].decode('ascii')}", 0x21, 0x00, 0, command)
    deadline = time.monotonic() + RESPONSE_TIMEOUT_S
    reply = bytearray()
    while time.monotonic() < deadline:
        try:
            next_notification(events, since, deadline, 0x01)
        except TimeoutError:
            break
        remaining_ms = max(1, int((deadline - time.monotonic()) * 1000))
        reply.extend(control(device, "Fetch response", 0xA1, 0x01, 0, 1024,
                             min(CONTROL_TIMEOUT_MS, remaining_ms)))
        lines = [line.strip() for line in bytes(reply).splitlines() if line.strip()]
        if lines and (lines[-1] in (b"OK", b"ERROR") or
                      lines[-1].startswith((b"+CME ERROR:", b"+CMS ERROR:"))):
            command_text = command[:-1]
            echo = [line for line in lines[:-1] if line == command_text]
            data = [line for line in lines[:-1] if line != command_text]
            log(f"{command_text.decode('ascii')} echo={echo!r} data={data!r} final={lines[-1]!r}")
            return
    raise TimeoutError(f"No terminal result in the response window; received {bytes(reply)!r}")


def probe(device, expected_address, commands):
    import usb.util

    cfg = device.get_active_configuration()
    interface = cfg[(INTERFACE, 0)]
    endpoint = usb.util.find_descriptor(interface, bEndpointAddress=INTERRUPT)
    if (cfg.bConfigurationValue != 1 or interface.bInterfaceClass != 2
        or interface.bInterfaceSubClass != 0x88 or interface.bInterfaceProtocol != 1
        or endpoint is None or endpoint.bmAttributes & 3 != 3 or endpoint.wMaxPacketSize != 16):
        raise RuntimeError("Live USB interface or endpoint does not match the recovered AT transport")
    if device.is_kernel_driver_active(INTERFACE):
        raise RuntimeError("Interface 4 already has a kernel driver")
    usb.util.claim_interface(device, INTERFACE)
    log("Claimed interface 4")
    stop = threading.Event()
    ready = threading.Event()
    events = queue.Queue()
    listener = threading.Thread(target=poll_interrupt, args=(endpoint, stop, ready, events))
    active = False
    listener.start()
    try:
        if not ready.wait(1):
            raise TimeoutError("Interrupt listener did not start")
        if address() != expected_address:
            raise RuntimeError("P905i USB address changed before initialization")
        vendor(device, events, "Initialize interface", 0x62, 0, b"\x02\x02")
        vendor(device, events, "Activate AT", 0x60, 2, b"")
        active = True
        for command in commands:
            run_command(device, events, command)
    except Exception as error:
        log(f"AT sequence stopped: {error!r}")
        raise
    finally:
        try:
            if active and address() == expected_address:
                vendor(device, events, "Deactivate AT", 0x60, 0, b"")
        finally:
            stop.set()
            listener.join()
            usb.util.release_interface(device, INTERFACE)
            log("Released interface 4")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--clock", action="store_true", help="send AT+CCLK?")
    mode.add_argument("--identify", action="store_true", help="send ATI1 through ATI4")
    args = parser.parse_args()
    commands = (b"AT\r",)
    if args.clock:
        commands = (b"AT+CCLK?\r",)
    if args.identify:
        commands = (b"ATI1\r", b"ATI2\r", b"ATI3\r", b"ATI4\r")

    import usb.core
    import usb.util

    expected = address()
    bus, devnum = expected
    if bus != 1 or not Path("/dev/usbmon1").exists():
        raise RuntimeError("Expected the working binary usbmon1 interface")
    if not Path(f"/dev/bus/usb/{bus:03}/{devnum:03}").exists():
        raise RuntimeError("P905i USB device node is missing")
    capture_fd, capture_path = tempfile.mkstemp(prefix="p905i-encapsulated-at-", suffix=".pcap")
    os.close(capture_fd)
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
                raise RuntimeError("P905i USB node could not be opened")
            try:
                probe(device, expected, commands)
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
    try:
        main()
    except Exception as error:
        log(f"Probe failed: {error!r}")
        raise SystemExit(1)
