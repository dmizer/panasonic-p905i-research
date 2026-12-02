# P905i Linux kernel initialized data and RAM layout

Date: 2026-12-02. This is a read-only analysis of the existing `P905iKernel` Ghidra program and the original NOR image. The raw-span candidate remains explicitly provisional as a complete kernel artifact; this report does not promote its overall boundary or mapping beyond the separately corroborated startup addresses.

## Result

The stock startup code contains an explicit word-copy from a NOR-resident initializer range into RAM, followed immediately by a word-zero loop for a distinct RAM interval. Thus runtime addresses in the `0xc0xxxxxx` range do not all refer to bytes that should be copied from NOR: part of the low RAM range receives initialized data, while the following range is BSS-style storage initialized to zero. Later kernel and driver initialization fills or updates these objects. The cold-start loops establish only their initial contents, not their later values.

| Region | Source / destination | Exact interval | Size | Evidence |
|---|---|---:|---:|---|
| Stored initialized-data image | NOR physical `0x07d528b8`; kernel runtime alias `0xe7d528b8` | `[0x07d528b8, 0x07d6b218)` | `0x18960` bytes | Source pointer literal at runtime `0xe7b40244`; source bytes are present in original NOR and candidate. |
| Initialized data in RAM | destination `0xc0008000` | `[0xc0008000, 0xc0020960)` | `0x18960` bytes | Destination and end literals at `0xe7b40248` and `0xe7b4024c`; startup copy loop. |
| Zero-initialized data (BSS-equivalent) | RAM only | `[0xc0020960, 0xc0088e5c)` | `0x684fc` bytes | Start/end literals at `0xe7b40074` and `0xe7b40078`; startup zero loop. |

The intervals are half-open. The source and destination copy lengths match exactly. The BSS interval is word aligned and its size is divisible by four.

## Startup evidence

The raw candidate maps at runtime base `0xe7b40000` for this analysis. At `0xe7b400c0–0xe7b400d8`, startup loads source, destination, and destination-end pointers, then loops:

```asm
ldr r5, [r2], #4     ; read one 32-bit word from source
str r5, [r3], #4     ; write it to RAM
cmp r3, r4
blt copy_loop
```

The literal values are:

```text
runtime 0xe7b40244: 0xe7d528b8   source in the mapped NOR image
runtime 0xe7b40248: 0xc0008000   RAM destination start
runtime 0xe7b4024c: 0xc0020960   RAM destination end
```

At `0xe7b400dc–0xe7b400f0`, the code loads the BSS start/end and clears each word:

```asm
mov fp, #0
cmp r4, r5
strcc fp, [r4], #4
bcc zero_loop
```

The BSS boundary literals at `0xe7b40074` and `0xe7b40078` are `0xc0020960` and `0xc0088e5c`. Startup then stores two boot values into RAM and branches to the `start_kernel` structural match at `0xe7b40558`. This places both the copy and clear before the ordinary C kernel startup path. The listing and decompilation of `start_kernel` show later `setup_arch`-like and subsystem initialization calls; they are not the mechanism responsible for the initial `.data` copy or BSS clear.

The assembly proves the operations and bounds. “Initialized data” and “BSS” are conventional Linux/linker descriptions of those observed ranges; the raw image has no ELF section headers here, so these are not recovered original linker-symbol names.

## NOR and candidate correlation

The confirmed source interval maps to raw NOR `[0x07d528b8, 0x07d6b218)`, contained inside the candidate slice `[0x07b40000, 0x07d70000)`. Relative candidate offsets are `[0x2128b8, 0x22b218)`. A byte-for-byte comparison against `firmware-analysis/raw/dump_nor.bin` matched the whole source interval. Its SHA-256 is `d1b1a36900f9da39b3be44f40390404989ffeca3d944e977a23b8995be75f86f`. The remaining candidate tail `[0x22b218, 0x230000)` is `0xff` padding.

Accordingly, the concrete initialized-data image required by this startup copy is already present in the recovered candidate; it is not a separate OneNAND, Cramfs, or additional NOR partition. A separate extracted `.data` artifact or a Ghidra RAM overlay could be derived from these exact bounds, but has not been created here. The current Ghidra project remains unchanged and maps only the candidate at `0xe7b40000`; no `0xc0xxxxxx` block was fabricated. These observations do not prove that the overall candidate contains every possible kernel-adjacent payload or that its full boundary is exact.

## Runtime references classified by startup behavior

- `softnet_data` at `0xc000aa80` (export inventory) falls inside the copied initialized-data RAM interval. This is consistent with a static object whose initial bytes are stored in NOR and then changed during networking initialization. The later runtime contents are not recoverable from its address alone.
- The `opncls` file-operations object referenced at `0xc001912c` in the hinge-driver analysis also falls inside the copied interval. Its initial callback table is therefore supplied by the NOR initializer bytes, rather than being an arbitrary unknown RAM value. The driver registration and any later changes remain governed by runtime code.
- The timer callback slot at `0xc002bf94–0xc002bf98`, including the pointer loaded for an indirect startup callback, lies inside the zeroed interval. It begins as zero under this startup path. The precise later writer and callback value remain unresolved; the startup call site alone does not establish who populates it.
- RTC queue/state locations `0xc002ef58`, `0xc002f1cc`, and `0xc002f1d0`, and inspected RTC state at `0xc0086b48`, also lie in the zeroed interval. Their observed request-time writes are later runtime activity. Startup establishes a zero initial state, not the identity of the queue consumer or underlying RTC transport.

These classifications explain why the existing candidate cannot display live `0xc0...` contents in Ghidra: most such addresses are runtime RAM, and the project deliberately has no synthetic RAM block. Where a particular address overlaps the copied-data interval, its initial bytes can be reconstructed from the source NOR range by offset. Where it lies in BSS, the only supported cold-start value is zero; no arbitrary post-init state should be inferred.

## Conclusions and limits

**Confirmed:** startup copies exactly `0x18960` bytes from NOR to `0xc0008000–0xc0020960`; it then zeros `0xc0020960–0xc0088e5c`; both operations precede `start_kernel`. The stored initializer bytes exist in the original NOR and in the candidate, with matching bytes and padding after the copy source.

**Strong interpretation:** these are the kernel's initialized-data and BSS setup ranges, respectively. The startup sequence has the expected ordinary Linux ARM meaning, independently supported here by the code's copy/clear operations rather than by importing upstream names.

**Unresolved:** exact linker section names and build configuration; whether any additional special copy/relocation ranges exist outside this startup path; actual RAM size and memory map beyond these bounds; runtime writes that populate BSS structures; exact data meaning for most objects; overall raw kernel candidate completeness. No contents were invented and no peripheral behavior was changed.

## Reproduction and integrity

Evidence was collected using `arm-linux-gnueabi-objdump` on the preserved candidate and a Ghidra headless script `derived/kernel-candidate/InspectKernelMemoryInit.java` against the existing project with `-noanalysis -readOnly`. No image was reimported, no automatic analysis rerun, and no Ghidra memory block or annotation was changed.

Verified hashes:

```text
NOR original: 67a22598b537f60a336a743afbf2f77db581b43b5f2fe9ae2a6966da856c78f9
candidate:    3c99ee6a65d7b29984adc1a0ae10f24484d707a0478182f3454447ec1c0bf7ad
data source:  d1b1a36900f9da39b3be44f40390404989ffeca3d944e977a23b8995be75f86f
```
