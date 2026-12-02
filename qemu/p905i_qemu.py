#!/usr/bin/env python3
"""Bounded P905i board bring-up using QEMU system-mode ARM."""

import argparse
from contextlib import contextmanager
import hashlib
import mmap
import os
from pathlib import Path
import shutil
import socket
import struct
import subprocess
import sys
import tempfile
import time


ROOT = Path(__file__).resolve().parent
NOR = Path(os.environ.get("P905I_NOR", ROOT.parent / "firmware-analysis/raw/dump_nor.bin"))
NOR_SHA256 = "67a22598b537f60a336a743afbf2f77db581b43b5f2fe9ae2a6966da856c78f9"
IPL_SIZE = 0x80000
NOR_SIZE = 0x08000000
RESET_TRACE = (0, 0x7DC0, 0x63B4, 0x63FC, 0x6400, 0x6404)
RAM_CASES = (
    (0x6578, 0xA0004000, 0xA000403C, 0xA000415B, 0x15D30, 0x63D0),
    (0x65B8, 0x8022C000, 0x8022C240, 0x8024DC30, 0x15D6C, 0x63E0),
)


def check(condition, description):
    if not condition:
        raise RuntimeError(description)


def sha256(path):
    with path.open("rb") as source:
        return hashlib.file_digest(source, "sha256").hexdigest()


class GdbRemote:
    def __init__(self, connection):
        self.connection = connection
        self.stream = connection.makefile("rb")

    def close(self):
        self.stream.close()

    def command(self, request):
        data = request.encode("ascii")
        checksum = f"{sum(data) & 255:02x}".encode("ascii")
        self.connection.sendall(b"$" + data + b"#" + checksum)
        check(self.stream.read(1) == b"+", f"QEMU did not acknowledge {request[:40]}")
        check(self.stream.read(1) == b"$", "Missing GDB response packet")
        response = bytearray()
        while True:
            byte = self.stream.read(1)
            if byte == b"#":
                break
            check(byte and len(response) < 65536, "Incomplete or oversized GDB packet")
            response.extend(byte)
        expected = f"{sum(response) & 255:02x}".encode("ascii")
        check(self.stream.read(2) == expected, "GDB response checksum mismatch")
        self.connection.sendall(b"+")
        text = response.decode("ascii")
        check(not text.startswith("E"), f"QEMU GDB rejected {request[:40]} with {text}")
        return text

    def registers(self):
        data = bytes.fromhex(self.command("g"))
        check(len(data) >= 64, "Missing ARM core registers")
        return struct.unpack_from("<16I", data)

    def set_register(self, index, value):
        # Use the register packet so this works with QEMU's baseline ARM RSP.
        data = self.command("g")
        offset = index * 8
        value_hex = struct.pack("<I", value).hex()
        check(self.command("G" + data[:offset] + value_hex + data[offset + 8:]) == "OK",
              "QEMU failed to set an initializer-fixture register")

    def memory(self, address, size):
        output = bytearray()
        while len(output) < size:
            count = min(1024, size - len(output))
            start = address + len(output)
            chunk = bytes.fromhex(self.command(f"m{start:x},{count:x}"))
            check(len(chunk) == count, f"Short GDB read at {start:#010x}")
            output.extend(chunk)
        return bytes(output)

    def write_memory(self, address, data):
        for offset in range(0, len(data), 1024):
            chunk = data[offset:offset + 1024]
            command = f"M{address + offset:x},{len(chunk):x}:{chunk.hex()}"
            check(self.command(command) == "OK", f"Cannot seed test memory at {address + offset:#x}")

    def run(self, command):
        stop = self.command(command)
        check(stop.startswith(("S05", "T05")), f"Unexpected QEMU stop {stop}")


@contextmanager
def machine(qemu, work, name, size, backend, *, machine_type="none"):
    endpoint = work / f"{name}.sock"
    log = work / f"{name}.qemu.log"
    command = [
        qemu, "-M", f"{machine_type},usb=off,dump-guest-core=off", "-accel", "tcg,one-insn-per-tb=on",
        "-cpu", "arm1136", "-smp", "1", "-m", size,
        "-nodefaults", "-nic", "none", "-display", "none",
        "-monitor", "none", "-serial", "none", "-no-reboot",
        "-chardev", f"socket,id=debugger,path={endpoint},server=on,wait=off",
        "-S", "-gdb", "chardev:debugger", "-d", "unimp,guest_errors", "-D", str(log),
        *backend,
    ]
    with subprocess.Popen(command, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                          stderr=subprocess.PIPE, text=True) as process:
        try:
            with socket.socket(socket.AF_UNIX) as connection:
                deadline = time.monotonic() + 5
                while True:
                    try:
                        connection.connect(str(endpoint))
                        break
                    except (FileNotFoundError, ConnectionRefusedError):
                        if process.poll() is not None:
                            raise RuntimeError(process.stderr.read().strip() or "QEMU exited")
                        check(time.monotonic() < deadline, "QEMU GDB socket did not start")
                        time.sleep(0.025)
                connection.settimeout(5)
                remote = GdbRemote(connection)
                try:
                    check(remote.command("?").startswith(("S", "T")), "No initial CPU stop")
                    yield remote
                finally:
                    remote.close()
        except (OSError, RuntimeError) as error:
            if process.poll() is None:
                try:
                    process.wait(timeout=0.2)
                except subprocess.TimeoutExpired:
                    pass
            detail = process.stderr.read().strip() if process.poll() is not None else ""
            if detail:
                raise RuntimeError(f"{error}. QEMU stderr: {detail}") from error
            raise
        finally:
            if process.poll() is None:
                process.terminate()
                try:
                    process.wait(timeout=3)
                except subprocess.TimeoutExpired:
                    process.kill()
                    process.wait()
            if log.exists() and log.stat().st_size:
                print(f"QEMU diagnostics ({name}):\n{log.read_text().rstrip()}", file=sys.stderr)


def reset_test(qemu, work, nor, ipl):
    filename = f"mem-path={nor}"
    options = [
        "-object", f"memory-backend-file,id=nor,size={NOR_SIZE},{filename},readonly=on,rom=on,share=off",
        "-machine", "memory-backend=nor",
    ]
    with machine(qemu, work, "reset", "128M", options) as remote:
        check(remote.memory(0, 32) == ipl[:32], "Reset vectors differ from the verified IPL")
        print("Reset fixture: ARM1136, stock 128 MiB NOR at 0 as ROM, no high RAM or MMIO")
        for position, expected_pc in enumerate(RESET_TRACE):
            registers = remote.registers()
            check(registers[15] == expected_pc,
                  f"Unexpected reset PC {registers[15]:#010x}, expected {expected_pc:#010x}")
            insn = remote.memory(expected_pc, 4)
            check(insn == ipl[expected_pc:expected_pc + 4], f"IPL changed at {expected_pc:#x}")
            print(f"PC={expected_pc:#010x} insn={int.from_bytes(insn, 'little'):#010x}")
            if position + 1 < len(RESET_TRACE):
                remote.run("s")
        check(insn == struct.pack("<I", 0xe7902001), "MMIO boundary instruction changed")
        address = (registers[0] + registers[1]) & 0xffffffff
        check(address == 0xD41901E4, f"Unexpected early MMIO address {address:#010x}")
        print(f"STOP unsupported read32 address={address:#010x} at PC={registers[15]:#010x} before access")


def ram_test(qemu, work, ipl):
    # Use anonymous memory for this isolated component test. The none machine
    # maps it contiguously. This does not model board holes or SDRAM aliases.
    source = work / "first-ipl.bin"
    source.write_bytes(ipl)
    options = ["-device", f"loader,file={source},addr=0,force-raw=on"]
    for _, dest, _, end, _, _ in RAM_CASES:
        seed = work / f"seed-{dest:x}.bin"
        seed.write_bytes(b"\xa5" * (end - dest + 2))
        options.extend(["-device", f"loader,file={seed},addr={dest - 1:#x},force-raw=on"])
    with machine(qemu, work, "ram", "2561M", options) as remote:
        run_ram_initializers(remote, ipl)


def run_ram_initializers(remote, ipl):
    for entry, dest, clear, end, source_offset, return_pc in RAM_CASES:
        count = end - dest + 2
        check(remote.memory(dest - 1, count) == b"\xa5" * count, "RAM was not prefilled")
        check(remote.memory(entry, 4) == ipl[entry:entry + 4], "Initializer code mismatch")
        bp = f"1,{return_pc:x},4"
        check(remote.command("Z" + bp) == "OK", "Cannot install return breakpoint")
        remote.set_register(14, return_pc)
        remote.set_register(15, entry)
        remote.run("c")
        check(remote.registers()[15] == return_pc, "Initializer did not reach stock return PC")
        check(remote.command("z" + bp) == "OK", "Cannot remove return breakpoint")
        expected = ipl[source_offset:source_offset + clear - dest] + b"\0" * (end - clear)
        check(remote.memory(dest - 1, count) == b"\xa5" + expected + b"\xa5",
              f"Initializer {entry:#x} corrupted a boundary or wrote unexpected bytes")
        print(f"IPL RAM initializer {entry:#06x}: copied {clear - dest} bytes at {dest:#010x}, "
              f"zeroed {end - clear} bytes at {clear:#010x}, boundary sentinels intact")


def seals_inventory(snapshot):
    # Use the same P905i decoder for direct pages and compressed members.
    from cramfs_lab import file_bytes, tree

    containers = (
        (0x00B80000, (
            "drivers/secure/sclam.txt", "drivers/secure/seals.eax",
            "drivers/secure/SD_LIB.eax", "drivers/secure/SEDEC.eax", "drivers/secure/TmSlib.eax",
            "drivers/secure/SD-Audio.eax", "drivers/secure/SD-Binding.eax",
            "drivers/secure/SD-Video.eax", "drivers/secure/SD-Format.eax",
            "drivers/secure/ItgchkSap.eax", "drivers/secure/TmSap.eax",
        )),
        (0x07A00000, (
            "modules/seals.o", "modules/sedec.o", "sclamd", "tm_sv.d", "libsclam.so",
            "libav_ec_sec.so", "libitgchk.so", "hashlist_init.bin", "hashlist_maw.bin",
            "hashlist_bind.bin",
        )),
    )
    print("nor_offset\tmember\tbytes\tsha256")
    with snapshot.open("rb") as nor:
        for start, names in containers:
            nor.seek(start)
            magic, length = struct.unpack("<II", nor.read(8))
            check(magic == 0x28CD3D45 and 76 <= length <= NOR_SIZE - start,
                  f"Invalid Cramfs extent at {start:#010x}")
            with mmap.mmap(nor.fileno(), length, offset=start, access=mmap.ACCESS_READ) as image:
                nodes = tree(image)
                for name in names:
                    node = nodes[name.encode("ascii")]
                    data = file_bytes(image, node)
                    check(len(data) == node.size, f"Truncated Cramfs member {name}")
                    print(f"{start:#010x}\t{name}\t{len(data)}\t{hashlib.sha256(data).hexdigest()}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--case", choices=("reset", "ram", "seals", "all"), default="all")
    parser.add_argument("--qemu", default="qemu-system-arm")
    args = parser.parse_args()
    with tempfile.TemporaryDirectory(prefix="p905i-qemu-") as directory:
        work = Path(directory)
        snapshot = work / "nor.bin"
        shutil.copyfile(NOR, snapshot)
        check(snapshot.stat().st_size == NOR_SIZE and sha256(snapshot) == NOR_SHA256,
              "Disposable NOR does not match the preserved stock capture")
        snapshot.chmod(0o400)
        if args.case == "seals":
            seals_inventory(snapshot)
            check(sha256(snapshot) == NOR_SHA256, "Disposable NOR changed")
            return
        with snapshot.open("rb") as file:
            ipl = file.read(IPL_SIZE)
        if args.case in ("reset", "all"):
            reset_test(args.qemu, work, snapshot, ipl)
        if args.case in ("ram", "all"):
            ram_test(args.qemu, work, ipl)
        check(sha256(snapshot) == NOR_SHA256, "Disposable NOR changed")
        print(f"Unchanged disposable NOR SHA-256 {NOR_SHA256}")


if __name__ == "__main__":
    try:
        main()
    except (OSError, RuntimeError, ValueError, subprocess.SubprocessError) as error:
        sys.exit(str(error))
