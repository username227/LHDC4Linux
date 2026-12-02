# Shared installation target (development preview)

Build the matching private encoder, patched BlueZ backend and LHDC codec first.
Use the exact stable distribution PipeWire source including its patches. The
backend must be configured with the distribution's prefix and data directory
(usually /usr and share), so the native bluez-hardware.conf can be found.

On Arch, with a matching minimal development build:

```sh
meson setup build-package --prefix=/usr --libdir=lib --sysconfdir=/etc \
    -Dinstall_overlay=true -Dvirtual_bluetooth=false
meson test -C build-package --print-errorlogs
DESTDIR="$PWD/stage-package" meson install -C build-package
```

Requires patchelf. The install target copies and relocates libraries into the
build directory before installing; the original development binaries are
unchanged. DESTDIR stages the install without changing any live system files.
The install target does not restart services, download sources, or run tests.
No test infrastructure is installed. The virtual test is for internal
development/CI only and must not be enabled in package builds.

For Debian-family systems use the distro multiarch libdir and set
-Dnative_codec_dir to its actual native bluez5 codec directory. Override
-Dsystemd_user_unit_dir if the distro uses a different systemd user unit
directory. Set -Dstock_source, -Dbluez_backend, -Dlhdc_plugin and
-Dencoder_library for nondefault build locations.

Arch staged layout (relative to DESTDIR):

```text
usr/lib/spa-0.2-lhdc4linux/bluez5/libspa-bluez5.so
usr/lib/spa-0.2-lhdc4linux/bluez5/libspa-codec-bluez5-lhdc.so
usr/lib/spa-0.2-lhdc4linux/liblhdc4linux-encoder.so
usr/lib/systemd/user/wireplumber.service.d/50-lhdc4linux.conf
usr/bin/lhdc4linux
usr/share/applications/lhdc4linux.desktop
etc/xdg/autostart/lhdc4linux.desktop
usr/share/doc/lhdc4linux/
usr/share/licenses/lhdc4linux/
```

The LHDC codec uses an origin-relative RUNPATH to find the private encoder.
The drop-in searches the private SPA directory before the distribution's
native SPA directory. Native codecs remain owned by the distribution.
The packaged tray starts at graphical login. Existing user drop-ins can
override the packaged environment; remove obsolete development overrides only
during an intentional migration. No migration is performed by Meson.

## Binary packages

Download and extract the archive matching your distribution and exact installed
PipeWire versions. Check its version manifest and SHA256SUMS before installing.

```sh
sha256sum -c SHA256SUMS
# Arch Linux:
sudo pacman -U ./lhdc4linux-*.pkg.tar.zst
# Ubuntu or Debian (use the archive for your distribution only):
sudo apt install ./lhdc4linux_*.deb
```

Do not force installation or bypass version dependencies. On Arch, remove the
overlay before upgrading PipeWire if a matching updated overlay is not available;
do not hold back security updates to keep it installed.

Debian and Ubuntu packages attempt to reload user service definitions and
restart already-running WirePlumber services after installation, upgrade or
removal. They respect the administrator's service policy, skip inactive
services and do not fail installation if a user manager cannot be reached.
Arch packages only display manual instructions.

Restarting WirePlumber interrupts audio; disconnect Bluetooth headphones
before installing, upgrading or removing the package if possible.
On Arch, or if automatic activation/deactivation is unsuccessful on Debian
or Ubuntu, run these commands as the desktop user:

```sh
systemctl --user daemon-reload
systemctl --user restart wireplumber
```

Reconnect the headphones and run `lhdc4linux profiles` (after installation).
Restarting WirePlumber temporarily interrupts audio. The tray launches at
graphical login; for the current session run `lhdc4linux tray`.

Remove with `sudo pacman -R lhdc4linux` (Arch) or
`sudo apt purge lhdc4linux` (Debian/Ubuntu). On Arch, manually reload and
restart WirePlumber; Debian/Ubuntu attempt this automatically.
User bitrate preferences remain in the user's state directory.

Installation, all five tests and removal were validated in all five CI
containers. Upgrade-in-place, physical Bluetooth and desktop integration
outside the initial test system, and the final license/source audits remain
release checks. Development artifacts are not permanent releases.
