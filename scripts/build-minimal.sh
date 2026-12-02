#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-3.0-or-later
set -euo pipefail
cd -- "$(dirname -- "$0")/.."
test -d work/pipewire && test -d work/encoder
test "$(git -C work/pipewire rev-parse HEAD)" = 7bd4a212127088e80570a125414e474fce58611d
if [[ -e work/pipewire-stock ]]; then
    echo 'Refusing to overwrite work/pipewire-stock' >&2
    exit 1
fi
git clone --depth 1 --branch 1.6.12 https://github.com/PipeWire/pipewire.git work/pipewire-stock
python3 scripts/backport-lhdc.py work/pipewire-stock work/pipewire
git -C work/pipewire-stock diff --check
make -C work/encoder PREFIX="$PWD/work/stage" install
PKG_CONFIG_PATH="$PWD/work/stage/lib/pkgconfig" \
    meson setup work/pipewire-stock/build-minimal work/pipewire-stock \
    --prefix=/usr --libdir="${PIPEWIRE_LIBDIR:-lib}" --datadir=share \
    -Dauto_features=disabled -Dspa-plugins=enabled -Dbluez5=enabled -Ddbus=enabled \
    -Dbluez5-backend-hsp-native=enabled -Dbluez5-backend-hfp-native=enabled \
    -Dbluez5-backend-ofono=enabled -Dbluez5-backend-native-mm=disabled \
    -Dbluez5-backend-hsphfpd=disabled -Dlibusb=enabled -Dbluez5-codec-lc3=enabled \
    -Dtests=disabled -Dexamples=disabled -Ddocs=disabled -Dman=disabled
ninja -C work/pipewire-stock/build-minimal \
    spa/plugins/bluez5/libspa-bluez5.so \
    spa/plugins/bluez5/libspa-codec-bluez5-lhdc.so
mkdir -p work/runtime-minimal/bluez5
for lib in libspa-bluez5.so libspa-codec-bluez5-lhdc.so; do
    ln -sfn "$PWD/work/pipewire-stock/build-minimal/spa/plugins/bluez5/$lib" \
        "work/runtime-minimal/bluez5/$lib"
done
echo 'Built isolated two-library overlay. No active audio configuration changed.'
