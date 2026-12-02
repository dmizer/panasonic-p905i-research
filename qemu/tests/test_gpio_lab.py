#!/usr/bin/env python3
"""Run synthetic ARMv6 GPIO RMW and fail-stop regressions."""
import pathlib
import re
import socket
import subprocess
import sys
import tempfile
import time

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
from p905i_qemu import GdbRemote, check

GPIO = 0x10000000
RAM = 0x80000000
MAILBOX = RAM + 0x1000
INITIAL0 = 0xA5A55A5A
INITIAL1 = 0x12345678
EXPECTED0 = INITIAL0 & ~0x2
EXPECTED1 = INITIAL1 | 0x2


def assemble(source, work):
    obj, elf, raw = work / "guest.o", work / "guest.elf", work / "guest.bin"
    subprocess.run(["arm-linux-gnueabi-as", "-march=armv6", "-o", obj, source], check=True)
    subprocess.run(["arm-linux-gnueabi-ld", "-Ttext=0x80000000", "--entry=_start",
                    "-o", elf, obj], check=True)
    subprocess.run(["arm-linux-gnueabi-objcopy", "-O", "binary", "--only-section=.text",
                    elf, raw], check=True)
    symbols = subprocess.check_output(["arm-linux-gnueabi-nm", "-n", elf], text=True)
    finished = int(re.search(r"^([0-9a-fA-F]+)\s+T\s+_finished$",
                             symbols, re.M).group(1), 16)
    return raw.read_bytes(), finished


def gdb_case(qemu, work, code, finished):
    socket_path = work / "gpio-gdb.sock"
    cmd = [qemu, "-M", "p905i-gpio-lab", "-accel", "tcg,one-insn-per-tb=on",
           "-global", f"p905i-gpio.initial0={INITIAL0:#x}",
           "-global", f"p905i-gpio.initial1={INITIAL1:#x}",
           "-nodefaults", "-nic", "none", "-display", "none", "-serial", "none",
           "-monitor", "none", "-no-reboot", "-chardev",
           f"socket,id=debugger,path={socket_path},server=on,wait=off",
           "-S", "-gdb", "chardev:debugger"]
    for offset in range(0, len(code), 4):
        word = code[offset:offset + 4]
        check(len(word) == 4, "ARM guest code is not word aligned")
        cmd += ["-device", f"loader,addr={RAM + offset:#x},"
                f"data={int.from_bytes(word, 'little'):#x},data-len=4"]
    cmd += ["-device", f"loader,addr={RAM:#x},cpu-num=0"]
    proc = subprocess.Popen(cmd, stdin=subprocess.DEVNULL,
                            stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True)
    try:
        with socket.socket(socket.AF_UNIX) as connection:
            deadline = time.monotonic() + 5
            while True:
                try:
                    connection.connect(str(socket_path))
                    break
                except (FileNotFoundError, ConnectionRefusedError):
                    if proc.poll() is not None:
                        raise RuntimeError(proc.stderr.read().strip() or "QEMU exited")
                    check(time.monotonic() < deadline, "GPIO regression GDB socket did not start")
                    time.sleep(0.02)
            connection.settimeout(5)
            remote = GdbRemote(connection)
            try:
                check(remote.command("?").startswith(("S", "T")), "No initial guest stop")
                check(remote.command(f"Z0,{finished:x},4") == "OK", "Cannot set guest completion breakpoint")
                remote.run("c")
                check(remote.command(f"z0,{finished:x},4") == "OK", "Cannot remove guest breakpoint")
                observed = remote.memory(MAILBOX, 12)
                values = tuple(int.from_bytes(observed[i:i + 4], "little")
                               for i in (0, 4, 8))
                check(values == (EXPECTED0, EXPECTED1, 1),
                      f"GPIO guest readback mismatch: {values!r}")
                print(f"ARMv6 GPIO RMW passed: reg0=0x{values[0]:08x} "
                      f"reg1=0x{values[1]:08x}; writes persisted and readbacks matched")
            finally:
                remote.close()
    finally:
        if proc.poll() is None:
            proc.terminate()
            try:
                proc.wait(timeout=3)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.wait()


def fail_case(qemu, address, instruction, label):
    # ldr r0,[pc] ; supplied faulting load ; literal target
    code = (0xE59F0000).to_bytes(4, "little") + instruction.to_bytes(4, "little")
    cmd = [qemu, "-M", "p905i-gpio-lab", "-accel", "tcg,one-insn-per-tb=on",
           "-global", f"p905i-gpio.initial0={INITIAL0:#x}", "-nodefaults",
           "-nic", "none", "-display", "none", "-serial", "none", "-monitor", "none",
           "-no-reboot", "-device", f"loader,addr={RAM:#x},data={int.from_bytes(code, 'little'):#x},data-len=8",
           "-device", f"loader,addr={RAM + 8:#x},data={address:#x},data-len=4",
           "-device", f"loader,addr={RAM:#x},cpu-num=0"]
    result = subprocess.run(cmd, capture_output=True, text=True, timeout=5)
    check(result.returncode == 1, f"{label}: expected fail-stop, got {result.returncode}: {result.stderr}")
    expected_width = "read8" if instruction == 0xE5D01000 else "read32"
    check(f"p905i: unsupported {expected_width} address={address:#010x} "
          f"pc={RAM + 4:#010x}" in result.stderr,
          f"{label}: missing enhanced address/width/PC diagnostic: {result.stderr.strip()}")
    check(re.search(r"lr=0x[0-9a-f]{8} cpsr=0x[0-9a-f]{8} state=ARM "
                    r"region=(?:p905i-gpio-lab|unimplemented)", result.stderr) is not None,
          f"{label}: missing LR/CPSR/state/region diagnostic: {result.stderr.strip()}")
    print(f"Enhanced fail-stop passed for {label}: {expected_width} at {address:#010x}")


def main():
    qemu = str(pathlib.Path(sys.argv[1]).resolve())
    source = pathlib.Path(__file__).with_name("gpio_mmio_guest.S")
    with tempfile.TemporaryDirectory(prefix="p905i-gpio-lab-") as directory:
        work = pathlib.Path(directory)
        code, finished = assemble(source, work)
        gdb_case(qemu, work, code, finished)
    fail_case(qemu, GPIO, 0xE5D01000, "unsupported access width")
    fail_case(qemu, GPIO + 8, 0xE5901000, "unsupported GPIO register offset")
    fail_case(qemu, 0x20000000, 0xE5901000, "unsupported address")
    print("All synthetic GPIO lab regressions passed.")


if __name__ == "__main__":
    try:
        main()
    except Exception as error:
        print(error, file=sys.stderr)
        sys.exit(1)
