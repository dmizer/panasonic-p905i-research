#!/usr/bin/env python3
"""Extract candidate Linux 2.4 export records from the P905i raw-span image.

Observed record format: little-endian u32 symbol value followed by little-endian
u32 pointer to a NUL-terminated name. The utility is read-only on the image.
"""
import argparse
import csv
import hashlib
import struct
from collections import Counter
from pathlib import Path

DEFAULT_IMAGE = Path(__file__).parent / "derived/kernel-candidate/p905i-linux-2.4.20-raw-span-candidate.bin"
DEFAULT_OUT = Path(__file__).parent / "derived/kernel-candidate/kernel-exports.tsv"
IMAGE_BASE = 0xE7B40000
TABLE_START = 0xE7D51E90
ANCHORS = {
    "get_rtc_time": 0xE7C8E078,
    "rtc_powon_check": 0xE7C8F000,
    "rtc_get_time_and_adjust": 0xE7C8F680,
}
RAM_LO, RAM_HI = 0xC0000000, 0xE0000000


def parse(image: bytes, base: int, start: int):
    end_va = base + len(image)
    start_off = start - base
    if start_off < 0 or start_off + 8 > len(image):
        raise ValueError("table start is outside candidate image")
    records, issues = [], []
    off = start_off
    boundary_reason = "scan limit"
    while off + 8 <= len(image):
        value, name_va = struct.unpack_from("<II", image, off)
        rec_va = base + off
        if value == 0 and name_va == 0:
            boundary_reason = "zero record"
            break
        name_off = name_va - base
        if name_off < 0 or name_off >= len(image):
            issues.append((rec_va, "invalid-name-pointer", value, name_va))
            boundary_reason = "invalid name pointer"
            break
        nul = image.find(b"\0", name_off, min(len(image), name_off + 256))
        if nul < 0:
            issues.append((rec_va, "unterminated-name", value, name_va))
            boundary_reason = "unterminated name"
            break
        raw = image[name_off:nul]
        if not raw or any(byte < 0x20 or byte > 0x7e for byte in raw):
            issues.append((rec_va, "invalid-name-bytes", value, name_va))
            boundary_reason = "invalid name bytes"
            break
        name = raw.decode("ascii")
        if base <= value < end_va:
            kind = "image-resident"
        elif RAM_LO <= value < RAM_HI:
            kind = "ram-address-candidate"
        else:
            kind = "unresolved-address"
        records.append({"record_va": rec_va, "value": value, "name_va": name_va,
                        "name": name, "classification": kind})
        off += 8
    else:
        boundary_reason = "end of candidate"
    return records, issues, base + off, boundary_reason


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--image", type=Path, default=DEFAULT_IMAGE)
    ap.add_argument("--output", type=Path, default=DEFAULT_OUT)
    ap.add_argument("--image-base", type=lambda x: int(x, 0), default=IMAGE_BASE)
    ap.add_argument("--table-start", type=lambda x: int(x, 0), default=TABLE_START)
    args = ap.parse_args()
    data = args.image.read_bytes()
    records, issues, boundary, reason = parse(data, args.image_base, args.table_start)
    counts = Counter(r["name"] for r in records)
    duplicate = {name for name, n in counts.items() if n > 1}
    args.output.parent.mkdir(parents=True, exist_ok=True)
    cols = ["record_va", "value", "name_va", "name", "classification", "duplicate_name"]
    with args.output.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=cols, delimiter="\t", lineterminator="\n")
        w.writeheader()
        for r in records:
            w.writerow({**{k: (f"0x{r[k]:08x}" if k.endswith("_va") or k == "value" else r[k]) for k in cols[:5]},
                        "duplicate_name": "yes" if r["name"] in duplicate else "no"})
    found = {r["name"]: r["value"] for r in records}
    missing = {k: v for k, v in ANCHORS.items() if found.get(k) != v}
    print(f"candidate={args.image} bytes={len(data)} sha256={hashlib.sha256(data).hexdigest()}")
    print(f"table_start=0x{args.table_start:08x} boundary=0x{boundary:08x} reason={reason}")
    print(f"records={len(records)} image_resident={sum(r['classification']=='image-resident' for r in records)} ram_candidates={sum(r['classification']=='ram-address-candidate' for r in records)} unresolved={sum(r['classification']=='unresolved-address' for r in records)}")
    print(f"duplicate_names={len(duplicate)} invalid_records={len(issues)} output={args.output}")
    for name, value in ANCHORS.items(): print(f"anchor {name}: {'OK' if found.get(name)==value else 'MISMATCH'} record=0x{found.get(name,0):08x} expected=0x{value:08x}")
    for issue in issues: print("issue", *(f"0x{x:08x}" if isinstance(x, int) else x for x in issue))
    if missing: raise SystemExit("RTC anchor validation failed")

if __name__ == "__main__": main()
