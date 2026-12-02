# P905i Linux payload: direct NOR inspection

Status: exploratory, unverified raw-span candidate. Original input is read-only `firmware-analysis/raw/dump_nor.bin` (SHA-256 `67a22598b537f60a336a743afbf2f77db581b43b5f2fe9ae2a6966da856c78f9`).

## Observations

- The ordinary Linux handoff/raw start is `0x07b40000`. The first words are little-endian ARM instructions; the first word `0xe1a0c000` copies `r0` to `r12`, followed by a branch. Disassembly at VA `0xe7b40000` begins with eight branches to `0xe7b47dc0` onward, consistent with an ARM exception-vector branch table. This is direct executable content, not a gzip/bzip2/xz/zstd/LZ4 or SquashFS header.
- The image contains plausible ARM code through the following NOR span. Known literal strings occur at raw offsets: `Linux version` `0x07d375b8`, `UNIPHIER4M` `0x07d3973c`, `driver/rtc` `0x07d4334c`, `get_rtc_time` `0x07d4de2c`, and `rtc_get_time_and_adjust` `0x07d4de4c`.
- RTC function references are `0xe7c8e078` and `0xe7c8f680`; string VAs are `0xe7d4de2c` and `0xe7d4de4c`. Each equals its raw offset plus `0xe0000000`. The export table raw address `0x07d51e90` is likewise recorded at runtime `0xe7d51e90`. This independently corroborates a raw-offset-to-VA bias of `+0xe0000000` for these kernel references.
- No recognized whole-image compression signature was found at the handoff. The region is not uniform through raw `0x07d6b207`; the aligned 64 KiB block at `0x07d70000` is all `0xff`. This makes `[0x07b40000,0x07d70000)` a useful exploratory span, but erased padding alone does not prove the exact kernel component boundary. NOR later contains unrelated data, so the entire remainder is not kernel.

## Candidate artifact

`p905i-linux-2.4.20-raw-span-candidate.bin` is an exact raw slice `[0x07b40000,0x07d70000)`, 0x230000 bytes, SHA-256 `3c99ee6a65d7b29984adc1a0ae10f24484d707a0478182f3454447ec1c0bf7ad`. It is an uncompressed executable-span candidate, **not claimed complete/decompressed kernel**. No decompressor output was produced because bytes at the handoff are already executable ARM code and no supported enclosing compression stream was identified.

## Methods/results

- Read-only Python byte inspection of the original NOR: vector/header bytes, known strings, common gzip/bzip2/xz/zstd/LZ4/SquashFS signatures, and 64 KiB erased-block scan.
- GNU `arm-linux-gnueabi-objdump -D -b binary -m arm --adjust-vma=0xe7b40000` at the first bytes decoded the eight branch-vector entries and startup instructions.
- RTC anchors validate the mapping bias but do not independently validate all code/data sections or establish a symbol table. Export-name/string and pointer pairs are still only partially recovered.

## Open questions

Exact image boundary and any embedded secondary payloads; whether the raw image is relocatable or linked for the observed VA; complete kernel symbols; extraction of full export-name/address arrays; Ghidra import and function analysis; any compressed subobjects. Do not feed this candidate to the reference emulator as a verified complete kernel.

## RTC anchor decompilation

The existing `P905iKernel` Ghidra project was opened with analysis disabled. `get_rtc_time` at `0xe7c8e078` and `rtc_get_time_and_adjust` at `0xe7c8f680` both decompiled successfully. Verified export names are applied to those function entries. Full decompilation, target instructions and references are preserved in `RTC_FUNCTION_ANALYSIS.txt`.

Neither target routine directly accesses MMIO. `get_rtc_time` uses helpers at `0xe7b8438c`, `0xe7b8467c`, `0xe7b845a4`, `0xe7b844dc`, `0xe7b63078`, `0xe7b68ec4`, and conditional `0xe7ba119c`; these imply an internal kernel driver/service path, but do not by themselves establish whether the lower layer is direct hardware access or IPC. It issues byte-oriented command/control values through helper structures. The exact device protocol, register addresses, MMIO widths and helper semantics remain unknown.

The output parameter is treated as seven 32-bit words. The routine applies `month -= 1` and `year -= 0x76c` after decoding, and initializes a fallback with year offset 100, month 6, day 1, and zero time fields. A `struct tm`-like representation is a reasonable interpretation, not a confirmed ABI type. `rtc_get_time_and_adjust` invokes `get_rtc_time`, checks bit 0 at `DAT_e7c8f6b4`, and conditionally invokes `0xe7c8f6b8` with the same structure. No direct register operation can be attributed to these two target bodies; follow their helper callees to locate the actual hardware boundary.
