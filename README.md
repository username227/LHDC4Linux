# LHDC4Linux

**High-resolution Bluetooth audio for Linux — with LHDC v5, adaptive bitrate control and a desktop tray application.**

LHDC4Linux brings LHDC v5 audio to PipeWire on Linux. Choose a fixed bitrate
for your listening environment, let adaptive mode adjust to connection
conditions, or switch between LHDC, LDAC and other available Bluetooth codecs
from a single interface.

It works with your existing PipeWire, WirePlumber and BlueZ installation.
No replacement audio server, custom kernel, external Bluetooth adapter or
proprietary Android binary is required.

[Downloads](https://github.com/username227/LHDC4Linux/releases) ·
[AUR](https://aur.archlinux.org/packages/lhdc4linux) ·
[Installation guide](docs/installation.md) ·
[Controller guide](docs/controller.md) ·
[Report an issue](https://github.com/username227/LHDC4Linux/issues)

## Features

- **LHDC v5:** nine fixed bitrate selections from 256 to 1000 kbps, plus
  adaptive mode.
- **High-resolution audio:** 44.1, 48 and 96 kHz at 16- or 24-bit PCM,
  subject to headset capabilities.
- **Live bitrate changes:** adjust LHDC quality without reconnecting your
  headphones or restarting the audio server.
- **Adaptive bitrate:** automatically adjusts the encoder rate in response
  to Bluetooth transport feedback.
- **Live LHDC bitrate display:** shows measured encoded audio payload rate,
  not merely the requested quality setting.
- **Desktop tray:** select Bluetooth devices, codecs and bitrate modes, and
  manage the default audio output. Starts automatically at graphical login.
- **LDAC controls:** adaptive and native fixed-quality modes.
- **Persistent settings:** remembers LHDC and LDAC quality preferences per
  Bluetooth device and restores them on codec changes and reconnects while
  the tray is running.
- **Command-line interface:** manage devices, profiles, quality and status
  without a graphical desktop.
- **Non-invasive installation:** native PipeWire codec libraries are left
  intact. Removing LHDC4Linux restores the original backend after a
  WirePlumber restart.

## Supported distributions

The initial release targets the following x86_64 distributions:

| Distribution | PipeWire version tested | WirePlumber |
|---|---|---|
| Arch Linux | 1.6.12 | 0.5 |
| Ubuntu 26.04 | 1.6.2 | 0.5 |
| Ubuntu 24.04 LTS (Linux Mint 22 base) | 1.0.5 | 0.4 |
| Debian 13 | 1.4.2 | 0.5 |
| Debian 13 with trixie-backports | 1.6.9 | 0.5 |

All five distribution targets have passed automated installation, encoder,
adaptive bitrate, controller, binary codec and virtual Bluetooth integration
tests, including removal without changes to native codec files. Physical
headset playback has been tested on Arch Linux; hardware compatibility on
other distributions is not yet independently verified.

Linux Mint 22 users can use the Ubuntu 24.04 build if their installed
PipeWire packages match its dependencies. Likewise, use the stock Debian
build on stock Debian, not the backports build unless matching backports
packages are already installed.

**Requirements:** an LHDC v5-capable Bluetooth audio device, PipeWire,
WirePlumber and BlueZ on a supported distribution. The tray requires a
desktop panel that supports AppIndicator/StatusNotifierItem icons.

The private Bluetooth backend depends on the exact distribution PipeWire
package version. Binary packages enforce these dependencies; do not bypass
them or install a package intended for a different distribution.

## Installation

Download the package for your distribution from
[GitHub Releases](https://github.com/username227/LHDC4Linux/releases), or
install from the AUR on Arch Linux. The initial public version is
[v0.1.0](https://github.com/username227/LHDC4Linux/releases/tag/v0.1.0),
published as a pre-release.

### Arch Linux

Install [lhdc4linux from the AUR](https://aur.archlinux.org/packages/lhdc4linux)
using your preferred AUR helper:

```bash
yay -S lhdc4linux
```

Alternatively, download and install the matching binary package:

```bash
sudo pacman -U ./lhdc4linux-*.pkg.tar.zst
```

As your desktop user, activate the overlay:

```bash
systemctl --user daemon-reload
systemctl --user restart wireplumber
```

### Ubuntu, Linux Mint and Debian

Install the matching distribution-specific package:

```bash
sudo apt install ./lhdc4linux_*.deb
```

The package attempts to restart already-running WirePlumber user services.
If it cannot reach your user session, run the two commands shown above.

Disconnect your Bluetooth headphones before installing or restarting
WirePlumber if possible, then reconnect them. Audio may be interrupted briefly.
If you downloaded a CI artifact, extract its ZIP archive before installing.

For more details, including removal, source builds and dependency
compatibility, see the [installation guide](docs/installation.md).

## Using LHDC4Linux

### Desktop tray

Launch **LHDC4Linux** from your applications menu, or run:

```bash
lhdc4linux tray
```

Click the headphones icon in your system tray. Select your Bluetooth
audio device, choose LHDC v5 and select a bitrate or adaptive mode.
The tray also controls native LDAC quality and other available codec profiles.

On desktops that do not show AppIndicator icons by default, enable an
appropriate panel applet or extension.

### Command line

```bash
lhdc4linux devices        # List Bluetooth audio devices
lhdc4linux profiles       # List available codecs
lhdc4linux codec lhdc     # Select LHDC v5
lhdc4linux set 800        # Select 800 kbps
lhdc4linux set adaptive   # Enable adaptive bitrate
lhdc4linux status         # Display codec, quality and live bitrate
```

No root privileges are required for ordinary controller operations.
For device selection and more examples, see the
[controller guide](docs/controller.md).

## LHDC v5 bitrate modes

| Mode | 44.1 / 48 kHz | 96 kHz |
|---|---:|---:|
| Adaptive | 400–900 | 400–1000 |
| 256k | 256 | 256 |
| 320k | 320 | 320 |
| 400k | 400 | 400 |
| 500k | 500 | 500 |
| 600k | 600 | 600 |
| 700k | 700 | 700 |
| 800k | 800 | 800 |
| 900k | 900 | 900 |
| 1000k | 900 | 1000 |

All values are nominal kbps. At 44.1 and 48 kHz, the 1000k setting is
limited to 900 kbps. The negotiated minimum and supported sample rates
also affect the available encoder settings.

Higher bitrates require a more reliable Bluetooth connection. If audio
stutters, try a lower fixed bitrate or adaptive mode. Adaptive starts at
400 kbps and adjusts according to transport feedback within its permitted
range. 192 kHz is not exposed by this implementation.

The live bitrate is calculated from encoded payload bytes and PCM frame
duration, not Bluetooth packet overhead or successful over-the-air delivery.
See [adaptive bitrate design](docs/adaptive.md) for technical details.

## How it works

LHDC4Linux installs a private PipeWire Bluetooth SPA backend, matching LHDC
codec plugin and encoder library. A WirePlumber systemd user-service drop-in
makes the private backend available alongside the distribution's native
plugins. Existing codec files are not overwritten, and native codecs
continue to be available.

The controller uses standard PipeWire and PulseAudio-compatible interfaces.
There is no separate privileged daemon. The LHDC encoder and plugin are
built from source, with extended bitrate modes and live quality controls.

## Troubleshooting

- **LHDC is not available:** confirm that your headphones support LHDC v5,
  the installed package matches your PipeWire version, and WirePlumber
  has been restarted.
- **Only the headset/HFP profile is available after a restart:** disconnect
  and reconnect the headphones. This known reconnection problem has been
  observed on Arch; its underlying cause is still under investigation.
- **Playback stutters:** reduce the fixed bitrate or enable adaptive mode.
- **Tray icon missing:** enable AppIndicator/StatusNotifierItem support
  in your desktop panel, or use the CLI.
- **PipeWire update conflicts with LHDC4Linux:** install a compatible
  LHDC4Linux update, or remove the overlay before updating PipeWire.
  Do not hold back system security updates or force dependencies.

When reporting a problem, include your Linux distribution, PipeWire and
WirePlumber versions, Bluetooth audio device, selected codec/quality and
the output of `lhdc4linux status`.

## Development and testing

The distribution CI builds and installs each candidate package and requires
five functional suites: encoder configurations, adaptive state machine,
controller, binary codec integration and virtual Bluetooth integration.
It also verifies native library integrity through installation and removal.

See [distribution validation](docs/distribution-testing.md) and
[packaging CI](packaging/ci/README.md) for build and test details.
Virtual Bluetooth testing does not replace real-world radio, headset and
desktop testing.

## Credits and license

LHDC4Linux builds on:

- [PipeWire](https://github.com/PipeWire/pipewire) and its Bluetooth SPA backend.
- [DBeidachazi/liblhdcv5](https://github.com/DBeidachazi/liblhdcv5/tree/0df76b08196dc26e460404189279b17a7101af74),
  the Linux wrapper for the Android 17 AOSP LHDC v5 encoder.
- [DBeidachazi/pipewire](https://github.com/DBeidachazi/pipewire/tree/7bd4a212127088e80570a125414e474fce58611d),
  the original LHDC integration used as the basis of the Linux port.
- The Android Open Source Project and the earlier Moto G84 LHDC test5
  bitrate implementation.

Project-owned code is licensed under [GPL-3.0](LICENSE) or later.
The upstream encoder remains Apache-2.0 and the PipeWire backend and codec
remain MIT; their respective notices and licenses apply to modified sources.
See [license notices](data/licenses/NOTICE).
