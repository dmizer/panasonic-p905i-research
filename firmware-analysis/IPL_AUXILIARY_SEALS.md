# P905i IPL auxiliary boot records and SEALS

## Confirmed findings

The ordinary first-stage handoff at `0xe3ac` stages two NOR pages and submits them through the **SEALS controller interface** before the Linux continuation. The `0xd6800000` register block moves bytes into RAM. The distinct `0xd4080000` block handles the subsequent request and context transition.

### Stored records

| NOR page start | First two little-endian words | Populated range within page | Bytes after the eight-byte prefix |
| --- | --- | --- | --- |
| `0x07b3e000` | `0x2b8`, zero | `[0,0x2b8)` | 688 |
| `0x07b3f000` | `0x108`, zero | `[0,0x108)` | 256 |

The first word of each page equals the offset where an uninterrupted `0xff` tail begins. This supports a total record length including the prefix. The meaning of the second word and whether the consumer parses these words remain open. Both bodies are opaque binary data. The estimated byte entropies were 7.672 and 7.113 bits per byte respectively, subject to the small samples. Neither body starts with an identifiable ELF, Cramfs, common compressed-stream or DER sequence header. The ASCII scan found only short incidental-looking runs and the UTF-16LE scan found no printable run of at least five characters. These checks do not classify the body format. SHA-256 of the full 8 KiB capture slice is `600db45e0a76de69a0d6b65566803700f33a38b93e9a61c424043d2c373abfb3`.

### Data flow and receiver

1. At `0xe3dc → 0xae34`, the normal wrapper selects `0x07b3e000`. The transfer at `0xaf30 → 0x7b0c` stages `0x2000` bytes at `0x86774010`. Stores at `0x7c94`, `0x7ca0`, and `0x7cb8` place the source, destination and byte count in the `0xd6800000` register block. A completion bit is polled. That is a DMA-style memory mover based on the code. Its vendor block name remains unverified.
2. The separate submission at `0xaf54` passes the enclosing workspace to `0x15d1c → 0x1481c`. Thumb code at `0x148d8` samples `0xd4080200`. The dispatcher at `0x1493c` writes request state and the descriptor pointer through `0xd4080204`, `0xd4080400` and `0xd4080404`. The ARM transition routine at `0x14a70` saves banked CPU state, performs controller operations from base `0xd4080000`, and restores context on return.
3. Stock `modules/seals.o` from the secure Cramfs independently names the subsystem. The code arrays `switchCode2.2` and `switchCode3.3` in its `.rodata` contain the same physical `0xd4080000` base and related controller access patterns. The named `SEALS_DD_Infnc_SetParam` path uses virtual register literals `0xf0080204` and `0xf0080400`. `SEALS_DD_Infnc_Switch` and `SEALS_DD_Infnc_TransSwitchCode` connect the Linux-visible control path to the switch code. This is cross-component evidence for the SEALS interface. It leaves open whether the hardware uses an independent processor or a protected execution context on the ACPU, and which code consumes the two records.
4. On return, `0xaff0–0xb00c` checks both the call result and workspace status and can invoke board error handling. The loop beginning at `0xb014` can respond to a returned nonzero request by transferring more bytes to a second workspace at `0xb048`. Its actual requested range is runtime-dependent. The normal wrapper later enters the Linux continuation at `0x00100000`. This pass did not run or alter those paths. [Normal boot evidence](IPL_NORMAL_BOOT.md)

## Interpretation and limits

- **Supported interpretation:** The records are inputs to a stock pre-kernel SEALS service exchange. SEALS control and protected execution are stronger explanations than treating the span as part of the Linux image. The Linux module also has named firmware-initialization and boot-state operations. These names do not prove that the IPL's request is the same operation, that the records contain executable auxiliary firmware, or that the records are configuration credentials.
- **Integrity:** The traced initial descriptor carries the auxiliary workspace and its size. No static kernel or main-Cramfs source span was supplied by this caller. The two returned status checks establish request handling, not the content of any validation. A service may inspect additional ranges directly or request them through the follow-up path. No such image-coverage edge, digest calculation, reference comparison or verified signature was established. The secure Cramfs separately contains named `hashlist_*.bin` files. The reviewed headers also begin with a size but use second word 3, and no link to these auxiliary records was identified. Neither nearby NOR placement nor the 256-byte body proves a signature.
- **Desk-clock relevance:** Preserve the original auxiliary span and its SEALS boot path in any analysis variant. Main-Cramfs mount checks alone do not establish boot acceptance. Before assigning coverage to this service, the missing evidence is a reachable receiver or a trusted service artifact that resolves the record semantics and any runtime follow-up reads. No firmware image, authentication mechanism or handset state was changed.

Evidence came from the checksum-verified NOR, stock SEALS module, and targeted GNU ARM/Thumb cross-references. The module's SHA-256 is `b11628bb0e0536a6d2f2939544f87e05ebbcf74e8e73fc5ba91f0f3440096314`. Secure Cramfs directory listing (referenced artifact excluded from this release) · Ghidra annotations (referenced artifact excluded from this release)

The [stock Linux SEALS investigation](SEALS_STOCK_ROLE.md) traces the separate Linux startup configuration and hash-list handling, and compares the known object headers with these records.
