# Excluded publication inputs

This manifest explains the intentional boundary of the public research package. It is not an inventory of every file in the private workspace; sensitive inputs are identified by category, not by owner-specific path or content.

| Excluded category | Reason |
| --- | --- |
| Original NOR, OneNAND, OOB, and handset firmware/update images | Proprietary firmware; may contain protected code or device-specific data; redistribution rights and corresponding-source status are unresolved. |
| Reconstructed Cramfs/partition images and extracted bootloader, kernel, module, library, JAM, Java application, and utility binaries | Firmware-derived executable contents; no permission to redistribute the exact extracted builds has been established. |
| Factory/installed DoJa JAR/JAM/ADF packages and SDK samples | Third-party application/SDK material; no redistribution license is established. |
| Panasonic/DoCoMo Datalink installers, Windows drivers, CAB/EXE/SYS/DLL payloads | Third-party software and driver distribution rights are unresolved. |
| Personal microSD/card snapshots, application bindings, card identifiers, private app metadata, and files | Owner data and potentially bound/protected content. |
| USB packet captures, handset photos, credentials, serials, private URLs, and local paths | Privacy/security and provenance; unnecessary for the reproducible public findings. |
| Authentication bypasses, secrets, or instructions to disable integrity checks | Outside the research package's safety and security scope. |
| Compiled QEMU binary, complete upstream QEMU source/build directory, Ghidra databases/projects, and temporary compiler outputs | Large/reproducible or third-party artifacts; users build the small authored overlay against separately acquired QEMU 10.0.13 source. |

The separate private archive at the owner's machine retains hashes and provenance for extracted firmware-related binaries. Its contents are not part of this repository. Public analysis tables and sanitized summaries are included where they contain research findings rather than payload bytes.
