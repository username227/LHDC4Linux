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

## Additional release gates (not implemented yet)

- Build and install each distribution-specific package against its precise
  installed PipeWire version and confirm the three private libraries resolve
  without build-directory RPATHs or replaced native libraries.
- Run isolated D-Bus, PipeWire, WirePlumber and a virtual A2DP peer advertising
  LHDC, LDAC and SBC, including an emulated MediaTransport socket. Verify
  profiles via pactl, actual packets across profile and quality changes,
  automatic preference restoration and the telemetry property through pw-cli.
- Test upgrades and uninstall/rollback in disposable distribution images.

Physical RF congestion, Bluetooth controller behavior, device-specific
negotiation and audible playback still require hardware testing. Do not label
a distribution hardware-verified solely on CI results.
