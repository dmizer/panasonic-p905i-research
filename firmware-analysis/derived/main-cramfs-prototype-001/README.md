# P905i modified stock prototype 001

`main.cramfs` is the exact 115,867,648-byte reconstruction at NOR extent `[0x00b80000,0x07a00000)`. It contains the existing ARM timestamp probe and the additional mode-5 WM registration for ID 1799. Its SHA-256 is `918a9bfd38f04faee6a521de1f242463738fa5fe64b398a7e37f5b7d47daae77`. This archive preserves the changed component and the simulated NOR plan. The whole-NOR overlay was a disposable comparison image.

- `p905i_probe.arm` and `wm_5.cnf` are the exact files embedded in the image.
- `new-row.bin` and `new-row.trace` record the isolated stock WM parser result.
- `preflight.json` records the complete modeled NOR diff and simulated readback.
- The builder and its original-image digest are in [cramfs_lab.py](../../cramfs_lab.py). The status of boot validation is in [main-Cramfs analysis](../../MAIN_CRAMFS_DEPLOYMENT.md#boot-time-validation).

Run `sha256sum -c SHA256SUMS` from this directory to verify the baseline artifacts.

## Startup evidence

`wm-resident-replay-entry.S` is the host-only replacement entry for the existing WM parser replay builder (referenced artifact excluded from this release). The isolated ARM1136 run exposed the archived `wm_5.cnf` read-only at `/usr/local/etc/wm/wm_5.cnf`, using the original fixture's dependency manifest and syscall filter. The entry invokes the unmodified stock parser, checks that ID 1799 is the final record with status 1 and flags 0, and calls the stock resident scan at that index. The host WM fixture SHA-256 was `8154772577e5976c716c0d531b02f5f5b1b4f85c5bda13bd5fd40d7147e62593`.

`wm-resident-replay.trace` records the path through `0x31618`, both unset attribute tests at `0x313c8` and `0x313d0`, the skip at `0x313d8`, and exit 0. The launch call at `0x31568` and launcher entry at `0x31654` were included in the trace filter and were unreached. The binary record output matched `new-row.bin` exactly. Run `sha256sum -c SHA256SUMS.startup` to verify the additional evidence.
