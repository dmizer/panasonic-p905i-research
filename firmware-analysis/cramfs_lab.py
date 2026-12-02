#!/usr/bin/env python3
"""Reconstruct a disposable P905i main Cramfs fixture for host tests."""

import argparse
from dataclasses import dataclass
import hashlib
import mmap
from pathlib import Path
import stat
import struct
import zlib

from extract_nor_elf import PAGE, SOURCE, inode


ROOT_SHA256 = "ab98ab5828cfed2c2f9e83dfcb323eb44a01fb97cee991ba8a5434249eec7b31"
BIN = b"usr/local/bin"
WM_TABLE = b"usr/local/etc/wm/wm_5.cnf"
APP_NAME = b"p905i_probe"
APP_PATH = BIN + b"/" + APP_NAME
APP_ID = 1799
APP_ROW = b"0000000000:/" + APP_PATH + b":6:1:" + str(APP_ID).encode("ascii") + b"\n"


@dataclass(frozen=True)
class Node:
    address: int
    mode: int
    size: int
    offset: int
    name_size: int

    @property
    def direct(self):
        return stat.S_ISREG(self.mode) and bool(self.mode & stat.S_ISVTX)

    def pointers(self, image):
        return struct.unpack_from(f"<{(self.size + PAGE - 1) // PAGE}I", image, self.offset)


def tree(image):
    nodes = {}

    def read_node(address, path):
        node = Node(address, *inode(image, address))
        if path in nodes or node.offset + (node.size if stat.S_ISDIR(node.mode) else 0) > len(image):
            raise ValueError(f"invalid inode for {path!r}")
        nodes[path] = node
        if stat.S_ISDIR(node.mode):
            offset = node.offset
            end = offset + node.size
            while offset < end:
                name_size = inode(image, offset)[3]
                next_entry = offset + 12 + name_size
                if not name_size or next_entry > end:
                    raise ValueError(f"invalid directory entry in {path!r}")
                name = bytes(image[offset + 12:next_entry]).rstrip(b"\0")
                read_node(offset, path + b"/" + name if path else name)
                offset = next_entry

    read_node(64, b"")
    return nodes


def file_bytes(image, node):
    if not node.size:
        return b""
    pointers = node.pointers(image)
    if node.direct:
        return b"".join(image[offset:offset + PAGE] for offset in pointers)[:node.size]
    offset = node.offset + 4 * len(pointers)
    data = bytearray()
    for end in pointers:
        length = min(PAGE, node.size - len(data))
        page = b"\0" * length if offset == end else zlib.decompress(image[offset:end])
        if len(page) != length:
            raise ValueError(f"invalid decompressed length at {offset:#x}")
        data.extend(page)
        offset = end
    return bytes(data)


def zero_gaps(image, nodes):
    ranges = [(0, 76)]
    for node in nodes.values():
        if stat.S_ISDIR(node.mode):
            ranges.append((node.offset, node.offset + node.size))
        elif node.size and (stat.S_ISREG(node.mode) or stat.S_ISLNK(node.mode)):
            pointers = node.pointers(image)
            table_end = node.offset + 4 * len(pointers)
            if node.direct:
                if any(offset % PAGE or offset + PAGE > len(image) for offset in pointers):
                    raise ValueError("invalid linear data page")
                ranges.append((node.offset, table_end))
                ranges.extend((offset, offset + PAGE) for offset in pointers)
            else:
                if list(pointers) != sorted(pointers) or not table_end <= pointers[0] <= pointers[-1] <= len(image):
                    raise ValueError("invalid compressed data range")
                ranges.append((node.offset, pointers[-1]))
    end = 0
    gaps = []
    for start, limit in sorted(ranges + [(len(image), len(image))]):
        if start > end and not image[end:start].strip(b"\0"):
            gaps.append((end, start))
        end = max(end, limit)
    return gaps


def set_inode(image, node, size, offset):
    if size >= 1 << 24 or offset % 4 or offset >= 1 << 28:
        raise ValueError("inode size or offset cannot be encoded")
    gid = image[node.address + 7]
    struct.pack_into("<II", image, node.address + 4, gid << 24 | size, offset << 4 | node.name_size // 4)


def align(value, units=4):
    return (value + units - 1) // units * units


def compressed_file(data, offset):
    pages = [zlib.compress(data[start:start + PAGE]) for start in range(0, len(data), PAGE)]
    end = offset + 4 * len(pages)
    pointers = bytearray()
    for page in pages:
        end += len(page)
        pointers.extend(struct.pack("<I", end))
    return bytes(pointers) + b"".join(pages)


def make_fixture(source, probe):
    nodes = tree(source)
    gaps = zero_gaps(source, nodes)
    start, limit = max(gaps, key=lambda pair: pair[1] - pair[0])
    if APP_PATH in nodes or not probe.startswith(b"\x7fELF\x01\x01\x01"):
        raise ValueError("expected a new fixture path and a little-endian ELF probe")
    table_node = nodes[WM_TABLE]
    original_table = file_bytes(source, table_node)
    if any(line.rsplit(b":", 1)[-1] == str(APP_ID).encode() for line in original_table.splitlines()):
        raise ValueError("fixture ID is already registered")
    table = original_table + (b"" if original_table.endswith(b"\n") else b"\n") + APP_ROW
    directory = nodes[BIN]
    entries = {
        path.rsplit(b"/", 1)[-1]: source[node.address:node.address + 12 + node.name_size]
        for path, node in nodes.items() if b"/" in path and path.rsplit(b"/", 1)[0] == BIN
    }
    directory_offset = align(start)
    directory_size = directory.size + 12 + align(len(APP_NAME))
    table_offset = directory_offset + directory_size
    compressed = compressed_file(table, table_offset)
    pointer_offset = align(table_offset + len(compressed))
    count = (len(probe) + PAGE - 1) // PAGE
    data_offset = align(pointer_offset + 4 * count, PAGE)
    end = data_offset + PAGE * count
    if end > limit:
        raise ValueError("fixture does not fit in the zero-filled Cramfs gap")
    entries[APP_NAME] = (
        struct.pack("<III", 0x83ED, len(probe), pointer_offset << 4 | align(len(APP_NAME)) // 4)
        + APP_NAME.ljust(align(len(APP_NAME)), b"\0")
    )
    directory_data = b"".join(entries[name] for name in sorted(entries))
    if len(directory_data) != directory_size:
        raise ValueError("unexpected stock bin directory length")
    image = bytearray(source)
    image[directory_offset:table_offset] = directory_data
    image[table_offset:table_offset + len(compressed)] = compressed
    struct.pack_into(f"<{count}I", image, pointer_offset, *range(data_offset, end, PAGE))
    image[data_offset:data_offset + len(probe)] = probe
    set_inode(image, directory, directory_size, directory_offset)
    set_inode(image, table_node, len(table), table_offset)
    blocks, files = struct.unpack_from("<II", image, 40)
    table_page_delta = (len(table) + PAGE - 1) // PAGE - len(table_node.pointers(source))
    struct.pack_into("<I", image, 32, 0)
    struct.pack_into("<II", image, 40, blocks + count + table_page_delta, files + 1)
    struct.pack_into("<I", image, 32, zlib.crc32(image))
    result = tree(image)
    if set(result) != set(nodes) | {APP_PATH}:
        raise ValueError("fixture node inventory differs unexpectedly")
    for path, node in nodes.items():
        rebuilt = result[path]
        if rebuilt.mode != node.mode or path not in (BIN, WM_TABLE) and (
            rebuilt.offset != node.offset or rebuilt.size != node.size
        ):
            raise ValueError(f"unintended inode change for {path!r}")
        if path not in (BIN, WM_TABLE) and image[rebuilt.address:rebuilt.address + 12] != source[node.address:node.address + 12]:
            raise ValueError(f"unintended inode metadata change for {path!r}")
    if file_bytes(image, result[WM_TABLE]) != table or file_bytes(image, result[APP_PATH]) != probe:
        raise ValueError("fixture bytes failed round-trip")
    print(f"{len(nodes)} stock nodes, {sum(b - a for a, b in gaps)} unreferenced zero bytes")
    print(f"largest zero gap [{start:#x}, {limit:#x}), fixture end {end:#x}")
    return image


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("probe", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    with SOURCE.open("rb") as stream, mmap.mmap(stream.fileno(), 0, access=mmap.ACCESS_READ) as source:
        if hashlib.sha256(source).hexdigest() != ROOT_SHA256:
            raise ValueError("unexpected source Cramfs capture")
        image = make_fixture(source, args.probe.read_bytes())
    with args.output.open("xb") as stream:
        stream.write(image)
    print(f"{hashlib.sha256(image).hexdigest()}  {args.output}")


if __name__ == "__main__":
    main()
