# P905i IPLDELTA reconstruction

The stock updater reconstructs one target NOR block at a time in RAM. Its patch worker consumes a record and old firmware bytes. The final image takes shape as the updater writes those reconstructed blocks to their selected addresses. The stock worker can be replayed without USB admission, firmware programming or a handset because its tested inputs and outputs are ordinary RAM buffers. This is a component test of original instructions. [Validation findings](IPLDELTA_PACKAGE.md#validation-classification)

## Data model and stock behavior

| Layer | Recovered behavior |
| --- | --- |
| Sections and records | Resident parser `0xd7f5c` reads section descriptors, then loops over their block records. Each traced block record supplies a record type, destination, old-data location and span, and a length-delimited patch. The per-record path passes the patch data to the worker at `0xd82d8`. The parser's cursor advances past the record and its data after successful completion. |
| Old firmware input | `0xd7aa8` checks the requested old-data range and stages it in RAM. Its path at `0xd7b6c–0xd7bec` can copy an already cached block or fill the cache through the stock NOR read wrapper. Target and old-data fields are distinct. Following the updater's source selection and cache state matters when reconstructing multiple records against a firmware baseline. |
| Patch stream | Worker `0xd06bc` takes old bytes, scratch space, an output buffer, the patch stream, its extent and its type. The plain stream starts with a little-endian 32-bit command-stream span. Encoded commands and their arguments precede literal data. The worker reads command families, writes literal bytes, copies runs from offsets relative to the current old-data position, and appends remaining literal bytes. Offset state carries between commands. A branch at `0xd0a10–0xd0a48` adjusts a three-byte value using state derived from old and reconstructed bytes. This arithmetic branch was inspected statically. |
| Optional decoding | Type 1 passes through `0xd0d9c` before the same patch interpreter. That helper has a stored-byte path and a chunk decoder. The fixture exercises the stored-byte path. The chunk codec and its state were inspected only enough to identify the branch, and were outside the replay. |
| Errors | The worker returns `-1` for the tested unsupported type. Static paths also reject missing required inputs, too-short streams, a decode that returns zero, and an operation that exceeds a selected output limit. The NOR caller treats a nonzero worker result as reconstruction failure and returns `-9` through its error exit. Earlier writes to the output buffer can precede a later failure, and the worker supplies no rollback. The traced fresh NOR path can issue erase start before calling the worker. Callsite evidence (referenced artifact excluded from this release) |
| Result and final image | A successful worker returns zero and leaves reconstructed bytes in the caller's RAM buffer. It returns no output hash or byte count. The caller supplies the target and its selected block length to the writer at `0xd8338`. Readback compares against that RAM result. For an offline whole-image comparison, the corresponding blocks must be placed at their target offsets in a disposable copy of the correct base and checked against an independent expected image. Worker success and matching readback alone establish neither the intended base nor the intended full image. |

## Isolated replay

The ARM probe (referenced artifact excluded from this release) maps only the stock worker and adjacent helper instructions at their original virtual address so the absolute branch tables resolve. It supplies small synthetic old-data and delta buffers and emits each status and 64-byte RAM output to stdout. The guest has no firmware image file, flash device or USB endpoint. The Bubblewrap syscall filter is the one used by the existing fixtures.

| Case | Worker status | Output prefix |
| --- | ---: | --- |
| Plain stream, first old-data buffer | 0 | `L1234T` |
| Same stream, second old-data buffer | 0 | `LbcdeT` |
| Stored-stream path, first old-data buffer | 0 | `L1234T` |
| Unsupported type | -1 | Output buffer remains zero |

The independent host comparison checked each signed status and all 64 bytes of every output. The first two cases demonstrate that the same record can produce different results when the old firmware input changes. The syscall trace shows a single 272-byte stdout write and exit. The result stream SHA-256 is `5ba5bffc86e3ad9ef221f9e7dfa0b740258e51d3511a8975ee35ec3a77091c54`.

Run from the project root:

```bash
probe=$(mktemp -d /tmp/p905i-ipl-reconstruct.XXXXXX)
arm-linux-gnueabi-as -o "$probe/probe.o" firmware-analysis/derived/stock-update/ipldelta-reconstruct-probe.S &&
arm-linux-gnueabi-ld -static --section-start=.stock=0x801e06bc -o "$probe/probe" "$probe/probe.o" &&
timeout 5s bwrap --unshare-user --unshare-pid --unshare-ipc --unshare-uts \
  --clearenv --new-session --die-with-parent --ro-bind "$probe/probe" /probe \
  --ro-bind /usr/bin/qemu-arm /qemu --seccomp 3 -- /qemu -cpu arm1136 -strace /probe \
  3<firmware-analysis/derived/maw-analysis/qemu-syscalls.bpf >"$probe/result.bin" &&
printf '%s  %s\n' 5ba5bffc86e3ad9ef221f9e7dfa0b740258e51d3511a8975ee35ec3a77091c54 \
  "$probe/result.bin" | sha256sum -c -
```

A complete offline replay needs a stock-accepted delta, its exact base and an independent expected post-update image or block digest set. Such a replay would also need to cover the packed chunk decoder, arithmetic transformations, cross-record source-cache behavior and the full block output extents. The component fixture leaves package admission, authenticity and compatibility governed by the preserved stock mechanisms. No handset or programming routine was used.
