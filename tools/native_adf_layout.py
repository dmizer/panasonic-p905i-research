#!/usr/bin/env python3
"""Inspect or construct the documented P905i native ADF wrapper layout.

This format utility is for offline research fixtures. It does not install
applications, create JavaSys records, provide trust/binding credentials, or
alter firmware/handset state. Fields with unresolved semantics are left zero.
"""
from __future__ import annotations

import argparse
import hashlib
from pathlib import Path

PREFIX_SIZE = 0x9B8
URL_SIZE = 0x304
JAM_LENGTH = 0x920


def build(jam: bytes, aptype: int, adf_url: str, loc_url: str) -> bytes:
    if not jam:
        raise ValueError("embedded JAM must not be empty")
    if not 0 <= aptype <= 0xFFFFFFFF:
        raise ValueError("APTYPE must fit a little-endian 32-bit word")
    prefix = bytearray(PREFIX_SIZE)
    prefix[:4] = aptype.to_bytes(4, "little")
    for offset, value in ((0x004, adf_url), (0x308, loc_url)):
        raw = value.encode("ascii")
        if b"\0" in raw or len(raw) >= URL_SIZE:
            raise ValueError("URL must be NUL-free and fit the observed field")
        prefix[offset:offset + len(raw) + 1] = raw + b"\0"
    prefix[JAM_LENGTH:JAM_LENGTH + 4] = len(jam).to_bytes(4, "little")
    # Values established for the factory-style positive control.
    prefix[0x924:0x928] = (0).to_bytes(4, "little")
    prefix[0x9B4:0x9B8] = (1).to_bytes(4, "little")
    return bytes(prefix) + jam


def inspect(data: bytes) -> dict[str, object]:
    if len(data) < PREFIX_SIZE:
        raise ValueError("file is shorter than the observed wrapper prefix")
    length = int.from_bytes(data[JAM_LENGTH:JAM_LENGTH + 4], "little")
    embedded = data[PREFIX_SIZE:]
    def cstring(offset: int) -> str:
        field = data[offset:offset + URL_SIZE]
        return field.split(b"\0", 1)[0].decode("ascii", errors="replace")
    return {
        "file_bytes": len(data),
        "sha256": hashlib.sha256(data).hexdigest(),
        "aptype_le": int.from_bytes(data[:4], "little"),
        "adf_url": cstring(0x004),
        "loc_url": cstring(0x308),
        "url3": cstring(0x60C),
        "embedded_jam_length_le": length,
        "embedded_jam_bytes": len(embedded),
        "embedded_length_matches": length == len(embedded),
        "factory_control_word_924": data[0x924:0x928].hex(),
        "observed_factory_marker_9b4": data[0x9B4:0x9B8].hex(),
        "unresolved_wrapper_bytes_are_not_interpreted_as_trust": True,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    p = sub.add_parser("inspect")
    p.add_argument("adf", type=Path)
    b = sub.add_parser("build")
    b.add_argument("jam", type=Path)
    b.add_argument("output", type=Path)
    b.add_argument("--aptype", type=lambda value: int(value, 0), default=1)
    b.add_argument("--adf-url", required=True)
    b.add_argument("--loc-url", required=True)
    args = parser.parse_args()
    if args.command == "inspect":
        import json
        print(json.dumps(inspect(args.adf.read_bytes()), indent=2))
    else:
        result = build(args.jam.read_bytes(), args.aptype,
                       args.adf_url, args.loc_url)
        args.output.write_bytes(result)
        print(f"wrote {len(result)} bytes; sha256={hashlib.sha256(result).hexdigest()}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
