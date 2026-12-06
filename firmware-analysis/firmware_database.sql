PRAGMA user_version = 6;

CREATE TABLE region (
    name TEXT PRIMARY KEY,
    space TEXT NOT NULL,
    start_offset INTEGER NOT NULL,
    end_offset INTEGER NOT NULL CHECK (end_offset > start_offset),
    status TEXT NOT NULL,
    description TEXT NOT NULL,
    source TEXT NOT NULL
);

CREATE TABLE finding (
    id TEXT PRIMARY KEY,
    area TEXT NOT NULL,
    evidence TEXT NOT NULL CHECK (evidence IN
        ('static_bytes', 'static_code', 'stock_configuration', 'inferred',
         'handset_observed', 'host_qemu', 'host_sim', 'documented')),
    address_space TEXT,
    address INTEGER,
    source TEXT NOT NULL,
    result TEXT NOT NULL,
    unresolved TEXT,
    CHECK ((address_space IS NULL) = (address IS NULL))
);

CREATE TABLE relation (
    source_id TEXT REFERENCES finding(id),
    target_id TEXT REFERENCES finding(id),
    relationship TEXT NOT NULL,
    PRIMARY KEY (source_id, target_id, relationship)
);

CREATE TABLE finding_assessment (
    finding_id TEXT PRIMARY KEY REFERENCES finding(id),
    confidence TEXT NOT NULL CHECK (confidence IN ('high', 'moderate', 'low')),
    basis TEXT NOT NULL
);

CREATE TABLE work_item (
    id TEXT PRIMARY KEY,
    priority INTEGER NOT NULL,
    finding_id TEXT NOT NULL REFERENCES finding(id),
    question TEXT NOT NULL,
    offline_test TEXT NOT NULL,
    success_evidence TEXT NOT NULL
);

CREATE TABLE elf (
    id TEXT PRIMARY KEY,
    locator TEXT NOT NULL,
    extraction TEXT NOT NULL,
    bytes INTEGER NOT NULL,
    sha256 TEXT NOT NULL CHECK (length(sha256) = 64),
    elf_type TEXT NOT NULL,
    entry_va INTEGER NOT NULL,
    flags INTEGER NOT NULL,
    interpreter TEXT,
    soname TEXT,
    linux_abi_note TEXT
);

CREATE TABLE dependency (
    elf_id TEXT NOT NULL REFERENCES elf(id),
    kind TEXT NOT NULL,
    name TEXT NOT NULL,
    PRIMARY KEY (elf_id, kind, name)
);

CREATE TABLE nor_path (member TEXT PRIMARY KEY);

CREATE TABLE stock_text (
    member TEXT PRIMARY KEY,
    bytes INTEGER NOT NULL,
    sha256 TEXT NOT NULL,
    cp932_text TEXT NOT NULL
);

CREATE TABLE native_config (
    member TEXT PRIMARY KEY,
    bytes INTEGER NOT NULL,
    sha256 TEXT NOT NULL CHECK (length(sha256) = 64),
    encoding TEXT NOT NULL,
    decoded_text TEXT NOT NULL
);

CREATE TABLE native_app (
    member TEXT NOT NULL REFERENCES native_config(member),
    line_number INTEGER NOT NULL,
    binary_flags TEXT NOT NULL,
    executable_path TEXT NOT NULL,
    task_group INTEGER NOT NULL,
    max_instances INTEGER NOT NULL,
    application_id INTEGER NOT NULL,
    PRIMARY KEY (member, line_number)
);

CREATE TABLE usb_descriptor_set (
    id TEXT PRIMARY KEY,
    source TEXT NOT NULL,
    source_offset INTEGER NOT NULL,
    vid INTEGER NOT NULL,
    pid INTEGER NOT NULL,
    usb_bcd INTEGER NOT NULL,
    device_bcd INTEGER NOT NULL,
    sha256 TEXT NOT NULL CHECK (length(sha256) = 64),
    device_descriptor BLOB NOT NULL CHECK (length(device_descriptor) = 18),
    configuration_descriptor BLOB NOT NULL
);

CREATE TABLE usb_interface (
    descriptor_id TEXT NOT NULL REFERENCES usb_descriptor_set(id),
    interface_number INTEGER NOT NULL,
    alternate_setting INTEGER NOT NULL,
    class_triplet TEXT NOT NULL,
    endpoints_json TEXT NOT NULL,
    extra_descriptors_json TEXT NOT NULL,
    PRIMARY KEY (descriptor_id, interface_number, alternate_setting)
);

CREATE VIEW dependency_candidates AS
SELECT d.elf_id, d.kind, d.name, p.member AS nor_candidate
FROM dependency AS d
LEFT JOIN nor_path AS p ON
    (d.kind = 'PT_INTERP' AND p.member = substr(d.name, 2)) OR
    (d.kind = 'DT_NEEDED' AND p.member LIKE '%/' || d.name
     AND substr(p.member, -length(d.name)-1) = '/' || d.name);

-- Half-open offsets. A window is an analysis scope rather than a proven partition.
INSERT INTO region VALUES
('nor-capture', 'nor', 0, 0x08000000, 'verified length', 'Full NOR capture', 'README.md#acquisition-and-integrity'),
('early-nor-window', 'nor', 0, 0x00b80000, 'analysis window', 'Contains IPL and native diagnostics; exact component boundaries unresolved', 'UART_FEASIBILITY.md'),
('kernel-tail-window', 'nor', 0x07b40000, 0x08000000, 'analysis window', 'Contains the raw kernel and associated data; full image extent unresolved', 'NATIVE_DEPLOYMENT.md');

INSERT INTO finding VALUES
('nor.root', 'NOR memory layout', 'static_bytes', 'raw NOR offset', 0x00b80000,
 'README.md#flash-layout-and-filesystem-evidence', 'Main Cramfs carve and kernel root physical offset agree.', NULL),
('nor.secure', 'NOR memory layout', 'stock_configuration', 'raw NOR offset', 0x07a00000,
 'etc/fstab:16; README.md#flash-layout-and-filesystem-evidence', 'Secondary Cramfs matches the physical location specified for /usr/local/secure.', 'Encryption, verification and live mount policy remain unresolved.'),
('boot.ipl', 'Bootloader stages', 'static_bytes', 'raw NOR offset', 0x00014f10,
 'UART_FEASIBILITY.md#recovered-configuration', 'IPL diagnostic strings occur in early NOR, including a second copy at 0x000e803c.', 'Reset entry, stage boundaries and the IPL-to-kernel handoff remain unmapped.'),
('boot.factory', 'Bootloader stages', 'static_code', 'raw NOR offset', 0x0015cdc4,
 'FOMA_EXTERNAL_CONNECTOR.md#p905i-specific-firmware-and-model-evidence',
 'A factory diagnostic message has an executable cross-reference to a serial/buffer dispatch. One output backend accesses 0xd5110000 in the diagnostic address map.',
 'Entry conditions, caller, pad routing and relationship to kernel UART remain unresolved.'),
('boot.kernel', 'Bootloader stages', 'static_code', 'raw NOR offset', 0x07b401b4,
 'derived/standalone-board-evidence.txt', 'Kernel startup reads CP15 CPU ID and compares the supported processor table.', 'Previous stage and incoming boot parameters remain unverified.'),
('kernel.board', 'Kernel initialization', 'static_code', 'raw NOR offset', 0x07b4d404,
 'derived/standalone-board-evidence.txt', 'UNIPHIER4M machine descriptor points to board fixup 0x07b43fc4 and callback 0x07b44080.', NULL),
('kernel.fixup', 'Kernel initialization', 'static_code', 'raw NOR offset', 0x07b43fc4,
 'UART_FEASIBILITY.md#recovered-configuration', 'Board fixup provides memory and root location; the generated command line has no console= argument.',
 'Final command line and live console binding remain unobserved.'),
('kernel.uart', 'Kernel initialization', 'static_code', 'raw NOR offset', 0x07b44080,
 'UART_FEASIBILITY.md#recovered-configuration', 'Registers line 0, IRQ 20, mapped register address 0xf1110000 and baud base 3000000.',
 'Physical pad, voltage and routed output remain unverified.'),
('kernel.syscall', 'Kernel initialization', 'static_code', 'raw NOR offset', 0x07b532c0,
 'NATIVE_DEPLOYMENT.md#compatibility-with-the-retail-kernel; STOCK_CONSOLE.md#kernel-routing',
 'Legacy ARM SWI dispatch uses 0x900000. Runtime table 0xc000b76c maps to raw NOR 0x07d56024. Slot 11 points to linked wrapper 0xe7b5339c, which branches to 0xe7b57c44.',
 'The stock ELF handler and header acceptance predicates remain unmapped.'),
('kernel.data-copy', 'Kernel initialization', 'static_code', 'raw NOR offset', 0x07b400c0,
 'STOCK_CONSOLE.md#kernel-routing; ghidra-headless/kernel-console-selection.txt',
 'The boot loop copies initialized data from linked 0xe7d528b8 to runtime 0xc0008000 up to exclusive bound 0xc0020960.',
 'Other RAM regions need their own mapping.'),
('kernel.init-console', 'Kernel initialization', 'static_code', 'raw NOR offset', 0x07b4e0e4,
 'STOCK_CONSOLE.md#effective-startup-configuration',
 'Kernel opens /dev/console, duplicates fd 0 twice and defaults to /sbin/init with HOME=/ and TERM=linux. An explicit init override is tried first.',
 'Complete boot arguments and live console-open result were not captured.'),
('kernel.console-open', 'Kernel initialization', 'static_code', 'raw NOR offset', 0x07c17780,
 'STOCK_CONSOLE.md#kernel-routing; ghidra-headless/kernel-console-selection.txt',
 'TTY open matches the console device 5:1, walks the registered console list, and invokes the first non-null device callback at record offset 0x10.',
 'Actual list order and foreground state remain unobserved.'),
('kernel.console-vt', 'Kernel initialization', 'static_code', 'raw NOR offset', 0x07b48dd4,
 'STOCK_CONSOLE.md#kernel-routing; ghidra-headless/kernel-console-selection.txt',
 'VT console record copied to 0xc0012bac has a device callback at 0xe7c273c8 returning major 4 and fixed minor or foreground index plus one.',
 'Live VT and keyboard/display reachability remain unverified.'),
('kernel.console-serial', 'Kernel initialization', 'static_code', 'raw NOR offset', 0x07c29be8,
 'STOCK_CONSOLE.md#kernel-routing; ghidra-headless/kernel-console-selection.txt',
 'Serial printk record copied to 0xc0012e84 has a writer and setup routine but a null device callback. The separately registered serial tty range starts at 4:64.',
 'A live mutation of the descriptor and a path to external UART pins remain unverified.'),
('kernel.banner', 'Kernel initialization', 'static_bytes', 'raw NOR offset', 0x07d375b8,
 'derived/standalone-board-evidence.txt', 'Linux 2.4.20 built with MontaVista GCC 3.3.1-7.0.24.custom.', NULL),
('startup.init', 'Native userspace startup', 'stock_configuration', NULL, NULL,
 'etc/inittab:1-3', 'Runs /etc/rc as sysinit, /etc/mawexec on sysreboot and a respawning login-style /bin/sh.',
 'Which console is selected on the deployed handset and whether it offers owner-accessible input remain open.'),
('startup.busybox', 'Native userspace startup', 'static_bytes', 'BusyBox ELF file offset', 0x5a428,
 'FIRMWARE_DATABASE.md#new-static-checks', 'The Cramfs links /sbin/init and /bin/sh both point to /bin/busybox. Stock BusyBox v0.60.3 contains /etc/inittab, action names and /dev/console.',
 'The link and string evidence leaves the console-selection and shell-execution predicates open.'),
('startup.parser', 'Native userspace startup', 'static_code', 'BusyBox ELF VA', 0x33c34,
 'FIRMWARE_DATABASE.md#new-static-checks', 'The BusyBox action parser calls stock libc fopen on /etc/inittab in mode r. The action-name comparison at 0x33f78 resolves to strcmp and matching entries proceed to 0x339bc.',
 'The parser is statically connected to the stock scheduler through the action record. Live activation remains open.'),
('startup.respawn', 'Native userspace startup', 'static_code', 'BusyBox ELF VA', 0x334b8,
 'ghidra-headless/README.md#busybox-startup-result',
 'The main loop dispatches action 2 (respawn). The scheduler calls the child launcher at 0x32a40 for a matching record with no child PID. The action constructor takes the console buffer at 0x720f4 for an empty terminal field.',
 'Normal stock startup must admit the action, return from sysinit, and open the selected device. Live outcome remains unobserved.'),
('startup.selector', 'Native userspace startup', 'static_code', 'BusyBox ELF VA', 0x3261c,
 'STOCK_CONSOLE.md#userspace-terminal-selection; ghidra-headless/busybox-console-selection.txt',
 'PID 1 closes descriptors 0-2 before the selector. It reads CONSOLE, tests serial then VT ioctls on fd 0, and tries /dev/console, /dev/vc/1, and /dev/null as needed.',
 'Retail boot arguments or an unexpected inherited environment could affect selection.'),
('startup.vt-default', 'Native userspace startup', 'inferred', NULL, NULL,
 'STOCK_CONSOLE.md#assessment-and-next-experiment',
 'Stock pathname and kernel callback evidence favor the foreground VT as the shell tty. No supported external input channel was established.',
 'VT registration and foreground state, handset controls, and any USB or UART routing need independent evidence.'),
('vt.display', 'Native userspace startup', 'static_code', 'Xfbdev ELF VA', 0x49ea0,
 'STOCK_VT.md#normal-display-ownership; ghidra-headless/xfbdev-vt-evidence.txt',
 'MAW executes mawrc2, which starts Xfbdev and the stock X client script. Xfbdev maps fb0 and switches its picked VT into KD_GRAPHICS.',
 'Live VT number and a supported return to the shell text VT remain unobserved.'),
('vt.keypad', 'Kernel initialization', 'static_code', 'raw NOR offset', 0x07b4a928,
 'STOCK_VT.md#keypad-and-terminal-input; ghidra-headless/kernel-vt-keypad.txt',
 'Vendor mob_kbd registers character major 240 matching keynt and keynt2. Its read path dispatches on device minor. MAW accesses keynt.',
 'The ordinary handset key producer feeding a Linux text tty has not been established.'),
('vt.x-input', 'Native userspace startup', 'static_code', 'Xfbdev ELF VA', 0x494f8,
 'STOCK_VT.md#keypad-and-terminal-input; ghidra-headless/xfbdev-vt-evidence.txt',
 'Xfbdev sets K_MEDIUMRAW on its numbered tty, reads encoded key events and passes code and release bit to the X input path.',
 'The connection from vendor keypad events to the X tty or the shell text tty remains unverified.'),
('vt.retail-access', 'Native userspace startup', 'inferred', NULL, NULL,
 'STOCK_VT.md#diagnostic-displays-and-remaining-obstacle',
 'No supported ordinary handset action exposing the BusyBox console was identified in the reviewed startup path or documentation.',
 'Need both a stock transition to visible text VT and a proven ordinary-key path to that VT.'),
('startup.exec', 'Native executable loading and dependencies', 'static_code', 'BusyBox ELF VA', 0x332a0,
 'ghidra-headless/README.md#busybox-startup-result', 'The stock child launcher opens the action terminal, interprets the leading dash, and calls libc execve. The configured path is /bin/sh with login-style argument zero.',
 'Live terminal selection, owner-accessible input, and acceptance of the timestamp probe remain open.'),
('startup.storage', 'Native userspace startup', 'stock_configuration', NULL, NULL,
 'etc/rc:7-39; etc/fstab:2-3,12-16', 'Mounts proc and tmpfs, mounts secure Cramfs, loads XSR/RFS stack, mounts data volumes and calls /home/rc2.',
 'Competing runtime mounts and reachability of temporary storage from outside Linux remain unverified.'),
('startup.rc2', 'Native userspace startup', 'stock_configuration', NULL, NULL,
 'home/rc2:11,34-38,80-82; etc/X11/xinit/xinitrc', 'Sources chkconsole.sh, loads runtime USB and other device modules, starts secure helpers and runs ipploader with ipp.rx. The X init script runs stock wm.',
 'The GUI launcher and ipploader image format/target require further code tracing. The presence of a boot image path does not demonstrate Linux ELF import.'),
('startup.console', 'Native userspace startup', 'stock_configuration', NULL, NULL,
 'etc/init.d/chkconsole.sh:2-8', 'The displayed branch starts logging and configures printk when chkcon exits 65.',
 'No terminal selection or shell admission decision is present in the reviewed script.'),
('startup.qemu-ash', 'Native userspace startup', 'host_qemu', NULL, NULL,
 'STOCK_CONSOLE.md#isolated-execution-check; ghidra-headless/qemu-stock-ash.strace',
 'Stock BusyBox echo and noninteractive ash ran under QEMU arm1136 with the matching vendor loader and libraries in a read-only fixture with socket creation blocked.',
 'Stock PID 1, tty drivers and handset access are outside the test.'),
('usb.ipl', 'USB subsystem', 'static_bytes', 'raw NOR offset', 0x00015e08,
 'DEBUG_USB_RESEARCH.md#firmware-correlation', 'The 224-byte descriptor chain matches the earlier debug capture hash for 0a3c:000d.',
 'Endpoint ownership, normal handoff and authorized service capabilities remain unmapped.'),
('usb.ipl-observed', 'USB subsystem', 'handset_observed', NULL, NULL,
 '../SIDELOADING_RESEARCH.md#modified-cable-02-enumeration-check; DEBUG_USB_RESEARCH.md',
 'Prior battery-out debug USB enumeration and owner-provided raw captures establish existing preservation evidence.',
 'No native process start or supported restore is verified.'),
('usb.mass', 'USB subsystem', 'static_bytes', 'raw NOR offset', 0x0012d5dd,
 'DEBUG_USB_RESEARCH.md#firmware-correlation', 'A different NOR descriptor carries 04da:2144 with mass-storage class.', NULL),
('usb.retail-observed', 'USB subsystem', 'handset_observed', NULL, NULL,
 '../CHECKPOINT.md; ../OBEX_CONNECT_RESULT.md', 'Observed 04da:2143 communications, 04da:2144 microSD block device, and 04da:2145 MTP enumeration. AT and OBEX had live successful exchanges in communications mode.',
 'MTP transactions and a native launch service are unverified.'),
('usb.hotplug', 'USB subsystem', 'static_code', 'udcd.o section-relative', 0x2d60,
 'FOMA_EXTERNAL_CONNECTOR.md#p905i-specific-firmware-and-model-evidence',
 'USBCore_detect_usb calls the PEGA state reader and tests bit 0. Runtime module imports connect to usbd VBUS handling.',
 'Physical connector-to-UART routing and a native command dispatch are unverified.'),
('diag.chkcon', 'Diagnostic and maintenance executables', 'static_bytes', NULL, NULL,
 'NATIVE_DEPLOYMENT.md#deployment-and-programming-evidence', 'chkcon is a stock ELF containing NVM device references.',
 'Trace its read-only decision and identify what the script does with each return class.'),
('diag.wm', 'Diagnostic and maintenance executables', 'static_bytes', NULL, NULL,
 'DEBUG_USB_RESEARCH.md#firmware-correlation', 'debugwm has X11/WM diagnostics; wdt_debug describes watchdog reporting to syslog/stdout.',
 'No authorized remote invocation has been identified.'),
('diag.mtd', 'Diagnostic and maintenance executables', 'static_code', 'mtd_test ELF VA', 0xb890,
 'NATIVE_DEPLOYMENT.md#deployment-and-programming-evidence', 'Device information calls glibc ioctl with 0x80204d01. The executable also contains local flash maintenance operations.',
 'Actual node permissions and flash mapping are unverified. Its NAND help geometry differs from captured OneNAND.'),
('update.pmf', 'Firmware update architecture', 'static_bytes', NULL, NULL,
 'STOCK_FIRMWARE_UPDATE.md#userspace-lifecycle-and-validation; libpmf_eng.so; libpmf_abs_rom.so',
 'PMF updates McAfee scanner data, as shown by mdo.sdb, mdo.xlm, ScanEnable and McAfee identity strings.',
 'The PMF network and signature paths do not establish requirements for the system ADL updater.'),
('update.carrier', 'Firmware update architecture', 'documented', NULL, NULL,
 'NATIVE_DEPLOYMENT.md#deployment-and-programming-evidence', 'Stock carrier updater documents network download, rewrite and reboot.',
 'An offline producer, authenticated service input and recovery procedure remain unverified.'),
('update.ccpu', 'Firmware update architecture', 'stock_configuration', NULL, NULL,
 'home/rc2:34; ELF dependency catalog', 'rc2 loads ccpu_swdl.o and other interprocessor components.',
 'The driver and MAW device paths implement a separate transfer facility. A production ADL package-to-CCPU writer edge remains open.'),
('native.stock', 'Native executable loading and dependencies', 'static_bytes', NULL, NULL,
 'NATIVE_LINUX_CLOCK.md#native-abi-and-toolchain; native ELF dependency catalog',
 'Stock ELF executables use legacy ARM flags and commonly request /lib/ld-linux.so.2, linked to the retained 2.3.2 loader.',
 'Stock binfmt loader acceptance of the standalone probe and availability of an owner-accessible launcher remain untested.'),
('native.libc', 'Native executable loading and dependencies', 'static_code', 'stock libc ELF VA', 0x412b78a0,
 'native-clock-smoke/stock-evidence.md', 'Stock gettimeofday wrapper uses svc 0x90004e.', NULL),
('native.probe', 'Native executable loading and dependencies', 'host_qemu', NULL, NULL,
 'FIRMWARE_DATABASE.md#qemu-smoke-test', 'Checksum-matched freestanding timestamp probe ran on qemu-arm arm1136 and exited zero.',
 'This is host syscall translation. Stock ELF loader, RTC, driver behavior and staging remain open.');

INSERT INTO relation VALUES
('boot.ipl', 'usb.ipl', 'same early NOR range; code ownership unresolved'),
('usb.ipl', 'usb.ipl-observed', 'descriptor matches prior capture'),
('boot.kernel', 'kernel.board', 'processor and machine initialization evidence'),
('kernel.board', 'kernel.fixup', 'callback pointer'),
('kernel.board', 'kernel.uart', 'callback pointer'),
('kernel.fixup', 'nor.root', 'literal address agrees with carve'),
('kernel.data-copy', 'kernel.syscall', 'maps the initialized syscall table'),
('kernel.data-copy', 'kernel.console-vt', 'maps the initialized VT record'),
('kernel.data-copy', 'kernel.console-serial', 'maps the initialized ttyS record'),
('kernel.console-open', 'kernel.console-vt', 'VT provides an eligible tty callback'),
('kernel.init-console', 'startup.init', 'kernel defaults to /sbin/init'),
('startup.init', 'startup.storage', 'sysinit invokes /etc/rc'),
('startup.init', 'startup.busybox', 'stock executable provider and config evidence'),
('startup.busybox', 'startup.parser', 'file string has a parser cross-reference'),
('startup.parser', 'startup.respawn', 'parsed action type 2 reaches stock scheduler via action record'),
('startup.respawn', 'startup.exec', 'scheduler calls child launcher that opens terminal and calls libc'),
('startup.selector', 'startup.respawn', 'selection becomes action terminal for blank field'),
('startup.selector', 'startup.vt-default', 'default pathname and fallback'),
('kernel.console-vt', 'startup.vt-default', 'only demonstrated eligible console callback'),
('startup.vt-default', 'vt.retail-access', 'shell device alone supplies neither keypad route nor display ownership'),
('vt.display', 'vt.x-input', 'X server uses the selected VT for medium-raw keyboard reads'),
('vt.keypad', 'vt.retail-access', 'vendor keypad events are available through character devices; VT producer remains open'),
('startup.storage', 'startup.rc2', 'rc invokes /home/rc2'),
('startup.rc2', 'startup.console', 'sources script'),
('startup.console', 'diag.chkcon', 'executes utility'),
('startup.rc2', 'usb.hotplug', 'declares runtime USB module load'),
('startup.rc2', 'update.ccpu', 'declares CCPU module load'),
('native.libc', 'kernel.syscall', 'instruction matches dispatcher convention'),
('native.probe', 'native.libc', 'uses matching legacy gettimeofday instruction');

INSERT INTO finding_assessment VALUES
('kernel.data-copy', 'high', 'Ghidra and GNU decode the same boot loop and source/destination literals.'),
('kernel.syscall', 'high', 'SWI dispatcher, startup data-copy range and slot-11 wrapper checked directly.'),
('kernel.init-console', 'high', 'The open and init callsites and copied default environment match.'),
('kernel.console-open', 'high', 'Ghidra and GNU show the 5:1 match, list traversal and indirect call.'),
('kernel.console-vt', 'high', 'Registration argument, copied descriptor and callback code agree.'),
('kernel.console-serial', 'high', 'Registration argument and copied ttyS record show a zero initial device field.'),
('startup.respawn', 'high', 'Raw script and BusyBox action table, constructor and dispatch agree.'),
('startup.selector', 'high', 'Cross-checked libc calls, path literals, fallback branches and fd close sequence.'),
('startup.vt-default', 'moderate', 'Static defaults favor VT. No retail foreground state or physical I/O was captured.'),
('vt.display', 'high', 'MAW system target, scripts and Xfbdev framebuffer and VT call sites agree.'),
('vt.keypad', 'high', 'Root inode device numbers match the raw NOR registration and read dispatch.'),
('vt.x-input', 'high', 'GNU and Ghidra agree on ioctl, fd slot and read call.'),
('vt.retail-access', 'moderate', 'Bounded firmware trace and manual review leave the display and key handoff unresolved.'),
('startup.qemu-ash', 'high', 'Observed both bounded applet runs exit zero in the isolated host fixture.');

INSERT INTO work_item VALUES
('init-chain', 1, 'vt.retail-access', 'Does a stock retail action restore the text VT and route ordinary keys to it?',
 'Resume only with an actionable in-scope lead from the stock VT-switch caller or keypad producer.',
 'Verified normal-mode display and keypad access to the same shell tty.'),
('elf-handler', 2, 'kernel.syscall', 'Which stock kernel binary handler accepts native ELF?',
 'Follow the mapped slot-11 wrapper to execve and the ELF handler; compare with the static probe ELF header.',
 'A resolved dispatch pointer, registered handler and specific header predicates.'),
('ipl-handoff', 4, 'boot.ipl', 'Which NOR code passes control to the Linux entry?',
 'Map executable windows and follow the stock boot image selection and transfer references.',
 'A verified boot-chain edge with source, target and load-address evidence.'),
('usb-dispatch', 5, 'usb.hotplug', 'Do recovered runtime USB handlers ever call a stock process launcher?',
 'Trace module callbacks and user-daemon consumers from supported interfaces, using the old captures as correlation only.',
 'A reachable stock handler and its prerequisites, or bounded coverage specifying which handlers were traced.');

INSERT INTO finding VALUES
('maw.startup', 'Native graphical applications', 'static_code', 'maw ELF VA', 0xccec,
 'MAW_NATIVE_APPS.md#startup-and-dependencies; /etc/mawexec; mawrc; mawrc2; xinitrc',
 'MAW invokes service and graphics scripts. xinit launches Xfbdev and its client script executes WM.',
 'The reduced standby script and actual boot-time state were not exercised.'),
('maw.selector', 'Native graphical applications', 'static_code', 'wm ELF VA', 0x351e8,
 'MAW_NATIVE_APPS.md#startup-and-dependencies; libmaw.so:0x419aa42c',
 'WM gets its mode via libmaw from shared memory offset 0x70 and retries with table mode 5 after parser failure.',
 'Writer and retail runtime value for the shared mode field are unverified.'),
('maw.tables', 'Native graphical applications', 'static_code', 'wm ELF VA', 0x32c58,
 'ghidra-headless/wm-native-app-evidence.txt; etc/fstab; Cramfs home/etc symlink',
 'WM stats /home/etc/wm_<mode>.cnf on internal RFS and on stat failure tries /usr/local/etc/wm/wm_<mode>.cnf in NOR.',
 'No override is listed in the incomplete internal reconstruction. No stock provisioning path is established.'),
('maw.records', 'Native graphical applications', 'stock_configuration', NULL, NULL,
 'derived/maw-analysis/SHA256SUMS; native_config; native_app; wm:0x32d10',
 'The mode-5 NOR file has 81 active five-field rows, 80 internal executable paths and one placeholder. Mode 0 has comments and mode 1 is empty.',
 'Mode-5 resource 0x098a and full runtime acceptance have not been verified.'),
('maw.launch', 'Native graphical applications', 'static_code', 'wm ELF VA', 0x31654,
 'ghidra-headless/wm-native-app-evidence.txt; MAW_NATIVE_APPS.md#lifecycle-and-ipc',
 'WM passes the record path at offset 0x70 to a fork/execl launcher, tracks the PID, reaps children and implements conditional termination.',
 'Representative APC request layout and full state transitions remain unresolved.'),
('maw.ipc', 'Native graphical applications', 'static_code', 'libmsb.so ELF VA', 0x4193c220,
 'ghidra-headless/libmsb-native-app-evidence.txt; wm:0x32928; libapc.so',
 'MSB implements local Unix datagrams. WM calls recvfrom and stock applications link lifecycle client libraries.',
 'Public development interface, sender admission and exact message layouts are unverified.'),
('maw.card', 'Native graphical applications', 'inferred', NULL, NULL,
 'MAW_NATIVE_APPS.md#removable-storage-and-deployment-candidates; native_app ID 1800',
 'A built-in native client supports the card-facing application path. Traced WM registration reads internal files.',
 'No stock removable-code or MAW resource loader was identified in the paths examined.'),
('maw.media', 'Native graphical applications', 'static_bytes', NULL, NULL,
 'usr/local/etc/av_plugin/AvpiPluginDatabase.txt; NOR listing',
 'The stock media plugin registry lists bundled library names and factories.',
 'The actual media loader and any external source remain unverified.'),
('maw.qemu', 'Native graphical applications', 'host_qemu', NULL, NULL,
 'derived/maw-analysis/qemu-status.txt; MAW_NATIVE_APPS.md#host-qemu-result',
 'Stock loader --verify and --list succeed for MAW and WM on QEMU arm1136 using libraries from both NOR Cramfs images.',
 'Only loader inspection ran. Vendor startup, actual register and launch behavior, and device I/O remain untested.');

INSERT INTO relation VALUES
('maw.startup', 'vt.display', 'graphics script starts Xfbdev'),
('maw.selector', 'maw.tables', 'runtime mode determines table number'),
('maw.tables', 'maw.records', 'NOR supplies the preserved fallback table'),
('maw.records', 'maw.launch', 'copied path at record offset 0x70 supplies launcher argument'),
('maw.ipc', 'maw.launch', 'local lifecycle transport and supervised processes'),
('maw.records', 'maw.card', 'internal executable is registered for the card-facing client'),
('maw.startup', 'maw.qemu', 'stock executable dependency inspection');

INSERT INTO finding_assessment VALUES
('maw.startup', 'high', 'Stock scripts, MAW libc GOT and executable string references agree.'),
('maw.selector', 'high', 'GNU cross-check resolves the prelinked libmaw provider and shared memory calls.'),
('maw.tables', 'high', 'Ghidra, GNU and literal GOT targets agree with the stock symlink and mount.'),
('maw.records', 'high', 'Recovered byte counts and checksums, schema comments and parser checks agree.'),
('maw.launch', 'high', 'Record field load, libc fork/execl/waitpid targets and PID accesses cross-check.'),
('maw.ipc', 'high', 'Socket arguments and local send and receive calls verified statically.'),
('maw.card', 'moderate', 'Fixed internal paths cover WM registration. Broader card consumers were sampled.'),
('maw.media', 'high', 'Manifest and referenced library filenames survive in the primary Cramfs.'),
('maw.qemu', 'high', 'Four successful exit statuses and loader traces are retained.');

UPDATE work_item SET priority = 6 WHERE id = 'init-chain';
INSERT INTO finding VALUES
('maw.mode5-qemu', 'Native graphical applications', 'host_qemu', 'wm ELF VA', 0x32c58,
 'derived/maw-parser/replay-summary.txt; MAW_NATIVE_APPS.md#isolated-mode-5-parser-test',
 'The original mode-5 table registers 86 process slots and stock ID 1800 at either path. With both paths present, the internal table wins.',
 'The fixture calls only the parser after library initialization. Child launch, the full retail resource environment and handset deployment were outside the test.'),
('maw.mode5-resource', 'Native graphical applications', 'host_qemu', 'libres.so ELF VA', 0x4160536c,
 'ghidra-headless/wm-parser-mode5-evidence.txt; derived/maw-parser/home.trace',
 'Resource 0x098a receives operations 1, 0, 0. The wrapper returns zero to WM each time, while all three underlying provider paths reach the -17 range failure.',
 'Resource contents, persistence and behavior after a retail boot are unverified.'),
('maw.home-seed', 'Native graphical applications', 'stock_configuration', NULL, NULL,
 'etc/rc:25-37; etc/init.d/nand.sh:65-67; MAW_NATIVE_APPS.md#internal-table-provenance',
 'Stock nand.sh creates /mnt/data/home/etc and copies wresolv.cnf into it on creation. It contains no copy of the WM table.',
 'No stock producer of the WM table was identified.'),
('maw.home-recovery', 'Native graphical applications', 'static_bytes', NULL, NULL,
 'derived/xsr2-0b-bpb-padded.img.listing.txt; layout.json; MAW_NATIVE_APPS.md#internal-table-provenance',
 'Recovered OneNAND lists wresolv.cnf, cyclog.cnf and debugwm.dat under home/etc. No WM table is listed in the retained OneNAND filesystems.',
 'Missing sectors and inconsistent FAT mirrors limit negative conclusions.'),
('maw.debugwm-dat', 'Native graphical applications', 'static_code', 'debugwm ELF VA', 0xb014,
 'MAW_NATIVE_APPS.md#internal-table-provenance; derived/maw-parser/maintenance-inputs.sha256',
 'debugwm attempts to populate /home/etc/debugwm.dat with a symlink to its NOR default when the initial read-only open fails.',
 'This is a diagnostic data path. Its trace supplies no producer for wm_<mode>.cnf.'),
('maw.table-update', 'Native graphical applications', 'static_bytes', NULL, NULL,
 'MAW_NATIVE_APPS.md#internal-table-provenance; derived/maw-parser/maintenance-inputs.sha256',
 'The audited PMF update binaries and ipploader have no direct home/etc or WM table path references.',
 'Carrier payload contents and derived destinations remain open. No service, update, regional or ordinary-management producer for the WM table is verified.');

INSERT INTO relation VALUES
('maw.mode5-qemu', 'maw.tables', 'the same stock parser exercised with read-only copies of the NOR table'),
('maw.mode5-qemu', 'maw.mode5-resource', 'registration followed the resource call sequence'),
('maw.home-seed', 'maw.home-recovery', 'storage initialization and the recovered directory agree'),
('maw.debugwm-dat', 'maw.home-recovery', 'diagnostic utility references an adjacent recovered file'),
('maw.home-recovery', 'maw.tables', 'no alternate table appears in the recovered directory coverage'),
('maw.table-update', 'maw.tables', 'candidate source of a preferred internal table under investigation');

INSERT INTO finding_assessment VALUES
('maw.mode5-qemu', 'high', 'Three isolated runs agree on selection, parser return, count and record fields. The exact input and checked replay are preserved.'),
('maw.mode5-resource', 'high', 'QEMU register traces show the resource ID and returns. Thumb GNU and Ghidra cross-check the two layers.'),
('maw.home-seed', 'high', 'Stock script gives the directory and exact source copied into it.'),
('maw.home-recovery', 'moderate', 'Two listing variants agree, but their common reconstruction is incomplete.'),
('maw.debugwm-dat', 'high', 'Both paths and the prelinked symlink callsite are independently resolved.'),
('maw.table-update', 'moderate', 'Negative literal checks on a bounded set of stock programs provide no package-level coverage.');

INSERT INTO finding VALUES
('update.adl-client', 'Firmware update architecture', 'static_code', 'adl_app ELF VA', 0x2d816,
 'STOCK_FIRMWARE_UPDATE.md#userspace-lifecycle-and-validation; ghidra-headless/stock-update-adl_app.txt',
 'WM IDs 4000 and 6900 register adl_app and adlbl. The ADL client links HTTP/SSL and calls libairm stage finalization and readback.',
 'Exact callback and package authentication policy remain open.'),
('update.stage', 'Firmware update architecture', 'static_code', 'libairm.so ELF VA', 0x46f7403c,
 'STOCK_FIRMWARE_UPDATE.md#package-and-storage; ghidra-headless/stock-update-libairm.so.txt',
 'The ADL library uses pwrite and pread on /dev/bml0/1. Staging bounds and erase geometry agree with OneNAND XSR partition 0x08.',
 'Live BML bad-block translation and the production package payload have not been verified.'),
('update.stage-check', 'Firmware update architecture', 'static_code', 'libairm.so ELF VA', 0x46f73e88,
 'STOCK_FIRMWARE_UPDATE.md#package-and-storage; GNU Thumb prelinked call trace',
 'The readback validator checks the AIRDELTA stage record, payload length, and accumulated 16-bit checksum.',
 'These checks establish stage integrity. Cryptographic production package validation remains unresolved.'),
('update.reboot', 'Firmware update architecture', 'static_code', 'maw ELF VA', 0x0ebe4,
 'STOCK_FIRMWARE_UPDATE.md#userspace-lifecycle-and-validation; ghidra-headless/stock-update-maw.txt',
 'OMFN submits DELTA_RW through libmaw and mtdnvm0. MAW has an update-specific reboot branch using adlrbt.',
 'The exact ADL request edge and kernel-side adlrbt handler remain open.'),
('update.boot-delta', 'Firmware update architecture', 'static_code', 'raw NOR offset', 0xd8484,
 'STOCK_FIRMWARE_UPDATE.md#package-and-storage; ghidra-headless/stock-update-nor.txt',
 'The second NOR stage selects AIRDELTA-family modes, builds a section table and processes bounded delta records with a decompression path.',
 'Full package section-to-physical-target mapping is not established.'),
('update.journal', 'Firmware update architecture', 'static_code', 'raw NOR offset', 0xd89c4,
 'STOCK_FIRMWARE_UPDATE.md#flash-management-and-recovery; ghidra-headless/stock-update-nor.txt',
 'Boot code reads and checks two OneNAND journal blocks, selects a valid sequence and has cleanup and NOR media-status paths.',
 'Retail behavior following power loss, rollback and the authorized service recovery path remain unverified.'),
('update.qemu-sum', 'Firmware update architecture', 'host_qemu', 'raw NOR offset', 0xd8c38,
 'STOCK_FIRMWARE_UPDATE.md#isolated-qemu-result; derived/stock-update/SHA256SUMS',
 'The isolated stock 508-byte journal sum helper returned 0xffffff81 for a captured erased sector, matching the independent host calculation.',
 'Only the calculation ran. Package admission, drivers and writes were outside the fixture.'),
('update.offline', 'Firmware update architecture', 'inferred', NULL, NULL,
 'STOCK_FIRMWARE_UPDATE.md#offline-source-assessment',
 'Internal BML staging allows continuation after reboot. The traced path does not expose a supported operator-selected offline input.',
 'An exact-model service or ADL payload and its stock consumer are needed to assess another authorized source.');

INSERT INTO relation VALUES
('update.carrier', 'update.adl-client', 'the native ADL client corroborates the documented carrier workflow'),
('update.adl-client', 'update.stage', 'client finalizer and validator enter libairm'),
('update.stage', 'update.stage-check', 'staged blocks are read back'),
('update.stage', 'update.boot-delta', 'internal stage is consumed by early NOR mode processing'),
('update.reboot', 'update.boot-delta', 'update-mode reboot bridges Linux and early NOR; kernel handler open'),
('update.boot-delta', 'update.journal', 'pre-Linux update state and cleanup'),
('update.qemu-sum', 'update.journal', 'isolated verification of the journal calculation'),
('update.stage', 'update.offline', 'internal staging supplies no established external input');

INSERT INTO finding_assessment VALUES
('update.pmf', 'high', 'Independent product labels and scanner configuration identify the subsystem.'),
('update.adl-client', 'high', 'WM rows, dependency metadata and two prelinked callsites agree.'),
('update.stage', 'high', 'Path pointers, libc GOT targets and bounds agree with XSR inventory.'),
('update.stage-check', 'high', 'GNU Thumb resolves the tag and readback compare.'),
('update.reboot', 'high', 'Stock flag and reboot callsites resolve in GNU and Ghidra.'),
('update.boot-delta', 'high', 'Raw ARM calls and shared tag literals agree across NOR address views.'),
('update.journal', 'high', 'Sequence and media operations are visible in the recovered code.'),
('update.qemu-sum', 'high', 'Preserved trace and independently checked output.'),
('update.offline', 'moderate', 'Negative conclusion is bounded to the traced carrier client and internal boot path.');

INSERT INTO work_item VALUES
('adl-package', 1, 'update.boot-delta', 'What section destinations and authentication are required by a genuine P905i update package?',
 'Use only an intact model-matched ADL or service package if one becomes available, and correlate its manifest and stock consumer offline.',
 'A verified compatibility and validation path plus section-to-media mapping, without applying the package.');

INSERT INTO finding VALUES
('usb.udc', 'USB subsystem', 'static_code', 'udcd.o section-relative', 0x1794,
 'STOCK_USB_ARCHITECTURE.md#linux-controller-and-switching; ghidra-headless/stock-usb-udcd.o.txt',
 'Stock USBCore hardware and IRQ layer invokes usbd_receive_setup at the control endpoint.',
 'No host controller role is established from this path.'),
('usb.nodes', 'USB subsystem', 'static_code', 'usbd.o section-relative', 0x3184,
 'STOCK_USB_ARCHITECTURE.md#linux-controller-and-switching; ghidra-headless/stock-usb-usbd.o.txt',
 'USBD registers UDC and UDAM adapters and switches node personalities. MAW and ELIB use privileged local character nodes.',
 'The exact retail UI-to-mode-switch callback was not isolated for all modes.'),
('usb.descriptors', 'USB subsystem', 'static_bytes', 'usbd.o .rodata offset', 0x11,
 'derived/stock-usb/descriptors.json; STOCK_USB_ARCHITECTURE.md#descriptor-inventory',
 'Seven descriptors sets include three Linux templates and four early NOR tables. The Linux communications device and configuration match the saved capture byte-for-byte.',
 'Pre-Linux 04da:2143 and 04da:2144 table selection has not been observed.'),
('usb.mcpc', 'USB subsystem', 'static_code', 'mcpc.o section-relative', 0x408c,
 'STOCK_USB_ARCHITECTURE.md#capability-matrix; ghidra-headless/stock-usb-mcpc.o.txt',
 'MCPC routes per-pipe FOMA link and activation requests to modem, OBEX, AT and OMF function records.',
 'The endpoint layout alone does not prove service admission.'),
('usb.modem-at', 'USB subsystem', 'static_code', 'atint ELF VA', 0x30310,
 'STOCK_USB_ARCHITECTURE.md#capability-matrix; udlfmdm.o; udlfat.o',
 'ATINT references both modem and Command Port nodes. The packet-modem driver attaches an IMC channel and has payload send and receive callbacks.',
 'No reverse host-network or filesystem service was established from this mapping.'),
('usb.obex-service', 'USB subsystem', 'static_code', 'wmui_memo ELF VA', 0xc494,
 'STOCK_USB_ARCHITECTURE.md#capability-matrix; ../DATALINK_PROFILE_TRACE.md',
 'Stock wmui_memo opens udlfobex and links libobex and libpctclt. Supported authenticated host software synchronizes model-specific object categories.',
 'Exact process and category handoff remains partial. No general internal file mount or native installation is established.'),
('usb.omf-service', 'USB subsystem', 'static_code', 'omtr ELF VA', 0xa13c,
 'STOCK_USB_ARCHITECTURE.md#capability-matrix; ghidra-headless/stock-usb-omtr.txt',
 'MCPC registers the OMF alternate service and OMTR opens the matching character node. Local diagnostic and authentication helpers are present.',
 'No supported retail host client, authenticated capability list, or direct storage/launch contract was verified.'),
('usb.mass-service', 'USB subsystem', 'static_code', 'elib ELF VA', 0xde730,
 'STOCK_USB_ARCHITECTURE.md#capability-matrix; ../IAPPLI_MOVE_20261127.md',
 'ELIB opens udlfmass and the SD character devices. Prior handset USB mass-storage access exposes the removable user volume.',
 'No internal BML or RFS LUN is evidenced.'),
('usb.mtp-service', 'USB subsystem', 'static_code', 'libwmp_mdl.so ELF VA', 0x44e2bc4c,
 'STOCK_USB_ARCHITECTURE.md#mtp-storage-policy; mtpa; libwmp_mdl.so',
 'MTP media service opens udlfmtp, publishes storage1 false and storage2 true at initialization, and configures the latter with the microSD media path.',
 'Host-visible storage IDs and any later state change remain unverified.'),
('usb.native-deploy', 'USB subsystem', 'inferred', NULL, NULL,
 'STOCK_USB_ARCHITECTURE.md#native-development-and-configuration',
 'Authenticated object synchronization and media transfer are distinct from developer execution and arbitrary host configuration deployment.',
 'No documented stock native developer transport, internal volume export, or supported maintenance client was identified in the mapped paths.');

INSERT INTO relation VALUES
('usb.udc', 'usb.nodes', 'device core supplies endpoint and event callbacks'),
('usb.nodes', 'usb.descriptors', 'active personality supplies descriptors'),
('usb.descriptors', 'usb.mcpc', 'communications interface groups and dispatch'),
('usb.mcpc', 'usb.modem-at', 'separate registered communication functions'),
('usb.mcpc', 'usb.obex-service', 'registered OBEX function'),
('usb.mcpc', 'usb.omf-service', 'alternate vendor function on shared pipe groups'),
('usb.nodes', 'usb.mass-service', 'distinct mass-storage personality'),
('usb.nodes', 'usb.mtp-service', 'distinct MTP personality'),
('usb.omf-service', 'usb.native-deploy', 'no supported external service contract verified'),
('usb.mtp-service', 'usb.native-deploy', 'stock media object namespace is scoped');

INSERT INTO finding_assessment VALUES
('usb.udc', 'high', 'GNU relocations and Ghidra show the hardware and setup handoff.'),
('usb.nodes', 'high', 'Module functions and local character-device calls agree.'),
('usb.descriptors', 'high', 'Strict parsing and exact comparison to preserved usbmon data.'),
('usb.mcpc', 'high', 'Function records and request dispatch match native modules and observed descriptor groups.'),
('usb.modem-at', 'high', 'Firmware paths and earlier live AT replies agree.'),
('usb.obex-service', 'high', 'Literal, ELF relocation and direct open corroborate the stock transport consumer.'),
('usb.omf-service', 'high', 'Module registration and prelinked OMTR open are resolved. External access remains open.'),
('usb.mass-service', 'high', 'Native initialization and prior card mount agree.'),
('usb.mtp-service', 'high', 'Path and property GOT references match fixed state values.'),
('usb.native-deploy', 'moderate', 'Bounded evidence across stock personalities and retained tools.');

DELETE FROM work_item WHERE id = 'usb-dispatch';
UPDATE work_item SET priority = 20, offline_test = 'Suspended pending an intact, model-matched package. ' || offline_test WHERE id = 'adl-package';
INSERT INTO work_item VALUES
('mtp-storage-observation', 1, 'usb.mtp-service', 'Which storage IDs does retail MTP advertise across a no-card control?',
 'Prepare offline from the existing MTP implementation and later, only during a separate handset session, issue GetDeviceInfo and GetStorageIDs with and without the test card. Stop before object retrieval.',
 'One bounded comparison of storage ID presence and response codes, with serial strings kept local.');

INSERT INTO finding VALUES
('flash.nor-program', 'Flash programming and recovery', 'static_code', 'raw NOR offset', 0xc4700,
 'FLASH_PROGRAMMING_RECOVERY.md#implemented-flash-paths',
 'The early NOR status caller uses sector erase and halfword program backends with status polling and readback.',
 'Physical sector map, exact NOR chip ID, and an authorized IPL host dispatch edge remain unverified.'),
('flash.onenand-backend', 'Flash programming and recovery', 'static_code', 'xsr.o section-relative', 0x1f04c,
 'FLASH_PROGRAMMING_RECOVERY.md#implemented-flash-paths',
 'PAM installs OneNAND erase, program, copyback, lock and verification callbacks. The stock Linux driver uses standard word-spaced OneNAND registers.',
 'Exact live chip identity and lock state remain open.'),
('flash.bml-protection', 'Flash programming and recovery', 'static_code', 'xsr.o section-relative', 0x73bc,
 'FLASH_PROGRAMMING_RECOVERY.md#implemented-flash-paths',
 'BML write and erase check the read-only partition attribute. BBM handles replacement and the driver has separate main and spare ECC helpers.',
 'The complete active BML remap table and captured ECC interpretation are unverified.'),
('flash.reservoir', 'Flash programming and recovery', 'static_bytes', 'raw OneNAND offset', 0x0fa80000,
 'FLASH_PROGRAMMING_RECOVERY.md#recovery-prerequisites-and-offline-checks',
 'Both stock reservoir signatures occur in the captured tail, each in adjacent 512-byte sectors. The two XSRPARTI sectors match byte-for-byte.',
 'Old and active generations have not been resolved against the stock validation logic.'),
('flash.provisioning', 'Flash programming and recovery', 'stock_configuration', NULL, NULL,
 'FLASH_PROGRAMMING_RECOVERY.md#implemented-flash-paths; home/onenand_init.sh',
 'A local stock script sets the BML partition table, then performs STL and RFS provisioning.',
 'An authorized retail trigger or host-client route remains unidentified.');

INSERT INTO relation VALUES
('update.journal', 'flash.nor-program', 'stock status update invokes NOR erase, program and readback'),
('flash.bml-protection', 'flash.onenand-backend', 'logical partition checks precede low-level operations'),
('flash.bml-protection', 'flash.reservoir', 'reservoir scanner signatures match captured media'),
('flash.provisioning', 'flash.onenand-backend', 'local block devices use Samsung XSR'),
('usb.ipl-observed', 'flash.nor-program', 'same captured NOR, no verified authorized USB dispatch edge');

INSERT INTO finding_assessment VALUES
('flash.nor-program', 'high', 'Direct ARM branches, hardware stores and readback in the captured NOR.'),
('flash.onenand-backend', 'high', 'ELF relocations identify callbacks and the register model matches independent Linux headers.'),
('flash.bml-protection', 'high', 'ARM checks and relocations point to the stock lock, remap and ECC routines.'),
('flash.reservoir', 'high', 'Aligned scan and byte comparison of the preserved OneNAND image.'),
('flash.provisioning', 'high', 'Recovered shell script and stock block-device mount table.');

UPDATE work_item SET priority = 30, offline_test = 'Deferred. ' || offline_test WHERE id = 'mtp-storage-observation';
INSERT INTO work_item VALUES
('flash-reservoir-replay', 1, 'flash.reservoir',
 'Can stock reservoir selection and remap parsing be reproduced offline?',
 'Replay the stock metadata reads against a disposable tail fixture and compare with captured OOB and synthetic invalid, stale or duplicated records.',
 'Independently corroborated selection and remap pairs with explicit limits on ECC interpretation and coverage.');

INSERT INTO finding VALUES
('flash.ipl-usb-fixed-write', 'Flash programming and recovery', 'static_code', 'raw NOR offset', 0xdd94,
 'IPL_FLASH_DEPLOYMENT.md#stock-ipl-receive-and-programming',
 'The stock IPL USB decoder and service dispatcher reach a firmware-selected fixed NOR sector rewrite via 0xe328.',
 'Host admission, availability in retail service states and host-selected image programming remain unverified.'),
('flash.ipl-execution-context', 'Flash programming and recovery', 'static_code', 'raw NOR offset', 0x63b4,
 'IPL_FLASH_DEPLOYMENT.md#execution-environment',
 'IPL establishes privileged CPU and board state and mode stacks before entering the USB service environment.',
 'The detailed flash bank execution mapping and recovery behavior remain open.'),
('flash.boot-onenand', 'Flash programming and recovery', 'static_code', 'raw NOR offset', 0xc6714,
 'IPL_FLASH_DEPLOYMENT.md#execution-environment',
 'The boot stage initializes a OneNAND media context independently of Linux and uses linked program and erase routines for its journal.',
 'The authorized mapping from a host session and bootable payload to this backend remains unresolved.'),
('flash.reservoir-selection-qemu', 'Flash programming and recovery', 'host_qemu', 'xsr.o section-relative', 0x2124,
 'IPL_FLASH_DEPLOYMENT.md#bounded-host-replay; derived/reservoir-selection.py',
 'Stock selector instructions chose blocks 2004 and 2047 for the captured headers. Synthetic equal, newer, bad-block and invalid-header cases matched expectations.',
 'Media reads and ECC were mocked. Remap reconstruction remains open.');

INSERT INTO relation VALUES
('flash.ipl-execution-context', 'flash.ipl-usb-fixed-write', 'board and CPU setup precede USB service dispatch'),
('flash.ipl-usb-fixed-write', 'flash.nor-program', 'separate first and second-stage NOR programmer sites'),
('update.journal', 'flash.boot-onenand', 'boot journal invokes independent OneNAND media backend'),
('flash.reservoir', 'flash.reservoir-selection-qemu', 'captured headers used as bounded emulation inputs');

INSERT INTO finding_assessment VALUES
('flash.ipl-usb-fixed-write', 'high', 'Direct ARM call chain and flash stores establish the fixed operation. Admission remains unresolved.'),
('flash.ipl-execution-context', 'high', 'The reset-vector path reaches CP15, board-register and stack setup.'),
('flash.boot-onenand', 'high', 'Boot journal setup and direct media wrapper calls converge on the linked backend.'),
('flash.reservoir-selection-qemu', 'high', 'Bounded QEMU fixture replays stock selector instructions with explicit callback substitutions.');

UPDATE work_item SET priority = 25,
    offline_test = 'Stock selection passed with mocked reads. Defer deeper media and ECC validation until a deployment route needs it.'
WHERE id = 'flash-reservoir-replay';
INSERT INTO work_item VALUES
('ipl-authorized-programming', 1, 'flash.ipl-usb-fixed-write',
 'Does the stock IPL have an authorized host path from USB session to image programming?',
 'Trace the stock session-state producer, capability checks and the permitted target and payload policy without modifying admission.',
 'Evidence of a legitimate service transition and a firmware-defined target and payload mapping.');

INSERT INTO finding VALUES
('flash.ipl-test-marker', 'Flash programming and recovery', 'static_code', 'raw NOR offset', 0xe328,
 'IPL_SERVICE_LIFECYCLE.md#fixed-nor-rewrite',
 'The fixed sector rewrite sets a marker used and cleared on next boot. The consumer selects TESTMODE and enters a resident NOR stage.',
 'The downstream TESTMODE feature set and alternate recovery for a damaged marker sector remain unverified.'),
('flash.ipl-admission', 'Flash programming and recovery', 'static_code', 'raw NOR offset', 0xd5fc,
 'IPL_SERVICE_LIFECYCLE.md#service-entry-and-admission',
 'Reset-time board gating and controller initialization precede a restricted service state. Successful stock response validation opens the operation dispatcher.',
 'Authorized host client and credential provenance remain unknown.'),
('flash.ipl-host-ram', 'Flash programming and recovery', 'static_code', 'raw NOR offset', 0xde80,
 'IPL_SERVICE_LIFECYCLE.md#host-bytes-persistent-writes-and-recovery',
 'The admitted transfer handler checks address range and length alignment, then copies received data to RAM. A separate admitted branch hands off to a RAM stage.',
 'No verified persistent image writer or authorized service-stage payload was supplied by this trace.'),
('flash.ipl-delta-input', 'Flash programming and recovery', 'static_code', 'raw NOR offset', 0xdb6c,
 'IPL_SERVICE_LIFECYCLE.md#resident-usb-programming-path; ghidra-headless/ipl-host-to-flash.txt',
 'The admitted IPLDELTA request enters the resident NOR updater in mode 2. The resident USB service fills the patch buffer and passes its records to the NOR writer. Mode 0 loads carrier staging from internal OneNAND.',
 'No authorized P905i host client or reference session and no known accepted service delta are available. Image authenticity policy and prototype 001 package eligibility remain unverified.');

INSERT INTO relation VALUES
('flash.ipl-admission', 'flash.ipl-test-marker', 'closed dispatcher gate precedes the maintenance operation'),
('flash.ipl-usb-fixed-write', 'flash.ipl-test-marker', 'same operation with purpose established by the next boot consumer'),
('flash.ipl-admission', 'flash.ipl-host-ram', 'admitted dispatcher accepts volatile transfer'),
('flash.ipl-admission', 'flash.ipl-delta-input', 'admitted dispatcher contains the separate resident updater handoff'),
('flash.ipl-delta-input', 'flash.boot-onenand', 'resident stage shares OneNAND journal handling with the carrier mode; IPLDELTA uses a separate USB payload source');

INSERT INTO finding_assessment VALUES
('flash.ipl-test-marker', 'high', 'Same NOR word at the producer and consumer with direct TESTMODE handoff.'),
('flash.ipl-admission', 'high', 'Direct state initialization, verifier branch and gate write.'),
('flash.ipl-host-ram', 'high', 'Direct USB buffer to bounded RAM copy and separate handoff.'),
('flash.ipl-delta-input', 'high', 'Stock mailbox literals, resident USB FIFO and buffer stores, same-buffer consumers, and direct NOR call targets agree.');

UPDATE finding SET unresolved = 'Purpose resolved as a test-mode marker. Host-selected persistent image programming remains unverified.'
WHERE id = 'flash.ipl-usb-fixed-write';
UPDATE work_item SET finding_id = 'flash.ipl-delta-input',
    question = 'Which authorized P905i service client or reference session and accepted service delta can validate the recovered IPLDELTA route?',
    offline_test = 'When the matching artifacts are available, replay stock admission and inspect accepted package structure, base-version requirements and permitted targets with the existing fixtures.',
    success_evidence = 'A legitimate session and matching package processed by stock code from USB receipt through the programming decision.'
WHERE id = 'ipl-authorized-programming';

UPDATE finding SET
    result = 'The one-shot NOR marker selects TESTMODE. The resident NOR continuation calls the stock Linux entry with the boot mailbox set.',
    unresolved = 'Availability of the guarded diagnostic services and recovery for a damaged marker sector remain unverified.'
WHERE id = 'flash.ipl-test-marker';

UPDATE finding SET
    result = 'The admitted transfer handler checks destination and length and copies received data to RAM. The recorded transfer state selects a fixed execution entry.',
    unresolved = 'A hard rejection on validation errors, the stock payload contract and an authorized host workflow remain unverified.'
WHERE id = 'flash.ipl-host-ram';

UPDATE finding_assessment
SET basis = 'Direct USB buffer to RAM copy and a shared flag between transfer and the execution handoff.'
WHERE finding_id = 'flash.ipl-host-ram';

INSERT INTO finding VALUES
('flash.ipl-testmode-kernel', 'Flash programming and recovery', 'static_code', 'raw NOR offset', 0x07b47ec4,
 'IPL_TESTMODE_RAM.md#resident-testmode; ghidra-headless/ipl-testmode-kernel.txt',
 'Stock Linux board initialization recognizes the IPL mailbox and records TESTMODE as mode 1. The LCD module independently consumes the mailbox and changes its display power-on behavior.',
 'Runtime display behavior and other board-mode consumers remain unverified.'),
('flash.ipl-testmode-maw', 'Flash programming and recovery', 'static_code', 'ELF virtual address', 0xd050,
 'IPL_TESTMODE_RAM.md#resident-testmode; ghidra-headless/ipl-testmode-maw.txt',
 'MAW reads TESTMODE as mode 1 and sends a distinct internal startup status.',
 'No direct chain from the boot status to starting the serial console was established.'),
('flash.ipl-maw-serial-test', 'Flash programming and recovery', 'static_code', 'ELF virtual address', 0x133c8,
 'IPL_TESTMODE_RAM.md#resident-testmode; ghidra-headless/ipl-testmode-maw.txt',
 'MAW has an event-dispatched serial shell path guarded by TM_CheckConsoleState over an AF_UNIX stream. Its child arguments specify stock agetty and ttyS0 at 115200.',
 'The service owner, authorized use conditions and external hardware routing remain unverified.'),
('flash.ipl-ram-handoff', 'Flash programming and recovery', 'static_code', 'raw NOR offset', 0xdf70,
 'IPL_TESTMODE_RAM.md#ipl-ram-transfer-and-execution',
 'An admitted handoff reads transfer state and selects a fixed pre-Linux ARM execution entry. A direct transfer can supply bytes to the alternate entry.',
 'The matching service payload, authorized host client and any additional payload policy are unverified. Stock Linux ELF launch and flash programming are separate.');

INSERT INTO relation VALUES
('flash.ipl-test-marker', 'flash.ipl-testmode-kernel', 'resident continuation enters stock Linux and supplies the boot mailbox'),
('flash.ipl-testmode-kernel', 'flash.ipl-testmode-maw', 'stock userspace reads the same boot mailbox independently'),
('flash.ipl-testmode-maw', 'flash.ipl-maw-serial-test', 'same executable with a separately guarded handler and unresolved startup relationship'),
('flash.ipl-host-ram', 'flash.ipl-ram-handoff', 'transfer sets the flag read by execution dispatch');

INSERT INTO finding_assessment VALUES
('flash.ipl-testmode-kernel', 'high', 'Direct boot veneer and exact mode-tag comparisons in stock kernel and LCD module.'),
('flash.ipl-testmode-maw', 'high', 'Mode parse and mode-specific status dispatch cross-checked with GNU and Ghidra.'),
('flash.ipl-maw-serial-test', 'high', 'A table entry, console-state guard, local socket client and child argument construction are visible in stock code.'),
('flash.ipl-ram-handoff', 'high', 'The same state byte connects the direct transfer and fixed-entry execution branches.');

INSERT INTO finding VALUES
('usb.omf-router', 'USB subsystem', 'static_code', 'omtr ELF VA', 0xa524,
 'OMF_OMTR_MAINTENANCE.md#service-and-session',
 'OMTR assembles USB queue fragments, dispatches requests to local AF_UNIX peers, and tracks session state.',
 'Authorized external client and all retail session prerequisites are unknown.'),
('usb.omfn-fixed-file', 'USB subsystem', 'static_code', 'omfn ELF VA', 0x2e400,
 'OMF_OMTR_MAINTENANCE.md#operation-families',
 'OMFn has a table-referenced diagnostic handler that writes request payload bytes to a fixed scenario path and synchronizes the file.',
 'General file transfer, authorized external reachability and a native deployment destination are unverified.'),
('usb.omtr-nvm-maintenance', 'USB subsystem', 'static_code', 'omtr ELF VA', 0xd504,
 'OMF_OMTR_MAINTENANCE.md#operation-families',
 'The service implements structured NVM writes with file mapping and kernel device backends. Fixed maintenance and resident updater paths are present.',
 'No host-facing image programming contract, native registration writer or boot recovery mechanism is established.'),
('usb.omf-operation-policy', 'USB subsystem', 'static_code', 'omfn ELF VA', 0xf0bc,
 'OMF_OMTR_MAINTENANCE.md#authorization-architecture',
 'OMFn applies local state to some callback dispatches. OMTR has separate UART policy, secure-service IPC and device-level write control.',
 'USB session admission and the full policy for individual operations are unresolved.');

INSERT INTO relation VALUES
('usb.omf-service', 'usb.omf-router', 'OMF character device supplies the native router'),
('usb.omf-router', 'usb.omfn-fixed-file', 'OMFn is a local peer with its own fixed-destination handler'),
('usb.omf-router', 'usb.omtr-nvm-maintenance', 'same executable provides structured maintenance primitives'),
('usb.omfn-fixed-file', 'usb.omf-operation-policy', 'local handler presence does not establish retail authorization');

INSERT INTO finding_assessment VALUES
('usb.omf-router', 'high', 'Ghidra and GNU call paths connect USB queue handling to local socket routing.'),
('usb.omfn-fixed-file', 'high', 'Static callback pointer and request-to-fwrite dataflow at a fixed embedded path.'),
('usb.omtr-nvm-maintenance', 'high', 'Direct calls to file and device APIs and stock kernel module symbols.'),
('usb.omf-operation-policy', 'high', 'Distinct runtime state, local secure-service calls and a device ioctl are visible.');

INSERT INTO finding VALUES
('flash.utility-capture-preflight', 'Flash programming and recovery', 'static_bytes', NULL, NULL,
 'FLASH_UTILITY.md#host-component-delivered',
 'The host verifier accepted the retained NOR and matched OneNAND/OOB capture and rejected same-size OOB corruption in a disposable copy.',
 'Capture identity and coverage do not establish acquisition-time ECC or image acceptance policy.'),
('flash.utility-nor-simulation', 'Flash programming and recovery', 'host_sim', NULL, NULL,
 'FLASH_UTILITY.md#host-component-delivered; test_flash_preflight.py',
 'A regular-file NOR model verifies changed-block planning, protection checks and simulated readback with explicit fixture geometry.',
 'P905i chip geometry, protection, write timing, interruptions and actual readback are unverified.'),
('flash.ipl-nor-argument-diagnostics', 'Flash programming and recovery', 'static_code', 'raw NOR offset', 0x91d4,
 'FLASH_UTILITY.md#findings-that-affect-the-utility',
 'The first-stage NOR programmer issues address and alignment diagnostics. The reviewed conditional paths rejoin the program routine.',
 'The reviewed checks do not establish a complete enforced target policy.');

INSERT INTO relation VALUES
('flash.ipl-admission', 'flash.utility-nor-simulation', 'host model supplies no evidence of an authorized USB writer'),
('flash.ipl-usb-fixed-write', 'flash.ipl-nor-argument-diagnostics', 'stock caller supplies a fixed target to the low-level programmer');

INSERT INTO finding_assessment VALUES
('flash.utility-capture-preflight', 'high', 'Verified working image hashes and a deliberate OOB bit flip in an exact disposable copy.'),
('flash.utility-nor-simulation', 'high', 'CLI test exercises both simulated operation classes and verifies unchanged inputs.'),
('flash.ipl-nor-argument-diagnostics', 'high', 'GNU ARM control-flow check confirms rejoin sites in the first-stage routine.');

INSERT INTO work_item VALUES
('nor-physical-geometry', 2, 'flash.ipl-nor-argument-diagnostics',
 'What exact NOR identity, erase ranges and protected boot dependencies apply to the P905i?',
 'Cross-check retained chip-identification evidence, stock erase/readback callsites and their callers. Keep unverified windows out of hardware planning.',
 'An exact chip and erase map with independently supported target and boot/recovery dependencies.');

INSERT INTO region VALUES
('nor-resident-second-stage', 'nor', 0x00080000, 0x00100000, 'static source window',
 '512 KiB resident second-stage source copied from NOR by the first stage', 'NOR_GEOMETRY.md#nor-map-and-recovery-policy'),
('nor-boot-status-block', 'nor', 0x003c0000, 0x003e0000, 'stock model',
 'Boot status writer targets the start of this modeled erase block. Capture bytes are all ff.', 'NOR_GEOMETRY.md#stock-erase-model'),
('nor-maintenance-record-block', 'nor', 0x00540000, 0x00560000, 'stock model',
 'Maintenance record area is 32 KiB inside a modeled 128 KiB erase block.', 'NOR_GEOMETRY.md#stock-erase-model'),
('nor-kernel-adjacent-boot-data', 'nor', 0x07b3e000, 0x07b40000, 'static reference',
 'Auxiliary data referenced by both first-stage and continuation code.', 'NOR_GEOMETRY.md#nor-map-and-recovery-policy'),
('nor-modeled-boot-protection-low', 'nor', 0, 0x00b80000, 'host simulation policy',
 'Preserve IPL, resident boot stages, status regions and unassigned early bytes.', 'NOR_GEOMETRY.md#nor-map-and-recovery-policy'),
('nor-modeled-boot-protection-high', 'nor', 0x07a00000, 0x08000000, 'host simulation policy',
 'Preserve secure Cramfs, adjacent boot-read data, kernel and tail.', 'NOR_GEOMETRY.md#nor-map-and-recovery-policy');

INSERT INTO finding VALUES
('flash.nor-stock-erase-model', 'Flash programming and recovery', 'static_code', 'raw NOR offset', 0x9578,
 'NOR_GEOMETRY.md#stock-erase-model; ghidra-headless/nor-geometry-evidence.txt',
 'Byte-identical classifiers select 32 KiB erase-check spans across the first and last 128 KiB and 128 KiB spans through the interior of the 128 MiB NOR window.',
 'No exact NOR part, JEDEC/CFI record or physical erase geometry has been established.'),
('flash.nor-marker-erase-span', 'Flash programming and recovery', 'static_code', 'raw NOR offset', 0xe328,
 'NOR_GEOMETRY.md#stock-erase-model',
 'The software preserves 32 KiB at 0x540000. Its erase verifier selects the interior 128 KiB span, whose other 96 KiB are all ff in the capture.',
 'Physical completion, lock state and power interruption behavior are unknown.'),
('flash.nor-classifier-qemu', 'Flash programming and recovery', 'host_qemu', 'raw NOR offset', 0xc4e54,
 'NOR_GEOMETRY.md#offline-validation',
 'Both stock classifier functions returned the expected result at 12 address cases under QEMU ARM1136.',
 'The fixture runs address arithmetic and comparisons. Actual flash is untested.'),
('flash.nor-profile-simulation', 'Flash programming and recovery', 'host_sim', NULL, NULL,
 'NOR_GEOMETRY.md#offline-validation; test_flash_preflight.py',
 'Default NOR preflight applies the mixed stock-code erase model and rejects changes to early boot and secure Cramfs/kernel/tail spans.',
 'This is offline planning. Image acceptance and persistence on the P905i are unverified.');

INSERT INTO relation VALUES
('flash.nor-stock-erase-model', 'flash.nor-marker-erase-span', 'copy length and stock erase span are different'),
('flash.nor-stock-erase-model', 'flash.nor-classifier-qemu', 'bounded replay uses the exact classifier instructions'),
('flash.nor-stock-erase-model', 'flash.nor-profile-simulation', 'model and conservative protection policy applied to host files');

INSERT INTO finding_assessment VALUES
('flash.nor-stock-erase-model', 'high', 'Two byte-identical classifiers and direct callers establish the software assumption.'),
('flash.nor-marker-erase-span', 'high', 'Direct copy/erase/program callsites and read-only capture comparison establish the mismatch.'),
('flash.nor-classifier-qemu', 'high', 'Original instruction bytes successfully exercised at region boundaries and maintenance starts.'),
('flash.nor-profile-simulation', 'high', 'Explicit test coverage and a disposable 128 MiB capture delta confirm model behavior.');

UPDATE work_item
SET finding_id = 'flash.nor-stock-erase-model',
    offline_test = 'Seek a retained NOR ID or exact model, board or component evidence. Compare the physical sector regions with the verified stock erase classifier.'
WHERE id = 'nor-physical-geometry';

INSERT INTO finding VALUES
('flash.nor-id-capability', 'Flash programming and recovery', 'static_code', 'raw NOR offset', 0xd5fc,
 'MAIN_CRAMFS_DEPLOYMENT.md#physical-nor-identification',
 'P905i ktdumper supplies only a NOR array dump and a separate OneNAND ID action. Other profiles do plain NOR sampling. The reviewed stock IPL service does not establish a NOR ID command.',
 'Exact NOR identity and a stock-authorized debug identification workflow remain unknown.'),
('nor.linear-cramfs-page-mode', 'NOR memory layout', 'static_code', 'raw NOR offset', 0x07bfa454,
 'MAIN_CRAMFS_DEPLOYMENT.md#format-and-space; ghidra-headless/lcramfs-layout-evidence.txt',
 'The stock linear Cramfs reader selects direct aligned data pointers on mode bit 0x0200, with a separate compressed path. The captured inode graph leaves 22510456 zero bytes unreferenced.',
 'Filesystem slack remains subject to any outer image or boot integrity policy.'),
('nor.main-cramfs-fixture', 'NOR memory layout', 'host_sim', 'raw NOR offset', 0x00b80000,
 'MAIN_CRAMFS_DEPLOYMENT.md#disposable-reconstruction-and-execution; cramfs_lab.py',
 'A deterministic main Cramfs fixture adds the ARM probe and one WM row with unchanged size and 827 unchanged unrelated file/symlink payloads. The full disposable NOR diff changes two modeled blocks.',
 'Retail Cramfs boot acceptance, real readback and authenticated image programming are unverified.'),
('maw.mode5-added-row-qemu', 'Native userspace startup', 'host_qemu', 'wm ELF VA', 0x32c58,
 'MAIN_CRAMFS_DEPLOYMENT.md#disposable-reconstruction-and-execution',
 'The stock mode-5 parser accepted the new NOR fallback row for ID 1799 and published 87 records. The host fixture exited before launching a child.',
 'The resource provider returned -17. Retail mode, override, resource persistence, executable acceptance and launch remain open.');

INSERT INTO relation VALUES
('flash.nor-stock-erase-model', 'flash.nor-id-capability', 'stock geometry assumption still requires independent hardware identity'),
('nor.linear-cramfs-page-mode', 'nor.main-cramfs-fixture', 'fixture preserves stock direct-page representation'),
('nor.main-cramfs-fixture', 'maw.mode5-added-row-qemu', 'WM reads the table decoded from the rebuilt Cramfs');

INSERT INTO finding_assessment VALUES
('flash.nor-id-capability', 'high', 'Pinned profile, acquisition archive listing and reviewed IPL dispatch constrain known identification options.'),
('nor.linear-cramfs-page-mode', 'high', 'Stock ARM inode and data paths plus full captured inode reference census.'),
('nor.main-cramfs-fixture', 'high', 'Byte-identical rebuild, CRC validation, file comparison and simulated whole-NOR diff.'),
('maw.mode5-added-row-qemu', 'high', 'Stock parser instructions and exact 99-entry dependency fixture produced the new in-memory record.');

UPDATE work_item
SET offline_test = 'The pinned acquisition tool and retained archive give no NOR ID. Compare a new exact-model ID record or authorized service diagnostic with stock span assumptions.'
WHERE id = 'nor-physical-geometry';

-- First modified stock prototype and stock boot validation.
INSERT INTO finding VALUES
('boot.main-cramfs-location', 'Kernel initialization', 'static_code', 'raw NOR offset', 0x07b43fc4,
 'MAIN_CRAMFS_DEPLOYMENT.md#boot-time-validation; ghidra-headless/main-cramfs-root-evidence.txt',
 'The ordinary IPL continuation jumps to 0x07b40000. The UNIPhier board fixup supplies physaddr=0x00b80000 and the default root path mounts lcramfs.',
 'The recovered path has no identified outer main-Cramfs signature or checksum gate. Retail execution and any separate programming admission remain unverified.'),
('boot.main-cramfs-mount-checks', 'Kernel initialization', 'static_code', 'raw NOR offset', 0x07bf9d94,
 'MAIN_CRAMFS_DEPLOYMENT.md#boot-time-validation; ghidra-headless/main-cramfs-root-evidence.txt',
 'The root mount tests the physical address, magic, feature flags, root type and offset, and maps the declared size. The traced mount consumes version-2 FSID counts without a full-image CRC or signature comparison.',
 'The stock kernel mount was traced and its predicates checked against the prototype bytes. A complete stock-kernel boot remains unverified.'),
('nor.main-cramfs-prototype001-metadata', 'NOR memory layout', 'host_sim', 'raw NOR offset', 0x00b80000,
 'MAIN_CRAMFS_DEPLOYMENT.md#simulated-modification-scope; derived/main-cramfs-prototype-001/README.md',
 'The preserved 115867648-byte image has CRC 0x8c560c42, 26190 blocks and 1123 files. Changes including metadata stay within modeled blocks 0x00b80000 and 0x012c0000. Whole-image and simulated readback hashes match.',
 'Physical write scope and possible authenticated outer metadata remain unverified.'),
('maw.mode5-prototype-resident-skip', 'Native userspace startup', 'host_qemu', 'wm ELF VA', 0x3133c,
 'MAIN_CRAMFS_DEPLOYMENT.md#wm-startup-eligibility; ghidra-headless/main-cramfs-wm-evidence.txt',
 'Normal WM startup calls the resident scan at 0x35238. The stock scan skipped the exact prototype record for ID 1799 in a bounded ARM1136 replay because flags 0 leaves bits 0 and 6 clear. It returned zero without child launch.',
 'The host entry exercised one record from the verified table. Retail mode, override, lifecycle state and explicit launch remain unverified.');

INSERT INTO relation VALUES
('boot.main-cramfs-location', 'boot.main-cramfs-mount-checks', 'board physical root selects the linear mount'),
('boot.main-cramfs-mount-checks', 'nor.main-cramfs-prototype001-metadata', 'archive meets the traced structural predicates and independently verified FSID CRC'),
('nor.main-cramfs-fixture', 'nor.main-cramfs-prototype001-metadata', 'exact original reconstruction preserved with its simulation result'),
('maw.mode5-added-row-qemu', 'maw.mode5-prototype-resident-skip', 'mode-5 registration followed by stock resident scan');

INSERT INTO finding_assessment VALUES
('boot.main-cramfs-location', 'high', 'GNU call chain, literal values and read-only Ghidra root selection anchors agree.'),
('boot.main-cramfs-mount-checks', 'high', 'Recovered mount branches and known header bytes establish the local structural predicates.'),
('nor.main-cramfs-prototype001-metadata', 'high', 'Archive hashes, independent CRC, whole NOR extent comparison and readback simulation agree.'),
('maw.mode5-prototype-resident-skip', 'high', 'Stock startup callsite, decompilation and isolated replay of the exact registered row agree.');

INSERT INTO finding VALUES
('flash.nor-updater-prototype-targets', 'Flash programming and recovery', 'static_code', 'raw NOR offset', 0xd5024,
 'NOR_GEOMETRY.md#resident-updater-target-profiles; ghidra-headless/nor-prototype-target-evidence.txt',
 'The recovered IPL startup sets selector 2. The resident updater accepts both prototype 001 target starts within its lower logical 64 MiB bank and a 128 KiB range-table row. The alternate selector 1 table models 64 KiB units across those offsets.',
 'Software profiles and command-family evidence do not identify the physical NOR or prove the live erase and protection map.'),
('flash.nor-updater-full-readback', 'Flash programming and recovery', 'static_code', 'raw NOR offset', 0xd5540,
 'FLASH_UTILITY.md#prototype-001-programming-feasibility; ghidra-headless/nor-prototype-target-evidence.txt',
 'The internal block routine checks selected target and length and compares all bytes of that length through the word loop at 0xc1894 after write. Stock USB dispatch has no established authorized link from a host image to this routine.',
 'Stock package admission, an authorized host interface, actual completion and independent readback remain unverified.'),
('flash.prototype001-snapshot-audit', 'Flash programming and recovery', 'host_sim', NULL, NULL,
 'FLASH_UTILITY.md#host-component-delivered; flash_preflight.py; test_flash_preflight.py',
 'The read-only command pins the frozen prototype plan, baseline and overlay. It accepts the exact disposable overlay, distinguishes per-block states and rejects mixed blocks, collateral changes, a wrong baseline and truncated readback.',
 'Observed bytes establish a saved-file match. Physical target geometry, device origin, update admission and recovery remain unverified.');

INSERT INTO relation VALUES
('flash.nor-stock-erase-model', 'flash.nor-updater-prototype-targets', 'value-2 updater table independently supports modeled target granularity'),
('flash.nor-updater-prototype-targets', 'flash.nor-updater-full-readback', 'target and length selection precede stock full-block comparison'),
('nor.main-cramfs-prototype001-metadata', 'flash.prototype001-snapshot-audit', 'frozen two-block plan and overlay checked against complete saved NOR bytes');

INSERT INTO finding_assessment VALUES
('flash.nor-updater-prototype-targets', 'high', 'ARM branches, saved startup selector, and both tables agree on the software profiles. Physical selection remains unverified.'),
('flash.nor-updater-full-readback', 'high', 'Direct write and compare callsites and the complete word compare loop identify internal behavior.'),
('flash.prototype001-snapshot-audit', 'high', 'Exact 128 MiB disposable overlay and intentional negative regular-file fixtures exercised the CLI.');


INSERT INTO finding VALUES
('boot.ipl-zero-view','Bootloader stages','static_code','raw NOR offset',0,
 'IPL_BOOT_STAGES.md#first-stage-ipl','The reset and exception vectors, absolute dispatch pointers and RAM initializer source corroborate the zero-based first-stage execution view.',
 'Hardware reset aliases and electrical mapping remain unresolved.'),
('boot.ipl-ram-init','Bootloader stages','static_code','raw NOR offset',0x6578,
 'IPL_BOOT_STAGES.md#first-stage-ipl','Stock reset code copies and clears RAM data windows, sets banked exception stacks, updates CP15 control and accesses board MMIO before selection.',
 'Clock divisors, SDRAM configuration, exact peripheral register fields and aliases remain unresolved.'),
('boot.ipl-resident-map','Bootloader stages','static_code','resident runtime VA',0x80190000,
 'IPL_BOOT_STAGES.md#resident-second-stage','First-stage copy and classifier tag references independently corroborate the complete resident RAM image mapping. The stock alternate entry branches directly to NOR.',
 'Board-specific choice of all alternate paths was not tested on hardware.');

INSERT INTO finding_assessment VALUES
('boot.ipl-zero-view','high','Vectors, absolute pointers and initializer source agree in the same address view.'),
('boot.ipl-ram-init','high','Reset callers, literal values and copy, clear and mode-switch instructions agree.'),
('boot.ipl-resident-map','high','Direct first-stage source, destination, size and classifier cross-check agree.');

INSERT INTO relation VALUES
('boot.ipl-zero-view','flash.ipl-execution-context','Vector path reaches the existing reset-sequence finding'),
('boot.ipl-ram-init','flash.ipl-execution-context','Concrete RAM and MMIO anchors refine the existing architectural finding'),
('boot.ipl-resident-map','update.boot-delta','Resident runtime mapping for the existing mode dispatcher'),
('boot.ipl-resident-map','flash.ipl-delta-input','The stock resident image is used by the existing IPLDELTA handoff');

CREATE TABLE ipl_annotation (
    stage TEXT NOT NULL CHECK (stage IN ('first','resident')),
    address INTEGER NOT NULL,
    label TEXT NOT NULL,
    status TEXT NOT NULL CHECK (status IN ('corroborated','partial','provisional')),
    basis TEXT NOT NULL,
    related_finding TEXT REFERENCES finding(id),
    PRIMARY KEY (stage,address)
);

INSERT INTO ipl_annotation VALUES
('resident', 0x801bbc04, 'Update-type classifier', 'corroborated', 'Three eight-byte tag comparisons and mode assignments match the dump.', 'update.boot-delta'),
('resident', 0x801d1894, 'Word-oriented memory comparison', 'corroborated', 'Paired word loads advance both pointers by four and compare values.', NULL),
('resident', 0x801bbb58, 'Pre-dispatch initialization', 'corroborated', 'Direct stores initialize shared state. The startup caller precedes dispatch.', NULL),
('resident', 0x801e87f8, 'Update-state initialization', 'corroborated', 'The existing dispatch export shows this call before classification and the media/status path.', 'update.journal'),
('resident', 0x801bc9a4, 'AIRDELTA initialization', 'corroborated', 'The mode-zero call reaches the AIRDELTA path. Exact subroutine responsibilities remain open.', 'update.boot-delta'),
('resident', 0x801bc4bc, 'Shared DELTA_RW/IPLDELTA coordinator', 'corroborated', 'Both nonzero recognized modes reach this call. Existing traces distinguish later payload sources.', 'flash.ipl-delta-input'),
('resident', 0x801bc434, 'Error-state halt', 'corroborated', 'The dispatcher fallback ends in a fixed self-branch after board and status writes.', NULL),
('resident', 0x801bd53c, 'Apparent power-off/termination handler', 'provisional', 'The function has a board-control sequence. The RMPOWOFF literal exists. The complete call chain and physical result remain open.', NULL),
('resident', 0x801d9f74, 'Hardware interface initialization', 'provisional', 'Owner classification. Peripheral role remains to be independently resolved.', NULL),
('resident', 0x801bd048, 'Protocol reception and dispatch', 'provisional', 'Owner classification. The exact entry contract remains open.', NULL),
('resident', 0x801bd80c, 'Initialization wrapper', 'provisional', 'Owner classification. Callee responsibilities remain open.', NULL),
('resident', 0x801bcea4, 'Secondary protocol-processing loop', 'provisional', 'Owner classification. Loop ownership remains open.', NULL),
('resident', 0x801dcd3c, 'Hardware event dispatcher', 'provisional', 'Owner classification. Event sources remain open.', NULL),
('resident', 0x801bc37c, 'Protocol error reporting', 'provisional', 'Owner classification. Error recipients remain open.', NULL),
('resident', 0x801bca88, 'Common update-processing coordinator', 'provisional', 'Owner classification. Shared caller set remains open.', NULL),
('resident', 0x801bc02c, 'Update finalization', 'provisional', 'Owner classification. Finalization scope remains open.', NULL),
('resident', 0x801e88f4, 'Flash record retrieval and page selection', 'provisional', 'Owner classification. Exact record and page contract remains open.', NULL),
('resident', 0x801e13f8, 'Metadata processing and finalization', 'partial', 'Prior trace confirms package header processing. Finalization remains provisional.', 'flash.ipl-delta-input'),
('resident', 0x801e14e0, 'Delta-processing wrapper', 'corroborated', 'The existing call chain reaches section processing.', 'flash.ipl-delta-input'),
('resident', 0x801e7f5c, 'Delta section-processing coordinator', 'corroborated', 'Existing trace identifies section and block-record processing.', 'flash.ipl-delta-input'),
('resident', 0x801e06bc, 'Compressed binary-delta reconstruction', 'corroborated', 'Existing static trace and RAM-only replay establish a delta worker with plain and optional decoded input. Packed-codec coverage remains partial.', NULL),
('resident', 0x801e67b4, 'Resumable update-entry processor', 'provisional', 'Owner classification. Journal resume is established at the architecture level. This function assignment remains open.', 'update.journal'),
('resident', 0x801e6e5c, 'Individual update-entry coordinator', 'provisional', 'Owner classification. Exact record types and call contract remain open.', NULL),
('resident', 0x801e4f7c, 'Address-checked storage-operation wrapper', 'corroborated', 'Prior replay identifies erase completion and status checks.', 'flash.nor-program'),
('resident', 0x801e4fc8, 'Address-checked storage-operation wrapper', 'corroborated', 'Prior replay identifies programming and full-block comparison.', 'flash.nor-program'),
('resident', 0x801e15b8, 'Secondary update-processing wrapper', 'provisional', 'Owner classification. Exact role remains open.', NULL),
('resident', 0x801e79ac, 'Progress reporting', 'provisional', 'Owner classification. Progress consumer remains open.', NULL),
('first', 0x0, 'Reset vector', 'corroborated', 'Branch via 0x7dc0 into 0x63b4.', 'flash.ipl-execution-context'),
('first', 0x4, 'Undefined-instruction vector', 'corroborated', 'Branch via 0x7dc4 to 0x8304.', 'flash.ipl-execution-context'),
('first', 0x8, 'Software interrupt vector', 'corroborated', 'Branch via 0x7dc8 to 0x84c4.', 'flash.ipl-execution-context'),
('first', 0xc, 'Prefetch-abort vector', 'corroborated', 'Branch via 0x7dcc to 0x8320.', 'flash.ipl-execution-context'),
('first', 0x10, 'Data-abort vector', 'corroborated', 'Branch via 0x7dd0 to 0x833c.', 'flash.ipl-execution-context'),
('first', 0x14, 'Reserved vector', 'corroborated', 'Branch via 0x7dd4 to 0x8358.', 'flash.ipl-execution-context'),
('first', 0x18, 'IRQ vector', 'corroborated', 'Branch via 0x7dd8 to 0xcecc.', 'flash.ipl-execution-context'),
('first', 0x1c, 'FIQ vector', 'corroborated', 'Branch via 0x7ddc to 0x8364.', 'flash.ipl-execution-context'),
('first', 0x7dc0, 'Reset veneer', 'corroborated', 'Absolute address interpretation is corroborated by first-stage pointers and copy sources.', 'flash.ipl-execution-context'),
('first', 0x63b4, 'Reset initialization', 'corroborated', 'Calls CPU, board and RAM setup before boot selection.', 'flash.ipl-execution-context'),
('first', 0x6438, 'CPU control and board setup', 'corroborated', 'Writes CP15 control and vendor registers. Register fields and frequency are unresolved.', 'flash.ipl-execution-context'),
('first', 0x64b4, 'Conditional board register setup', 'corroborated', 'Software branches on a board configuration value. SDRAM geometry is unverified.', 'flash.ipl-execution-context'),
('first', 0x64f0, 'Exception-mode stack setup', 'corroborated', 'Writes banked stack pointers through CPSR mode switches.', 'flash.ipl-execution-context'),
('first', 0x6578, 'Early data and BSS initialization', 'corroborated', 'Copies NOR initializers into the a000 RAM window and zeros adjacent bytes.', 'flash.ipl-execution-context'),
('first', 0x65b8, 'Secondary data and BSS initialization', 'corroborated', 'Copies and clears state in the 8022c000 RAM area.', 'flash.ipl-execution-context'),
('first', 0x730c, 'Instruction-cache enable', 'corroborated', 'Sets CP15 control bit 12.', 'flash.ipl-execution-context'),
('first', 0xcf4c, 'Stock boot selector', 'corroborated', 'Selects continuation and gated recovery or maintenance branches.', 'flash.ipl-execution-context'),
('first', 0xd41c, 'Resident second-stage handoff', 'corroborated', 'Conditional RAM copy or direct NOR entry.', 'flash.ipl-execution-context'),
('first', 0xe3ac, 'Stock boot continuation handoff', 'corroborated', 'Uses the veneer to raw NOR 0x100000.', 'flash.ipl-execution-context');


INSERT INTO finding VALUES
('boot.ipl-auxiliary-transaction','Bootloader stages','static_code','raw NOR offset',0xae34,
 'IPL_NORMAL_BOOT.md#confirmed-static-findings',
 'The ordinary first-stage handoff performs a status-checked transaction using a 0x2000-byte NOR input at 0x07b3e000 before entering the continuation.',
 'The receiving component, payload meaning and any authentication role remain unverified.'),
('boot.ipl-normal-selection','Bootloader stages','static_code','raw NOR offset',0xd194,
 'IPL_NORMAL_BOOT.md#confirmed-static-findings',
 'The ordinary nonmatch path clears the updater mailbox before the stock continuation. A separate status-selector default enters the same continuation. The fixed veneer jumps directly to the mapped NOR kernel.',
 'The hardware selection coverage, exact kernel extent and whole-image validation outside the traced path remain unresolved.');

INSERT INTO finding_assessment VALUES
('boot.ipl-auxiliary-transaction','high','Direct call arguments, NOR and workspace literals, MMIO stores and returned status branches agree.'),
('boot.ipl-normal-selection','high','Static branch targets, mailbox store and fixed continuation veneer agree.');

INSERT INTO relation VALUES
('boot.ipl-normal-selection','boot.main-cramfs-location','Ordinary IPL flow reaches the stock kernel and its physical root fixup'),
('boot.ipl-normal-selection','boot.ipl-auxiliary-transaction','Pre-kernel device transaction runs from the ordinary handoff wrapper');

UPDATE finding SET
    unresolved = 'The physical reset alias, precise first-stage extent and full normal-path validation coverage remain unverified. The ordinary Linux handoff is documented separately.'
WHERE id = 'boot.ipl';

UPDATE work_item SET finding_id = 'boot.ipl-auxiliary-transaction',
    question = 'What component receives the auxiliary boot transaction, and what does its status establish?',
    offline_test = 'Use the existing ARM/Thumb traces to correlate the receiving component, payload role and failure behavior.',
    success_evidence = 'Resolved receiver and an evidence-backed account of whether it validates any boot image.'
WHERE id = 'ipl-handoff';


UPDATE finding SET source = 'IPL_AUXILIARY_SEALS.md#data-flow-and-receiver',
 result = 'The ordinary first-stage handoff stages an 8 KiB auxiliary NOR input then submits its workspace to the SEALS controller before Linux.',
 unresolved = 'The service operation, record meaning, runtime follow-up reads and any image-integrity role remain unverified.'
WHERE id = 'boot.ipl-auxiliary-transaction';

INSERT INTO finding VALUES
('boot.ipl-auxiliary-records','Bootloader stages','static_bytes','raw NOR offset',0x07b3e000,
 'IPL_AUXILIARY_SEALS.md#stored-records',
 'Two 4 KiB pages carry length-like prefixes, opaque binary bodies and erased tails. Prefix values 0x2b8 and 0x108 equal the occupied extents.',
 'Record format, body encoding and consumer interpretation remain unresolved.'),
('boot.ipl-auxiliary-seals','Bootloader stages','static_code','raw NOR offset',0x1493c,
 'IPL_AUXILIARY_SEALS.md#data-flow-and-receiver',
 'Preboot controller registers and context-transition operations match the stock SEALS driver family. The d6800000 memory mover is distinct from the d4080000 request block.',
 'The physical execution topology and exact preboot request semantics remain open. No kernel or main-Cramfs verification coverage is established.');

INSERT INTO finding_assessment VALUES
('boot.ipl-auxiliary-records','high','Bounded byte-level inspection of both pages confirms prefixes and padding.'),
('boot.ipl-auxiliary-seals','high','Independent firmware and named stock Linux driver code agree on the controller base and request/context pattern.');

INSERT INTO relation VALUES
('boot.ipl-auxiliary-transaction','boot.ipl-auxiliary-records','Both captured records are included in the initial transfer'),
('boot.ipl-auxiliary-transaction','boot.ipl-auxiliary-seals','Memory mover stages data before the separate service request');

UPDATE work_item SET question = 'What does the preboot SEALS service do with the two auxiliary records?',
 offline_test = 'Correlate the captured records with a recovered SEALS receiver or a provenance-verified service artifact. Track runtime follow-up read scope from retained evidence.',
 success_evidence = 'A verified consumer and an evidence-backed description of whether it verifies any boot image.'
WHERE id = 'ipl-handoff';

INSERT INTO ipl_annotation VALUES
('first', 0xae34, 'Pre-kernel SEALS auxiliary transaction', 'corroborated', 'Normal boot submits the auxiliary NOR pages to the SEALS controller and checks returned status. Contents and verification scope are unresolved.', 'boot.ipl-auxiliary-transaction'),
('first', 0xaf30, 'Transfer auxiliary NOR input', 'corroborated', 'Calls the memory-transfer helper with the auxiliary span and staging workspace. The data mover and SEALS request registers are separate.', 'boot.ipl-auxiliary-transaction'),
('first', 0x7b0c, 'Board memory-transfer helper', 'corroborated', 'Programs source, destination and length in the d6800000 register block and polls completion.', 'boot.ipl-auxiliary-transaction'),
('first', 0xaf54, 'Submit staged SEALS request', 'corroborated', 'The ARM-to-Thumb service veneer passes the workspace to the request path using the d4080000 aperture.', 'boot.ipl-auxiliary-seals'),
('first', 0x14a70, 'SEALS controller context transition', 'corroborated', 'Saves and restores ARM context and accesses d4080000. Correlated with stock Linux seals.o switch code; internal processor topology is unresolved.', 'boot.ipl-auxiliary-seals');

INSERT INTO finding VALUES
('boot.seals-linux-startup','Kernel initialization','stock_configuration',NULL,NULL,
 'SEALS_STOCK_ROLE.md#normal-linux-startup',
 'Stock Linux mounts the secure Cramfs, loads seals.o and sedec.o and starts sclamd and tm_sv.d. The Panasonic secure configuration identifies SEALS firmware, shared libraries and secure applications including ItgchkSap.',
 'No acronym expansion or block-level specification was located in preserved documents. Internal execution topology and individual secure-application activation are unverified.'),
('boot.seals-hashlist-client','Kernel initialization','static_code','tm_sv.d ELF VA',0x957a,
 'SEALS_STOCK_ROLE.md#integrity-evidence-and-limits',
 'Stock tm_sv.d reaches the init hash-list wrapper during daemon startup. Other static call sites select the MAW and binding hash lists. The libitgchk.so common path reads a fixed list, checks its header and marshals the result through an indirect service interface.',
 'Exact service endpoint, covered files or ranges, and broader failure policy are unverified. No relationship to either auxiliary IPL record, whole-kernel verification or whole-Cramfs verification was established.');

INSERT INTO finding_assessment VALUES
('boot.seals-linux-startup','high','Stock init files, secure configuration and named Linux module agree on component roles and launch order.'),
('boot.seals-hashlist-client','high','The ARM entry path, Thumb calls, resolved prelinked GOT entries, fixed paths and file-header checks independently support the Linux client trace.');

INSERT INTO relation VALUES
('boot.seals-linux-startup','boot.ipl-auxiliary-seals','Named stock driver bridges Linux to the same interface used during IPL'),
('boot.seals-linux-startup','boot.seals-hashlist-client','Stock startup launches the integrity-list client'),
('boot.seals-hashlist-client','boot.ipl-auxiliary-records','Recovered Linux list headers supply a comparison, with no established format or execution link'),
('boot.seals-hashlist-client','boot.main-cramfs-mount-checks','Separate Linux checks with independently established scope');

INSERT INTO finding VALUES
('flash.ipl-transport-replay', 'USB subsystem', 'host_qemu', 'raw NOR offset', 0xd744,
 'IPL_EMULATION.md#replay-after-the-boot-and-resident-ipl-mapping',
 'The existing controller fixture replayed bus reset, standard enumeration and an inert EP8 packet with stock IPL instructions. Admission stayed zero. The buffered control separately distinguished valid and damaged checksums. Both disposable NOR snapshots matched stock.',
 'The fixture supplies controller events and initial board state. Full reset-to-service replay, positive admission, an approved host-side workflow and accepted packages remain unverified.'),
('flash.ipl-nor-component-replay', 'Flash programming and recovery', 'host_qemu', 'resident runtime VA', 0x801e4fc8,
 'IPL_EMULATION.md#replay-after-the-boot-and-resident-ipl-mapping',
 'Existing resident stock routines recreated the exact two-block prototype overlay on disposable 128 MiB NOR. Busy reads, modeled lock and injected program failure reproduced the prior results.',
 'The fixture calls stock NOR routines directly and models physical media. No admitted dispatch, package validation, physical programming or recovery was verified.'),
('boot.prototype001-extracted-userspace', 'Native userspace startup', 'host_qemu', NULL, NULL,
 'IPL_EMULATION.md#prototype-cramfs-compatibility',
 'The archived Cramfs passed host structure and CRC checks and retained the stock init symlink and 827 unrelated file/symlink payloads. Its extracted probe and BusyBox echo ran under isolated ARM1136 with the extracted stock userspace dependencies.',
 'The installed emulator has no P905i machine. Stock kernel mounting, preboot SEALS, Linux integrity policy, init and normal WM launch are not exercised by this component test.');

INSERT INTO finding_assessment VALUES
('flash.ipl-transport-replay','high','Trace required the stock reset, EP0, EP8, checksum and restricted branch. The full disposable snapshot matched stock.'),
('flash.ipl-nor-component-replay','high','The host independently compared the complete saved snapshot and verified success and failure states.'),
('boot.prototype001-extracted-userspace','high','Host parsing verified the exact embedded inputs and metadata. The extracted processes returned zero with the expected output in the read-only fixture.');

INSERT INTO relation VALUES
('flash.ipl-transport-replay','flash.ipl-admission','Tests the original closed-gate behavior with no credentials'),
('flash.ipl-nor-component-replay','flash.ipl-delta-input','Resident stock NOR backend tested independently of the package receiver'),
('boot.prototype001-extracted-userspace','boot.main-cramfs-mount-checks','Host structure and userspace tests leave the actual stock kernel mount open'),
('boot.prototype001-extracted-userspace','maw.mode5-prototype-resident-skip','Independent direct execution leaves the existing stock startup skip result intact');

INSERT INTO finding VALUES
('emulator.p905i-reset-boundary','Bootloader stages','host_qemu','raw NOR offset',0x6404,
 'P905I_QEMU_MODEL.md#what-runs-today',
 'QEMU system-mode ARM1136 with a read-only stock NOR at zero executed the original reset vector and veneer. The harness stopped before the unsupported 32-bit read at 0xd41901e4.',
 'Physical reset ROM alias, register semantics, exact CPU model and subsequent startup remain unverified.'),
('emulator.p905i-ipl-ram','Bootloader stages','host_qemu','raw NOR offset',0x6578,
 'P905I_QEMU_MODEL.md#what-runs-today',
 'Stock IPL initializer routines 0x6578 and 0x65b8 copied and cleared both recovered high-memory intervals in a separate system-mode test. Entire ranges and boundary sentinels matched.',
 'The test uses temporary contiguous RAM and isolated function entry. Physical RAM topology and reset-time RAM initialization are unverified.'),
('emulator.p905i-seals-dependencies','Bootloader stages','static_code','raw NOR offset',0x14c90,
 'P905I_QEMU_MODEL.md#seals-execution-dependency',
 'Stock IPL uses ARM banked context and CP15 state together with controller coordination and a wait-for-interrupt instruction. Linux seals.o copies ARM switch code and invokes an indirect transition path. The exact 21-file stock SEALS inventory is recorded.',
 'The preboot receiver execution context, any auxiliary core, EAX loading semantics, protected memory and hardware completion behavior are unresolved.');

INSERT INTO finding_assessment VALUES
('emulator.p905i-reset-boundary','high','System-mode PC sequence, verified ROM bytes and guest-derived address agree. Unsupported access was stopped before execution.'),
('emulator.p905i-ipl-ram','high','Exact stock functions ran in system mode against prefilled RAM. Full output and boundary bytes were compared.'),
('emulator.p905i-seals-dependencies','high','Raw IPL ARM instructions, stock module relocations and NOR filesystem inventory establish the documented interfaces. The topology remains open.');

INSERT INTO relation VALUES
('emulator.p905i-reset-boundary','boot.ipl-zero-view','Observed first vector and veneer in an unpatched system-mode replay'),
('emulator.p905i-ipl-ram','boot.ipl-ram-init','Independent system-mode output comparison'),
('emulator.p905i-seals-dependencies','boot.ipl-auxiliary-seals','Identifies the stock CPU and hardware coordination needed to model the caller'),
('emulator.p905i-seals-dependencies','boot.seals-linux-startup','Adds exact recovered files and Linux-side transition code to the startup evidence');

INSERT INTO work_item VALUES
('p905i-qemu-reset-mmio',1,'emulator.p905i-reset-boundary','What hardware state does the first stock reset read at 0xd41901e4 sample?',
 'Correlate retained IPL and board evidence before modeling a reset value. Run the system-mode reset regression.',
 'Stock execution passes the first access using independently supported register semantics and reports the next unsupported operation.'),
('p905i-qemu-sparse-map',2,'emulator.p905i-ipl-ram','What separate address windows are necessary for reset-to-RAM initialization?',
 'Add a sparse native QEMU board map with readonly NOR and separately backed evidence-supported RAM windows. Run reset and RAM regressions.',
 'The stock initializers run from reset, preserving NOR and rejecting unmapped transactions.'),
('p905i-qemu-seals-receiver',3,'emulator.p905i-seals-dependencies','What independently supported execution environment processes the original SEALS request?',
 'Trace caller and receiver entry, address aliases, interrupts and protected memory using the recovered files and register evidence.',
 'Unpatched stock code receives a corroborated hardware response or stops at a precisely identified unsupported dependency.');

INSERT INTO finding VALUES
('emulator.p905i-first-register-role','Bootloader stages','static_code','physical MMIO',0xd41901e4,
 'P905I_QEMU_MODEL.md#first-reset-register',
 'The first-stage and continuation both use the word to select GPIO bit-5 changes. Stock idle.o uses the corroborated Linux alias 0xf01901e4 around idle and writes zero or one according to an HCM configuration flag.',
 'Vendor register name, reset value, register retention and physical GPIO electrical role remain open. Runtime writes do not establish cold reset data.'),
('emulator.p905i-native-reset','Bootloader stages','host_qemu','raw NOR offset',0x6404,
 'P905I_QEMU_MODEL.md#native-sparse-machine',
 'The native p905i QEMU machine executed unmodified stock reset and caught the actual read32 at 0xd41901e4 without returning data. Independent negative controls reject unmapped writes, NOR command writes and short input.',
 'Stock hardware setup cannot continue until the first board register has an evidence-backed implementation.'),
('emulator.p905i-native-ram','Bootloader stages','host_qemu','raw NOR offset',0x6578,
 'P905I_QEMU_MODEL.md#native-sparse-machine',
 'Both original IPL copy and clear functions passed with the native sparse RAM windows and read-only NOR. The regression checked both NOR array edges, full RAM outputs and sentinels.',
 'The tests enter the stock functions directly. Physical RAM topology and initializer reachability from cold reset remain unverified.');

INSERT INTO finding_assessment VALUES
('emulator.p905i-first-register-role','high','Two independently located IPL code paths and named Linux idle GPIO paths agree on the selection and companion control bits. The cold reset value remains open.'),
('emulator.p905i-native-reset','high','Compiled native board, stock snapshot, CPU transaction diagnostics and negative controls agree.'),
('emulator.p905i-native-ram','high','Native memory-region runs reproduced the stock ranges byte for byte and preserved the full snapshot.');

INSERT INTO relation VALUES
('emulator.p905i-first-register-role','emulator.p905i-reset-boundary','The Linux idle driver corroborates the first reset read and its GPIO-related use'),
('emulator.p905i-native-reset','emulator.p905i-first-register-role','Actual guest read stops at the identified register without providing a value'),
('emulator.p905i-native-ram','emulator.p905i-ipl-ram','Moves the isolated initializer regression from generic contiguous RAM to the native sparse map');

UPDATE work_item SET finding_id = 'emulator.p905i-first-register-role',
 question = 'What initializes or retains the GPIO idle-control word across cold reset and idle restart?',
 offline_test = 'Trace the reset source and Linux HCM selector 0x61c from earlier board state or authoritative register evidence. Keep the native trap until the reset value is established.',
 success_evidence = 'Unmodified reset reaches the next unsupported transaction using a corroborated register value and semantics.' WHERE id = 'p905i-qemu-reset-mmio';

UPDATE work_item SET finding_id = 'emulator.p905i-native-ram',
 question = 'Can the new sparse board reach the stock RAM initializers from reset?',
 offline_test = 'Use the checked native map and regressions. Extend it only with ranges and board behavior supported by retained evidence.',
 success_evidence = 'Reset naturally reaches both initializer calls and their expected outputs without unintended memory accesses.' WHERE id = 'p905i-qemu-sparse-map';

UPDATE work_item SET priority = 4,
 offline_test = 'Defer until stock execution reaches SEALS or a concrete emulator dependency requires it. Preserve the previous inventory and receiver questions.'
 WHERE id = 'p905i-qemu-seals-receiver';

INSERT INTO finding VALUES
('usb.udc-physical-mmio', 'USB subsystem', 'static_code', 'raw NOR offset', 0x07d6a630,
 'STOCK_USB_ARCHITECTURE.md#linux-mmio-address-mapping',
 'The live stock board map translates virtual 0xec000000 through 0xfbffffff to physical 0xd0000000 through 0xdfffffff. The three driver targets map to 0xdc140000–0xdc140220, 0xd4158000–0xd4158014 and 0xd4191300.',
 'Physical addresses are established statically. Register side effects and reset values are outside this result.');
INSERT INTO finding_assessment VALUES
('usb.udc-physical-mmio', 'high', 'Verified the initialized mapping list, board call, section installer and separate preboot physical references for all three target bases.');
INSERT INTO relation VALUES
('usb.udc-physical-mmio', 'usb.udc', 'Stock kernel section descriptor translates the three recovered Linux MMIO references'),
('usb.udc-physical-mmio', 'emulator.p905i-first-register-role', 'Same kernel I/O aperture also corroborates the earlier GPIO idle-control alias');

INSERT INTO finding VALUES
('flash.ipl-independent-host-feasibility','Flash programming and recovery','inferred',NULL,NULL,
 'IPLDELTA_PACKAGE.md#independent-host-feasibility',
 'Standard USB access can carry the observed transport subset. The captured service exposes no DFU interface and the stock update uses proprietary admission and resident delta processing. No reviewed supported interface is documented to accept independently produced persistent firmware.',
 'An independent end-to-end client needs an authorized service contract and a legitimate way to authenticate a new session, plus a stock-accepted MA905i package and compatible base. Whole-package signature and release policy remain unresolved.');
INSERT INTO finding_assessment VALUES
('flash.ipl-independent-host-feasibility','moderate','Saved descriptors, static lifecycle and existing component tests establish the layered requirements. The feasibility judgment is conditional because authorized host artifacts and a known accepted package are absent.');
INSERT INTO relation VALUES
('flash.ipl-independent-host-feasibility','flash.ipl-admission','Fresh legitimate admission is distinct from transport and package validation'),
('flash.ipl-independent-host-feasibility','flash.ipl-delta-input','Resident update path requires the native package contract'),
('flash.ipl-independent-host-feasibility','flash.ipl-transport-replay','Existing replay proves restricted transport only'),
('flash.ipl-independent-host-feasibility','flash.ipl-nor-component-replay','Direct NOR fixture does not establish update admission or signature policy'),
('flash.ipl-independent-host-feasibility','update.offline','Carrier staging does not establish a supported local firmware source');

INSERT INTO finding VALUES
('flash.ipl-inflate-integrity','Firmware update architecture','static_code','resident runtime VA',0x801cf464,
 'IPLDELTA_PACKAGE.md#focused-firmware-signature-trace',
 'The conditional secondary record pass can reach embedded zlib 1.2.3. The traced decoder uses an IEEE CRC-32 helper and checks stream data and length on its trailer path.',
 'The result covers this compressed-stream path. Coverage of other decoder variants and package-wide integrity remains unverified.'),
('flash.ipl-firmware-signature-scope','Firmware update architecture','static_code','resident runtime VA',0x801bc02c,
 'IPLDELTA_PACKAGE.md#focused-firmware-signature-trace',
 'Newly resolved checks on the traced mode-2 path include a secondary-record structural comparison and a progress-display comparison. No independent package-wide cryptographic verification was identified in the direct paths reviewed.',
 'A conditional finalization target comes from MMIO. Alternate paths, external package policy, required signing material and acceptance of independently produced packages remain unverified.');

INSERT INTO finding_assessment VALUES
('flash.ipl-inflate-integrity','high','Direct call path, CRC table and decoder error branches independently agree.'),
('flash.ipl-firmware-signature-scope','moderate','Direct call and dataflow evidence distinguish examined operations from verification, within a bounded trace.');

INSERT INTO relation VALUES
('flash.ipl-inflate-integrity','flash.ipl-delta-input','A reachable compressed-record branch uses a codec-local integrity check'),
('flash.ipl-firmware-signature-scope','flash.ipl-admission','No established binding between the admitted session and a cryptographic package check'),
('flash.ipl-firmware-signature-scope','flash.ipl-independent-host-feasibility','Newly checked calls leave external signing requirements unresolved'),
('flash.ipl-firmware-signature-scope','boot.seals-hashlist-client','Linux startup integrity is independent evidence with separate scope');

UPDATE ipl_annotation SET label='Word-oriented memory comparison', status='corroborated', basis='Paired word loads advance both pointers by four against a byte-count bound and compare unsigned word values.' WHERE stage='resident' AND address=0x801d1894;
UPDATE ipl_annotation SET label='Pre-dispatch updater software-state initialization', status='corroborated', basis='Direct stores initialize shared RAM state and a byte fill clears display-cache storage before dispatch.' WHERE stage='resident' AND address=0x801bbb58;
UPDATE ipl_annotation SET label='Persistent update-state initialization and lookup', status='corroborated', basis='Clears RAM bookkeeping, checks board and media state and can recover a persistent update entry.' WHERE stage='resident' AND address=0x801e87f8;
INSERT INTO ipl_annotation VALUES ('resident', 0x801d17b8, 'memcmp_bytes', 'corroborated', 'Paired LDRB and unsigned comparison return -1, 0 or 1. The progress display calls this helper at 0x801e3620.', 'flash.ipl-firmware-signature-scope');
INSERT INTO ipl_annotation VALUES ('resident', 0x801d1800, 'memcpy_bytes', 'corroborated', 'Post-indexed LDRB and STRB copy one byte per iteration.', NULL);
INSERT INTO ipl_annotation VALUES ('resident', 0x801d1828, 'memset_bytes', 'corroborated', 'Masks the value to eight bits and loops over STRB.', NULL);
INSERT INTO ipl_annotation VALUES ('resident', 0x801d1850, 'memcpy_words', 'corroborated', 'Copies words using post-indexed LDR and STR against a byte-count bound.', NULL);
INSERT INTO ipl_annotation VALUES ('resident', 0x801d1874, 'memset_words', 'corroborated', 'Writes a repeated full word and advances four bytes against a byte-count bound.', NULL);
INSERT INTO ipl_annotation VALUES ('resident', 0x801bfe44, 'CRC-32 codec helper', 'corroborated', 'A complemented bytewise table update and the recovered IEEE table corroborate CRC-32. Called by the inflater at 0x801cf464.', 'flash.ipl-inflate-integrity');


-- Previously recorded public aggregate export result, required as a relation target.
INSERT INTO finding VALUES
('dtm.export.host-complete','DTM backup','handset_observed',NULL,NULL,'MoapLTool compatibility report; owner-supplied physical run','Unmodified upstream MoapLTool completed and host-validated a P905i DTM export: 1,404 records, 72,666,382 content bytes, ordinary shutdown.','The handset later displayed an unresolved generic path-write error; it does not establish the destination or invalidate host archive validation.');
INSERT INTO finding_assessment VALUES
('dtm.export.host-complete','high','Physical ordinary export completed; upstream archive validation and aggregate record totals were reported.');

-- Sanitized Phases 40–44 DTM restoration findings.
INSERT INTO finding VALUES
('dtm.restore-repeatable-failure','DTM restoration','handset_observed',NULL,NULL,'P905I_DTM_RESTORATION_RESEARCH.md#transfer-failure-exactly-measured','Two physical restores with the same source and unchanged upstream MoapLTool both accepted preparation, transmitted 1,275 complete records, then stopped at fragment 20 of record 1276 after 320 of 2,037 bytes. Phase 43 usbmon independently captured the partial completion; handset remained operational after reboot.','Device-side cause, application consumption, and persistence remain unknown; no completed restoration is established.'),
('dtm.restore-partial-effects','DTM restoration','inferred',NULL,NULL,'P905I_DTM_RESTORATION_RESEARCH.md#phase-42-post-restore-evidence','Phase 41 validated export and Phase 42 comparison found source-like values for two earlier restore-plan records and 48 source records absent from export, all after failure. Evidence is consistent with possible partial persistent restoration.','Export absence does not prove deletion; identical files do not prove rewriting; full import semantics remain unverified.'),
('dtm.restore-usbmon-observation','USB subsystem','handset_observed',NULL,NULL,'P905I_DTM_RESTORATION_RESEARCH.md#what-usbmon-establishesand-does-not','Phase 43 passive usbmon recorded 149,826 packets with zero drops, submitted frame, 320-byte completion with status -2 after 5.000188 seconds, successful cleanup, and later disconnect during reboot.','usbmon does not prove STALL, device-side receipt, persistent writes, or unpolled activity.');
INSERT INTO finding_assessment VALUES
('dtm.restore-repeatable-failure','high','Two logs match at the failed request; independent Phase 43 usbmon confirms submitted bytes and actual length.'),
('dtm.restore-partial-effects','moderate','Manifest/content comparisons show source-like outcomes and post-failure export absences; normal handset activity/export variability remain alternatives.'),
('dtm.restore-usbmon-observation','high','Passive capture reports zero drops; interpretation is limited to host-visible transactions.');
INSERT INTO relation VALUES
('dtm.restore-repeatable-failure','dtm.export.host-complete','Import and export use the same upstream host tool but are separate capabilities'),
('dtm.restore-partial-effects','dtm.restore-repeatable-failure','Post-restore comparison provides limited context after incomplete transfer'),
('dtm.restore-usbmon-observation','dtm.restore-repeatable-failure','Independent URB evidence corroborates the short write');

-- Consolidated P905i application-system findings, sanitized for public release.
INSERT INTO finding VALUES
('iappli.java-store-architecture','i-appli application store','static_bytes',NULL,NULL,
 'IAPPLI_APPLICATION_SYSTEM.md#internal-application-store',
 'Recovered P905i specimens use numbered ADF/JAR/SP/SDF paths with shared JavaSys, entry, JavaAdl and JavaExe manager objects. The native SD restore set, file presence, JAM inventory, menu visibility and launch are distinct stages.',
 'The full entry schema and some auxiliary manager state remain unresolved.'),
('iappli.adf-wrapper-layout','Native ADF format','static_bytes',NULL,NULL,
 'IAPPLI_APPLICATION_SYSTEM.md#native-adf-wrapper-and-embedded-descriptor',
 'The installed ADF has an observed 0x9b8-byte little-endian native prefix followed by embedded JAM data. A host serializer reproduced a factory-derived installed positive control byte for byte.',
 'APTYPE semantics and several wrapper-tail fields remain unknown; format compatibility alone is not eligibility.'),
('iappli.javasys-reconstruction','JavaSys recovery','static_code',NULL,NULL,
 'IAPPLI_APPLICATION_SYSTEM.md#javasys-inventory-menu-order-and-recovery',
 'Stock code validates JavaSys CRC and has a mismatch reconstruction path that scans 100 application slots and rebuilds ordinary manager state. Physical P905i experiments corroborated order reconstruction and the Phase 88 HelloWorld registration result.',
 'Checksum mismatch is not an authorization bypass; exact treatment of every application and failure condition remains bounded to reviewed code/device evidence.'),
('iappli.sdf-conditional','SDF and application metadata','static_code',NULL,NULL,
 'IAPPLI_APPLICATION_SYSTEM.md#sdf-and-application-metadata',
 'The traced JavaSys reconstruction SDF read is conditional and correlates strongly with TrustedAPID; 3 active JavaSys applications lack SDF, and HelloWorld launched without one.',
 'This establishes that SDF is not universally required, not that all application features work without it.'),
('iappli.path-list-boundary','Native SD restoration','handset_observed',NULL,NULL,
 'IAPPLI_APPLICATION_SYSTEM.md#native-sd-backuprestore-dtm-and-path-lists',
 'The native restore consumes the card Path_List and Link_List as file inputs. Candidate bytes omitted from Path_List were not part of the effective restore set in two Phase 88 attempts.',
 'The file restore response alone does not establish later JAM enumeration, eligibility, or execution.'),
('iappli.helloworld-phase88','P905i offline application execution','handset_observed',NULL,NULL,
 'PHASE88_HELLOWORLD_SUCCESS.md#completion-evidence',
 'On 2026-12-06 the owner confirmed project-authored HelloWorld appeared in the P905i menu, launched normally, and showed expected output after the corrected native SD restore and stock JavaSys reconstruction workflow.',
 'Single physical P905i and fixture. The successful run combined complete candidate paths, checksum-triggered reconstruction, and HTTP-form outer ADF; the checksum trigger was introduced mid-experiment by the owner citing Yuu. No universal installer or cross-model compatibility is claimed.'),
('iappli.sd-bind-not-required-demonstrated','SD_BIND and application installation','handset_observed',NULL,NULL,
 'IAPPLI_APPLICATION_SYSTEM.md#phase-88-helloworld-installation-and-launch',
 'The successful HelloWorld fixture launched without adding HelloWorld-specific SD_BIND, TRUST, certificate, binding, or SDF material; stock eligibility processing remained active.',
 'This negative result is limited to the tested package and P905i; it does not establish the role of SD_BIND for unrelated storage APIs or applications.');

INSERT INTO finding_assessment VALUES
('iappli.java-store-architecture','high','Repeated reconstructed and handset-generated application-store specimens correlate numbered payload directories and shared manager objects.'),
('iappli.adf-wrapper-layout','high','The layout was compared across descriptors and byte-matched against a recovered factory-derived installed positive control.'),
('iappli.javasys-reconstruction','high','Static CRC and slot-scan code agrees with multiple physical JavaSys differentials and the Phase 88 menu result.'),
('iappli.sdf-conditional','high','Conditional read path, TrustedAPID correlation, and active no-SDF applications provide independent evidence.'),
('iappli.path-list-boundary','high','Native restore source and preserved Phase 88 pre/post snapshots show listed-path boundaries.'),
('iappli.helloworld-phase88','high','Owner physically confirmed menu presence, normal launch, and expected output; operation logs and separate captures were retained privately.'),
('iappli.sd-bind-not-required-demonstrated','high','The successful controlled fixture had no added candidate SD_BIND/security records and launched through stock checks.');

INSERT INTO relation VALUES
('iappli.java-store-architecture','iappli.javasys-reconstruction','JavaSys is one part of the broader application manager state'),
('iappli.path-list-boundary','iappli.helloworld-phase88','Candidate ADF/JAR paths had to be in the restore set for the successful run'),
('iappli.javasys-reconstruction','iappli.helloworld-phase88','Stock reconstruction populated the successful menu entry'),
('iappli.adf-wrapper-layout','iappli.helloworld-phase88','Candidate outer ADF wrapper was part of the tested fixture'),
('iappli.sdf-conditional','iappli.helloworld-phase88','HelloWorld launched without SDF'),
('iappli.sd-bind-not-required-demonstrated','iappli.helloworld-phase88','Successful case did not add app-specific SD_BIND records');

-- Aggregate DTM findings already present in the public SQLite database.
INSERT INTO finding VALUES
('dtm.cp-model-p905i','DTM CP decoding','static_code',NULL,NULL,'MoapLTool compatibility report; recovered libdtm.so analysis','Stock CP derivation consumes fixed model label P905i; host-side --device P905i successfully decoded the physical export.','The CP model label is separate from DTM session identity and is not transmitted as a DTM command.'),
('dtm.regular-profile-physical','DTM archive profile','handset_observed',NULL,NULL,'MoapLTool compatibility report; stock 525-byte record analysis','Existing upstream regular profile decoded and validated the P905i export without source modification.','Regular is operationally compatible for this export; it is not proven exclusive or an exhaustive Panasonic protocol classification.'),
('dtm.javaap-coverage','Java application store','handset_observed',NULL,NULL,'MoapLTool compatibility report; aggregate OneNAND comparison','All 62 Java-store entries matched reconstructed OneNAND listing by path and size; 55 of 56 file payloads were byte-identical.','One ScratchPad differed at equal length; cause unknown. Presence does not establish restore or fresh-install support.'),
('dtm.restore-unverified','DTM restoration','inferred',NULL,NULL,'MoapLTool compatibility report; Phases 40 and 43 follow-up','Two physical DTM restores were attempted; both accepted preparation and stopped at the same incomplete transfer. Native SD restore separately succeeded for HelloWorld in Phase 88.','Complete DTM/PDTF restoration remains unverified; this is separate from the successful native SD application installation.'),
('dtm.ready-observation-series','DTM readiness','handset_observed',NULL,NULL,'Sanitized Phase 10 and Phase 22–25 session records','Five separate P905i ready queries returned DTM choice 3/status 0; upstream CLI reported ready=false. Each query had successful session setup and normal closure. Conditions included restart, corrected clock, UIM removal, and IC Card Lock unlock.','Status 0 meaning remains unknown; no authorization denial was observed. The UIM state at the final unlocked-lock query is not explicit.'),
('dtm.backup-after-not-ready','DTM backup','handset_observed',NULL,NULL,'Sanitized ordinary backup transcript and pinned upstream flow analysis','After the five NOT READY queries, an ordinary upstream backup was accepted by the handset preparation/export sequence and validated on the host: 1,404 records, 72,666,382 content bytes.','The exact handset condition that allowed the backup is not isolated. One physical success does not guarantee all states or units.'),
('dtm.path-write-ui-error','DTM backup handset UI','handset_observed',NULL,NULL,'Owner-reported handset screen; sanitized photo evidence','After the backup progress screen, the handset displayed a generic failure stating that writing to the specified path failed, then rebooted.','Destination and causal relation to the complete host export are unknown.'),
('dtm.ready-vs-prepare-distinct','DTM readiness and backup preparation','static_code',NULL,NULL,'Pinned MoapLTool commit 2d593a2d85a2edec8e1f9be89576b584a2ebad55; sanitized physical session records','Standalone ready sends choice 2 and waits for choice 3; backup instead calls Session.prepare(0, identity), then distinct identity/export requests. Backup neither calls nor gates on standalone ready. Preserved physical records show the different outcomes.','Static source and captures do not establish whether handset-internal predicates differ, overlap, or why the responses differed. Secondary observations do not establish causality. One successful backup only.');
INSERT INTO finding_assessment VALUES
('dtm.cp-model-p905i','high','Stock binary dataflow and successful physical archive decode agree.'),
('dtm.regular-profile-physical','high','Successful decode with unchanged regular implementation proves compatibility for the tested export, not exclusivity.'),
('dtm.javaap-coverage','high','Aggregate path/size and payload comparisons against reconstructed listing; payloads remain private.'),
('dtm.restore-unverified','high','Two physical attempts establish incomplete restoration; full DTM/PDTF restoration remains unverified.'),
('dtm.ready-observation-series','high','Five preserved session outputs agree on choice 3/status 0 and normal cleanup; handset-condition notes are owner supplied.'),
('dtm.backup-after-not-ready','high','Host event transcript records preparation acceptance, export terminator and completed host validation; state causality remains unresolved.'),
('dtm.path-write-ui-error','moderate','Owner report and screen photo establish the displayed text; no evidence maps it to a specific destination.'),
('dtm.ready-vs-prepare-distinct','high','Direct source control flow identifies distinct requests, response choices, and host acceptance rules; confidence does not extend to handset-internal predicate semantics.');
INSERT INTO relation VALUES
('dtm.ready-vs-prepare-distinct','dtm.ready-observation-series','explains protocol path for'),
('dtm.ready-vs-prepare-distinct','dtm.backup-after-not-ready','explains protocol path for');

-- Reconcile the aggregate DTM rows with the latest public report wording.
UPDATE finding SET
 source='Pinned MoapLTool commit 2d593a2d85a2edec8e1f9be89576b584a2ebad55: protocol/pdtf/panasonic.py service_device, Session.prepare, backup_capture; sanitized physical session records',
 result='Standalone ready sends choice 2, waits for choice 3, and computes ready from status_code == 1. Backup instead calls Session.prepare(0, identity): choice 12/13 status 1, then choice 14/15 and choice 4/5 followed by choice 24 records. Backup neither calls nor gates on standalone ready. Five physical ready responses were choice 3/status 0; one backup preparation returned choice 13/status 1 and export was host-validated. Thus host paths and response choices differ; this is not one response interpreted two ways.',
 unresolved='Static source and captures do not establish whether handset-internal predicates differ, overlap, or why the responses differed. Secondary observations (clock, UIM, IC Card Lock, accessory indication) do not establish causality. One successful backup only.'
 WHERE id='dtm.ready-vs-prepare-distinct';
UPDATE finding SET
 result='The Phase 41 validated export and Phase 42 comparison found source-like values for two earlier restore-plan records and 48 source records absent from the export, all after transfer failure. Evidence is consistent with possible partial persistent restoration.',
 unresolved='Export absence does not prove deletion; identical files do not prove rewriting; full import semantics and causal attribution remain unverified.'
 WHERE id='dtm.restore-partial-effects';
UPDATE finding SET
 result='Two ordinary physical restores using the same source and unchanged upstream MoapLTool both accepted import preparation, transmitted 1,275 complete records, and stopped at fragment 20 of record 1276 after 320 of 2,037 bytes. Phase 43 usbmon independently captured the partial completion; the handset remained operational after reboot.',
 unresolved='The device-side cause, application consumption, and persistence of received bytes remain unknown; no completed restoration is established.'
 WHERE id='dtm.restore-repeatable-failure';
UPDATE finding SET
 result='Phase 43 passive usbmon recorded 149,826 packets with zero drops, submitted restore frame, 320-byte completion with status -2 after 5.000188 seconds, successful cleanup traffic, and later disconnect during reboot.',
 unresolved='usbmon observes host-visible URBs and does not prove STALL, device-side receipt, persistent writes, or unpolled activity.'
 WHERE id='dtm.restore-usbmon-observation';
UPDATE finding SET source='MoapLTool compatibility report; Phases 40 and 43 follow-up'
 WHERE id='dtm.restore-unverified';
UPDATE finding_assessment SET basis='Direct source control flow identifies distinct requests, response choices, and host acceptance rules; preserved physical records demonstrate both outcomes. Confidence applies to the operation distinction, not handset-internal predicate semantics.' WHERE finding_id='dtm.ready-vs-prepare-distinct';
UPDATE finding_assessment SET basis='Manifest/content comparisons show two pre-failure source-like outcomes and post-failure export absences, but ordinary handset activity and export variability remain alternatives.' WHERE finding_id='dtm.restore-partial-effects';
UPDATE finding_assessment SET basis='Two logs match at the failed request; independent Phase 43 usbmon confirms submitted bytes and actual length. Both used the same plan and protocol source.' WHERE finding_id='dtm.restore-repeatable-failure';
UPDATE finding_assessment SET basis='Two physical attempts establish incomplete restoration; full DTM/PDTF restoration remains unverified.' WHERE finding_id='dtm.restore-unverified';
UPDATE finding_assessment SET basis='Passive capture reports zero drops and correlates the URB sequence; interpretation is limited to host-visible transactions.' WHERE finding_id='dtm.restore-usbmon-observation';
UPDATE relation SET relationship='Import and export use the same validated upstream host tool but are separate capabilities' WHERE source_id='dtm.restore-repeatable-failure' AND target_id='dtm.export.host-complete';
UPDATE relation SET relationship='Independent URB evidence corroborates the repeatable short write' WHERE source_id='dtm.restore-usbmon-observation' AND target_id='dtm.restore-repeatable-failure';

-- README method hierarchy correction: native SD is the demonstrated P905i
-- application-recovery route; DTM/PDTF restoration and its emergency role
-- remain unverified.
INSERT OR REPLACE INTO finding
    (id,area,evidence,address_space,address,source,result,unresolved)
VALUES
    ('publication.native-sd-primary-20261206','publication','documented',NULL,NULL,
     'README backup/recovery section; SD_RESTORE_RESEARCH.md; Phase 46, 61, 84, 88 reports; upstream MoapLTool README section 7',
     'MoapLTool sdbackup/sdrestore with contents2 is the primary physically demonstrated P905i application-store recovery route. Phase 46 preserved the recovery set; Phase 61 restored the original inventory; Phase 84 compared pre-exit and post-startup captures; Phase 88 installed and launched HelloWorld through native SD restoration and stock processing. This does not recover complete firmware.',
     'Complete PDTF restoration has not been demonstrated on the P905i. Yuu advised against routine DTM/PDTF restoration; its proposed emergency-recovery role remains unverified.');
INSERT OR REPLACE INTO finding_assessment (finding_id,confidence,basis)
VALUES ('publication.native-sd-primary-20261206','high',
        'Multiple owner-observed physical operations and preserved native backup comparisons support application inventory recovery and the Phase 88 HelloWorld result; scope is limited to logical contents2/user-store data.');
