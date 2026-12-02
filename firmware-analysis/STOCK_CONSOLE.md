# P905i stock init and console routing

The recovered retail configuration starts a BusyBox shell internally after sysinit. Its expected input and output are the kernel virtual terminal, through `/dev/console` or the virtual-terminal fallback. The kernel's stock `ttyS` console record has a printk writer and setup routine with no terminal-device callback. I found no retail path from this shell to the external FOMA connector, runtime USB, or IPL USB. The active terminal and the actual handset's keyboard/display behavior remain unobserved.

## Effective startup configuration

The kernel opens `/dev/console` read/write at raw NOR `0x07b4e0e4` and duplicates descriptor 0 twice. It attempts an explicit init override if set, then `/sbin/init` at `0x07b4e13c`. Copied default init environment data contains `HOME=/` and `TERM=linux`, with no default `CONSOLE` variable. The P905i board fixup supplies a command line without `console=`. This is the recovered default path. The complete boot-time command line and any additional init arguments were never captured. [Kernel mapping and tty trace](#kernel-routing)

The main NOR filesystem links `/sbin/init` and `/bin/sh` to BusyBox 0.60.3. The complete `/etc/inittab` is:

```text
::sysinit:/etc/rc
::sysreboot:/etc/mawexec
::respawn:-/bin/sh
```

- `/etc/rc` sources `/etc/profile`, mounts proc and two tmpfs volumes, loads storage modules and mounts the NAND-backed data volumes, then runs `/home/rc2`. `/home/rc2` sources `chkconsole.sh` and brings up runtime USB and other modules. `/etc/profile` sets `TERM=vt100` in its shell and exports the stock application environment. It does not assign `CONSOLE`, and a child script's environment cannot rewrite the init parent's console buffer.
- The status-65 branch of `chkconsole.sh` starts `syslogd` and `klogd` and changes printk verbosity. The reviewed script only uses that status for logging. The parent already constructed the shell action before starting sysinit. The stock `sbin/agetty` file has no entry in the recovered init configuration or the traced startup scripts.
- The separate `sysreboot` action dispatches `/etc/mawexec`, which sources the profile and execs `/usr/local/bin/maw`. The BusyBox loop dispatches that action type separately before `respawn`. `/etc/rc6` exists, but has no entry in `inittab`. The stock X init script execs Panasonic's window manager. Display ownership and console availability can therefore change independently of shell scheduling.

BusyBox calls the console selector from `0x34204`, then parses the file along its ordinary no-argument path at `0x34348`. Its special single-user argument branch is separate. The parser records the blank terminal field as the selected console path. Normal init dispatches sysinit synchronously before type 2 (respawn). The scheduler at `0x333e8` starts the shell when no child PID is recorded and retries it after the ordinary child-exit path clears that PID. At `0x32a40` the child closes descriptors 0–2, opens the saved terminal read/write and duplicates it twice. After successful open, the leading dash produces login-style `argv[0]` and the child execs `/bin/sh` at `0x332a0`. A terminal-open failure exits before exec. The `respawn` branch has no separate getty or keypress step in the traced launcher. Running this action still requires the stock kernel to reach init, the normal action record to be admitted, sysinit to return, and the terminal open and exec to succeed. Ghidra BusyBox scheduler (referenced artifact excluded from this release) · Child terminal and exec decompilation (referenced artifact excluded from this release)

## Userspace terminal selection

All addresses in this section are BusyBox ELF VAs. GNU objdump, data literals and the prelinked libc GOT identities were checked against the Ghidra export.

| Location | Implemented behavior |
| --- | --- |
| `0x341ec–0x34204` | Normal init closes descriptors 0, 1 and 2 before calling selector `0x3261c`. This is why the inherited kernel descriptor does not itself determine the resulting tty. |
| `0x3261c–0x32734` | Reads `TERM` for the child's terminal type and reads `CONSOLE` for an explicit path. With no explicit value it tries `TIOCGSERIAL` (`0x541e`) and then `VT_GETSTATE` (`0x5603`) on fd 0, formatting `/dev/tts/%d` and `/dev/vc/%d` respectively on success. Since normal init closed fd 0, the expected initial choice is `/dev/console`. |
| `0x32738–0x327d0` | Opens the current choice. If unavailable it retries `/dev/console` when it has yet to try that path, then `/dev/vc/1`. If all attempts fail it stores `/dev/null`. The NOR filesystem contains `/dev/vc/1` and lacks the examined `/dev/tts/` directory. |
| `0x327d4–0x32870` | After a successful open it probes fd 0 again with `TIOCGSERIAL`. The success branch adjusts terminal defaults and logging related state. It does not rewrite the selected device path. |
| `0x339bc`, `0x32d34`, `0x32fd0`, `0x332a0` | Constructor copies the terminal from buffer `0x720f4` into the action at offset `0x104`. The child opens that path and duplicates its descriptor for shell output before exec. |

## Kernel routing

Kernel code references in the table use raw NOR offsets unless a runtime address is marked. The RAM mapping is now directly verified. The copy loop at `0x07b400c0–0x07b400d8` uses linked source `0xe7d528b8` (raw `0x07d528b8`) and copies to runtime `0xc0008000–0xc0020960`, exclusive at the end. This mapping applies to this initialized-data interval. It resolves both console records and also maps syscall table runtime pointer `0xc000b76c` to NOR `0x07d56024`. Slot 11 points to `0xe7b5339c`, a wrapper which branches to `0xe7b57c44`. The retail ELF handler predicates remain open. Ghidra kernel export (referenced artifact excluded from this release)

| Evidence | Consequence |
| --- | --- |
| Cramfs `/dev/console` node is character 5:1. Kernel setup registers it through the tty driver registry at `0x07b481d0`. The character-open path at `0x07c17780` matches `0x0501`, scans the registered console list, and invokes the first available device callback at record offset `0x10`. It returns `ENODEV` if no such callback exists. | The printable log destination and the shell's data tty require separate checks. |
| VT registration tail-calls `register_console` at `0x07b48dd4` with runtime descriptor `0xc0012bac` (raw `0x07d5d464`). Its name is `tty`. Its device callback points to `0xe7c273c8`, which returns major 4 with a fixed console minor or foreground VT plus one. The foreground index source is `fg_console` at runtime `0xc0070768`. | This is the demonstrated interactive-backend candidate. With foreground index zero, it gives 4:1, matching both `/dev/vc/1` and `/dev/tty1` in the root image. Kernel registration, foreground selection and continued keyboard/display ownership are runtime dependencies. |
| Serial code calls `register_console` at `0x07c29be8` with runtime record `0xc0012e84` (raw `0x07d5d73c`). The copied `ttyS` record has write `0xe7c2d92c`, setup `0xe7c2db00`, and a zero device callback field. The independent serial tty driver registers the major-4/minor-64 range from the setup around `0x07b48f98–0x07b490d4`. Board code wires line 0 to IRQ 20 and mapped registers `0xf1110000`. | UART service and possible serial printk output are implemented. The `ttyS` printk record as recovered cannot satisfy the `/dev/console` data-tty callback test. An explicit tty selection or runtime descriptor mutation would need separate evidence. No stock init terminal entry names `ttyS0`. |
| Retail USB drivers use distinct `/dev/usbd` endpoints, and the observed PC interfaces provide modem/AT, OBEX, removable storage or MTP. The reviewed startup code contains no tty shell assignment to those nodes. The early IPL descriptor belongs to another startup path. | Neither previously observed USB identity establishes a stock Linux shell bridge. |

Confidence is high for the static BusyBox action, terminal-selector branches, kernel data copy, VT callback and initial serial record. Confidence is moderate for the default end-to-end VT binding because boot arguments, driver registration order and any runtime mutation have yet to be observed. The evidence does not place shell input on a particular keypad or shell output on a visible handset screen.

## Isolated execution check

Ran recovered BusyBox `echo` and a noninteractive `ash -c` with its internal `echo` under QEMU ARMv6 user mode. Both printed their marker and exited zero with the stock loader and libc. The fixture used read-only `/bin`, `/lib`, and emulator binds, a private PID namespace, a minimal device tree, and a seccomp filter denying socket creation. An initially incomplete fixture failed on missing vendor libraries. Adding matching NSS, resolver and SJIS objects from the same Cramfs resolved the loader failures. The first ash command used `printf`, which this ash resolved externally and could not find in the fixture. The rerun used its builtin `echo`. These tests cover stock loader and shell applet execution under QEMU's host syscall translation. They do not boot stock init or exercise the P905i tty drivers. Input hashes (referenced artifact excluded from this release) · Echo trace (referenced artifact excluded from this release) · Ash trace (referenced artifact excluded from this release) · Replay script (referenced artifact excluded from this release)

## Assessment and next experiment

The stock shell is an internal native execution path. The strongest recovered default route is a virtual terminal. No supported external input path was established. UART output, if independently observed in a later session, would establish diagnostics only. The next host-only experiment is to trace the foreground-VT keyboard input and output ownership through the existing Xfbdev and keypad-driver evidence. Correlate the foreground index and VT ioctls with vendor keypad delivery and the startup ordering. That will test whether the internal shell's tty is usable through ordinary handset controls without changing the firmware or authentication. The handset stayed disconnected.
