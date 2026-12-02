#!/usr/bin/env bash
# Development CI only; run inside a disposable distro container as root.
set -euo pipefail
target=$1
base=/tmp/lhdc-ci
out=/out
mkdir -p "$base" "$out/logs"
exec > >(tee "$out/logs/build.log") 2>&1
export DEBIAN_FRONTEND=noninteractive
case "$target" in
  arch)
    pacman -Syu --noconfirm --needed archlinux-keyring
    pacman -S --noconfirm --needed base-devel git rust meson ninja patchelf pkgconf \
      pipewire pipewire-audio libpipewire pipewire-pulse wireplumber bluez bluez-libs \
      dbus glib2 glibc libusb libgcc python libpulse python-gobject python-dbus gtk3 \
      libayatana-appindicator alsa-lib libdrm ncurses sbc liblc3 gettext glib2-devel systemd
    native=/usr/lib/spa-0.2/bluez5
    private=/usr/lib/spa-0.2-lhdc4linux
    ;;
  ubuntu-26.04|ubuntu-24.04|debian-13|debian-13-backports)
    # Explicit signed distro binary AND source repositories; never use an
    # upstream tarball in lieu of the installed Debian-family source package.
    rm -f /etc/apt/sources.list /etc/apt/sources.list.d/*.sources /etc/apt/sources.list.d/*.list
    if [[ "$target" == ubuntu-* ]]; then
      if [[ "$target" == ubuntu-26.04 ]]; then suite=resolute; else suite=noble; fi
      for s in "$suite" "$suite-updates"; do
        printf 'deb http://archive.ubuntu.com/ubuntu %s main universe\ndeb-src http://archive.ubuntu.com/ubuntu %s main universe\n' "$s" "$s"
      done >/etc/apt/sources.list
      printf 'deb http://security.ubuntu.com/ubuntu %s-security main universe\ndeb-src http://security.ubuntu.com/ubuntu %s-security main universe\n' "$suite" "$suite" >>/etc/apt/sources.list
    else
      for s in trixie trixie-updates; do
        printf 'deb http://deb.debian.org/debian %s main\ndeb-src http://deb.debian.org/debian %s main\n' "$s" "$s"
      done >/etc/apt/sources.list
      printf 'deb http://deb.debian.org/debian-security trixie-security main\ndeb-src http://deb.debian.org/debian-security trixie-security main\n' >>/etc/apt/sources.list
      if [[ "$target" == debian-13-backports ]]; then
        printf 'deb http://deb.debian.org/debian trixie-backports main\ndeb-src http://deb.debian.org/debian trixie-backports main\n' >>/etc/apt/sources.list
      fi
    fi
    # Prevent package postinst scripts from attempting to start system daemons.
    printf '#!/bin/sh\nexit 101\n' >/usr/sbin/policy-rc.d
    chmod 755 /usr/sbin/policy-rc.d
    apt-get update
    apt-get install -y --no-install-recommends ca-certificates git build-essential \
      dpkg-dev patch meson ninja-build patchelf pkg-config python3 python3-dbus python3-gi \
      dbus dbus-daemon systemd pulseaudio-utils bluez \
      libayatana-appindicator3-1 gir1.2-ayatanaappindicator3-0.1 gir1.2-gtk-3.0
    apt_args=()
    if [[ "$target" == debian-13-backports ]]; then apt_args=(-t trixie-backports); fi
    apt-get install -y --no-install-recommends "${apt_args[@]}" \
      pipewire pipewire-bin pipewire-pulse libspa-0.2-bluetooth libspa-0.2-modules wireplumber
    multiarch=$(dpkg-architecture -qDEB_HOST_MULTIARCH)
    native="/usr/lib/$multiarch/spa-0.2/bluez5"
    private="/usr/lib/$multiarch/spa-0.2-lhdc4linux"
    ;;
  *) echo "Unknown distro target: $target" >&2; exit 2;;
esac

# Keep the source checkout immutable, and build and test as a regular user.
useradd -m -s /bin/bash builder
# Copy the trusted, read-only CI checkout before invoking Git as builder.
mkdir "$base/repo"
cp -a /checkout/. "$base/repo/"
chown -R builder:builder "$base"
as_builder() { runuser -u builder -- "$@"; }
revision=$(as_builder git -C "$base/repo" rev-parse HEAD)
hash_native() { find "$native" -type f -name '*.so' -print0 | sort -z | xargs -0 sha256sum; }
hash_native >"$out/logs/native-before.sha256"
test -s "$out/logs/native-before.sha256"
cd "$base/repo"
printf 'target=%s\nproject_commit=%s\n' "$target" "$revision" >"$out/logs/versions.txt"
if [[ "$target" == arch ]]; then
  pacman -Q pipewire pipewire-audio libpipewire pipewire-pulse wireplumber >>"$out/logs/versions.txt"
  # Record the exact official recipe corresponding to the installed package.
  bash packaging/ci/audit-arch.sh "$out/logs"
  # The standalone PKGBUILD uses the release tag. CI builds this exact checkout.
  sed -i 's|git+${url}.git#tag=v${pkgver}|git+file:///tmp/lhdc-ci/repo#commit='"$revision"'|' PKGBUILD
  grep -Fq "git+file:///tmp/lhdc-ci/repo#commit=$revision" PKGBUILD
  as_builder makepkg -C --noconfirm --log
  shopt -s nullglob
  packages=(lhdc4linux-[0-9]*-x86_64.pkg.tar.zst)
  [[ "${#packages[@]}" == 1 ]]
  package="$PWD/${packages[0]}"
  source_tree="$PWD/src/pipewire-stock"
  pacman -Qip "$package" >"$out/logs/package-info.txt"
  pacman -Qlp "$package" >"$out/logs/package-files.txt"
  pacman -U --noconfirm "$package"
else
  dpkg-query -W pipewire pipewire-bin pipewire-pulse libpipewire-0.3-0t64 \
    libspa-0.2-bluetooth libspa-0.2-modules wireplumber >>"$out/logs/versions.txt"
  source_version=$(dpkg-query -W -f='${source:Version}' libspa-0.2-bluetooth)
  mkdir "$base/distro-source"
  chown builder:builder "$base/distro-source"
  (cd "$base/distro-source"; as_builder apt-get source --only-source "pipewire=$source_version")
  mapfile -t sources < <(find "$base/distro-source" -mindepth 1 -maxdepth 1 -type d -name 'pipewire-*')
  [[ "${#sources[@]}" == 1 ]]
  source_tree="${sources[0]}"
  grep 'define SPA_VERSION_BLUEZ5_CODEC_MEDIA' "$source_tree/spa/plugins/bluez5/media-codecs.h" | tee -a "$out/logs/versions.txt"
  abi=$(awk '$1 == "#define" && $2 == "SPA_VERSION_BLUEZ5_CODEC_MEDIA" {print $3}' "$source_tree/spa/plugins/bluez5/media-codecs.h")
  case "$abi" in
    16) ;;
    7)
      [[ "$target" == ubuntu-24.04 && "${source_version#*:}" == 1.0.5-* ]] || {
        echo "No reviewed ABI-7 source port for $target $source_version" >&2; exit 1;
      }
      ;;
    12)
      # ABI-12 port is initially scoped to Debian's PipeWire 1.4.2.
      [[ "$target" == debian-13 && "${source_version#*:}" == 1.4.2-* ]] || {
        echo "No reviewed ABI-12 source port for $target $source_version" >&2; exit 1;
      }
      ;;
    *) echo "Native codec ABI $abi requires a version-specific port; refusing an incompatible binary." >&2; exit 1;;
  esac
  wp_version=$(dpkg-query -W -f='${Version}' wireplumber)
  rust_packages=(rustc cargo)
  if [[ "$target" == ubuntu-24.04 ]]; then
    [[ "$wp_version" == 0.4.17-* ]] || { echo "Unreviewed WirePlumber version: $wp_version"; exit 1; }
    # The encoder needs Rust >=1.82; use Ubuntu's versioned toolchain.
    rust_packages=(rustc-1.85 cargo-1.85)
  else
    dpkg --compare-versions "$wp_version" ge 0.5 || { echo "WirePlumber 0.4 requires a separate port"; exit 1; }
  fi
  apt-get install -y --no-install-recommends "${apt_args[@]}" "${rust_packages[@]}" gettext \
    libasound2-dev libdrm-dev libncurses-dev libdbus-1-dev libbluetooth-dev \
    libusb-1.0-0-dev libglib2.0-dev libudev-dev libsbc-dev liblc3-dev
  [[ "$(dpkg-query -W -f='${source:Version}' libspa-0.2-bluetooth)" == "$source_version" ]]
  as_builder bash packaging/ci/build-deb.sh "$target" "$source_tree" "$native" "$out/logs"
  package=$(find "$base/repo/dist" -maxdepth 1 -name 'lhdc4linux_*.deb' -type f)
  test -f "$package"
  dpkg-deb -I "$package" >"$out/logs/package-info.txt"
  dpkg-deb -c "$package" >"$out/logs/package-files.txt"
  apt-get install -y --no-install-recommends "$package"
fi

# Test the actual installed artifacts, not unstripped build-tree copies.
test -s /usr/share/licenses/lhdc4linux/encoder/inventory.json
cp /usr/share/licenses/lhdc4linux/encoder/inventory.json "$out/logs/encoder-licenses.json"
hash_native >"$out/logs/native-installed.sha256"
cmp "$out/logs/native-before.sha256" "$out/logs/native-installed.sha256"
for library in "$private/bluez5/libspa-bluez5.so" "$private/bluez5/libspa-codec-bluez5-lhdc.so" "$private/liblhdc4linux-encoder.so"; do
  test -f "$library"
  readelf -d "$library" >>"$out/logs/elf.txt"
  ldd "$library" | tee -a "$out/logs/elf.txt"
done
if grep -q 'not found' "$out/logs/elf.txt"; then
  echo 'Unresolved runtime dependency' >&2
  exit 1
fi
[[ "$(patchelf --print-rpath "$private/bluez5/libspa-codec-bluez5-lhdc.so")" == '$ORIGIN/..' ]]
[[ -z "$(patchelf --print-rpath "$private/bluez5/libspa-bluez5.so")" ]]
[[ -z "$(patchelf --print-rpath "$private/liblhdc4linux-encoder.so")" ]]
as_builder meson setup build-ci-installed \
  -Dstock_source="$source_tree" -Dnative_codec_dir="$native" \
  -Dbluez_backend="$private/bluez5/libspa-bluez5.so" \
  -Dlhdc_plugin="$private/bluez5/libspa-codec-bluez5-lhdc.so" \
  -Dencoder_library="$private/liblhdc4linux-encoder.so" \
  -Dvirtual_bluetooth=true -Dinstall_overlay=false
# Always preserve test results, including failures. No optional fifth test.
status=0
as_builder meson test -C build-ci-installed --print-errorlogs --verbose || status=$?
cp -a build-ci-installed/meson-logs/. "$out/logs/"
(( status == 0 )) || exit "$status"
python3 - "$out/logs/testlog.junit.xml" <<'PY'
import sys, xml.etree.ElementTree as ET
root = ET.parse(sys.argv[1]).getroot()
cases = list(root.iter("testcase"))
expected = {"encoder-configurations", "adaptive-state-machine", "controller",
            "binary-codec-integration", "virtual-bluetooth-integration"}
actual = {c.attrib["name"].rsplit(":", 1)[-1].rsplit(" / ", 1)[-1].strip() for c in cases}
if len(cases) != 5 or actual != expected or any(
        c.find(tag) is not None for c in cases for tag in ("failure", "error", "skipped")):
    raise SystemExit(f"Expected five passing tests, got {actual}")
PY

# Check uninstall and rollback at the filesystem/package level in the container.
if [[ "$target" == arch ]]; then
  pacman -R --noconfirm lhdc4linux
else
  dpkg --purge lhdc4linux
fi
test ! -e "$private/bluez5/libspa-bluez5.so"
test ! -e "$private/bluez5/libspa-codec-bluez5-lhdc.so"
test ! -e "$private/liblhdc4linux-encoder.so"
test ! -e /usr/bin/lhdc4linux
test ! -e /etc/xdg/autostart/lhdc4linux.desktop
test ! -e /usr/lib/systemd/user/wireplumber.service.d/50-lhdc4linux.conf
test ! -e /lib/systemd/user/wireplumber.service.d/50-lhdc4linux.conf
hash_native >"$out/logs/native-removed.sha256"
cmp "$out/logs/native-before.sha256" "$out/logs/native-removed.sha256"
mkdir "$out/packages"
cp "$package" "$out/packages/"
cp "$out/logs/versions.txt" "$out/packages/"
(cd "$out/packages"; sha256sum "$(basename "$package")") >"$out/packages/SHA256SUMS"
echo "All five tests and package removal checks passed: $target"
