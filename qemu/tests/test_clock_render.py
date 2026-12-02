#!/usr/bin/env python3
"""Build and run the freestanding ARM clock renderer in the display lab."""
import argparse
import hashlib
import pathlib
import subprocess
import sys
import tempfile
import time


WIDTH, HEIGHT = 480, 854
HEADER = f"P6\n{WIDTH} {HEIGHT}\n255\n".encode()
EXPECTED_BYTES = len(HEADER) + WIDTH * HEIGHT * 3
BG = bytes((0x10, 0x18, 0x28))
TIME = bytes((0xF2, 0xEE, 0xE3))
DATE = bytes((0x6B, 0xCA, 0xFF))
CLOCK_PPM_SHA256 = "f60409dd3bc8b93851f9613482a339b54b22642209212592defdb3ef619ea5bb"


def check(ok, message):
    if not ok:
        raise RuntimeError(message)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("qemu", type=pathlib.Path)
    parser.add_argument("--artifact", type=pathlib.Path,
                        help="preserve the verified PPM here")
    parser.add_argument("--preview-png", type=pathlib.Path,
                        help="also save a host-viewable PNG using Pillow")
    args = parser.parse_args()
    qemu = str(args.qemu.resolve())
    src = pathlib.Path(__file__).resolve().parent

    with tempfile.TemporaryDirectory(prefix="p905i-clock-render-") as tmp:
        work = pathlib.Path(tmp)
        elf, raw, image = work / "clock.elf", work / "clock.bin", work / "clock.ppm"
        gcc = ["arm-linux-gnueabi-gcc", "-march=armv6", "-marm", "-O2",
               "-ffreestanding", "-fno-builtin", "-nostdlib", "-static",
               "-Wl,-Ttext=0x80000000", "-Wl,-e,_start",
               "-Wl,--build-id=none", "-o", elf,
               src / "clock_guest_start.S", src / "clock_renderer.c",
               src / "clock_framebuffer_guest.c"]
        subprocess.run(gcc, check=True)
        subprocess.run(["arm-linux-gnueabi-objcopy", "-O", "binary", elf, raw],
                       check=True)
        code = raw.read_bytes()
        check(len(code) < 16 * 1024 * 1024,
              f"guest image does not fit lab RAM: {len(code)} bytes")
        cmd = [qemu, "-M", "p905i-display-lab", "-nodefaults", "-nic", "none",
               "-display", "none", "-serial", f"file:{image}", "-monitor", "none",
               "-no-reboot"]
        for offset in range(0, len(code), 8):
            chunk = code[offset:offset + 8]
            cmd += ["-device", f"loader,addr={0x80000000 + offset:#x},"
                    f"data={int.from_bytes(chunk, 'little'):#x},data-len={len(chunk)}"]
        cmd += ["-device", "loader,addr=0x80000000,cpu-num=0"]
        proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        try:
            deadline = time.monotonic() + 10
            while time.monotonic() < deadline and (
                    not image.exists() or image.stat().st_size < EXPECTED_BYTES):
                if proc.poll() is not None:
                    _, err = proc.communicate()
                    raise RuntimeError(f"QEMU stopped before clock frame output: {err.decode(errors='replace')}")
                time.sleep(0.02)
            check(image.exists() and image.stat().st_size == EXPECTED_BYTES,
                  f"incomplete clock image: {image.stat().st_size if image.exists() else 0} bytes")
            ppm = image.read_bytes()
            check(ppm.startswith(HEADER), "clock PPM dimensions/header differ from 480x854")
            body = ppm[len(HEADER):]
            check(len(body) == WIDTH * HEIGHT * 3, "clock PPM pixel data length mismatch")

            def pixel(x, y):
                pos = (y * WIDTH + x) * 3
                return body[pos:pos + 3]

            check(pixel(0, 0) == BG, "background pixel mismatch")
            check(pixel(60, 250) == TIME, "large clock digit sample is missing")
            check(DATE in body, "date glyph color is missing")
            check(TIME in body, "time glyph color is missing")
            digest = hashlib.sha256(ppm).hexdigest()
            check(digest == CLOCK_PPM_SHA256,
                  f"full-frame checksum mismatch: {digest}")
            if args.artifact:
                args.artifact.parent.mkdir(parents=True, exist_ok=True)
                args.artifact.write_bytes(ppm)
            if args.preview_png:
                from PIL import Image
                args.preview_png.parent.mkdir(parents=True, exist_ok=True)
                Image.frombytes("RGB", (WIDTH, HEIGHT), body).save(args.preview_png)
            print(f"Rendered deterministic 12:34:56 / 2026-12-02 at {WIDTH}x{HEIGHT}.")
            print(f"PPM verified: {len(ppm)} bytes, SHA-256 {digest}.")
            if args.artifact:
                print(f"PPM artifact: {args.artifact}")
            if args.preview_png:
                print(f"PNG preview: {args.preview_png}")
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
