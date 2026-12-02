#!/usr/bin/env python3
"""Recover the selected P905i NOR ELF files from Cramfs direct-page pointers."""

import mmap
import stat
import struct
from pathlib import Path


ROOT = Path(__file__).resolve().parent
SOURCE = ROOT / "derived/layout/nor-00b80000.cramfs"
PAGE = 4096
MEMBERS = (
    "usr/local/bin/jam_app",
    "usr/local/bin/browser",
    "usr/local/lib/libjamlib.so",
    "usr/local/lib/libjamutil.so",
    "usr/local/lib/libsdfil.so",
)


def inode(image, offset):
    mode, size, packed = struct.unpack_from("<III", image, offset)
    return mode & 0xffff, size & 0xffffff, (packed >> 6) * 4, (packed & 63) * 4


def lookup(image, path):
    mode, size, offset, _ = inode(image, 64)
    for component in path.split("/"):
        if not stat.S_ISDIR(mode) or offset + size > len(image):
            raise ValueError(f"Invalid directory in {path}")
        limit = offset + size
        while offset < limit:
            child = inode(image, offset)
            end = offset + 12 + child[3]
            if child[3] == 0 or end > limit:
                raise ValueError(f"Invalid directory entry in {path}")
            if image[offset + 12:end].rstrip(b"\0") == component.encode("ascii"):
                mode, size, offset, _ = child
                break
            offset = end
        else:
            raise ValueError(f"Missing {component} in {path}")
    if not stat.S_ISREG(mode):
        raise ValueError(f"Not a regular file: {path}")
    return size, offset


def extract(image, path):
    size, offset = lookup(image, path)
    count = (size + PAGE - 1) // PAGE
    pointers = struct.unpack_from(f"<{count}I", image, offset)
    if not pointers or any(p % PAGE or p + PAGE > len(image) for p in pointers):
        raise ValueError(f"Invalid direct pages for {path}")
    if image[pointers[0]:pointers[0] + 7] != b"\x7fELF\x01\x01\x01":
        raise ValueError(f"First direct page does not contain a little-endian ELF: {path}")
    return b"".join(image[p:p + PAGE] for p in pointers)[:size]


if __name__ == "__main__":
    dest = ROOT / "derived/nor-elf"
    dest.mkdir(mode=0o700)
    with SOURCE.open("rb") as source, mmap.mmap(source.fileno(), 0, access=mmap.ACCESS_READ) as image:
        for path in MEMBERS:
            data = extract(image, path)
            with (dest / Path(path).name).open("xb") as output:
                output.write(data)
            print(path, len(data))
