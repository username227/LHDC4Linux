# Development package — do not publish to the AUR until release gates pass.
pkgname=lhdc4linux
pkgver=0.1.0
pkgrel=1
pkgdesc='Enhanced LHDC v5 Bluetooth audio and bitrate controller for PipeWire'
arch=('x86_64')
url='https://github.com/username227/LHDC4Linux'
license=('GPL-3.0-or-later' 'MIT' 'Apache-2.0')

# The private Bluetooth SPA backend is tied to this exact distro build.
_pwver=1.6.12
_pwpkgver=1:1.6.12-1
_project_commit=65e5b7b
_encoder_commit=0df76b08196dc26e460404189279b17a7101af74
_donor_commit=7bd4a212127088e80570a125414e474fce58611d

depends=(
  "pipewire=${_pwpkgver}"
  "pipewire-audio=${_pwpkgver}"
  "libpipewire=${_pwpkgver}"
  "pipewire-pulse=${_pwpkgver}"
  'wireplumber>=0.5'
  'bluez' 'bluez-libs' 'dbus' 'glib2' 'glibc' 'libusb' 'libgcc'
  'python' 'libpulse' 'python-gobject' 'gtk3' 'libayatana-appindicator'
)
makedepends=(
  'git' 'rust' 'meson' 'ninja' 'patchelf' 'pkgconf'
  'alsa-lib' 'libdrm' 'ncurses' 'sbc' 'liblc3' 'gettext'
)
optdepends=(
  'gnome-shell-extension-appindicator: System tray support for GNOME Shell (enable the extension)'
)
conflicts=(
  'pipewire-bluez5-lhdc-git'
  'wireplumber-lhdc-config'
  'pipewire-lhdc-meta'
)
# No replaces/provides: do not substitute for the competing implementation.
options=('!lto')

# All Git sources are selected before prepare(). The project revision is the
# tested shared-install snapshot, not the moving development branch.
source=(
  "LHDC4Linux::git+${url}.git#commit=${_project_commit}"
  "encoder::git+https://github.com/DBeidachazi/liblhdcv5.git#commit=${_encoder_commit}"
  "pipewire-donor::git+https://github.com/DBeidachazi/pipewire.git#commit=${_donor_commit}"
  "pipewire-stock::git+https://github.com/PipeWire/pipewire.git#tag=${_pwver}"
)
sha256sums=('SKIP' 'SKIP' 'SKIP' 'SKIP')

prepare() {
  cd "$srcdir/LHDC4Linux"
  mkdir -p build
  cp -a "$srcdir/encoder" build/encoder
  cp -a "$srcdir/pipewire-donor" build/pipewire
  cp -a "$srcdir/pipewire-stock" build/pipewire-stock

  git -C build/encoder apply "$PWD/patches/encoder-fixed-rates.patch"
  local patch
  for patch in fixed-rates live-quality abr-probe adaptive recovery early-congestion; do
    git -C build/pipewire apply "$PWD/patches/pipewire-$patch.patch"
  done

  # Development preview uses the upstream release already tested on Arch.
  # Before public release, audit/apply the exact Arch downstream source patches.
  python scripts/backport-lhdc.py build/pipewire-stock build/pipewire
  git -C build/pipewire-stock diff --check

  # Download locked Rust dependencies during preparation, not compilation.
  cargo fetch --locked --manifest-path build/encoder/aosp/Cargo.toml
}

build() {
  cd "$srcdir/LHDC4Linux"
  CARGO_NET_OFFLINE=true make -C build/encoder PREFIX="$PWD/build/stage" install

  PKG_CONFIG_PATH="$PWD/build/stage/lib/pkgconfig" \
    meson setup build/pipewire-stock/build-minimal build/pipewire-stock \
      --prefix=/usr --libdir=lib --datadir=share \
      --buildtype=plain --wrap-mode=nodownload \
      -Dauto_features=disabled -Dspa-plugins=enabled -Dbluez5=enabled -Ddbus=enabled \
      -Dbluez5-backend-hsp-native=enabled -Dbluez5-backend-hfp-native=enabled \
      -Dbluez5-backend-ofono=enabled -Dbluez5-backend-native-mm=disabled \
      -Dbluez5-backend-hsphfpd=disabled -Dlibusb=enabled -Dbluez5-codec-lc3=enabled \
      '-Dsession-managers=[]' \
      -Dtests=disabled -Dexamples=disabled -Ddocs=disabled -Dman=disabled

  ninja -C build/pipewire-stock/build-minimal \
    spa/plugins/bluez5/libspa-bluez5.so \
    spa/plugins/bluez5/libspa-codec-bluez5-lhdc.so

  meson setup build-package \
    --prefix=/usr --libdir=lib --sysconfdir=/etc \
    --buildtype=plain --wrap-mode=nodownload \
    -Dstock_source=build/pipewire-stock \
    -Dbluez_backend=build/pipewire-stock/build-minimal/spa/plugins/bluez5/libspa-bluez5.so \
    -Dlhdc_plugin=build/pipewire-stock/build-minimal/spa/plugins/bluez5/libspa-codec-bluez5-lhdc.so \
    -Dencoder_library=build/stage/lib/liblhdc4linux-encoder.so \
    -Dnative_codec_dir=/usr/lib/spa-0.2/bluez5 \
    -Dinstall_overlay=true -Dvirtual_bluetooth=false
  ninja -C build-package
}

check() {
  cd "$srcdir/LHDC4Linux"
  meson test -C build-package --print-errorlogs
}

package() {
  cd "$srcdir/LHDC4Linux"
  DESTDIR="$pkgdir" meson install -C build-package --no-rebuild
}
