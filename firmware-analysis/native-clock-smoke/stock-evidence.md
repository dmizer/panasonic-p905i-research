# P905i native clock evidence and reproduction

## Inputs and extraction

Run from the project root. The raw NOR path in this recipe is the analysis copy. The kernel range begins on the raw kernel boundary. Commands write only to a temporary directory.

```bash
p905i_clock_evidence=$(mktemp -d)
p905i_cramfs=firmware-analysis/derived/layout/nor-00b80000.cramfs
7z e -so "$p905i_cramfs" usr/X11R6/bin/Xfbdev > "$p905i_clock_evidence/Xfbdev"
for p905i_module in lcddrv idle ramoff; do
  7z e -so "$p905i_cramfs" "lib/modules/2.4.20/$p905i_module.o" \
    > "$p905i_clock_evidence/$p905i_module.o"
done
dd if=firmware-analysis/raw/dump_nor.bin of="$p905i_clock_evidence/kernel-tail.bin" \
  iflag=skip_bytes skip=$((0x07b40000)) status=none
sha256sum "$p905i_clock_evidence"/*.o "$p905i_clock_evidence/Xfbdev"
arm-none-eabi-readelf -hlW "$p905i_clock_evidence/Xfbdev"
```

| Cramfs extraction | SHA-256 |
| --- | --- |
| `usr/X11R6/bin/Xfbdev` | `1cb02116f322766d851ba4b3636e0a841f0a3d12b2eb4179783087f4a1af6a44` |
| `lib/modules/2.4.20/lcddrv.o` | `093826bc01e9eac4406c0db09174436ca866ce0a2e3e1e6d118d2283b2114c24` |
| `lib/modules/2.4.20/idle.o` | `6a00f762eea718b236e3757b7469f73e6a894ff629636ce94d8deaa30526060e` |
| `lib/modules/2.4.20/ramoff.o` | `91acf7ea8ad28c772c3a560028ae3f7ef31901f9f682e2b9bab8d59aa85f80ae` |

## Userspace calls and driver symbols

`arm-none-eabi-objdump -d --start-address=0x387b0 --stop-address=0x388d0 "$p905i_clock_evidence/Xfbdev"` covers framebuffer setup. The prelinked jump table resolves these PLT addresses using `PC + 8` at the first PLT instruction. Read little-endian words in the second load segment at file offset `VA - 0x10000`. For the literal pool and strings in the first load segment the offset is `VA - 0x8000`.

| PLT address | GOT address | Recovered glibc target |
| --- | --- | --- |
| `0xa310` | `0xcfe60` | `open` `0x4125a5f0` |
| `0xa37c` | `0xcfe84` | `ioctl` `0x412635f0` |
| `0x9f50` | `0xcfd20` | `mmap` `0x4126c090` |

| Xfbdev address | Evidence |
| --- | --- |
| `0x387c4–0x387d0` | Literal at `0x389fc` points to `/dev/fb0` at `0xaee98`. `r1=2` (`O_RDWR`). |
| `0x387e8–0x38808` | `0x38a04` holds `0x4602`. Second call to ioctl sets `r1=0x4600` directly. Both branch on negative return. |
| `0x38818–0x38834` | Length from fixed-info field at state offset `0xb4`. Protection 3, flags 1, framebuffer fd and file offset 0. Compares result against `-1`. |
| `0x3886c–0x38890` | Private ioctl values from `0x38a10` (`0x4627`, third argument 32) and `0x38a14` (`0x462c`, third argument 2). Another caller at `0x89e04` has a failure string `FBIOPUT_LCD_SCREENMODE` at `0x89e18`'s literal reference. |
| `0x388c0–0x388c8` | Literal at `0x38a1c` points to `/dev/fb1` at `0xaeef0`. Opens with flag 2. |
| `0x4a174–0x4a1ac` | Literal at `0x4a208` points to `/dev/tty0` at `0xb3b2c`. Flags at `0x4a20c` equal `0x802`. Ioctl arguments `0x5603` and `0x5608` come from `0x4a1f8` and `0x4a210`. |

Use `arm-none-eabi-nm` for the relocatable module symbols and `arm-none-eabi-objdump -dr` for their calls and relocations. `lcddrv.o` has `p_lcd_disp_on` at `0x4ed4`, `p_lcd_disp_off` at `0x4f24`, `p_lcd_ioctl` at `0x5640`, `p_lcd_jump_func` at `0xd4f8` and `p_lcd_backlight_bright_set` at `0xfc1c`. `idle.o` has `ppm_idle_init` at `0x0` and `ppm_idle_judge` at `0xb68`. `ramoff.o` has an undefined `RTC_counter` import. 

For the legacy syscall evidence run

```bash
arm-none-eabi-objdump -d --start-address=0x412b78a0 --stop-address=0x412b78ac \
  firmware-analysis/derived/handoff-elf/libc-2.3.2.so
```

The function entry has ARM instruction word `ef90004e`. It is labelled `__gettimeofday@@GLIBC_2.0` by objdump. The stock loader is available in the same working-copy folder. The Cramfs listing records the `ld-linux.so.2` and `libc.so.6` symlinks. Stock filesystem listing (referenced artifact excluded from this release) · Library checksum manifest (referenced artifact excluded from this release)

## RTC initialization evidence

```bash
arm-none-eabi-objdump -D -b binary -m arm --adjust-vma=0x07b40000 \
  --start-address=0x07b4aeb0 --stop-address=0x07b4af14 \
  "$p905i_clock_evidence/kernel-tail.bin"
```

The kernel export pairs at raw NOR `0x07d51e90/94` point to `0xe7c8e078` and the string `get_rtc_time` at `0xe7d4de2c`. The pair at `0x07d51ea0/a4` points to `0xe7c8f680` and `rtc_get_time_and_adjust` at `0xe7d4de4c`. The init-like routine at raw NOR `0x07b4aec0` branches to `0x07c8e078`. It conditionally passes the same stack buffer to `0x07c8f6b8` at `0x07b4aed4`. At `0x07b4aee8` it calls `0x07bf4a44` with `r0` set to the `driver/rtc` string and stores a callback pointer on success. This establishes an RTC initialization path and the proc entry. The exact wall-clock adjustment and direct `/dev/rtc` contract remain open.

## Boot configuration

Extract individual files with `7z e -so "$p905i_cramfs" <path>`. In `etc/inittab`, the `sysinit` action runs `/etc/rc` and a `respawn` entry names `/bin/sh`. `etc/rc` loads XSR and RFS and calls `/home/rc2` at line 39. `home/rc2` sources `etc/init.d/chkconsole.sh` at line 11, loads display and RAM retention at line 34 and loads the idle module at line 82. `etc/init.d/chkconsole.sh` invokes `/usr/local/bin/chkcon`. `etc/X11/xinit/xinitrc` ends by executing `/usr/local/bin/wm`. These files show internal startup, with no externally accessible launch route established.

## Formatter test

The same `format_utc_clock` function was compiled without `P905I_ARM_TEST` and exercised using these fixed vectors. Each comparison covers all nine output bytes, including newline.

| UTC epoch seconds | Expected output excluding newline |
| --- | --- |
| 0 | `00:00:00` |
| 1 | `00:00:01` |
| 60 | `00:01:00` |
| 86399 | `23:59:59` |
| 86400 | `00:00:00` |
| 172801 | `00:00:01` |
| 2147483647 | `03:14:07` |

```bash
p905i_formatter_test=$(mktemp -d)
cat > "$p905i_formatter_test/test.c" <<'C'
#include <assert.h>
#include <string.h>

void format_utc_clock(unsigned long, char [9]);

int main(void)
{
    const unsigned long times[] = {0, 1, 60, 86399, 86400, 172801, 2147483647};
    const char *expected[] = {
        "00:00:00\n", "00:00:01\n", "00:01:00\n", "23:59:59\n",
        "00:00:00\n", "00:00:01\n", "03:14:07\n",
    };
    for (unsigned int i = 0; i < sizeof(times) / sizeof(times[0]); i++) {
        char output[9];
        format_utc_clock(times[i], output);
        assert(memcmp(output, expected[i], sizeof(output)) == 0);
    }
    return 0;
}
C
cc -O2 -Wall -Wextra -Werror firmware-analysis/native-clock-smoke/clock.c \
  "$p905i_formatter_test/test.c" -o "$p905i_formatter_test/test"
"$p905i_formatter_test/test"
```
