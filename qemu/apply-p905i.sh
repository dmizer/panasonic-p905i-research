#!/bin/sh
# Apply the P905i board additions to a clean QEMU 10.0.13 source tree.
set -eu
if [ "$#" -ne 1 ]; then echo "usage: $0 QEMU_SOURCE" >&2; exit 2; fi
src=$(CDPATH= cd -- "$1" && pwd)
repo=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
[ -f "$src/VERSION" ] || { echo "not a QEMU source tree" >&2; exit 2; }
case "$(cat "$src/VERSION")" in 10.0.13*) ;; *) echo "requires QEMU 10.0.13" >&2; exit 2;; esac
cp "$repo"/qemu/hw/arm/p905i*.c "$src/hw/arm/"
cp "$repo"/qemu/hw/arm/p905i-fb-lab.h "$src/hw/arm/"
cp "$repo"/qemu/configs/devices/arm-softmmu/p905i.mak "$src/configs/devices/arm-softmmu/"
grep -q '^config P905I$' "$src/hw/arm/Kconfig" || printf '\nconfig P905I\n    bool\n    depends on TCG\n' >> "$src/hw/arm/Kconfig"
grep -q "CONFIG_P905I" "$src/hw/arm/meson.build" || sed -i "2a arm_ss.add(when: 'CONFIG_P905I', if_true: files('p905i.c', 'p905i-usb.c', 'p905i-uart.c', 'p905i-display-lab.c', 'p905i-fb-lab.c', 'p905i-gpio-lab.c'))" "$src/hw/arm/meson.build"
echo "P905i additions installed in $src; configure/build using the documented QEMU recipe."
