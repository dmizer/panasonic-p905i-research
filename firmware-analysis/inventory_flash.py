#!/usr/bin/env python3
"""Inventory P905i working images and reconstruct evidenced filesystem candidates."""

import json
import mmap
import struct
from collections import Counter
from contextlib import ExitStack
from pathlib import Path


ROOT = Path(__file__).resolve().parent
ERASE = 0x20000
SPARE = ERASE // 32
SECTOR = 512
ERASED = b"\xff" * SECTOR
TABLE_MAGIC = b"XSRPARTI\x00\x10\x01\x00"
SLOTS = 252


def table_from(nand):
    copies = {}
    pos = -1
    while (pos := nand.find(TABLE_MAGIC, pos + 1)) >= 0:
        if pos % 512:
            continue
        count, = struct.unpack_from("<I", nand, pos + 12)
        if not 1 <= count <= 32:
            continue
        end = pos + 16 * (count + 1)
        copies[pos] = nand[pos + 16:end]
    if len(copies) != 2 or len(set(copies.values())) != 1:
        raise ValueError("Expected two equal XSR partition tables")
    rows = list(struct.iter_unpack("<IIII", next(iter(copies.values()))))
    if any(start + count > len(nand) // ERASE for _, _, start, count in rows):
        raise ValueError("Partition extends beyond OneNAND image")
    return list(copies), rows


def reconstruct(nand, oob, part_id, start, count, output):
    # XSR2 block selection and OOB tags follow the published assembler's model.
    latest = {}
    variants = {}
    selected = {}
    stats = Counter()
    for physical in range(start, start + count):
        base = physical * ERASE
        spare = physical * SPARE
        if nand[base + 12:base + 16] != b"XSR2":
            continue
        owner, = struct.unpack_from("<I", nand, base + 64)
        stats["xsr_headers"] += 1
        if owner != part_id or oob[spare + 6] == 0:
            stats["headers_excluded"] += 1
            continue
        group, generation, epoch = struct.unpack_from("<IHH", nand, base + 16)
        if group * SLOTS >= count * ERASE // SECTOR:
            raise ValueError(f"implausible logical group in {part_id:x}: {group}")
        first = group * SLOTS
        rank = (epoch, generation)
        newest = group not in latest or latest[group] < rank
        if newest:
            latest[group] = rank
            for i in range(SLOTS):
                value, state = nand[base + 256 + 2 * (i // 2):base + 258 + 2 * (i // 2)]
                selected[first + i] = value & 0x7f if state < 0xfe else None
        for i in range(SLOTS):
            tag = spare + 64 + 16 * i + 2
            index, complement = oob[tag:tag + 2]
            if index ^ complement != 255:
                continue
            if index >= SLOTS:
                stats["out_of_range_tags"] += 1
                continue
            logical = first + index
            variants.setdefault(logical, {})[generation] = base + 2048 + i * SECTOR
            if newest:
                selected[logical] = generation
    if not variants:
        return dict(stats)
    stats["logical_sectors"] = max(variants) + 1
    present = bytearray(stats["logical_sectors"])
    with output.open("xb") as file:
        for logical in range(stats["logical_sectors"]):
            generation = selected.get(logical)
            source = variants.get(logical, {}).get(generation)
            if source is None:
                stats["filled_sectors"] += 1
                if generation is not None:
                    stats["missing_selected_sectors"] += 1
                file.write(ERASED)
            else:
                present[logical] = 1
                file.write(nand[source:source + SECTOR])
    with output.with_suffix(".sectors").open("xb") as coverage:
        coverage.write(present)
    stats["logical_groups"] = len(latest)
    return dict(stats)


def carve_cramfs(image, name, destination):
    signature = b"Compressed ROMFS"
    pos = -1
    results = []
    while (pos := image.find(signature, pos + 1)) >= 0:
        start = pos - 16
        if start < 0 or image[start:start + 4] != b"\x45\x3d\xcd\x28":
            continue
        length, flags = struct.unpack_from("<II", image, start + 4)
        if length < 76 or start + length > len(image):
            continue
        path = destination / f"{name}-{start:08x}.cramfs"
        with path.open("xb") as file:
            file.write(image[start:start + length])
        results.append({"source": name, "offset": start, "size": length, "flags": flags,
                        "output": path.name})
    return results


def main():
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    args.output.mkdir(mode=0o700)
    with ExitStack() as stack:
        def image(name):
            file = stack.enter_context((ROOT / "raw" / name).open("rb"))
            return stack.enter_context(mmap.mmap(file.fileno(), 0, access=mmap.ACCESS_READ))

        nand, oob, nor = (image(name) for name in ("onenand.bin", "onenand.oob", "dump_nor.bin"))
        if len(nand) % ERASE or len(oob) != len(nand) // 32:
            raise ValueError("OneNAND and OOB sizes do not match expected block geometry")
        positions, rows = table_from(nand)
        report = {"table_offsets": positions, "block_data_size": ERASE, "block_oob_size": SPARE,
                  "partitions": []}
        for part_id, flags, start, count in rows:
            path = args.output / f"xsr2-{part_id:02x}.img"
            details = reconstruct(nand, oob, part_id, start, count, path)
            report["partitions"].append({
                "id": part_id, "flags": flags, "offset": start * ERASE, "length": count * ERASE,
                "output": path.name if path.exists() else None, **details,
            })
        report["cramfs_candidates"] = carve_cramfs(nand, "onenand", args.output)
        report["cramfs_candidates"].extend(carve_cramfs(nor, "nor", args.output))
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
