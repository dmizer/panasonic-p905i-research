#!/usr/bin/env python3
"""Exercise the P905i UDC MMIO fixture with disposable ARM guest code."""

import argparse
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from p905i_qemu import NOR, NOR_SHA256, check, sha256


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("qemu", type=Path)
    parser.add_argument("--as", dest="assembler", default="arm-linux-gnueabi-as")
    parser.add_argument("--ld", dest="linker", default="arm-linux-gnueabi-ld")
    parser.add_argument("--objcopy", default="arm-linux-gnueabi-objcopy")
    args = parser.parse_args()
    qemu = str(args.qemu.resolve())
    source = Path(__file__).with_name("usb_mmio_guest.S")

    with tempfile.TemporaryDirectory(prefix="p905i-usb-mmio-") as tmp:
        work = Path(tmp)
        nor = work / "nor.bin"
        shutil.copyfile(NOR, nor)
        check(sha256(nor) == NOR_SHA256, "NOR differs from preserved stock image")
        nor.chmod(0o400)
        obj = work / "guest.o"
        elf = work / "guest.elf"
        raw = work / "guest.bin"
        subprocess.run([args.assembler, "-march=armv6", "-o", obj, source], check=True)
        subprocess.run([args.linker, "-Ttext=0xa0000000", "--entry=_start",
                        "-o", elf, obj], check=True)
        subprocess.run([args.objcopy, "-O", "binary", "--only-section=.text",
                        elf, raw], check=True)
        code = raw.read_bytes()
        command = [qemu, "-M", "p905i,dump-guest-core=off", "-accel",
                   "tcg,one-insn-per-tb=on", "-bios", str(nor), "-nodefaults",
                   "-nic", "none", "-display", "none", "-serial", "none",
                   "-monitor", "none", "-no-reboot", "-d", "guest_errors",
                   "-global", "p905i-usb.test-mode=on"]
        # Use the generic loader's immediate-data path: on this sparse board
        # the loader's file-to-address path cannot resolve the provisional RAM
        # alias, while the existing board tests already validate immediate
        # writes to that window.
        for offset in range(0, len(code), 8):
            chunk = code[offset:offset + 8]
            value = int.from_bytes(chunk.ljust(8, b"\0"), "little")
            command += ["-device", f"loader,addr={0xa0000000 + offset:#x},"
                        f"data={value:#x},data-len={len(chunk)}"]
        command += ["-device", "loader,addr=0xa0000000,cpu-num=0"]
        result = subprocess.run(command, capture_output=True, text=True, timeout=10)
        expected_stop = "p905i: unsupported read32 address=0xdead0000 pc="
        check(result.returncode == 1 and expected_stop in result.stderr,
              f"guest missed success sentinel: rc={result.returncode}; {result.stderr}")
        check("p905i-usb test tx ep=7 byte=5a count=1" in result.stderr,
              "guest did not write the expected IN FIFO byte")
        check("address=0xbad00000" not in result.stderr,
              "guest failed an OUT FIFO/status assertion")
        check(sha256(nor) == NOR_SHA256, "disposable QEMU run changed NOR snapshot")
        print("System-mode guest consumed 3 synthetic EP8 bytes, acknowledged OUT, "
              "and wrote 0x5a to EP7 TX FIFO.")
        print("Run stopped at the intentional unmapped-read sentinel; NOR SHA-256 unchanged.")


if __name__ == "__main__":
    try:
        main()
    except (OSError, RuntimeError, ValueError, subprocess.SubprocessError) as error:
        sys.exit(str(error))
