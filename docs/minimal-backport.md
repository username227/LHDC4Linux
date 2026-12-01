# Minimal official PipeWire backport (experimental)

Official 1.6.12 uses private Bluetooth codec ABI 16 and does not register
LHDC. The original LHDC fork uses ABI 17 and inserts LHDC in the middle of
the public codec enum. This experiment keeps the official ABI, appends LHDC
after existing A2DP IDs, adds only its capability definitions, type
registration and loader entry, and copies the already patched LHDC codec
and ABR header. Stock media-codecs.h and native codec implementations are
unchanged. The official media sink already supplies the ABR callbacks.

Use existing fully patched work/encoder and work/pipewire trees, or
prepare them from a fresh checkout with scripts/prepare-sources.sh.

    ./scripts/build-minimal.sh

This clones official PipeWire 1.6.12, prepares the backport, and builds only
libspa-bluez5.so and libspa-codec-bluez5-lhdc.so. Neither is installed.
The current development overlay remains untouched. The private encoder is
staged as in the existing development build.

For runtime testing only, back up the existing user WirePlumber override,
then set SPA_PLUGIN_DIR to work/runtime-minimal followed by /usr/lib/spa-0.2.
Do NOT include /usr/lib/spa-0.2-lhdc: its ABI-17 codecs cannot be mixed with
the ABI-16 monitor. PipeWire's loader searches colon-separated plugin
directories per library, so the official native codecs remain available.

Restart WirePlumber, verify actual loaded paths in /proc/PID/maps,
confirm LHDC and LDAC playback, all other available native profiles,
fixed-rate switching, and a fresh adaptive packet capture. Restore the
previous override if anything fails. Do not remove the original packages
until this test passes. The stock core and WirePlumber do not know the new
codec numeric ID; the backported monitor supplies its own type table and
codec name. Cross-process behavior remains to be verified.

Package version must match official PipeWire because the codec ABI is
private. Packaging and persistent bitrate selection remain pending
until hardware testing succeeds.
