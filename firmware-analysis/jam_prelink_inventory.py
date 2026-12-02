#!/usr/bin/env python3
"""Build a read-only address/symbol inventory for the recovered P905i JAM ELFs.

The tool reads the reconstructed NOR Cramfs and existing extracted ELF copies.
It writes only derived TSV reports. It does not alter firmware or Ghidra inputs.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import mmap
import struct
import sys
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
from cramfs_lab import SOURCE as CRAMFS, file_bytes, tree  # noqa: E402

KNOWN_TARGETS = [
    # component, function, call target, static context
    ("libjamlib.so", "FUN_49fdac50", 0x4176F1F8, "event callback/state helper"),
    ("libjamlib.so", "FUN_49fdac50", 0x4176F5EC, "event completion helper"),
    ("libjamlib.so", "FUN_49fe8ecc", 0x41EC0744, "session/state query"),
    ("libjamlib.so", "FUN_49fe8ecc", 0x41ECF284, "ADF/session validation helper"),
    ("libjamlib.so", "FUN_49fe8ecc", 0x41ED7494, "request/session helper"),
    ("libjamlib.so", "FUN_49fe9518", 0x41775D70, "POSIX open on cdf_cert path"),
    ("libjamlib.so", "FUN_49fe9518", 0x417751A0, "POSIX write of certificate record"),
    ("libjamlib.so", "FUN_49fe9518", 0x41775300, "POSIX close"),
    ("libjamlib.so", "FUN_49fe9518", 0x4125D2F8, "libc malloc"),
    ("libjamlib.so", "FUN_49fe9518", 0x41265E20, "libc memset"),
    ("libjamlib.so", "FUN_49fe9518", 0x4125D6C0, "libc free"),
    ("libjcl.so", "FUN_4801e8a0", 0x4160BA50, "libres internal file helper; call arguments indicate JavaSys open"),
    ("libjcl.so", "FUN_4801e8a0", 0x4160BB48, "libres internal record I/O helper; read/write role inferred from callers"),
    ("libjcl.so", "FUN_4801e8a0", 0x4160B988, "libres internal handle close/release helper"),
    ("libjcl.so", "FUN_4801e8a0", 0x4160BA08, "libres internal wrapper; delegates to libc lseek"),
    ("libjcl.so", "FUN_4801e8a0", 0x4160BAAC, "libres internal read helper; semantics inferred from caller arguments"),
    ("libjcl.so", "FUN_48025168", 0x4127C2E8, "libc getenv"),
    ("libjcl.so", "FUN_48025168", 0x41265F70, "libc strlen"),
    ("libjcl.so", "FUN_48025168", 0x41264A10, "libc sprintf"),
    ("libjcl.so", "FUN_48025168", 0x41265E20, "libc memset"),
    ("libjcl.so", "FUN_48025168", 0x4129E7C8, "libc snprintf"),
    ("libjcl.so", "FUN_48025168", 0x4160B460, "libres internal helper; semantics unresolved"),
    # libc calls reached by libjcl's internal libres resource/file wrappers.
    ("libres.so", "FUN_4160c2f8", 0x4125A5F0, "libc open; resource-store file open wrapper"),
    ("libres.so", "FUN_4160de5c", 0x4125A730, "libc read; buffered resource-file read wrapper"),
    ("libres.so", "FUN_4160dec0", 0x4125A7D0, "libc write; buffered resource-file write wrapper"),
    ("libres.so", "FUN_4160c58c", 0x412D73D0, "libc fsync; resource-handle close/finalize path"),
    ("libres.so", "FUN_4160c58c", 0x41259504, "libc errno accessor"),
    ("libres.so", "FUN_4160de5c", 0x41259504, "libc errno accessor for EINTR retry"),
    ("libres.so", "FUN_4160dec0", 0x41259504, "libc errno accessor for EINTR retry"),
    ("libres.so", "FUN_4160ba08", 0x4125A560, "libc lseek; resource-handle positioning wrapper"),
    ("libres.so", "FUN_4160b460", 0x412BF1A0, "libc mkdir; path/directory setup helper"),
]


@dataclass
class Symbol:
    value: int
    size: int
    typ: int
    bind: int
    visibility: int
    shndx: int
    name: str


@dataclass
class Elf:
    name: str
    path: str
    data: bytes
    etype: int
    entry: int
    loads: list[tuple[int, int, int, int, int]]  # vaddr, file end, mem end, flags, offset
    soname: str
    needed: list[str]
    prelinked: bool
    symbols: list[Symbol]
    reloc_count: int
    conflict_count: int
    imported_symbols: list[str]

    def exec_ranges(self):
        return [(a, c) for a, _b, c, flags, _off in self.loads if flags & 1]

    def contains_exec(self, address: int) -> bool:
        return any(start <= address < end for start, end in self.exec_ranges())

    def symbol_at(self, address: int) -> Symbol | None:
        candidates = [s for s in self.symbols if s.typ == 2 and s.shndx != 0 and s.size and
                      s.value <= address < s.value + s.size]
        return max(candidates, key=lambda s: s.value) if candidates else None


def parse_elf(name: str, path: str, data: bytes) -> Elf:
    if len(data) < 52 or data[:7] != b"\x7fELF\x01\x01\x01":
        raise ValueError(f"not ELF32 little-endian: {path}")
    h = struct.unpack_from("<16sHHIIIIIHHHHHH", data)
    etype, entry, phoff, shoff = h[1], h[4], h[5], h[6]
    phentsize, phnum, shentsize, shnum, shstrndx = h[9], h[10], h[11], h[12], h[13]
    loads: list[tuple[int, int, int, int, int]] = []
    dynamic = None
    for i in range(phnum):
        p_type, p_off, p_va, _paddr, p_filesz, p_memsz, p_flags, _align = struct.unpack_from(
            "<IIIIIIII", data, phoff + i * phentsize)
        if p_type == 1:
            loads.append((p_va, p_va + p_filesz, p_va + p_memsz, p_flags, p_off))
        elif p_type == 2:
            dynamic = (p_off, p_filesz)

    def vread(va: int, size: int) -> bytes:
        for start, file_end, _mem_end, _flags, off in loads:
            if start <= va and va + size <= file_end:
                return data[off + va - start:off + va - start + size]
        raise ValueError(f"virtual address {va:#x} is not file-backed")

    tags: dict[int, list[int]] = {}
    if dynamic:
        off, size = dynamic
        for p in range(off, off + size, 8):
            tag, value = struct.unpack_from("<iI", data, p)
            if tag == 0:
                break
            tags.setdefault(tag, []).append(value)
    strtab_va = tags.get(5, [0])[0]
    strsz = tags.get(10, [0])[0]
    dynstr = vread(strtab_va, strsz) if strtab_va and strsz else b""

    def cstr(buf: bytes, off: int) -> str:
        if off < 0 or off >= len(buf):
            return ""
        return buf[off:buf.find(b"\0", off) if b"\0" in buf[off:] else len(buf)].decode("utf-8", "replace")

    sections = []
    for i in range(shnum):
        sections.append(struct.unpack_from("<IIIIIIIIII", data, shoff + i * shentsize))
    shstr = b""
    if shstrndx < len(sections):
        ss = sections[shstrndx]
        shstr = data[ss[4]:ss[4] + ss[5]]
    symbols: list[Symbol] = []
    reloc_count = 0
    conflict_count = 0
    imported_symbols: list[str] = []
    for sec in sections:
        name_off, stype, _flags, _addr, soff, ssize, link, _info, _align, entsize = sec
        sname = cstr(shstr, name_off)
        if stype == 11 and entsize == 16 and link < len(sections):  # SHT_DYNSYM
            strsec = sections[link]
            strbytes = data[strsec[4]:strsec[4] + strsec[5]]
            for p in range(soff, soff + ssize, entsize):
                st_name, st_value, st_size, st_info, st_other, st_shndx = struct.unpack_from("<IIIBBH", data, p)
                symbols.append(Symbol(st_value, st_size, st_info & 15, st_info >> 4,
                                      st_other & 3, st_shndx, cstr(strbytes, st_name)))
        if stype in (9, 4):  # SHT_REL / SHT_RELA
            step = entsize or (8 if stype == 9 else 12)
            for p in range(soff, soff + ssize, step):
                if sname == ".gnu.conflict":
                    conflict_count += 1
                else:
                    reloc_count += 1
                if sname != ".gnu.conflict" and link < len(sections) and sections[link][1] == 11 and stype == 9:
                    _ro, r_info = struct.unpack_from("<II", data, p)
                    si = r_info >> 8
                    symsec = sections[link]
                    if si and symsec[9] == 16:
                        sp = symsec[4] + si * symsec[9]
                        st_name = struct.unpack_from("<I", data, sp)[0]
                        strsec = sections[symsec[6]]
                        imported_symbols.append(cstr(data[strsec[4]:strsec[4] + strsec[5]], st_name))

    needed = [cstr(dynstr, x) for x in tags.get(1, [])]
    soname = cstr(dynstr, tags.get(14, [0])[0]) if tags.get(14) else ""
    prelinked = bool(tags.get(0x6FFFFDF5))
    return Elf(name, path, data, etype, entry, loads, soname, needed, prelinked,
               symbols, reloc_count, conflict_count, sorted(set(filter(None, imported_symbols))))


def load_elf_set() -> tuple[dict[str, Elf], list[str]]:
    image_data = CRAMFS.read_bytes()
    nodes = tree(image_data)
    source_files: dict[str, tuple[str, bytes]] = {}
    for path, node in nodes.items():
        if b"/lib/" in path or path.startswith(b"lib/"):
            base = path.rsplit(b"/", 1)[-1].decode("ascii", "ignore")
            try:
                contents = file_bytes(image_data, node)
            except Exception:
                continue
            if contents.startswith(b"\x7fELF\x01\x01\x01"):
                source_files.setdefault(base, (path.decode("ascii", "replace"), contents))
    extracted = ROOT / "derived"
    for folder in ("nor-elf", "handoff-elf"):
        for file in (extracted / folder).glob("*"):
            if not file.is_file():
                continue
            try:
                contents = file.read_bytes()
                if contents.startswith(b"\x7fELF\x01\x01\x01"):
                    source_files.setdefault(file.name, (str(file.relative_to(ROOT)), contents))
            except OSError:
                pass

    parsed: dict[str, Elf] = {}
    by_soname: dict[str, Elf] = {}
    for name, (path, contents) in source_files.items():
        try:
            elf = parse_elf(name, path, contents)
        except Exception:
            continue
        parsed[name] = elf
        if elf.soname:
            by_soname.setdefault(elf.soname, elf)

    roots = ["jam_app", "libjamlib.so", "libjcl.so", "libentry.so", "libjamutil.so", "libjsl.so"]
    by_name: dict[str, Elf] = {}
    missing: set[str] = set()
    queue = list(roots)
    while queue:
        name = queue.pop(0)
        if name in by_name:
            continue
        elf = parsed.get(name) or by_soname.get(name)
        if elf is None:
            missing.add(name)
            continue
        # Keep the dependency's requested name as an alias in the output map.
        if name != elf.name:
            elf = Elf(name, elf.path, elf.data, elf.etype, elf.entry, elf.loads,
                      elf.soname, elf.needed, elf.prelinked, elf.symbols,
                      elf.reloc_count, elf.conflict_count, elf.imported_symbols)
        by_name[name] = elf
        for dep in elf.needed:
            if dep not in by_name and dep not in queue:
                queue.append(dep)
    return by_name, sorted(missing)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out-dir", type=Path, default=ROOT / "derived/jam-library-analysis")
    parser.add_argument("--extract-providers", action="store_true",
                        help="preserve raw copies of providers for the traced external call targets")
    args = parser.parse_args()
    args.out_dir.mkdir(parents=True, exist_ok=True)
    elves, missing = load_elf_set()
    address_map = args.out_dir / "JAM_LIBRARY_ADDRESS_MAP.tsv"
    with address_map.open("w", encoding="utf-8") as f:
        f.write("name\tpath\tsoname\telf_type\tentry\texecutable_ranges\tload_ranges\tprelinked\tneeded\tdynfunc_exports\tordinary_relocations\tgnu_conflict_records\tsha256\n")
        for elf in sorted(elves.values(), key=lambda e: min((x[0] for x in e.exec_ranges()), default=0)):
            exec_ranges = ";".join(f"{a:#010x}-{b:#010x}" for a, b in elf.exec_ranges())
            load_ranges = ";".join(f"{a:#010x}-{c:#010x}:{'R' if flags & 4 else ''}{'W' if flags & 2 else ''}{'X' if flags & 1 else ''}"
                                     for a, _b, c, flags, _off in elf.loads)
            funcs = sum(1 for s in elf.symbols if s.typ == 2 and s.shndx and s.bind in (1, 2))
            digest = hashlib.sha256(elf.data).hexdigest()
            fields = (elf.name, elf.path, elf.soname, "EXEC" if elf.etype == 2 else "DYN",
                      f"{elf.entry:#010x}", exec_ranges, load_ranges, str(elf.prelinked).lower(),
                      ";".join(elf.needed), str(funcs), str(elf.reloc_count),
                      str(elf.conflict_count), digest)
            f.write("\t".join(fields) + "\n")

    resolutions = args.out_dir / "JAM_PRELINKED_CALL_RESOLUTION.tsv"
    with resolutions.open("w", encoding="utf-8") as f:
        f.write("caller_elf\tfunction\ttarget\towner_elf\towner_soname\towner_range\tdynamic_function_symbol\tresolution\tcontext\n")
        for caller, function, target, context in KNOWN_TARGETS:
            owners = [e for e in elves.values() if e.contains_exec(target)]
            for owner in owners:
                sym = owner.symbol_at(target)
                owner_range = next((f"{a:#010x}-{b:#010x}" for a, b in owner.exec_ranges() if a <= target < b), "")
                if sym:
                    resolved = f"exact/range dynamic FUNC symbol {sym.name}@{sym.value:#x}"
                    symbol = sym.name
                else:
                    resolved = "executable provider mapped; function name absent from available dynamic symbols"
                    symbol = ""
                f.write("\t".join((caller, function, f"{target:#010x}", owner.name, owner.soname,
                                   owner_range, symbol, resolved, context)) + "\n")
            if not owners:
                f.write("\t".join((caller, function, f"{target:#010x}", "", "", "", "",
                                   "unresolved: outside recovered dependency executable ranges", context)) + "\n")
    if args.extract_providers:
        provider_dir = args.out_dir / "providers"
        provider_dir.mkdir(exist_ok=True)
        with resolutions.open(encoding="utf-8") as rf:
            needed_owners = {row["owner_elf"] for row in csv.DictReader(rf, delimiter="\t")
                             if row["owner_elf"]}
        manifest = args.out_dir / "PROVIDER_ELF_SHA256SUMS"
        with manifest.open("w", encoding="utf-8") as mf:
            for name in sorted(needed_owners):
                elf = elves[name]
                out = provider_dir / Path(elf.path).name
                digest = hashlib.sha256(elf.data).hexdigest()
                if out.exists() and hashlib.sha256(out.read_bytes()).hexdigest() != digest:
                    raise FileExistsError(f"refusing to replace different provider artifact: {out}")
                if not out.exists():
                    out.write_bytes(elf.data)
                mf.write(f"{digest}  providers/{out.name}\n")
        print(provider_dir)
        print(manifest)
    print(f"libraries={len(elves)} missing-dependencies={len(missing)}")
    if missing:
        print("missing:", ", ".join(missing))
    print(address_map)
    print(resolutions)


if __name__ == "__main__":
    main()
