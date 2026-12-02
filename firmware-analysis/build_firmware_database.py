#!/usr/bin/env python3
"""Build a new firmware evidence database from retained, read-only analysis inputs."""

import argparse
import hashlib
import json
import mmap
import os
import re
import sqlite3
import struct
import subprocess
import tempfile
from pathlib import Path

from extract_nor_elf import ROOT, SOURCE, extract, lookup


MEMBERS = """
bin/busybox
usr/X11R6/bin/Xfbdev
usr/etc/bin/debugwm
usr/etc/bin/mtd_test
usr/etc/bin/wdt_debug
usr/local/bin/adl_app
usr/local/bin/adlbl
usr/local/bin/atint
usr/local/bin/chkcon
usr/local/bin/elib
usr/local/bin/ipp/ipploader
usr/local/bin/maw
usr/local/bin/mtpa
usr/local/bin/mui_pmf_upd
usr/local/bin/omfn
usr/local/bin/omtr
usr/local/bin/pctsvr
usr/local/bin/wm
usr/local/bin/wmui_memo
usr/local/bin/wmui_sdpim
usr/lib/libpmf_eng.so
usr/local/lib/libairm.so
usr/local/lib/libapc.so
usr/local/lib/libcert.so
usr/local/lib/libmaw.so
usr/local/lib/libmsb.so
usr/local/lib/libobex.so
usr/local/lib/libpmf.so
usr/local/lib/libpmf_abs.so
usr/local/lib/libpmf_abs_rom.so
usr/local/lib/libwmp_mdl.so
lib/modules/2.4.20/UartDD.o
lib/modules/2.4.20/udcd.o
lib/modules/2.4.20/udlfat.o
lib/modules/2.4.20/udlfmdm.o
lib/modules/2.4.20/udlfmass.o
lib/modules/2.4.20/udlfmtp.o
lib/modules/2.4.20/udlfobex.o
lib/modules/2.4.20/udlfomf.o
lib/modules/2.4.20/usbd.o
lib/modules/2.4.20/mass.o
lib/modules/2.4.20/mcpc.o
lib/modules/2.4.20/mtp.o
lib/modules/2.4.20/ccpu_swdl.o
lib/modules/2.4.20/nandnvm.o
lib/modules/2.4.20/rfs.o
lib/modules/2.4.20/xsr.o
""".split()

SCRIPTS = (
    "etc/inittab", "etc/profile", "etc/rc", "etc/fstab", "etc/mawexec", "etc/rc6",
    "etc/init.d/chkconsole.sh", "etc/init.d/nand.sh", "home/rc2", "etc/X11/xinit/xinitrc",
    "usr/local/etc/maw/mawrc", "usr/local/etc/maw/mawrc2", "usr/local/etc/maw/mawstnrc",
)

NATIVE_CONFIGS = tuple(f"usr/local/etc/wm/wm_{mode}.cnf" for mode in (0, 1, 5))


def readelf(path, *options):
    return subprocess.check_output(
        ["arm-linux-gnueabi-readelf", *options, str(path)], text=True,
        env={**os.environ, "LC_ALL": "C"},
    )


def extract_compressed(member):
    return subprocess.check_output(
        ["7z", "x", "-so", str(SOURCE), member], stderr=subprocess.PIPE,
    )


def record_native_config(db, image, member):
    size, _ = lookup(image, member)
    data = extract_compressed(member) if size else b""
    if len(data) != size:
        raise ValueError(f"Inode size mismatch for {member}")
    decoded = data.decode("euc_jp")
    db.execute("INSERT INTO native_config VALUES (?, ?, ?, ?, ?)",
               (member, size, hashlib.sha256(data).hexdigest(), "euc_jp", decoded))
    for line_number, line in enumerate(decoded.splitlines(), 1):
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        fields = re.fullmatch(r"([01]+):([^:]+):([0-9]+):([0-9]+):([0-9]+)", line)
        if not fields:
            raise ValueError(f"Unexpected WM record at {member}:{line_number}")
        flags, path, group, instances, app_id = fields.groups()
        db.execute("INSERT INTO native_app VALUES (?, ?, ?, ?, ?, ?, ?)",
                   (member, line_number, flags, path, int(group), int(instances), int(app_id)))


def record_elf(db, key, locator, method, data, path, module):
    if data[:7] != b"\x7fELF\x01\x01\x01" or struct.unpack_from("<H", data, 18)[0] != 40:
        raise ValueError(f"Expected 32-bit little-endian ARM ELF: {locator}")
    elf = readelf(path, "-ldnW")
    elf_type, _, _, entry, _, _, flags = struct.unpack_from("<HHIIIII", data, 16)
    interpreter = re.search(r"Requesting program interpreter: ([^\]]+)", elf)
    soname = re.search(r"\(SONAME\).*\[([^\]]+)\]", elf)
    abi = re.search(r"OS: Linux, ABI: ([\d.]+)", elf)
    db.execute("INSERT INTO elf VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)", (
        key, locator, method, len(data), hashlib.sha256(data).hexdigest(),
        {1: "REL", 2: "EXEC", 3: "DYN"}.get(elf_type, str(elf_type)),
        entry, flags, interpreter[1] if interpreter else None,
        soname[1] if soname else None, abi[1] if abi else None,
    ))
    db.executemany("INSERT INTO dependency VALUES (?, ?, ?)", (
        (key, "DT_NEEDED", name)
        for name in sorted(set(re.findall(r"\(NEEDED\).*\[([^\]]+)\]", elf)))
    ))
    if interpreter:
        db.execute("INSERT INTO dependency VALUES (?, ?, ?)", (key, "PT_INTERP", interpreter[1]))
    if module:
        undefined = set()
        for line in readelf(path, "-sW").splitlines():
            match = re.search(r"\bUND\s+(\S+)", line)
            if match:
                undefined.add(match[1])
        db.executemany("INSERT INTO dependency VALUES (?, ?, ?)",
                       ((key, "undefined symbol", name) for name in sorted(undefined)))


def populate(db, work):
    layout = json.loads((ROOT / "layout.json").read_text())
    db.executemany("INSERT INTO region VALUES (?, ?, ?, ?, ?, ?, ?)", (
        (entry["output"], entry["source"], entry["offset"], entry["offset"] + entry["size"],
         "carved", "Cramfs candidate", "layout.json#cramfs_candidates")
        for entry in layout["cramfs_candidates"]
    ))
    db.executemany("INSERT INTO region VALUES (?, ?, ?, ?, ?, ?, ?)", (
        (f'xsr2-{entry["id"]:02x}', "onenand", entry["offset"], entry["offset"] + entry["length"],
         "parsed", f'XSR2 table ID 0x{entry["id"]:02x}', "layout.json#partitions")
        for entry in layout["partitions"]
    ))
    for member in SCRIPTS:
        data = extract_compressed(member)
        if not data:
            raise ValueError(f"Empty script: {member}")
        db.execute("INSERT INTO stock_text VALUES (?, ?, ?, ?)",
                   (member, len(data), hashlib.sha256(data).hexdigest(),
                    data.decode("cp932", errors="replace")))
    for path in sorted((ROOT / "derived").glob("*-elf/*")):
        if path.is_file():
            data = path.read_bytes()
            if data.startswith(b"\x7fELF"):
                locator = path.relative_to(ROOT).as_posix()
                record_elf(db, locator, locator, "retained extraction", data, path,
                           path.suffix == ".o")
    descriptor_inventory = ROOT / "derived/stock-usb/descriptors.json"
    for descriptor in json.loads(descriptor_inventory.read_text()):
        device = bytes.fromhex(descriptor["device_hex"])
        config = bytes.fromhex(descriptor["configuration_hex"])
        digest = hashlib.sha256(device + config).hexdigest()
        if digest != descriptor["sha256"]:
            raise ValueError(f"Descriptor hash mismatch: {descriptor['id']}")
        db.execute("INSERT INTO usb_descriptor_set VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)", (
            descriptor["id"], descriptor["source"], descriptor["offset"], descriptor["vid"],
            descriptor["pid"], descriptor["usb_bcd"], descriptor["device_bcd"], digest,
            device, config,
        ))
        db.executemany("INSERT INTO usb_interface VALUES (?, ?, ?, ?, ?, ?)", (
            (descriptor["id"], i["number"], i["alternate"], i["class_triplet"],
             json.dumps(i["endpoints"]), json.dumps(i["records"]))
            for i in descriptor["interfaces"]
        ))
    with SOURCE.open("rb") as source, mmap.mmap(source.fileno(), 0, access=mmap.ACCESS_READ) as image:
        for member in NATIVE_CONFIGS:
            record_native_config(db, image, member)
        for member in MEMBERS:
            size, _ = lookup(image, member)
            try:
                data = extract(image, member)
                method = "Cramfs direct pages"
            except ValueError:
                data = extract_compressed(member)
                method = "Cramfs via 7z"
            if len(data) != size:
                raise ValueError(f"Inode size mismatch for {member}")
            path = work / "member.elf"
            path.write_bytes(data)
            record_elf(db, member, member, method, data, path, member.endswith(".o"))
    listing = ROOT / "derived/nor-00b80000.cramfs.listing.txt"
    db.executemany("INSERT INTO nor_path VALUES (?)", (
        (line.removeprefix("Path = "),) for line in listing.read_text().splitlines()
        if line.startswith("Path = ")
    ))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path, help="new SQLite file, existing files are preserved")
    output = parser.parse_args().output.resolve()
    if output.exists():
        parser.error(f"Output already exists: {output}")
    with tempfile.TemporaryDirectory(dir=output.parent, prefix=".firmware-db-") as tmp:
        work = Path(tmp)
        staged = work / "evidence.sqlite"
        with sqlite3.connect(staged) as db:
            db.execute("PRAGMA foreign_keys = ON")
            db.executescript((ROOT / "firmware_database.sql").read_text())
            populate(db, work)
            if db.execute("PRAGMA integrity_check").fetchall() != [("ok",)]:
                raise RuntimeError("SQLite integrity check failed")
            if db.execute("PRAGMA foreign_key_check").fetchone() is not None:
                raise RuntimeError("Invalid evidence relation")
        os.link(staged, output)


if __name__ == "__main__":
    main()
