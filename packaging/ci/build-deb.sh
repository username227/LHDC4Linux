#!/usr/bin/env bash
# Build a native Debian-family binary package using the shared Meson installer.
set -euo pipefail
target=$1
stock=$(realpath "$2")
native=$3
logs=$4
root=$PWD
mkdir -p build dist
fetch_pinned() {
  git init -q "$1"
  git -C "$1" fetch --depth=1 "$2" "$3"
  git -C "$1" checkout --detach FETCH_HEAD
  [[ "$(git -C "$1" rev-parse HEAD)" == "$3" ]]
}
fetch_pinned build/encoder https://github.com/DBeidachazi/liblhdcv5.git 0df76b08196dc26e460404189279b17a7101af74
patch -d build/encoder -Np1 --fuzz=0 -i "$root/patches/encoder-fixed-rates.patch"
abi=$(awk '$1 == "#define" && $2 == "SPA_VERSION_BLUEZ5_CODEC_MEDIA" {print $3}' "$stock/spa/plugins/bluez5/media-codecs.h")
case "$abi" in
  16) pw_patch=pipewire-lhdc.patch;;
  7) pw_patch=pipewire-lhdc-abi7.patch;;
  12) pw_patch=pipewire-lhdc-abi12.patch;;
  *) echo "Unsupported native codec ABI: $abi" >&2; exit 1;;
esac
patch -d "$stock" -Np1 --fuzz=0 -i "$root/patches/$pw_patch"
if [[ "$target" == ubuntu-24.04 ]]; then
  export PATH="/usr/lib/rust-1.85/bin:$PATH"
fi
rustc --version
cargo --version
cargo fetch --locked --manifest-path build/encoder/aosp/Cargo.toml
CARGO_NET_OFFLINE=true make -C build/encoder PREFIX="$root/build/stage" install
multiarch=$(dpkg-architecture -qDEB_HOST_MULTIARCH)
PKG_CONFIG_PATH="$root/build/stage/lib/pkgconfig" \
  meson setup "$stock/build-minimal" "$stock" \
    --prefix=/usr --libdir="lib/$multiarch" --datadir=share \
    --buildtype=plain --wrap-mode=nodownload \
    -Dauto_features=disabled -Dspa-plugins=enabled -Dbluez5=enabled -Ddbus=enabled \
    -Dbluez5-backend-hsp-native=enabled -Dbluez5-backend-hfp-native=enabled \
    -Dbluez5-backend-ofono=enabled -Dbluez5-backend-native-mm=disabled \
    -Dbluez5-backend-hsphfpd=disabled -Dlibusb=enabled -Dbluez5-codec-lc3=enabled \
    '-Dsession-managers=[]' -Dtests=disabled -Dexamples=disabled -Ddocs=disabled -Dman=disabled
ninja -C "$stock/build-minimal" spa/plugins/bluez5/libspa-bluez5.so spa/plugins/bluez5/libspa-codec-bluez5-lhdc.so
unit=$(dpkg-query -L wireplumber | grep '/systemd/user/wireplumber.service$' | head -n1)
test -n "$unit"
meson setup build-deb --prefix=/usr --libdir="lib/$multiarch" --sysconfdir=/etc \
  --buildtype=plain --wrap-mode=nodownload \
  -Dstock_source="$stock" -Dnative_codec_dir="$native" \
  -Dbluez_backend="$stock/build-minimal/spa/plugins/bluez5/libspa-bluez5.so" \
  -Dlhdc_plugin="$stock/build-minimal/spa/plugins/bluez5/libspa-codec-bluez5-lhdc.so" \
  -Dencoder_library="$root/build/stage/lib/liblhdc4linux-encoder.so" \
  -Dsystemd_user_unit_dir="$(dirname "$unit")" -Dinstall_overlay=true -Dvirtual_bluetooth=false
ninja -C build-deb
meson test -C build-deb --print-errorlogs
stage="$root/build/deb-root"
DESTDIR="$stage" meson install -C build-deb --no-rebuild
mkdir -p "$stage/DEBIAN"
install -m755 "$root/packaging/debian/wireplumber-restart" "$stage/DEBIAN/postinst"
install -m755 "$root/packaging/debian/wireplumber-restart" "$stage/DEBIAN/postrm"
# Match each exact installed binary version, including distro revisions.
deps=()
for p in pipewire pipewire-bin pipewire-pulse libpipewire-0.3-0t64 libspa-0.2-bluetooth libspa-0.2-modules; do
  deps+=("$p (= $(dpkg-query -W -f='${Version}' "$p"))")
done
depends=$(printf '%s, ' "${deps[@]}")
if [[ "$target" == ubuntu-24.04 ]]; then
  depends+="wireplumber (>= 0.4.17), wireplumber (<< 0.5), "
else
  depends+="wireplumber (>= 0.5), "
fi
depends+="bluez, dbus, python3, python3-gi, pulseaudio-utils, gir1.2-gtk-3.0, gir1.2-ayatanaappindicator3-0.1, libayatana-appindicator3-1, libc6, libgcc-s1, libdbus-1-3, libusb-1.0-0"
# PKGBUILD is the authoritative package version and release.
pkgver=$(sed -n 's/^pkgver=//p' "$root/PKGBUILD")
pkgrel=$(sed -n 's/^pkgrel=//p' "$root/PKGBUILD")
[[ "$pkgver" =~ ^[0-9]+\.[0-9]+\.[0-9]+$ && "$pkgrel" =~ ^[0-9]+$ ]] || {
  echo "Invalid package version or release in PKGBUILD" >&2; exit 1;
}
version="${pkgver}-${pkgrel}+${target//-/.}"
arch=$(dpkg --print-architecture)
cat >"$stage/DEBIAN/control" <<EOF
Package: lhdc4linux
Version: $version
Architecture: $arch
Section: sound
Priority: optional
Maintainer: LHDC4Linux contributors
Homepage: https://github.com/username227/LHDC4Linux
Depends: $depends
Suggests: gnome-shell-extension-appindicator
Description: Enhanced LHDC v5 Bluetooth audio and bitrate controller for PipeWire
 Private Bluetooth SPA overlay, fixed and adaptive bitrate controls,
 and a desktop tray controller. Does not replace the native codec files.
EOF
# Debian packages preserve locally edited autostart configuration on upgrade.
printf '/etc/xdg/autostart/lhdc4linux.desktop\n' >"$stage/DEBIAN/conffiles"
dpkg-deb --root-owner-group --build "$stage" "dist/lhdc4linux_${version}_${arch}.deb"
