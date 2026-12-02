# P905i display and W-open hinge architecture

## Scope and evidence method

This is an offline, read-only analysis of the recovered stock `lcddrv.o`, the
stock Xfbdev evidence, the recovered filesystem listing, the MAW window
manager ELF, and the existing annotated Linux kernel project/export
inventory. The source object
was verified by SHA-256 as
`093826bc01e9eac4406c0db09174436ca866ce0a2e3e1e6d118d2283b2114c24`.
Ghidra decompilation was produced in the temporary scratch project
`/tmp/p905i-lcd-ghidra/P905iLCD`; the annotated kernel project and all QEMU
machines were left unchanged. Function addresses below are ELF `.text`
offsets in `lcddrv.o`. The scratch Ghidra import placed `.text` at an address
10000 bytes above those offsets, so its displayed addresses have that
temporary bias.

Labels such as “confirmed” mean the binary directly shows the operation. They
do not imply that the physical panel was exercised or that the complete
hardware semantics are known.

## Findings

| Question | Finding | Confidence |
| --- | --- | --- |
| Main display dimensions | Product/firmware research identifies a 480 × 854 main TFT and a 96 × 25 subdisplay. This is a product specification, not a runtime framebuffer mode read from the handset. | Confirmed specification; actual active mode unverified |
| Pixel format and stride | Xfbdev queries Linux `fb_fix_screeninfo` and `fb_var_screeninfo`, uses a length obtained from fixed-screen-info state offset `0xb4`, and mmaps that length. No captured ioctl result or static initializer establishes bits per pixel, channel offsets, line length, virtual dimensions, or page layout. | Unknown |
| `/dev/fb0` and `/dev/fb1` | Xfbdev opens both read/write, queries both with standard framebuffer ioctls and issues vendor LCD screen-mode ioctls. The firmware also contains `/dev/fb2`. The available evidence does not assign these nodes to the main TFT, subdisplay, overlays, or buffers. | Access behavior confirmed; roles unknown |
| Rotation implementation | `lcddrv.o` has a rotation command wrapper, a four-case rectangle coordinate transform, a layer-rotation predicate, and a platform rotation notification call. This proves software-side geometry and mode handling in the LCD driver. It does not prove that the complete framebuffer is rotated there or exclude panel/controller rotation support. | Confirmed driver behavior; pixel rotation layer unresolved |
| Hinge-state source | Character-device nodes `dev/opncls` and `dev/opncls2` exist, alongside `dev/keynt` and `dev/keynt2`. Kernel strings identify `driver/opncls` and opncls diagnostic labels, and the driver identifier points into a kernel init routine. MAW contains `/dev/opncls2` as an unreferenced string. No verified read/ioctl ABI, state values, or sensor-to-rotation connection is established. | Driver/init lead confirmed; runtime interface and hinge path unknown |
| Orientation events to applications | Rotation code calls the unresolved external `pcam_pl_lcd_rotate_notice` callback when its stored base-rotation state changes under a mode flag. That establishes an internal notification hook, not a public application event ABI or proof that hinge changes invoke it. | Internal hook confirmed; app event delivery unknown |
| Backlight and display power | The module provides a brightness setter routed through pcom access channel 5, plus display-on/off wrappers that dispatch internal LCD commands 0x16/0x17. Automatic dimming policy, pcom channel meaning, brightness range, and hinge-triggered blanking are not established. | Calls confirmed; policy/hardware semantics unresolved |

## Rotation functions: direct binary evidence

### `p_lcd_set_base_rotate` (`.text+0x5490`)

The wrapper takes the requested mode in `r0`, masks it to 16 bits, takes the
LCD interrupt lock, calls `p_lcd_jump_func` with command `0x33`, and unlocks.
The original Ghidra prototype did not show the parameter, but the ARM
instructions preserve the entry `r0` value through the command dispatch. This
is a driver command path, not an application pixel-rendering routine.

### `p_lcd_set_base_rotate_func` (`.text+0xfb10`)

Ghidra decompilation:

```c
void p_lcd_set_base_rotate_func(short mode) {
    short notice = 2;
    if (mode == 0) {
        char changed = p_lcd_param_replace_func(1);
        notice = 0;
        /* on return value 1, refresh all VAPI hints and text color */
    } else {
        char changed = p_lcd_param_replace_func(2);
    }
    if (rotation_notification_enabled && stored_mode != mode)
        pcam_pl_lcd_rotate_notice(notice);
    stored_mode = mode;
}
```

The actual object compares the state word at the parameter structure's
`+0x0a` with 1, compares the old mode at `+0x08`, and writes the new 16-bit
mode there. The function calls `pcam_pl_lcd_rotate_notice(0)` for mode zero
and `(2)` for the nonzero branch when notification is enabled and the mode
changed. These are observed values, but their human meanings (portrait,
landscape, direction, or hinge configuration) are not encoded in the
available evidence. The helper also invokes `p_lcd_param_replace_func(1/2)`;
its complete configuration semantics are outside this report.

### `p_lcd_rect_rotate` (`.text+0xdee4`)

The function reads four integers from an input rectangle and writes a
transformed rectangle. Its `switch` has cases 0 through 3. Cases 1–3 subtract
coordinates or extents from the supplied `param_4` and `param_5` dimensions;
case 0 copies the four values. This is a software coordinate transform used
by graphics/layer paths. It does not iterate framebuffer pixels, change
framebuffer memory layout, or program a display register in this function.

### `p_lcd_layer_rotate_check` (`.text+0xe7d8`)

This helper checks whether layer/surface state differs and compares the top
two bits (`0xc0`) of fields at offset `+0x58` in two surface records. It also
checks a layer count of 12 and a flag at `+0x44`. It returns 0 or `0xff`.
This supports a rotation-related layer eligibility/change test, but the
structure field meanings and downstream action are not fully established.

### `p_lcd_mode_change` (`.text+0x121a8`)

This function updates a mode bitset in `g_lcd_mc`, indexes
`t_lcd_mc_eventtbl`, compares the resulting state with the current state,
and coordinates a wait queue and semaphore. On a transition it locks LCD
interrupt handling and dispatches internal command `0x23` through
`p_lcd_jump_func`. The module has multiple internal callers. The code proves
an LCD mode/event state machine, but does not identify a hinge sensor as its
input or map its mode values to open/closed orientations.

### Dispatch boundary

`p_lcd_jump_func` selects an operation through internal command/mode tables
and calls an indirect function pointer. The rotation wrapper's command
`0x33` therefore enters driver dispatch. The exact low-level panel operation
behind that entry is not established here. The rectangle conversion and
mode-state code are software-side; whether separate hardware also rotates
scanout remains unknown.

## Framebuffer interface and memory layout

Static analysis of stock Xfbdev finds:

* `/dev/fb0` is opened `O_RDWR`; ioctl requests `0x4602` (`FBIOGET_FSCREENINFO`)
  and `0x4600` (`FBIOGET_VSCREENINFO`) are issued and negative results are
  handled.
* The framebuffer is mapped read/write, shared, at file offset zero. The map
  length comes from the returned fixed-info structure (Xfbdev state offset
  `0xb4`).
* Vendor requests `0x4627` and `0x462c` are issued. Recovered strings name
  `FBIOPUT_LCD_SCREENMODE` for both fb0 and fb1 paths.
* `/dev/fb1` is separately opened and queried/mapped. The filesystem contains
  `/dev/fb0`, `/dev/fb1`, and `/dev/fb2` nodes.

These calls imply runtime negotiation rather than a hard-coded pixel layout
in the inspected Xfbdev path. The static binary does not reveal the ioctl
outputs. Therefore **pixel format, bytes per pixel, `line_length`/stride,
virtual resolution, buffer count, physical backing address, and node roles
remain unknown**. The synthetic 32-bit RGB framebuffer used by the separate
QEMU display lab is test-only and is not evidence for the P905i format.

## Hinge detection and orientation delivery

The recovered filesystem contains `dev/opncls`, `dev/opncls2`, `dev/keynt`,
and `dev/keynt2`. Their existence is confirmed. No accessible evidence in the
current kernel symbols, LCD module cross-references, or Xfbdev call path
shows a read/ioctl of `opncls*`, a GPIO/interrupt source for the W-open hinge,
or a translation from closed/open/rotated states to LCD modes.

`pcam_pl_lcd_rotate_notice` is an undefined external symbol imported by the
LCD module. `p_lcd_set_base_rotate_func` invokes it on a driver state change.
This is the strongest evidence for a notification boundary, but the target
implementation and recipient are not present in this object. There is no
verified event structure, signal, message, ioctl, or public native-app API.
Accordingly, the following distinctions are important:

1. A driver-side rotation mode setter exists.
2. A driver-side callback is invoked on some changes.
3. A physical hinge-state detector may exist (the `opncls*` nodes are leads).
4. The detector-to-driver connection and application-facing event path are
   not yet demonstrated.

Do not treat those four statements as one confirmed event pipeline.

## Backlight and display power behavior

`p_lcd_backlight_bright_set` (`.text+0xfc1c`) disables IRQ handling around
the operation, opens pcom access channel 5, prepares an 18-byte message with
the caller's value, submits it with `pcom_acc_write(fd, 5, ...)`, then closes
the channel. Its return paths distinguish open (7), write (9), and close (8)
failures. It contains no direct LCD MMIO access. This demonstrates a service
message route for a brightness value, but not the receiver, unit/range, PWM,
electrical control, or user-facing policy.

`p_lcd_disp_on` dispatches internal LCD command `0x16`, then increments an
on/off semaphore; `p_lcd_disp_off` decrements it and dispatches `0x17`.
These are stock display-power API calls. The actual command handlers and
physical panel sequencing are not inferred from the wrapper names alone.
The recovered filesystem has `/dev/lamp*` device nodes and the kernel
inventory has ordinary power-related symbols, but this pass did not establish
their ABI or connect them to hinge state or an idle timeout policy.

## Practical conclusion

The recovered software supports a main display framebuffer stack with two
explicitly used framebuffer nodes, vendor screen-mode configuration, LCD
mode dispatch, software geometry transformation, a rotation notification
hook, a brightness service call, and display on/off calls. It does **not** yet
provide enough evidence to implement real P905i scanout or hinge behavior.

For the native clock, the reusable synthetic renderer remains useful, but a
device-facing implementation still needs observed framebuffer metadata and
ownership, plus a verified open/closed event ABI. The best next evidence would
be read-only runtime capture of fb0/fb1 `fb_fix_screeninfo` and
`fb_var_screeninfo`, followed by tracing the stock process that opens
`opncls`/`opncls2` and the target of `pcam_pl_lcd_rotate_notice`. This report
does not change the strict or experimental QEMU machine or the clock renderer.

## Evidence files

* `native-clock-smoke/stock-evidence.md` — Xfbdev call evidence.
* `derived/standalone-board-evidence.txt` — recovered filesystem node list,
  object hashes, exported module symbols, and stock strings.
* `CUSTOM_FIRMWARE_FEASIBILITY.md` — device display dimensions and known
  hardware-information gaps.
* `P905I_DISPLAY_LAB.md` — separate synthetic framebuffer/clock renderer
  design and regressions; its pixel format and MMIO are explicitly synthetic.
* `/tmp/p905i-lcd-ghidra-decomp.log` and
  `/tmp/p905i-flash.2WsdKe/lcd-mode.dis` — actual temporary Ghidra
  decompilation and object disassembly for this pass.

## Targeted hinge-interface and MAW follow-up (2026-12-02)

### Device nodes and driver artifact

The recovered Cramfs listing identifies both paths as character devices:

| Path | Cramfs encoded device value | Mode |
| --- | ---: | --- |
| `/dev/opncls` | `61697` (`0xf101`) | `crw-------` |
| `/dev/opncls2` | `61712` (`0xf110`) | `crw-------` |

Interpreting those values using the Linux device-number encoding gives the
same major `0xf1` and minor values 1 and 16. The encoding interpretation is
strong, but the intended distinction between the two minors is not known.
The filesystem's complete `lib/modules/2.4.20` listing contains no
`opncls.o` or other separately named hinge module. The kernel candidate
contains the driver identifier and initialization code, so the relevant
implementation appears to be built into the kernel image rather than a
recoverable standalone module. The monolithic kernel is preserved as the
existing candidate; no separate hinge-driver object was found to extract.

### Kernel string xrefs and decompilation

The kernel candidate has `driver/opncls` at runtime `0xe7d429f8`, followed
by diagnostic strings including `(gdctl_opncls_status)`,
`(MAW) (gdctl_opncls2_status)`, `(gdctl_opncls_read_flg)`,
`(MAW) (gdctl_opncls2_read_flg)`, `(gdctl_opncls_chat_flg)`, and
`(gdctl_nvm_data.opncls_wait_xxx)`. A no-analysis, read-only headless Ghidra
query found one defined reference to the driver identifier: from
`0xe7c87860` inside `FUN_e7c87644`. Its caller reference is at `0xe7b4ac50`,
outside a defined function in the candidate project. This is consistent with
an early registration/initialization table, but the exact init-table
semantics are not yet proven.

The actual decompilation of `FUN_e7c87644` initializes shared counters and
state records, calls `FUN_e7c0832c`, then `FUN_e7c7a148` and
`FUN_e7c7a4c0`; later branches call `FUN_e7b65b90` and `FUN_e7bf4a44` and
update shared queues/records. It returns status values 0 or 1. None of those
calls is a direct Linux `read`, `ioctl`, `poll`, `select`, or `open` call, and
the helper targets are not identified here as the user-visible file
operations. The diagnostic string names suggest status/read-flag tracking,
but string labels alone do not establish an ioctl number, read record shape,
poll behavior, or notification ABI. The read-only Ghidra script is
`derived/kernel-candidate/InspectOpnclsXrefs.java`; its output was
`/tmp/p905i-opncls-ghidra.log`.

Decompilation excerpt showing the nature and limit of the recovered path:

```c
iVar7 = FUN_e7c0832c(uVar9, 0, auStack_50);
if (iVar7 == 0 && (local_42 & 1) != 0)
    *pcVar4 = 1;
FUN_e7c7a148();
cVar6 = FUN_e7c7a4c0(&local_2d);
/* status branches update shared records and return 0 or 1 */
```

The `DAT_*` operands and helper semantics remain unresolved. In particular,
this excerpt does not show a file-operation table or a hinge state returned
to MAW.

### MAW user-space consumer check

The already recovered MAW executable (`/tmp/p905i-flash.2WsdKe/maw`, ARM
ELF, SHA-256
`23382888327c3d41e374bdcd50d07398b98dac2f962b773ce0de008e76d5216a`)
contains `/dev/opncls2` at ELF virtual address `0x198ac`. In the temporary
Ghidra MAW project, no defined reference
to that string or any byte within it was found; a raw search also found no
absolute pointer to the string. Therefore this establishes only that the
path text is present in the executable, not that MAW opens or polls it.
The same binary has a referenced `/dev/fb1` string, with xrefs in functions
`FUN_0000b600`, `FUN_0000af00`, `FUN_0000b730`, and `FUN_0000b148`; those
functions call the generic open/ioctl wrappers. MAW has a concrete fb1
management path, but no verified path from `opncls2` to a hinge event or a
rotation action. Xfbdev's previously analyzed code likewise does not show an
opncls path.

One relevant MAW decompilation excerpt is:

```c
iVar1 = FUN_0001462c(DAT_0000b714, 2);
if (iVar1 != -1) {
    iVar2 = thunk_EXT_FUN_412635f0(iVar1, DAT_0000b718);
    /* checks result and closes/releases the handle */
}
```

The `/dev/fb1` string xref is in this code path; the associated calls match
the recovered MAW open/ioctl plumbing. By contrast, no string xref or
absolute pointer reference to `/dev/opncls2` was recovered. The ioctl request
semantics in this MAW path are not needed to establish the absence of a
hinge-node reference and are not expanded here.

### Interface and state conclusions

* **Read:** node existence and kernel diagnostic labels are evidence of a
  device/driver family; the supported read operation and returned state
  encoding are unverified.
* **ioctl:** no opncls ioctl request number or argument format was recovered.
* **Polling/notification:** no `poll`/`select`/wait-queue ABI for these device
  nodes was established. The LCD module's separate
  `pcam_pl_lcd_rotate_notice(0 or 2)` callback remains an internal unresolved
  external and is not cross-referenced to the opncls initialization path.
* **Closed, portrait-open, landscape-open:** no enum or bit mapping was
  validated. The observed LCD rotation mode values 0 and nonzero (notification
  arguments 0 and 2) cannot safely be named as those hinge states.
* **Window manager response:** MAW accesses `/dev/fb1` through ioctl paths,
  but no recovered call graph shows it consuming hinge state or responding
  to an orientation notification. Xfbdev's framebuffers/screen-mode setup is
  confirmed; dynamic orientation handling is not.

The temporary MAW import is `/tmp/P905iMAW`; the decompilation log is
`/tmp/p905i-maw-ghidra.log`, produced by
`derived/maw-analysis/InspectMawHinge.java`. Both headless project inspections
used `-noanalysis -readOnly` for the existing kernel project and an isolated
temporary MAW project. No firmware, existing annotated kernel project,
clock renderer, or QEMU machine was changed.

## Device-number registration and file-operations follow-up (2026-12-02)

### Device numbers and shared major

The Cramfs listing reports `dev/opncls` as a character node with encoded
device value 61697 (`0xf101`) and `dev/opncls2` as a character node with
encoded device value 61712 (`0xf110`). Under the Linux 2.4 8:8 `dev_t`
encoding, these are respectively major 241/minor 1 and major 241/minor 16.
The two nodes therefore route through the same registered character-device
major; the minors distinguish them at the common file-operation boundary.
This confirms the major/minor relationship, but not the meaning of either
minor.

### Registration and teardown path

In the kernel startup block at runtime `0xe7b4abe0`, the ARM instructions set
`r0=0xf1` (241), load a name pointer at `0xe7d41d84` and a third argument at
`0xc001912c`, then call `0xe7bd123c`. The name pointer resolves to the
`rh-dctl` registration label. The startup block then calls
`FUN_e7c87644` (the earlier `driver/opncls` initialization lead) and other
initializers. Its failure path calls `0xe7bd1350` with major 241.

Ghidra decompilation of `FUN_e7bd123c` shows a registry indexed by
`major * 8`: it stores the second argument at the slot base and the third
argument at `+4`; it rejects majors above 254 with `-EINVAL`, rejects an
occupied slot with `-EBUSY`, and supports major zero by searching for a free
slot. `FUN_e7bd1350` checks the same indexed pair, calls a helper on the first
field, clears both words and returns success/failure. These behaviors match
the Linux 2.4 `register_chrdev` / `unregister_chrdev` registry contract with
high confidence, although the project does not have a verified original
function symbol annotation for these addresses.

The fixed-major registration call passes the string `rh-dctl` and pointer
`0xc001912c`. By the Linux 2.4 registration ABI, the third argument is the
driver's `struct file_operations *`. This establishes a shared `rh-dctl`
character-device dispatch table for major 241. The static kernel candidate
does not map the pointed-to RAM address `0xc001912c`; it contains only the
pointer literal. The Cramfs module inventory has no separate `opncls.o` or
`dctl.o`. The opncls-related code and registration data therefore appear to
be part of the resident kernel/runtime data, not a separately recoverable
loadable module.

### Per-operation handlers and limits

The recovered evidence establishes the common major and a runtime
file-operations pointer, but not the contents of the RAM structure. Therefore
the handlers cannot yet be assigned:

| Operation | Result from available image |
| --- | --- |
| `open` | Handler address/behavior not recoverable; RAM `file_operations` contents unavailable. |
| `read` | Handler address, state bytes, blocking behavior and returned record unknown. |
| `ioctl` | No opncls request number or argument layout established. |
| `poll` | Handler and wait-queue semantics unknown. |
| `release` | Handler not identified. |

No closed/portrait-open/landscape-open enum or bitfield was observed in the
device-number mapping or the registration helper. No event/wakeup path from
the hinge driver to `pcam_pl_lcd_rotate_notice` is established. The existing
major registration evidence narrows the right place to inspect next—the
runtime `file_operations` object at `0xc001912c` and its backing RAM image—but
does not supply those contents or authorize inventing them.

The targeted script is `derived/kernel-candidate/InspectMajor241.java`; it
ran against the existing `P905iKernel` project using `-noanalysis -readOnly`.
The actual decompilation and GNU disassembly output is
`/tmp/p905i-major241-ghidra.log`. The kernel project was not saved or
modified.

## Initialized kernel RAM mapping and `rh-dctl` handlers (2026-12-02)

This section supersedes the earlier statement above that the `rh-dctl` handlers were unavailable. The missing object at `0xc001912c` is now backed by the initializer copied during early kernel startup.

### Ghidra memory blocks and byte validation

Before changing the annotated `P905iKernel` project, a project backup was made at `firmware-analysis/backups/ghidra-kernel/P905iKernel-before-ram-blocks-20261202/`. The existing project was extended in place; no reimport or automatic analysis was run.

| Ghidra block | Range | Representation | Meaning |
| --- | --- | --- | --- |
| `kernel_data_copied_to_ram` | `[0xc0008000, 0xc0020960)` | Initialized, `0x18960` bytes | Exact bytes copied from NOR `[0x07d528b8, 0x07d6b218)`. |
| `kernel_bss_boot_zero_runtime_unknown` | `[0xc0020960, 0xc0088e5c)` | Separate initialized-zero view, `0x684fc` bytes | Startup zero-loop result only. Runtime values after kernel initialization are unknown; this is not a runtime RAM dump. |

The Ghidra script compared all `0x18960` initializer bytes with the original NOR before creating the block and again confirmed equality with the existing mapped kernel image. A separate host-side comparison also matched the NOR slice and candidate slice byte-for-byte (SHA-256 `d1b1a36900f9da39b3be44f40390404989ffeca3d944e977a23b8995be75f86f`). The original NOR hash remains `67a22598b537f60a336a743afbf2f77db581b43b5f2fe9ae2a6966da856c78f9`; the kernel candidate hash remains `3c99ee6a65d7b29984adc1a0ae10f24484d707a0478182f3454447ec1c0bf7ad`.

The copied region contains the `rh-dctl` `file_operations` object at `0xc001912c`. The kernel registration code loads that address from the literal at `0xe7b4ae18` and passes it as the third argument to the previously identified `register_chrdev`-compatible routine. A data reference was added in Ghidra from the literal to the RAM object. Explicit Ghidra data references now also connect all six non-NULL `file_operations` slots to their callback entries and six verified pointer literals in kernel code/data to the two status and two readiness bytes in BSS. The BSS mapping also resolves the handler's pointers to four distinct one-byte state locations at `0xc0086a94` through `0xc0086a97`; those locations are zero only in the modeled early-startup state.

### `rh-dctl` file operations

The 18 32-bit slots at `0xc001912c` match the Linux 2.4 ARM `struct file_operations` ordering. The reference field order is documented in the [Linux 2.4 kernel internals](https://www.kernel.org/doc/mirror/lki-single.html) and the corresponding [Linux 2.4 `fs.h` definition](https://sources.debian.org/src/kernel-image-2.4.18-hppa/62.3/linux/include/linux/fs.h). The P905i values are directly recovered from the copied initializer, not inferred from names:

| Slot | Address | Value / handler |
| --- | --- | --- |
| `llseek` | `+0x04` | `0xe7bd05b8`; returns `-ESPIPE` (`-29`), so this interface is not seekable. |
| `read` | `+0x08` | `0xe7c72638` (`rh_dctl_read`). |
| `write` | `+0x0c` | NULL. |
| `poll` | `+0x14` | `0xe7c7469c` (`rh_dctl_poll`). |
| `ioctl` | `+0x18` | `0xe7c7035c` (`rh_dctl_ioctl`). |
| `open` | `+0x20` | `0xe7c70084` (`rh_dctl_open`). |
| `release` | `+0x28` | `0xe7c74e2c` (`rh_dctl_release`). |
| Other slots | remaining fields | NULL, including `readdir`, `mmap`, `flush`, `fsync`, `fasync`, `readv`, and `writev`. |

The table was represented in Ghidra as individually named 32-bit fields so null slots and callback addresses remain explicit. Verified callback entries were labeled without changing prior export or kernel annotations.

### `/dev/opncls` and `/dev/opncls2`

The recovered Cramfs device nodes are `/dev/opncls` (major 241, minor 1) and `/dev/opncls2` (major 241, minor 16). Both use the same `rh-dctl` operations table; the driver's handlers switch on the inode minor. Their filesystem permissions are `crw-------`, so ordinary unprivileged access is not established by the presence of the nodes.

* **Open/release:** `open` checks the registered major, accepts minors below 21, and increments a per-minor open count. Its minor-1 branch clears readiness byte `0xc0086a96`; minor 16 follows the shared accepted path without that open-time clear. `release` decrements the count and takes per-minor last-close paths, including for minors 1 and 16. The broader effects of the last-close helper state are not assigned a hinge meaning.
* **Read:** for minor 1, the handler waits on a readiness condition associated with `0xc0086a96`, reads the byte at `0xc0086a94`, zero-extends it, and attempts to copy a 4-byte value to the caller. For minor 16 it uses readiness byte `0xc0086a97` and status byte `0xc0086a95` in the same pattern. The code clears the corresponding readiness byte after a successful copy and invokes a helper. The exact user-visible return convention and status encoding should be confirmed from a matching vendor source or runtime observation.
* **Poll:** when supplied a poll table, the handler registers a wait queue for the selected minor through a kernel poll-wait helper, then checks the corresponding readiness byte (`0xc0086a96` or `0xc0086a97`) to produce its readiness result. This establishes a pollable notification path in the implementation, but not what physical transition sets the byte.
* **Ioctl:** both minor 1 and minor 16 accept command value `0x4415` in the recovered dispatch. That branch copies one byte to userspace from the minor's status location (`0xc0086a94` or `0xc0086a95`). Other commands in these two minor branches take the driver's error path. The command's symbolic name, intended ABI structure, and whether the byte is a hinge state, edge/event code, or other status remain unknown.
* **Writes:** no `write` callback exists, so this character interface does not implement a normal `write(2)` operation.

These findings establish distinct status/readiness channels for the two nodes, not a mapping to closed, portrait-open, or landscape-open. Static code does not yet identify the hardware producer of the state bytes, a complete interrupt or event source, or a path from these events to `pcam_pl_lcd_rotate_notice`, Xfbdev, MAW, or application orientation notifications. The LCD rotation callback analysis remains unchanged.

Actual decompilation and bounded disassembly for all six non-NULL callbacks are preserved in `derived/kernel-candidate/RH_DCTL_FOPS_ANALYSIS.txt`; the mapping/inspection script is `derived/kernel-candidate/MapKernelRamAndInspectHinge.java`, and the idempotent reference pass is `derived/kernel-candidate/FinalizeKernelRamReferences.java`. Ghidra saved the project with 16 explicit pointer references in total: 12 for the operations table/state literals and 4 additional callback/open-reset pointers. No original firmware, candidate bytes, QEMU machine, or handset was modified.

## Hinge status producers and notification path (2026-12-02)

This targeted pass follows writes to the four mapped status/readiness bytes. It does not reinterpret the earlier LCD rotation disassembly.

### Producers and assigned values

The initialized state is established by `FUN_e7c87644` at `0xe7c87644`, the `driver/opncls` initialization path:

* It zeroes readiness bytes `0xc0086a96` (minor 1) and `0xc0086a97` (minor 16).
* It calls `FUN_e7c7a4c0` to obtain an initial sample and writes the resulting byte to both status bytes, `0xc0086a94` and `0xc0086a95`. Under a configuration-flag branch, it substitutes `0x20` before initializing both. This is confirmed initialization behavior, not proof of a current physical state.

The state-sampling routine is the code at `0xe7c87b6c`. Its pointer is stored at `0xe7c87b64` in a callback-bearing record configured nearby and passed to a kernel helper. This supports treating it as a callback; the helper's trigger and cadence are unresolved. Ghidra did not previously have this callback as a function entry, so the address and raw prologue are used instead of assigning a Panasonic name. On successful sample acquisition it writes the sampled byte to both status locations. If sampling fails, this callback does not commit a new sample.

`FUN_e7c7a4c0` obtains the sample through the common kernel request queue: it calls `FUN_e7b8438c` with selector `9`, then uses `FUN_e7b8467c` and `FUN_e7b844dc` to submit/complete the request and receive a byte. Those helpers use the previously identified request records/queue (`0xc002f1cc`, `0xc002f1d0`, queue state at `0xc002ef58`). The low-level request consumer and the device or service that produces this byte remain unidentified; this path does not show direct GPIO/MMIO sampling.

The helper masks the returned byte with `0xa0`. Its accepted masked results are `0x00`, `0x20`, and `0x80`; other masked results are normalized to `0x80`. Thus these three are the confirmed normal sample values written by this helper. The callback has an additional minor-16 transition rule: when its previous minor-16 status was `0x20` and the new sample is `0x80`, it replaces the minor-16 status with `0xff`. That is a confirmed software sentinel/transition value, but its physical meaning is unknown.

| Location | Writer | Confirmed writes/conditions |
| --- | --- | --- |
| Status `0xc0086a94` (minor 1) | `FUN_e7c87644`; callback `0xe7c87b6c` | Initialization sample (or configured `0x20`); later successful samples `0x00`, `0x20`, or `0x80`. |
| Status `0xc0086a95` (minor 16) | `FUN_e7c87644`; callback `0xe7c87b6c` | Same initialization/sample values; callback may replace `0x20 → 0x80` with `0xff`. |
| Ready `0xc0086a96` (minor 1) | initializer, callback, `open`, `read` | Initialized to 0; callback sets 1 only when the newly sampled minor-1 status differs from its previous value; minor-1 open and successful read clear it to 0. |
| Ready `0xc0086a97` (minor 16) | initializer, callback, `read` | Initialized to 0; callback sets 1 only when the effective minor-16 status changes (including the `0xff` special case); successful read clears it to 0. |

### Reader and poll notification

When a status changes, the callback sets the associated readiness byte and calls `FUN_e7ba11e8` with the corresponding wait-queue head (`0xc00191a8` for minor 1, `0xc00191b0` for minor 16), wait mask `1`, and wake limit `1`. The helper walks the wait queue and tests task state against the supplied mask before invoking the queued wake function. This behavior is directly visible in its decompilation and is consistent with the Linux 2.4 wait-queue wakeup path; its original Panasonic symbol name is not established.

The `read` handler waits on the corresponding queue while its readiness byte is clear, then returns the status through the copy path and clears readiness after a successful copy. `poll` registers its poll table on the same per-minor queue and reports readiness from that same byte. Therefore the implementation has a concrete wake path for blocked readers and poll/select waiters. The exact userspace scheduling outcome is static-code inference; no runtime trace was performed.

### Physical meaning and LCD relationship

The code confirms sample values `0x00`, `0x20`, `0x80`, and a special minor-16 `0xff`. It does **not** map them to closed, portrait-open, or landscape-open. The fact that both status bytes initially receive the same sample and later have separate readiness queues does not define two physical orientations.

No connection from the producer or wake path to `pcam_pl_lcd_rotate_notice` was found. The state callback only updates driver state and wakes the two `rh-dctl` wait queues. The previously identified LCD callback remains a separate internal hook; no hinge-triggered call to it, Xfbdev/MAW consumer, or application orientation event path is confirmed.

**Evidence confidence:** Ghidra xrefs, byte assignments, comparisons, and queue arguments are directly confirmed in the mapped candidate (high confidence). Identifying `FUN_e7ba11e8` with the generic Linux wait-queue wake path is a behavior-based match (high confidence, original symbol unverified). Assigning physical hinge positions to any reported byte or connecting the callback to the LCD rotation hook is unsupported.

Supporting evidence is in `derived/kernel-candidate/HINGE_STATE_PRODUCERS.txt` (state-byte xrefs and decompilation of `FUN_e7c87644` and `rh_dctl_read`) and `derived/kernel-candidate/HINGE_HELPERS.txt` (sample request and wait-queue helper decompilations). Focused GNU ARM disassembly around the unlabelled producer is represented by the xrefs at `0xe7c87bd8`, `0xe7c87bfc`, `0xe7c87c34`, `0xe7c87c88`, and `0xe7c87ca0`. A read-only Ghidra pass found the writer instructions; the existing project was then saved with explicit data references for the minor-1 open reset, callback pointer, and helper registration pointers. No firmware, renderer, QEMU machine, or handset was modified.
