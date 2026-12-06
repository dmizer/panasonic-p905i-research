# Excluded publication inputs

This manifest explains the intentional boundary of the public research package. It is not an inventory of every file in the private workspace; sensitive inputs are identified by category, not by owner-specific path or content.

| Excluded category | Reason |
| --- | --- |
| Original NOR, OneNAND, OOB, and handset firmware/update images | Proprietary firmware; may contain protected code or device-specific data; redistribution rights and corresponding-source status are unresolved. |
| Reconstructed Cramfs/partition images and extracted bootloader, kernel, module, library, JAM, Java application, and utility binaries | Firmware-derived executable contents; no permission to redistribute the exact extracted builds has been established. |
| Factory/installed DoJa JAR/JAM/ADF packages and SDK samples | Third-party application/SDK material; no redistribution license is established. |
| Panasonic/DoCoMo Datalink installers, Windows drivers, CAB/EXE/SYS/DLL payloads | Third-party software and driver distribution rights are unresolved. |
| Personal microSD/card snapshots, application bindings, card identifiers, private app metadata, and files | Owner data and potentially bound/protected content. |
| Raw USB/DTM packet captures, original handset photos, credentials, serials, private URLs, and local paths | Privacy/security and provenance; raw captures and originals remain private. Four owner-authorized handset-screen copies are published under `artifacts/moapltool/` and `artifacts/helloworld/`; they were visually reviewed, re-encoded, orientation normalized, and stripped of camera metadata. The HelloWorld images show only app output and the ordinary application menu. No photo originals or EXIF are published. |
| Authentication bypasses, secrets, or instructions to disable integrity checks | Outside the research package's safety and security scope. |
| Compiled QEMU binary, complete upstream QEMU source/build directory, Ghidra databases/projects, and temporary compiler outputs | Large/reproducible or third-party artifacts; users build the small authored overlay against separately acquired QEMU 10.0.13 source. |

The separate private archive at the owner's machine retains hashes and provenance for extracted firmware-related binaries. Its contents are not part of this repository. Public analysis tables and sanitized summaries are included where they contain research findings rather than payload bytes.

The DTM backup itself is not included: no decoded records, archive, EEPROM/NO_CLEAR_BSS payloads, application files, or raw transport logs are part of the publication.
