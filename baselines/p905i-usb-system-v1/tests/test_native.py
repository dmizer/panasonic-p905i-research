#!/usr/bin/env python3
"""Run the P905i native QEMU board regressions against a disposable NOR."""

import argparse
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from p905i_qemu import NOR, NOR_SHA256, RAM_CASES, check, machine, run_ram_initializers, sha256

STOCK_STOP = (
    "p905i: unsupported read32 address=0xd41901e4 pc=0x00006404 region=unimplemented"
)
SCRATCH = 0xA0000000


def run_stopping_case(qemu, nor, expected, devices=()):
    result = subprocess.run(
        [qemu, "-M", "p905i,usb=off,dump-guest-core=off", "-accel",
         "tcg,one-insn-per-tb=on", "-bios", str(nor),
         "-nodefaults", "-nic", "none", "-display", "none",
         "-serial", "none", "-monitor", "none", "-no-reboot", *devices],
        capture_output=True, text=True, timeout=10,
    )
    check(result.returncode == 1 and expected in result.stderr,
          f"Unexpected native QEMU result {result.returncode}: {result.stderr.strip()}")
    print(expected)


def diagnostic_case(qemu, nor, target, instruction, expected):
    # LDR r0, [pc] loads the literal at +8, then the second instruction
    # probes an unsupported bus write. This is disposable test code.
    devices = [
        "-device", f"loader,addr={SCRATCH:#x},data={instruction << 32 | 0xE59F0000:#x},data-len=8",
        "-device", f"loader,addr={SCRATCH + 8:#x},data={target:#x},data-len=4",
        "-device", f"loader,addr={SCRATCH:#x},cpu-num=0",
    ]
    run_stopping_case(qemu, nor, expected, devices)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("qemu", type=Path, help="QEMU binary with the native P905i machine")
    args = parser.parse_args()
    qemu = str(args.qemu.resolve())
    with tempfile.TemporaryDirectory(prefix="p905i-native-") as directory:
        work = Path(directory)
        nor = work / "nor.bin"
        shutil.copyfile(NOR, nor)
        check(sha256(nor) == NOR_SHA256, "Stock NOR digest mismatch")
        nor.chmod(0o400)
        run_stopping_case(qemu, nor, STOCK_STOP)
        with nor.open("rb") as stock:
            ipl = stock.read(0x80000)
            stock.seek(-32, 2)
            tail = stock.read(32)
        with machine(qemu, work, "native", "0", ["-bios", str(nor)],
                     machine_type="p905i") as remote:
            check(remote.registers()[15] == 0, "Native CPU reset PC is not zero")
            check(remote.memory(0, 32) == ipl[:32], "Native NOR vector read mismatch")
            check(remote.memory(0x08000000 - 32, 32) == tail, "Native NOR tail read mismatch")
            for _, dest, _, end, _, _ in RAM_CASES:
                remote.write_memory(dest - 1, b"\xa5" * (end - dest + 2))
            run_ram_initializers(remote, ipl)
            check(remote.memory(0, 32) == ipl[:32], "NOR vector changed after RAM tests")

        diagnostic_case(qemu, nor, 0x81000000, 0xE5C00000,
                        "p905i: unsupported write8 address=0x81000000 pc=0xa0000004 region=unimplemented")
        diagnostic_case(qemu, nor, 0, 0xE5800000,
                        "p905i: unsupported write32 address=0x00000000 pc=0xa0000004 region=nor")
        short = work / "short.bin"
        short.write_bytes(ipl)
        run_stopping_case(qemu, short, "p905i: expected a complete 128 MiB raw NOR image")
        check(sha256(nor) == NOR_SHA256, "Native QEMU run changed the NOR snapshot")
        print(f"All native board regressions passed. Unchanged NOR SHA-256 {NOR_SHA256}")


if __name__ == "__main__":
    try:
        main()
    except (OSError, RuntimeError, ValueError, subprocess.SubprocessError) as error:
        sys.exit(str(error))
