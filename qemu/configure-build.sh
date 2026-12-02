#!/bin/sh
# Configure and build QEMU 10.0.13 ARM system emulation after apply-p905i.sh.
set -eu
if [ "$#" -ne 2 ]; then echo "usage: $0 QEMU_SOURCE EMPTY_BUILD_DIRECTORY" >&2; exit 2; fi
src=$(CDPATH= cd -- "$1" && pwd)
bld=$(CDPATH= cd -- "$2" && pwd)
[ "$src" != "$bld" ] || { echo "source and build directories must differ" >&2; exit 2; }
[ ! -e "$bld/build.ninja" ] || { echo "build directory must be empty" >&2; exit 2; }
cd "$bld"
"$src/configure" --target-list=arm-softmmu --with-devices-arm=p905i \
  --without-default-devices --without-default-features --enable-tcg \
  --disable-docs --disable-tools --disable-user --disable-guest-agent \
  --disable-download --disable-install-blobs --disable-werror -Dfdt=enabled
ninja qemu-system-arm
