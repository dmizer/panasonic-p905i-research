# P905i GPIO-related register evidence

Date: 2026-12-02. Offline, read-only comparison of the preserved first-stage IPL, the analyzed Linux kernel candidate and stock modules recovered from the main NOR Cramfs. The strict QEMU board, GPIO lab, handset and original NOR were not changed.

## Findings at a glance

The Stage 1 registers at `0xd41901e4`, `0xd4152010`, and `0xd415401c` have direct stock Linux corroboration through the high virtual aliases `0xf01901e4`, `0xf0152010`, and `0xf015401c` in `lib/modules/2.4.20/idle.o`. A separate module, `ccpu_swdl.o`, references aliases `0xf0152004` and `0xf0152008`, corroborating Stage 1's neighboring physical addresses `0xd4152004` and `0xd4152008`.

These sources establish 32-bit reads and writes and specific software bit operations. They do **not** establish a generic GPIO controller specification, a pin-number map, electrical polarity, direction/configuration registers, reset values, or the side effects of the registers on actual hardware. “GPIO-related” is therefore a software-context classification, not an identification of a specific UniPhier IP block.

## Address-by-address evidence

All operations below are ARM word accesses (`LDR`/`STR`, or their equivalent disassembly). Thus the observed access width is 32 bits. The Linux-to-physical aliases are already independently established in the project memory-map work; they are not inferred from address shape alone.

| Stage 1 physical address | Stock Linux alias | Confirmed software behavior | Assessment and limits |
|---|---|---|---|
| `0xd41901e4` | `0xf01901e4` | Stage 1 at raw `0x63fc–0x6434` reads a word and compares it with exactly `1`. If equal, it clears bit 5 by word read-modify-write at `0xd4152010` and `0xd415401c`. In `idle.o`, `ppm_idle1_gpio` (`.text+0x2e94`) reads this word and also compares it with `1`; `ppm_idle3`'s `ppm_sdram_end_idle3` path (`.text+0x35cc`) performs the same comparison. | High confidence that this is a board condition/state word consumed by low-power/GPIO sequencing. The vendor register name, source of the state, physical signal, cold-reset value, and retention are unknown. The cited idle paths only read it; its boot-time/HCM-dependent writes are separate initialization evidence summarized in `P905I_QEMU_MODEL.md`. |
| `0xd4152010` | `0xf0152010` | Stage 1 clears bit 5 with `LDR`, `BIC #0x20`, `STR` only when the `0xd41901e4` read equals 1. `idle.o` sets bit 5 with `LDR`, `ORR #0x20`, `STR` in `ppm_idle1_gpio` after the same condition. In the idle-3 path, the same bit is set. | High confidence that software controls bit 5 while preserving other bits in the value it read. `idle.o` names the relevant helper `ppm_idle1_gpio`, supporting “GPIO-related.” No evidence identifies the pin or proves direction semantics, write-one behavior, or an atomic set/clear alias. |
| `0xd415401c` | `0xf015401c` | Stage 1 clears bit 5 by word RMW under the same condition. `idle.o`'s idle-3 path sets bit 5 by word RMW along with the operation at `0xf0152010`. | High confidence for the observed bit-5 software operation and idle-sequencing context. Physical pin/function and all other bits remain unknown. |
| `0xd4152004` | `0xf0152004` | Stage 1 at `0x6498–0x64a0` stores the literal `0x20` as a 32-bit word when the preceding `0xd4110000` bit-1 test does not take the skip branch. `ccpu_swdl.o`, `pswdl_pgdl_start` (`.text+0x21f0`), loads the word, sets bit 5, and stores it back. | Moderate confidence that this register participates in board control, also used in a CCPU software-download sequence. Stage 1's direct assignment may replace the whole word; kernel code instead preserves other bits. The exact output, direction, or peripheral function is unresolved. |
| `0xd4152008` | `0xf0152008` | Stage 1 conditionally stores `0x20` as a 32-bit word. In `pswdl_pgdl_start`, `ccpu_swdl.o` loads the word, clears bit 5, and writes it back. Additional download-mode paths access the same alias. | Moderate confidence for board-control use and bit-5 sequencing. Its relation to the `0xf0152004` control is visible in the download routine, but the controlled signals and hardware semantics are unknown. |

The Stage 1 guard for writes to `0xd4152004/2008` is a word read of `0xd4110000`, masking with `2`, and comparison against `2`; if equal, execution skips those stores. Otherwise it performs a zero/one write sequence to `0xd4111100` and then writes `0x20` to each neighboring register. This confirms conditional initialization behavior, not a reset value or a direction register definition.

## Kernel driver evidence

The stock `idle.o` module has the symbols `ppm_idle1_gpio` and `ppm_idle3` in its ARM ELF/disassembly. Around `ppm_idle1_gpio`:

```asm
ldr r1, =0xf01901e4
ldr r2, [r1]
cmp r2, #1
bne idle1_wfi_start
ldr r1, =0xf0152010
ldr r2, [r1]
orr r3, r2, #32
str r3, [r1]
```

The `ppm_sdram_end_idle3` path reads the state word, tests `== 1`, reads both `0xf015401c` and `0xf0152010`, ORs `0x20` into each value and stores both words. The reverse-direction operation is explicit in the Stage 1 code, which uses `BIC #0x20` on the same two registers.

The stock `ccpu_swdl.o` download-start path at `.text+0x2258–0x2274` loads `0xf0152008`, clears `0x20`, writes the result, then loads `0xf0152004`, sets `0x20`, and writes it. Its enclosing routine is `pswdl_pgdl_start`; the module's recovered strings identify it as `ccpu_swdl`. This is evidence of two control bits toggled during a firmware-download path. It does not justify assigning a modem reset, boot-mode, or pin direction meaning to either bit.

The analyzed kernel candidate also contains aligned data sequences pairing numeric tags with entries in the `0xf0152000`–`0xf015201c` and `0xf0154000`–`0xf015401c` address series. They are consistent with register-map tables, but their consumer, labels, and semantics are not resolved, so they are not used to name individual registers here. No generic GPIO character device or pin-mapping interface was established by this investigation.

Recovered module provenance:

| Cramfs path | Bytes | SHA-256 |
|---|---:|---|
| `lib/modules/2.4.20/idle.o` | 27,432 | `6a00f762eea718b236e3757b7469f73e6a894ff629636ce94d8deaa30526060e` |
| `lib/modules/2.4.20/ccpu_swdl.o` | 48,376 | `2f410d41d1b45158d94c1320ad8464a58af7ee600c7064081b9e7930736825ec` |

## Semantic boundaries

**Confirmed:** all five listed register accesses are 32-bit. The state word is compared to exactly one. The listed bit-5 writes use read-modify-write in the cited Linux paths; the two Stage 1 initialization stores to `0xd4152004/2008` are literal full-word writes of `0x20`. The access/conditional sequences and Linux aliases are corroborated by preserved binaries.

**Reasonable interpretation:** the `0xd4152xxx/0xd4154xxx` words are GPIO-related board-control registers because the stock idle driver explicitly labels its operation `ppm_idle1_gpio` and manipulates them in power/idle sequences. The `0xf0152004/2008` pair is also used by the CCPU download path. These contexts do not identify a particular pad, GPIO bank, alternate function, direction bit, active polarity, or output latch.

**Unresolved:** the exact controller/peripheral owner and vendor register names; data-vs-direction-vs-mux meanings; input sampling behavior; valid writable bit masks; reset and retention values; clock/power dependencies; whether operations have write-one, write-zero, edge, or external electrical side effects; and the physical meanings of the CCPU download controls. No cold-reset value for `0xd41901e4` is established. The strict board must continue to fail-stop at that read.

## Reuse in the synthetic GPIO lab

The existing `p905i-gpio-lab` can be reused as a **software-operation test harness**: its configurable register values, 32-bit reads/writes, persistence checks, RMW guest and fail-stop diagnostics are directly useful for testing known masks and preserving unrelated bits. Its synthetic address `0x10000000`, free-form register bank, default values, and persistent-RAM semantics are not evidence-backed P905i hardware behavior and must not be copied as the strict machine's GPIO model. Hardware-facing modeling still requires independent evidence for each register's reset and side-effect semantics; until then, `p905i` remains unchanged.

## Reproduction

The comparisons used `arm-linux-gnueabi-objdump -dr` on the preserved first-stage binary and the two modules extracted read-only from the NOR Cramfs at `0x00b80000`. The NOR and kernel Ghidra project were not modified. The relevant existing summary is in `P905I_QEMU_MODEL.md` under “First reset register”; no QEMU peripheral behavior was changed in this investigation.
