# P905i USB modem and Command Port

Both USB AT paths enter the application CPU (ACPU) and reach its stock Linux `atint` process. The modem's connected packet-data branch enters a local kernel IMC queue. The recovered PPP modules consume that style of queue, but the active peer configured for a retail USB dial-up session remains unverified. No supported path from the modem to a general-purpose ACPU service or a native executable loader was identified.

## AT command paths

| USB input | Recovered ARM call path | CPU attribution |
| --- | --- | --- |
| Command Port, interface 4, encapsulated control request | MCPC dispatch → `udlfat.o:0x160` class event → call at `0x1e4` to `atcf_rcv_atcmd` → local `atcf_read:0x870` via `/dev/usbd/udlfat`. `atint:0x30310–0x3031e` opens the node. | USB-facing interpreter runs on the ACPU. |
| Modem, interfaces 0/1, bulk OUT in command state | `udlfmdm.o:0xc48` receive callback → `mdmctl_recv_data_int:0x1c68` → `copy_to_mdmat_buffer:0x3f90` on the command branch. The same module exports the command buffer to ACPU userspace. | The modem's command path also reaches ACPU `atint`. |
| Modem, encapsulated control requests | `usbmdm_class_event:0x38c` → call at `0x408` to `mdmctl_recv_at_command:0x20e0` → `copy_to_mdmat_buffer_comm:0x41d0`. `atint` opens `/dev/usbd/udlfmdm_at` at `0x30306` and `/dev/usbd/udlfmdm` at `0x30500`. | ACPU command ingress. The CPU that ultimately executes each cellular operation remains unverified. |

Stock `mawrc2` starts `/usr/local/bin/atint` under ACPU Linux. The three open sites use Thumb helper `0xd1d0`, whose PLT/GOT resolves the prelinked pthread `open`. The corresponding path literals are at `atint` VAs `0x5228c`, `0x52274` and `0x52260`. The binary contains AT command names and response text as well as a separate `/tmp/rif_at_socket` path. The trace establishes the front-end process. It does not assign every handler to that process or resolve a specific downstream communications-CPU (CCPU) interpreter. Previous USB captures show successful AT and identity exchanges on both ports. They do not provide a controlled no-service test.

## Packet-data branch and OMF

1. In data state, `udlfmdm.o:0x1ca4` copies host bulk input to an IMC buffer. Its deferred handler at `0xcf0` calls `mdmctl_recv_data_push:0x1d24`; the call at `0x1db0` reaches `send_imc_rcvd_cmd:0x37fc` and `imc_send` at `0x3868`.
2. `imc.o:0x152c` implements a Linux kernel queue handoff. It checks for connected channel state at `0x1570`, enqueues at `0x1600`, and can notify the opposite-side callback at `0x1650`. This locates the first packet receiver on the ACPU and shows that the call to IMC by itself is no evidence of a CPU boundary crossing.
3. Both stock PPP paths implement the opposite IMC role. `pppopdcp.o:uplane_connect` attaches and connects at `0xcc/0xf4`, with receive at `0x1fe8`. `pppoudi.o:uplane_connect` does so at `0x924/0x938`, with receive at `0x1124/0x1154`; a forwarding branch reaches `sif_write_ul_upln` at `0x16f4`. Both take their channel from a connection request. The recovered evidence in this pass leaves the actual request and selected peer open. It establishes a native PPP processing path, with no verified host-to-handset IP endpoint or ordinary local application receiving the modem stream.
4. OMF shares the controller and MCPC dispatcher. `udlfomf.o` registers its own function and uses its own read and mmap queue, opened by `omtr:0xa13c` and mapped at `0xa166`. The modem receive branches above reach AT buffering or IMC. No handoff to OMTR was found along those branches.

ACPU USB command reception is implemented locally, without a cellular bearer check in the traced receive branch. The data branch depends on a connected IMC context, and the conditions that create that context on the stock handset remain open. This is insufficient to treat the modem as an offline network link or a deployment channel. Deprioritize it unless new evidence identifies an application-facing consumer.

Module addresses are GNU section offsets. Userspace addresses are linked VAs. This pass reused the [stock USB Ghidra exports and SQLite findings](STOCK_USB_ARCHITECTURE.md), and checked the recovered modules and `atint` against GNU ARM disassembly and relocation records. The handset remained disconnected.
