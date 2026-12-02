#!/usr/bin/env python3
"""Run a loopback USB/IP smoke test against the QEMU ARM P905i USB component."""

import argparse
import errno
from hashlib import file_digest, sha256
import json
from pathlib import Path
import selectors
import shutil
import socket
import struct
import subprocess
import sys
import tempfile
import time
from threading import Thread

from usb.core import USBError

ROOT = Path(__file__).resolve().parent
PROJECT = ROOT.parent
BASELINE = PROJECT / "baselines/usb-transport-v1"
sys.path[:0] = [str(BASELINE), str(BASELINE / "tests")]

from usb_transport import EndpointStalled, USBTransport, describe, discover, read_usb_descriptors
from virtual_usb import VirtualUSB  # Reuse only descriptor parsing and local claim bookkeeping.


VERSION = 0x111
BUSID = b"1-1".ljust(32, b"\0")
DEVICE_ID = 0x10001
OP = struct.Struct("!HHI")
URB_BASE = struct.Struct("!5I")
SUBMIT = struct.Struct("!Iiiii8s")
COMPLETE = struct.Struct("!iiiii8x")
UNLINK_REPLY = struct.Struct("!i24x")
DEVICE = struct.Struct("!256s32sIIIHHH6B")


def read_all(read, length):
    data = bytearray()
    while len(data) < length:
        chunk = read(length - len(data))
        if not chunk:
            raise EOFError("USB bridge stream closed")
        data.extend(chunk)
    return bytes(data)


def worker_read(process, length):
    with selectors.DefaultSelector() as sel:
        sel.register(process.stdout, selectors.EVENT_READ)
        def read(size):
            if not sel.select(3):
                raise TimeoutError("QEMU USB worker response timed out")
            return process.stdout.read(size)
        return read_all(read, length)


def guest_transfer(process, op, data, length):
    process.stdin.write(bytes((op, length)) + data)
    count = worker_read(process, 1)[0]
    if count == 0xff:
        return -errno.EPIPE, b""
    return 0, worker_read(process, count)


class SystemUDCGuest:
    """Local chardev adapter for the polling guest and P905i UDC MMIO model."""
    def __init__(self, conn):
        self.conn = conn
        self.pending_in = 0

    def write_out(self, data):
        if not 1 <= len(data) <= 64:
            return -errno.EPIPE
        self.conn.settimeout(5)
        self.conn.sendall(bytes((0, len(data))) + data)
        if read_all(self.conn.recv, 1) != b"A":
            return -errno.EIO
        self.pending_in = len(data)
        return 0

    def read_in(self, requested):
        if not self.pending_in or self.pending_in > requested:
            raise ValueError("guest response length does not match pending OUT")
        self.conn.settimeout(5)
        data = read_all(self.conn.recv, self.pending_in)
        self.pending_in = 0
        return data


def start_system_guest(qemu, snapshot, work):
    source = ROOT / "qemu-p905i/usbip_guest.S"
    obj, elf, raw = work / "usbip_guest.o", work / "usbip_guest.elf", work / "usbip_guest.bin"
    subprocess.run(["arm-linux-gnueabi-as", "-march=armv6", "-o", obj, source], check=True)
    subprocess.run(["arm-linux-gnueabi-ld", "-Ttext=0xa0000000", "--entry=_start",
                    "-o", elf, obj], check=True)
    subprocess.run(["arm-linux-gnueabi-objcopy", "-O", "binary", "--only-section=.text",
                    elf, raw], check=True)
    code = raw.read_bytes()
    sockpath = work / "udc.sock"
    command = [str(qemu), "-M", "p905i,dump-guest-core=off", "-accel",
               "tcg,one-insn-per-tb=on", "-bios", str(snapshot), "-nodefaults",
               "-nic", "none", "-display", "none", "-serial", "none",
               "-monitor", "none", "-no-reboot", "-chardev",
               f"socket,id=udc,path={sockpath},server=on,wait=off", "-global",
               "p905i-usb.chardev=udc"]
    for offset in range(0, len(code), 8):
        chunk = code[offset:offset + 8]
        value = int.from_bytes(chunk.ljust(8, b"\0"), "little")
        command += ["-device", f"loader,addr={0xa0000000 + offset:#x},"
                    f"data={value:#x},data-len={len(chunk)}"]
    command += ["-device", "loader,addr=0xa0000000,cpu-num=0"]
    process = subprocess.Popen(command, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
    try:
        for _ in range(100):
            if sockpath.exists():
                break
            if process.poll() is not None:
                raise RuntimeError(f"system QEMU exited: {process.stderr.read().decode(errors='replace')}")
            time.sleep(0.05)
        else:
            raise TimeoutError("system QEMU UDC chardev did not appear")
        conn = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        for _ in range(100):
            try:
                conn.connect(str(sockpath))
                conn.settimeout(5)
                return process, SystemUDCGuest(conn)
            except (FileNotFoundError, ConnectionRefusedError):
                time.sleep(0.05)
        raise TimeoutError("could not connect to system QEMU UDC chardev")
    except Exception:
        process.terminate()
        process.wait(timeout=5)
        raise


def device_record(reference):
    device = bytes.fromhex(reference["device_hex"])
    return DEVICE.pack(b"/virtual/p905i", BUSID, 1, 1, 2, reference["vid"],
                       reference["pid"], reference["device_bcd"], *device[4:7],
                       0, device[17], reference["interface_count"])


def transfer(process, direction, endpoint, setup, length, data, system_guest=None):
    # One full-speed packet per synthetic transfer. EP0 admits only bounded
    # standard requests in the ARM worker, and no requests reach the service.
    if endpoint == 0:
        if (length > 255 or (not direction and length) or
                direction != setup[0] >> 7 or length != int.from_bytes(setup[6:8], "little")):
            return -errno.EPIPE, b"", 0
        status, reply = guest_transfer(process, 0, setup, 8)
    elif (direction, endpoint) in ((0, 8), (1, 7)) and 1 <= length <= 64:
        if system_guest is None:
            status, reply = guest_transfer(process, endpoint, data, length)
        elif endpoint == 8:
            status, reply = system_guest.write_out(data), b""
        else:
            status, reply = 0, system_guest.read_in(length)
    else:
        return -errno.EPIPE, b"", 0
    return status, reply, (len(reply) if direction else length) if not status else 0


def serve(listener, process, reference, events, system_guest=None):
    record = device_record(reference)
    classes = b"".join(bytes.fromhex(i["class_triplet"]) + b"\0"
                       for i in reference["interfaces"] if i["alternate"] == 0)
    while True:
        with listener.accept()[0] as conn:
            conn.settimeout(5)
            read = conn.recv
            version, command, status = OP.unpack(read_all(read, OP.size))
            if version != VERSION or status or command not in (0x8005, 0x8003):
                raise ValueError("unexpected USB/IP management request")
            response = OP.pack(VERSION, command & 0x7fff, 0)
            if command == 0x8005:
                conn.sendall(response + struct.pack("!I", 1) + record + classes)
                continue
            if read_all(read, 32) != BUSID:
                raise ValueError("unexpected USB/IP bus ID")
            conn.sendall(response + record)
            while True:
                # An attached kernel device can remain idle between human-paced commands.
                conn.settimeout(None)
                try:
                    first = read(1)
                except ConnectionResetError:
                    return
                if not first:
                    return
                conn.settimeout(5)
                command, seq, device, direction, endpoint = URB_BASE.unpack(
                    first + read_all(read, URB_BASE.size - 1))
                body = read_all(read, SUBMIT.size)
                if device != DEVICE_ID:
                    raise ValueError("unexpected USB/IP device ID")
                if command == 2:
                    # Completions are synchronous. A late UNLINK has no pending URB.
                    conn.sendall(URB_BASE.pack(4, seq, 0, 0, 0) + UNLINK_REPLY.pack(0))
                    continue
                _, length, _, packets, _, setup = SUBMIT.unpack(body)
                if (command != 1 or direction not in (0, 1)
                        or packets not in (0, -1) or not 0 <= length <= 4096):
                    raise ValueError("unsupported USB/IP submission")
                data = read_all(read, length) if not direction else b""
                status, payload, count = transfer(process, direction, endpoint, setup,
                                                  length, data, system_guest)
                events.append((direction, endpoint, setup.hex(), length, status, count))
                conn.sendall(URB_BASE.pack(3, seq, 0, 0, 0) +
                             COMPLETE.pack(status, count, 0, 0, 0) + payload)


class USBIPBackend(VirtualUSB):
    """Test adapter for a single imported device and serialized USB/IP submissions."""

    def __init__(self, conn):
        self.conn = conn
        self.sequence = 0
        device = self.submit(1, 0, 18, struct.pack("<BBHHH", 0x80, 6, 0x100, 0, 18))
        header = self.submit(1, 0, 9, struct.pack("<BBHHH", 0x80, 6, 0x200, 0, 9))
        length = int.from_bytes(header[2:4], "little")
        config = self.submit(1, 0, length, struct.pack("<BBHHH", 0x80, 6, 0x200, 0, length))
        super().__init__(device, config)
        self.device.bus, self.device.address = 1, 1

    def submit(self, direction, endpoint, length, setup=bytes(8), data=b"", timeout=1000):
        self.sequence += 1
        self.conn.settimeout(timeout / 1000)
        self.conn.sendall(URB_BASE.pack(1, self.sequence, DEVICE_ID, direction, endpoint) +
                          SUBMIT.pack(0, length, 0, 0, 0, setup) + data)
        reply = URB_BASE.unpack(read_all(self.conn.recv, URB_BASE.size))
        status, count, _, _, _ = COMPLETE.unpack(read_all(self.conn.recv, COMPLETE.size))
        if reply != (3, self.sequence, 0, 0, 0) or not 0 <= count <= length:
            raise ValueError("invalid USB/IP completion")
        if status:
            raise USBError("virtual endpoint stalled", -9, -status)
        return read_all(self.conn.recv, count) if direction else count

    def ctrl_transfer(self, handle, request_type, request, value, index, buffer, timeout):
        self._check(handle)
        direction = request_type >> 7
        setup = struct.pack("<BBHHH", request_type, request, value, index, len(buffer))
        data = b"" if direction else bytes(buffer)
        response = self.submit(direction, 0, len(buffer), setup, data, timeout)
        return self._copy(buffer, response) if direction else response

    def get_configuration(self, handle):
        self._check(handle)
        response = self.submit(1, 0, 1, struct.pack("<BBHHH", 0x80, 8, 0, 0, 1))
        return response[0]

    def set_configuration(self, handle, config):
        self._check(handle)
        self.submit(0, 0, 0, struct.pack("<BBHHH", 0, 9, config, 0, 0))
        super().set_configuration(handle, config)

    def set_interface_altsetting(self, handle, number, alternate):
        raise NotImplementedError("USB/IP lab only supports alternate zero on the bulk pair")

    def _read(self, kind, handle, address, interface, buffer, timeout):
        self._endpoint(handle, address, interface, kind)
        return self._copy(buffer, self.submit(1, address & 0x7f, len(buffer), timeout=timeout))

    def _write(self, kind, handle, address, interface, buffer, timeout):
        self._endpoint(handle, address, interface, kind)
        return self.submit(0, address, len(buffer), data=bytes(buffer), timeout=timeout)


def smoke(port, reference):
    with socket.create_connection(("127.0.0.1", port), timeout=5) as conn:
        conn.sendall(OP.pack(VERSION, 0x8005, 0))
        assert OP.unpack(read_all(conn.recv, OP.size)) == (VERSION, 5, 0)
        assert read_all(conn.recv, 4) == b"\0\0\0\1"
        assert read_all(conn.recv, DEVICE.size) == device_record(reference)
        read_all(conn.recv, 4 * reference["interface_count"])
    with socket.create_connection(("127.0.0.1", port), timeout=5) as conn:
        conn.sendall(OP.pack(VERSION, 0x8003, 0) + BUSID)
        assert OP.unpack(read_all(conn.recv, OP.size)) == (VERSION, 3, 0)
        assert read_all(conn.recv, DEVICE.size) == device_record(reference)
        backend = USBIPBackend(conn)
        device, = discover(vendor_id=0x0a3c, product_id=0x000d, backend=backend)
        for index, size in ((0, 4), (1, 32), (2, 22), (3, 32)):
            language = 0x0409 if index else 0
            value = 0x0300 | index
            short = backend.submit(1, 0, 2, struct.pack("<BBHHH", 0x80, 6, value, language, 2))
            full = backend.submit(1, 0, 255,
                                  struct.pack("<BBHHH", 0x80, 6, value, language, 255))
            assert short == full[:2] == bytes((size, 3)) and len(full) == size
        config, = describe(device)
        assert len(config.interfaces) == 7
        raw_device, raw_config = read_usb_descriptors(device)
        assert raw_device == bytes.fromhex(reference["device_hex"])
        assert raw_config == bytes.fromhex(reference["configuration_hex"])
        assert sha256(raw_device + raw_config).hexdigest() == reference["sha256"]
        with USBTransport(device, configuration=1, interfaces={4: 0}) as transport:
            try:
                transport.control_in(0x81, 10, index=4, length=1)
            except EndpointStalled:
                pass
            else:
                raise AssertionError("unsupported GET_INTERFACE did not stall")
            payload = bytes.fromhex("00 11 22 33 44 55 66 ff")
            assert transport.write(0x08, payload) == len(payload)
            assert transport.control_in(0x80, 6, 0x0100, length=18) == raw_device
            received = transport.read(0x87, 64)
            assert received == bytes(x ^ 0x5a for x in payload)
            full_packet = bytes(range(64))
            assert transport.write(0x08, full_packet) == 64
            assert transport.read(0x87, 64) == bytes(x ^ 0x5a for x in full_packet)
        assert not backend.opened and not backend.claims
        seq = backend.sequence + 1
        conn.sendall(URB_BASE.pack(2, seq, DEVICE_ID, 0, 0) +
                     struct.pack("!I24x", backend.sequence))
        assert URB_BASE.unpack(read_all(conn.recv, URB_BASE.size)) == (4, seq, 0, 0, 0)
        assert UNLINK_REPLY.unpack(read_all(conn.recv, UNLINK_REPLY.size)) == (0,)
        print(f"0a3c:000d, {len(raw_device)}+{len(raw_config)} descriptor bytes, "
              f"SHA-256 {reference['sha256']}", flush=True)
        print(f"bulk OUT 0x08: {payload.hex(' ')}; bulk IN 0x87: {received.hex(' ')}", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--serve", action="store_true",
                        help="export one session on loopback instead of running the smoke client")
    parser.add_argument("--system-mode-qemu", type=Path,
                        help="route synthetic bulk OUT/IN through the system-mode UDC guest")
    args = parser.parse_args()
    reference = next(row for row in json.loads(
        (ROOT / "derived/stock-usb/descriptors.json").read_text()) if row["id"] == "ipl-observed")
    with tempfile.TemporaryDirectory(prefix="p9u-") as directory:
        work = Path(directory)
        guest = work / "bridge"
        snapshot = work / "nor.bin"
        shutil.copyfile(ROOT / "raw/dump_nor.bin", snapshot)
        with snapshot.open("rb") as image:
            original_hash = file_digest(image, "sha256").hexdigest()
        subprocess.run(["arm-linux-gnueabi-gcc", "-Wall", "-Wextra", "-Werror",
                        "-static", "-march=armv6", "-O2",
                        "-Wl,-Ttext-segment=0x200000", "-o", guest, ROOT / "ipl_usb_bridge.c"],
                       check=True, timeout=30)
        policy = ROOT / "derived/maw-analysis/qemu-syscalls.bpf"
        with policy.open("rb") as rules, socket.socket() as listener:
            listener.bind(("127.0.0.1", 0))
            listener.listen()
            listener.settimeout(60 if args.serve else 5)
            qemu = shutil.which("qemu-arm")
            if qemu is None:
                raise RuntimeError("qemu-arm is required")
            command = ["bwrap", "--unshare-all", "--clearenv", "--die-with-parent",
                       "--ro-bind", qemu, "/qemu", "--ro-bind", str(guest), "/guest",
                       "--ro-bind", str(snapshot), "/lab/nor.bin", "--seccomp", str(rules.fileno()),
                       "--", "/qemu", "-cpu", "arm1136", "-B", "0x100000000", "/guest"]
            with subprocess.Popen(command, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                  bufsize=0, pass_fds=(rules.fileno(),)) as process:
                failures = []
                events = []
                system_process = None
                system_guest = None
                if args.system_mode_qemu:
                    system_process, system_guest = start_system_guest(
                        args.system_mode_qemu.resolve(), snapshot, work)
                def export():
                    try:
                        serve(listener, process, reference, events, system_guest)
                    except (OSError, EOFError, ValueError) as error:
                        failures.append(error)
                try:
                    port = listener.getsockname()[1]
                    if args.serve:
                        print(f"USB/IP export 127.0.0.1:{port}, bus ID 1-1", flush=True)
                        if args.system_mode_qemu:
                            print("system-mode UDC guest enabled for synthetic bulk traffic", flush=True)
                        serve(listener, process, reference, events, system_guest)
                    else:
                        thread = Thread(target=export)
                        thread.start()
                        try:
                            smoke(port, reference)
                        finally:
                            thread.join()
                finally:
                    if system_guest is not None:
                        system_guest.conn.close()
                    if system_process is not None:
                        system_process.terminate()
                        try:
                            system_process.wait(timeout=5)
                        except subprocess.TimeoutExpired:
                            system_process.kill()
                            system_process.wait()
                    process.stdin.close()
                    try:
                        status = process.wait(timeout=5)
                    except subprocess.TimeoutExpired:
                        process.kill()
                        process.wait()
                        raise
                if failures:
                    raise failures[0]
                if status:
                    raise RuntimeError(f"QEMU USB worker exited {status}")
                print(json.dumps({"usbip_submissions": events}))
        with snapshot.open("rb") as image:
            if file_digest(image, "sha256").hexdigest() != original_hash:
                raise RuntimeError("read-only NOR snapshot changed")
        print(f"NOR snapshot SHA-256 unchanged: {original_hash}")
        print("USB/IP lab completed; no protected service dispatcher or flash writer invoked")


if __name__ == "__main__":
    main()
