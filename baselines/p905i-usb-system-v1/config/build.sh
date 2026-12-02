#!/bin/bash
set -euo pipefail
root=$(cd -- "$(dirname -- "$0")/.." && pwd)
src=$root/qemu-source
build=$root/build
prefix=$root/deps
meson=$prefix/usr/bin/meson
ninja=$prefix/usr/bin/ninja
export PATH="$prefix/usr/bin:$PATH"
export PYTHONPATH="$prefix/usr/lib/python3/dist-packages${PYTHONPATH:+:$PYTHONPATH}"
export PKG_CONFIG_PATH="$prefix/usr/lib/x86_64-linux-gnu/pkgconfig${PKG_CONFIG_PATH:+:$PKG_CONFIG_PATH}"
export LDFLAGS="-L$prefix/usr/lib/x86_64-linux-gnu${LDFLAGS:+:$LDFLAGS}"
export CFLAGS="-I$prefix/usr/include${CFLAGS:+ $CFLAGS}"
unset PKG_CONFIG_LIBDIR PKG_CONFIG_SYSROOT_DIR
if [[ ! -f $build/build.ninja ]]; then
  printf 'CONFIG_P905I=y\nCONFIG_GENERIC_LOADER=y\n' > "$build/p905i.mak"
  (cd "$build" && "$src/configure" --target-list=arm-softmmu --with-devices-arm=p905i \
    --without-default-devices --without-default-features --enable-tcg \
    --disable-docs --disable-tools --disable-user --disable-guest-agent \
    --disable-download --disable-install-blobs --disable-werror -Dfdt=enabled \
    --prefix="$root/install")
fi
"$ninja" -C "$build" qemu-system-arm
