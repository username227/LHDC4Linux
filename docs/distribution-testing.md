# Cross-distribution validation

Use the actual distribution package's PipeWire source (including distribution
patches) and installed native codec libraries. The stock-source compatibility
backport must be completed for each supported version before running this gate.
Do not replace native codec plugins with freshly compiled copies in this test.

## Binary integration gate

```sh
meson setup build-tests
meson test -C build-tests --print-errorlogs
```

The standalone root Meson project registers four named tests:
`encoder-configurations`, `adaptive-state-machine`, `controller`, and
`binary-codec-integration`. All must pass. Meson writes a JUnit report to
`build-tests/meson-logs/testlog.junit.xml`. Paths can be overridden with
`-Dstock_source=...`, `-Dlhdc_plugin=...`, `-Dencoder_library=...`, and
`-Dnative_codec_dir=...`. The old shell entry point now delegates to Meson.

On Debian-family systems the native path is typically
`/usr/lib/$(dpkg-architecture -qDEB_HOST_MULTIARCH)/spa-0.2/bluez5`.
The private encoder must be discoverable via the packaged dynamic-linker
configuration or the development build's RUNPATH. The test does not change
any services or configuration. Run in a fresh process with no unusual
LD_PRELOAD or library overrides.

The gate opens binary SPA plugin factories, verifies the private interface
version and native codec IDs, negotiates LHDC configurations, exercises all
fixed modes and live transitions at 44.1/48/96 kHz with 16/24-bit PCM, verifies
RTP framing/sequence and actual encoded payload rate against the telemetry,
checks the low-rate 1000k clamp, and drives real adaptive callbacks with
healthy and congested synthetic queue samples. It also exercises native LDAC
quality changes and re-creates LHDC sessions while native plugins are loaded.
Every installed native codec plugin is checked for loadability and interface
ABI. Existing controller and ABR state-machine tests are included.

A pass is **binary codec compatibility**, not a claim that BlueZ or
WirePlumber has successfully switched profiles on a real or virtual peer.

## Virtual Bluetooth integration

```sh
meson configure build-tests -Dvirtual_bluetooth=true
meson test -C build-tests --suite virtual-bluetooth --verbose 2>&1 | tee /tmp/lhdc-virtual-tests.log
```

Requires the installed PipeWire, pipewire-pulse, WirePlumber (0.4 Lua or 0.5 configuration
syntax), PulseAudio utilities, dbus-run-session, busctl, Python D-Bus bindings
and PyGObject. Uses a new private D-Bus bus and temporary runtime, home and state
directories. The actual distro audio daemons load the two private SPA libraries
and stock native codecs. A synthetic BlueZ service advertises three A2DP
endpoints, responds to codec configuration, and supplies a Unix seqpacket
transport. The test checks real audio packets at multiple rates, codec profile
changes via the CLI, saved-rate restoration on codec switches, and live telemetry.

The fixture derives peer capabilities from the local codecs and restricts them
to 48 kHz. It does not emulate Bluetooth HCI/AVDTP, real BlueZ internals, RF
congestion, headset interoperability, or tray restart/reconnect behavior.
The Unix transport's TIOCOUTQ semantics differ from Bluetooth socket feedback.
The virtual test checks entering adaptive mode at its starting rate and
returning to fixed quality; it does not assert automatic upward/downward
adaptation on the synthetic socket. The required binary integration and ABR
tests exercise those transitions using controlled queue feedback.

The virtual suite is internal development/CI only, not part of ordinary package builds.
All five targets passed all five installed-package tests on three consecutive
attempts of workflow run 20 (commit cfbfa6a). The development distribution workflow
requires all five tests against each installed candidate before uploading a package.
A failed fixture must not be reported as a codec regression without investigating
its logs. See [development CI](../packaging/ci/README.md) for target details.

## Release validation status

- Build and install each distribution-specific package against its precise
  installed PipeWire version and confirm the three private libraries resolve
  without build-directory RPATHs or replaced native libraries.
- Require all five Meson tests in internal distribution CI; add device-loss and
  tray restoration coverage when practical. Keep the virtual test opt-in for
  ordinary local builds, since it requires additional daemon and D-Bus dependencies.
- Validate the shared Meson installation target (see [installation](installation.md)),
  audit upstream and transitive dependency license notices, and enforce the exact
  distribution PipeWire package version in each package's dependency metadata.
  Neither Meson nor the package build may restart live user services.
  Debian/Ubuntu maintainer scripts may refresh already-running user services
  during package installation/removal; Arch prints manual instructions.
- Test upgrades and uninstall/rollback in disposable distribution images.

Physical RF congestion, Bluetooth controller behavior, device-specific
negotiation and audible playback still require hardware testing. Do not label
a distribution hardware-verified solely on CI results.

## Older PipeWire compatibility

Development CI includes an initial source-specific ABI-12 port for Debian 13
(PipeWire 1.4.2). It uses the distro's original ABI-12 headers and native
plugins, with a separate consolidated patch adapting the codec callback
signature and main-loop telemetry lifecycle. Both ABI-12 and ABI-16 builds
must pass the same five tests and package removal checks. The ABI-12 port has passed the complete CI matrix; hardware testing remains separate.

Ubuntu 24.04 uses PipeWire 1.0.5 (ABI 7) and WirePlumber 0.4.17. An
experimental source-specific ABI-7 patch adapts the older callback signatures
and telemetry lifecycle. The virtual fixture uses WirePlumber 0.4 Lua
configuration instead of 0.5 fragments; the installed overlay still uses
the same systemd environment drop-in. All five tests remain mandatory.
The encoder builds with Ubuntu's versioned Rust 1.85 toolchain. The ABI-7 port has passed the complete CI matrix; hardware testing remains separate.
