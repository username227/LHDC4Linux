# LHDC4Linux

Enhanced LHDC V5 Bluetooth audio for PipeWire.

**Development preview — not installable or released.** This branch begins the
source-level port of the Moto G84 Android test5 implementation. The fixed-rate encoder and plugin have compiled and played LHDC v5 audio on the
initial Arch Linux test system. Fixed-rate runtime switching has been verified at 600, 700 and 800 kbps.

## Fixed quality modes

| Selection | 44.1 / 48 kHz | 96 kHz | Encoder index |
|---|---:|---:|---:|
| Adaptive | 400–900 | 400–1000 | 13 |
| 256k | 256 | 256 | 1 |
| 320k | 320 | 320 | 2 |
| 400k | 400 | 400 | 3 |
| 500k | 500 | 500 | 4 |
| 600k | 600 | 600 | 5 |
| 700k | 700 | 700 | 6 |
| 800k | 800 | 800 | 7 |
| 900k | 900 | 900 | 8 |
| 1000k | 900 | 1000 | 9 (8 at low rates in plugin) |

All rates are nominal kbps. 16/24-bit PCM. 192 kHz is deliberately not exposed
by the experimental plugin; its upstream encoder table is unchanged.
The private encoder and matching plugin must be used together. The upstream
plugin's explicit fixed-quality override of the peer-advertised maximum is
retained for initial testing; the negotiated minimum is respected. Adaptive mode starts at 400 kbps and uses an experimental per-stream controller. Fixed-rate and adaptive switching are available through SPA Props.

## First milestone: offline encoder test

```sh
./scripts/prepare-sources.sh
make -C work/encoder
python3 tests/check_encoder.py work/encoder/build/liblhdc4linux-encoder.so
```

This builds locally and does **not** install anything, change WirePlumber or
restart Bluetooth. Requires git, Python 3, make, a C compiler and Rust/Cargo.
Cargo may need to download dependencies. The source preparation script pins
both repositories and applies the matching patches. It refuses to overwrite
existing work directories. The PipeWire patch is staged for later integration;
do not install it before verifying the installed PipeWire/SPA ABI and the
overlay layout.

## Experimental live fixed-rate switching

After building the matching plugin and loading it into the Bluetooth backend,
find the active LHDC sink with `wpctl status`, then run (replace NODE_ID):

```sh
pw-cli enum-params NODE_ID PropInfo
pw-cli set-param NODE_ID Props '{quality=6}' # 700k
pw-cli set-param NODE_ID Props '{quality=7}' # 800k
pw-cli enum-params NODE_ID Props
```

The property values are the encoder indices in the table, not kbps.
The reported property is the requested quality; negotiated minimums and
sample-rate ceilings can clamp the actual rate. Actual encoded output needs
capture-based verification. Quality 13 selects adaptive mode.
Runtime quality changes are not persisted across node recreation.

## Adaptive feedback calibration

See [the Android test5 policy and Linux feedback plan](docs/adaptive.md).
The opt-in ABR probe measures congestion without changing fixed rates. Adaptive mode uses the Android test5 state machine with provisional Linux thresholds.

## Scope

- Fixed quality tables, sample-rate-dependent ceilings and matching index mapping.
- Experimental: runtime PipeWire quality properties and fixed-rate live switching.
- Experimental: per-session adaptive bitrate management using real transport feedback.
- Experimental: CLI and GTK tray controller ([instructions](docs/controller.md)).
- No custom audio server, PulseAudio/BlueALSA backend or mandatory daemon.

## Upstream sources

The encoder patch targets [DBeidachazi/liblhdcv5](
https://github.com/DBeidachazi/liblhdcv5/tree/0df76b08196dc26e460404189279b17a7101af74), an Apache-2.0
Linux wrapper for the Android 17 AOSP LHDC V5 encoder.
The codec patch targets [DBeidachazi/pipewire](
https://github.com/DBeidachazi/pipewire/tree/7bd4a212127088e80570a125414e474fce58611d).
The upstream encoder remains Apache-2.0 and the modified SPA codec remains MIT.
Retain their copyright and license notices. Project-owned scripts/documentation
are under the repository's GPL license. The patches retain the licenses of
their respective target source files.

No Android binary, offsets, device-specific module or Java hook is needed
for the Linux source port.

## Cross-distribution testing

See [distribution validation](docs/distribution-testing.md) for the hardware-independent binary integration gate and remaining release tests.

## Known restart issue (under investigation)

On the initial Arch test system, restarting WirePlumber while the headphones
are connected can leave only the low-quality HFP/mSBC headset profile. BlueZ
registers all local codec endpoints but the remote A2DP endpoints are absent.
Disconnecting and reconnecting the headphones restores A2DP and the codec
list. This appears to be an upstream reconnection issue; a stock-backend
control test is still pending. LHDC4Linux does not automatically disconnect
or reconnect devices to work around it.
