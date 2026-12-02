#!/usr/bin/env python3
"""Pixel-exact regression for the isolated synthetic P905i framebuffer lab."""
import argparse
import pathlib
import subprocess
import sys
import tempfile
import time


def check(ok, message):
    if not ok:
        raise RuntimeError(message)


def ppm_expected():
    header = b"P6\n8 8\n255\n"
    pixels = bytearray()
    for y in range(8):
        for x in range(8):
            pixels.extend((x * 32, y * 32, 255 if (x ^ y) & 1 else 0))
    return header + pixels


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("qemu", type=pathlib.Path)
    parser.add_argument("--artifact", type=pathlib.Path,
                        help="also preserve the verified PPM at this path")
    args = parser.parse_args()
    qemu = str(args.qemu.resolve())
    guest_source = pathlib.Path(__file__).with_name("framebuffer_guest.S")

    with tempfile.TemporaryDirectory(prefix="p905i-fb-lab-") as tmp:
        work = pathlib.Path(tmp)
        obj, elf, raw, image = (work / "guest.o", work / "guest.elf",
                                work / "guest.bin", work / "frame.ppm")
        subprocess.run(["arm-linux-gnueabi-as", "-march=armv6", "-o", obj,
                        guest_source], check=True)
        subprocess.run(["arm-linux-gnueabi-ld", "-Ttext=0x80000000",
                        "--entry=_start", "-o", elf, obj], check=True)
        subprocess.run(["arm-linux-gnueabi-objcopy", "-O", "binary",
                        "--only-section=.text", elf, raw], check=True)
        code = raw.read_bytes()
        cmd = [
            qemu, "-M", "p905i-display-lab", "-nodefaults", "-nic", "none",
            "-display", "none", "-serial", f"file:{image}", "-monitor", "none",
            "-no-reboot",
        ]
        for offset in range(0, len(code), 4):
            word = code[offset:offset + 4]
            check(len(word) == 4, "guest code is not word-sized")
            cmd += ["-device", f"loader,addr={0x80000000 + offset:#x},"
                    f"data={int.from_bytes(word, 'little'):#x},data-len=4"]
        cmd += ["-device", "loader,addr=0x80000000,cpu-num=0"]
        proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        try:
            expected = ppm_expected()
            deadline = time.monotonic() + 5
            while time.monotonic() < deadline and (
                    not image.exists() or image.stat().st_size < len(expected)):
                if proc.poll() is not None:
                    out, err = proc.communicate()
                    raise RuntimeError(f"QEMU exited before frame commit: {err.decode(errors='replace')}")
                time.sleep(0.02)
            check(image.exists() and image.stat().st_size == len(expected),
                  "guest did not emit the complete framebuffer image")
            actual = image.read_bytes()
            if actual != expected:
                first = next((i for i, (a, b) in enumerate(zip(actual, expected))
                              if a != b), None)
                raise RuntimeError(
                    f"PPM mismatch: got {len(actual)} bytes, expected {len(expected)}; "
                    f"first differing offset={first}, got={actual[first:first + 12].hex() if first is not None else ''}, "
                    f"expected={expected[first:first + 12].hex() if first is not None else ''}")
            print("Synthetic ARM guest generated an 8x8 framebuffer; PPM bytes and all 64 pixels match.")
            if args.artifact:
                args.artifact.parent.mkdir(parents=True, exist_ok=True)
                args.artifact.write_bytes(actual)
                print(f"Saved verified PPM artifact: {args.artifact}")
        finally:
            proc.terminate()
            try:
                proc.wait(timeout=3)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.wait(timeout=3)


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print(exc, file=sys.stderr)
        sys.exit(1)
