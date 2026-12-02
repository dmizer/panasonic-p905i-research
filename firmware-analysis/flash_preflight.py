#!/usr/bin/env python3
"""Verify P905i captures, simulate NOR changes and check saved readbacks."""

import argparse
import hashlib
import json
import mmap
import os
import stat
from contextlib import ExitStack, contextmanager
from pathlib import Path


ROOT = Path(__file__).resolve().parent
CAPTURE_SIZES = {
    "dump_nor.bin": 128 * 1024**2,
    "onenand.bin": 256 * 1024**2,
    "onenand.oob": 8 * 1024**2,
}
MAIN_PAGE_BYTES = 2048
SPARE_PAGE_BYTES = 64
PAGES_PER_BLOCK = 64
NOR_EDGE_BYTES = 0x20000
NOR_EDGE_ERASE_BYTES = 0x8000
NOR_INTERIOR_ERASE_BYTES = 0x20000
NOR_ROOT_START = 0x00B80000
NOR_ROOT_END = 0x07A00000
PROTOTYPE001 = ROOT / "derived" / "main-cramfs-prototype-001"
PROTOTYPE001_PLAN_SHA256 = "0544a65b4c62bafdca8c9773ff7223a317ba498b4425bbccff58005e9f315702"


def p905i_nor_layout():
    """Return the stock erase-verification model and conservative lab policy."""
    nor_size = CAPTURE_SIZES["dump_nor.bin"]
    ranges = (
        (0, NOR_EDGE_BYTES, NOR_EDGE_ERASE_BYTES, True),
        (NOR_EDGE_BYTES, NOR_ROOT_START, NOR_INTERIOR_ERASE_BYTES, True),
        (NOR_ROOT_START, NOR_ROOT_END, NOR_INTERIOR_ERASE_BYTES, False),
        (NOR_ROOT_END, nor_size - NOR_EDGE_BYTES, NOR_INTERIOR_ERASE_BYTES, True),
        (nor_size - NOR_EDGE_BYTES, nor_size, NOR_EDGE_ERASE_BYTES, True),
    )
    return [
        {"start": start, "end": end, "erase_size": erase_size, "protected": protected}
        for start, end, erase_size, protected in ranges
    ]


@contextmanager
def read_image(path):
    if not stat.S_ISREG(path.stat().st_mode):
        raise ValueError(f"{path}: expected a regular image file")
    with path.open("rb") as stream:
        info = os.fstat(stream.fileno())
        if not stat.S_ISREG(info.st_mode) or not info.st_size:
            raise ValueError(f"{path}: expected a nonempty regular image file")
        with mmap.mmap(stream.fileno(), 0, access=mmap.ACCESS_READ) as image:
            yield image


def digest(data):
    return hashlib.sha256(data).hexdigest()


def verify_capture(directory):
    expected = {}
    for line in (ROOT / "SHA256SUMS").read_text().splitlines():
        checksum, name = line.split(maxsplit=1)
        expected[Path(name).name] = checksum
    files = {}
    for name, length in CAPTURE_SIZES.items():
        with read_image(directory / name) as image:
            if len(image) != length:
                raise ValueError(f"{name}: expected {length} bytes, got {len(image)}")
            checksum = digest(image)
            if checksum != expected[name]:
                raise ValueError(f"{name}: SHA-256 differs from the retained capture")
            files[name] = {"size": len(image), "sha256": checksum}
    main_pages = files["onenand.bin"]["size"] // MAIN_PAGE_BYTES
    spare_pages = files["onenand.oob"]["size"] // SPARE_PAGE_BYTES
    if main_pages != spare_pages or main_pages % PAGES_PER_BLOCK:
        raise ValueError("OneNAND main and spare captures have inconsistent geometry")
    return {
        "scope": "known capture identity and byte coverage",
        "files": files,
        "onenand": {
            "page_pairs": main_pages,
            "block_positions": main_pages // PAGES_PER_BLOCK,
            "page_data_bytes": MAIN_PAGE_BYTES,
            "page_oob_bytes": SPARE_PAGE_BYTES,
        },
    }


def validate_layout(regions, image_size):
    if not isinstance(regions, list) or not regions:
        raise ValueError("layout must be a nonempty array of regions")
    offset = 0
    for region in regions:
        if not isinstance(region, dict) or set(region) != {
            "start", "end", "erase_size", "protected"
        }:
            raise ValueError("each region needs start, end, erase_size and protected")
        start, end, erase_size, protected = (
            region[name] for name in ("start", "end", "erase_size", "protected")
        )
        if any(type(value) is not int for value in (start, end, erase_size)):
            raise ValueError("layout offsets and erase sizes must be integers")
        if type(protected) is not bool:
            raise ValueError("protected must be a JSON boolean")
        if start != offset or not start < end <= image_size:
            raise ValueError("layout must describe contiguous, ordered image ranges")
        if erase_size <= 0 or erase_size % 2 or (end - start) % erase_size:
            raise ValueError("range length must be a multiple of an even erase size")
        offset = end
    if offset != image_size:
        raise ValueError("layout must cover the entire image")


def program_nor(existing, requested):
    if len(existing) != len(requested):
        raise ValueError("program range must preserve length")
    return bytes(before & after for before, after in zip(existing, requested))


def verify_readback(actual, expected, offset):
    if actual != expected:
        raise ValueError(f"simulated readback mismatch at {offset:#x}")


def simulate_nor(baseline, candidate, regions):
    if len(baseline) != len(candidate):
        raise ValueError("baseline and candidate must have the same size")
    validate_layout(regions, len(baseline))
    changes = []
    for region in regions:
        erase_size = region["erase_size"]
        for start in range(region["start"], region["end"], erase_size):
            end = start + erase_size
            before = baseline[start:end]
            after = candidate[start:end]
            if before == after:
                continue
            if region["protected"]:
                raise ValueError(f"candidate changes protected block at {start:#x}")
            readback = program_nor(before, after)
            operation = "program-only"
            if readback != after:
                operation = "erase-then-program"
                readback = program_nor(b"\xff" * erase_size, after)
            verify_readback(readback, after, start)
            changes.append({
                "start": start,
                "end": end,
                "operation": operation,
                "before_sha256": digest(before),
                "expected_sha256": digest(after),
                "simulated_readback_sha256": digest(readback),
            })
    return {
        "scope": "offline NOR bit-transition model with caller-supplied geometry",
        "image_size": len(baseline),
        "baseline_sha256": digest(baseline),
        "candidate_sha256": digest(candidate),
        "changed_blocks": changes,
    }


def simulate_p905i_nor(baseline, candidate):
    if len(baseline) != CAPTURE_SIZES["dump_nor.bin"]:
        raise ValueError("P905i stock model requires a 128 MiB baseline")
    regions = p905i_nor_layout()
    report = simulate_nor(baseline, candidate, regions)
    report["scope"] = "offline P905i NOR model from stock erase verification"
    report["geometry"] = {
        "evidence": "first- and second-stage erase verification classifiers",
        "physical_geometry_verified": False,
        "regions": regions,
    }
    return report


def first_difference_in_span(snapshot, baseline, start, end):
    chunk_size = 1024**2
    for offset in range(start, end, chunk_size):
        stop = min(end, offset + chunk_size)
        observed = snapshot[offset:stop]
        expected = baseline[offset:stop]
        if observed != expected:
            return next(offset + i for i, (a, b) in enumerate(zip(observed, expected)) if a != b)
    return None


def compare_prototype_readback(snapshot, baseline, prototype, changes):
    """Compare all saved array bytes to the exact prototype overlay."""
    if len(snapshot) != len(baseline):
        raise ValueError(f"readback has {len(snapshot)} bytes, expected {len(baseline)}")
    blocks = []
    unchanged_start = 0
    outside_mismatch = None
    for change in changes:
        start, end = change["start"], change["end"]
        if outside_mismatch is None:
            outside_mismatch = first_difference_in_span(snapshot, baseline, unchanged_start, start)
        observed = snapshot[start:end]
        if observed == prototype[start - NOR_ROOT_START:end - NOR_ROOT_START]:
            state = "prototype"
        elif observed == baseline[start:end]:
            state = "stock"
        else:
            state = "mismatch"
        blocks.append({"start": start, "end": end, "state": state, "sha256": digest(observed)})
        unchanged_start = end
    if outside_mismatch is None:
        outside_mismatch = first_difference_in_span(snapshot, baseline, unchanged_start, len(baseline))
    return {
        "size": len(snapshot),
        "sha256": digest(snapshot),
        "first_difference_outside_target_blocks": outside_mismatch,
        "blocks": blocks,
        "matches_prototype": outside_mismatch is None and all(
            block["state"] == "prototype" for block in blocks
        ),
    }


def check_prototype001(baseline, prototype, snapshot=None):
    plan_data = (PROTOTYPE001 / "preflight.json").read_bytes()
    if digest(plan_data) != PROTOTYPE001_PLAN_SHA256:
        raise ValueError("prototype 001 preflight manifest differs from the frozen copy")
    plan = json.loads(plan_data)
    if len(baseline) != plan["image_size"] or digest(baseline) != plan["baseline_sha256"]:
        raise ValueError("baseline differs from the frozen stock NOR capture")
    if len(prototype) != NOR_ROOT_END - NOR_ROOT_START:
        raise ValueError("prototype 001 main Cramfs has an unexpected size")
    with memoryview(baseline) as stock:
        overlay_hash = hashlib.sha256(stock[:NOR_ROOT_START])
        overlay_hash.update(prototype)
        overlay_hash.update(stock[NOR_ROOT_END:])
    if overlay_hash.hexdigest() != plan["candidate_sha256"]:
        raise ValueError("prototype 001 overlay differs from the frozen plan")
    report = {
        "scope": "offline identity and saved NOR readback comparison",
        "prototype": "001",
        "main_cramfs_sha256": digest(prototype),
        "plan": plan,
    }
    if snapshot is not None:
        report["readback"] = compare_prototype_readback(
            snapshot, baseline, prototype, plan["changed_blocks"]
        )
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    verify = commands.add_parser("verify-capture", help="verify saved NOR and OneNAND captures")
    verify.add_argument("--directory", type=Path, default=ROOT / "raw")
    simulate = commands.add_parser("simulate-nor", help="simulate changed blocks of two image files")
    simulate.add_argument("baseline", type=Path)
    simulate.add_argument("candidate", type=Path)
    simulate.add_argument(
        "--layout", type=Path,
        help="override the stock P905i model for an explicit offline fixture",
    )
    prototype = commands.add_parser(
        "check-prototype001", help="verify the frozen two-block plan and optionally a saved readback"
    )
    prototype.add_argument("--baseline", type=Path, default=ROOT / "raw" / "dump_nor.bin")
    prototype.add_argument("--readback", type=Path, help="full 128 MiB saved NOR image to compare")
    args = parser.parse_args()
    try:
        if args.command == "verify-capture":
            report = verify_capture(args.directory)
        elif args.command == "check-prototype001":
            with ExitStack() as inputs:
                baseline = inputs.enter_context(read_image(args.baseline))
                image = inputs.enter_context(read_image(PROTOTYPE001 / "main.cramfs"))
                snapshot = inputs.enter_context(read_image(args.readback)) if args.readback else None
                report = check_prototype001(baseline, image, snapshot)
        else:
            with read_image(args.baseline) as baseline, read_image(args.candidate) as candidate:
                if args.layout is None:
                    report = simulate_p905i_nor(baseline, candidate)
                else:
                    regions = json.loads(args.layout.read_text())
                    report = simulate_nor(baseline, candidate, regions)
    except (OSError, ValueError) as error:
        parser.exit(1, f"{error}\n")
    print(json.dumps(report, indent=2))
    if args.command == "check-prototype001" and args.readback and not report["readback"]["matches_prototype"]:
        parser.exit(1, "saved NOR readback differs from prototype 001\n")


if __name__ == "__main__":
    main()
