# P905i normal IPL-to-Linux boot

## Confirmed static findings

- **Normal selection.** The first-stage alternate-state check at `0xd138–0xd14c` falls through to `0xd194` when its update selector does not match. That path clears the eight-byte updater mailbox at `0x80001000` and calls `0xe3ac` at `0xd1a4`. The status-selector default at `0xd2b8` also calls `0xe3ac`. These are two control-flow edges into the ordinary continuation. No hardware run selected between them in this pass.
- **Kernel handoff.** The first-stage wrapper at `0xe3ac` performs board preparation and calls `0xae34` before entering `0x00100000` through `0xe410`. In that continuation, `0x100040 → 0x1001dc` runs before `0x1023c4`. The latter runs board setup, then `0x10244c → 0x102460` loads the fixed NOR entry `0x07b40000` into the PC. No kernel copy, decompression or entry lookup occurs in that veneer. Stock kernel startup checks the CP15 CPU ID against its processor table. Kernel execution from mapped NOR at the handoff leaves later text and data mapping to Linux. Kernel startup evidence (referenced artifact excluded from this release)
- **Auxiliary boot input.** The normal wrapper invokes `0xae34` at `0xe3dc`. On the observed call branch, `0xaefc` selects NOR `0x07b3e000`, then `0xaf30` passes that address, workspace `0x86774010` and length `0x2000` to `0x7b0c`. The transfer helper programs registers in the `0xd6800000` block. The caller submits the containing workspace at `0xaf54` using the ARM-to-Thumb veneer `0x15d1c → 0x1481c`. It checks the return and workspace status at `0xaff0–0xb00c`, and the follow-up loop at `0xb014–0xb188` processes additional returned fields. This proves a normal-path dependency on the two pages immediately before the kernel and on a device transaction with status handling. It does not establish what the receiving component does with those bytes. The nearby continuation helper `0x1024a4` has matching address literals. Its reachability from the ordinary continuation was not established here.
- **Root filesystem loading.** The kernel board fixup at `0x07b43fc4` supplies `physaddr=0x00b80000`. The normal mount path at `0x07b40b98 → 0x07b40bc8` mounts `lcramfs` as root. The stock mount checks the page-aligned physical address, magic, supported flags, directory-root attributes and offset, and maps the declared extent. Regular-file direct-page encoding is a stock format requirement. The traced mount does not compare the FSID CRC or call a signature verifier. Host CRC and structure checks serve a separate role. [Root mount and direct-page evidence](MAIN_CRAMFS_DEPLOYMENT.md#boot-time-validation)

## Storage boundaries

All ranges below are raw NOR offsets with an exclusive end.

| Range | Definition and use |
| --- | --- |
| `[0x00000000,0x00080000)` | First-stage preservation slice. The exact IPL endpoint remains open. |
| `[0x00080000,0x00100000)` | Resident updater source. The ordinary Linux branch enters the following continuation. |
| `0x00100000` | Confirmed continuation entry. No exact extent assigned to that component in this pass. |
| `[0x00540000,0x00560000)` | Modeled erase span containing the adjacent boot/test marker and update status. In the saved image the words at `0x547fe0` and `0x547ffc` are `0xffffffff` and zero respectively. The physical sector geometry remains unverified. |
| `[0x00b80000,0x07a00000)` | Main Cramfs. Header size `0x06e80000` and stock board fixup agree with the captured range. |
| `[0x07a00000,0x07b3e000)` | Secure Cramfs, header size `0x0013e000`. Stock fstab associates it with `/usr/local/secure`. |
| `[0x07b3e000,0x07b40000)` | Auxiliary input to the ordinary IPL transaction above. Both pages contain data in the saved NOR. |
| `0x07b40000` | Fixed ARM Linux entry. The end of the occupied kernel-area run is not a verified kernel length. |

These entries combine executable references and filesystem headers. They do not constitute a complete physical partition or erase map. [NOR inventory and region evidence](NOR_GEOMETRY.md#nor-map-and-recovery-policy)

## Recovery and open questions

- **Documented retail behavior.** The previously reviewed P905i manual describes the handset-managed carrier update and directs the owner to the repair counter after a failed rewrite. The preserved documentation gives no consumer procedure for loading a local restore image. [Prior manual review](DEBUG_USB_RESEARCH.md#panasonic-and-carrier-service-software-search) · [DoCoMo P905i manual, software-update section](https://www.docomo.ne.jp/binary/pdf/support/manual/p905i/P905i_J_23.pdf)
- **Implemented behavior.** The resident journal selects a valid update record by sequence and checksum and can resume an internally staged rewrite. The preboot maintenance branch depends on intact early IPL and stock service admission. The existing traces show no automatic alternate kernel or root selection on failure of the ordinary handoff. Recovery of a damaged first stage and automatic rollback are unverified. [Journal and recovery evidence](STOCK_FIRMWARE_UPDATE.md#flash-management-and-recovery) · [Stock preboot service](IPL_SERVICE_LIFECYCLE.md)
- **Provisional interpretation.** The follow-up identifies the SEALS controller through matching stock Linux driver evidence. Record semantics, returned-status policy and integrity coverage remain unresolved. [SEALS follow-up](IPL_AUXILIARY_SEALS.md) Neither the fixed kernel veneer nor the filesystem mount establishes what that transaction validates. No whole-image signature or digest comparison was demonstrated for the Linux kernel or main Cramfs in the traced ordinary path.

This pass used the preserved boot slices, existing Ghidra exports and targeted ARM/Thumb and literal cross-checks against the NOR working copy. Original images and both boot-stage binaries matched their manifests. The handset stayed disconnected.
