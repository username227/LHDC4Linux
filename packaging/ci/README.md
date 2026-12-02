# Distribution package CI

The workflow builds in native x86_64 distribution containers. Each successful job uploads its installable package, checksums, version manifest, and separate test diagnostics. No release is published. A failed job never uploads an installation package. All five tests are mandatory, including the virtual BlueZ integration suite; the ordinary Arch PKGBUILD still runs the four lightweight tests.

Targets: Arch (current pinned package), Ubuntu 26.04, Debian 13 with explicitly enabled official trixie-backports, Debian 13 stock, and Ubuntu 24.04 (Mint 22 base). Stock Debian 13 uses the CI-verified native ABI-12 port; Ubuntu 24.04 uses the CI-verified native ABI-7 and WirePlumber 0.4 port. Physical device testing and release review are separate. Debian backports artifacts are NOT compatible with stock Debian or LMDE unless the user already has matching backports packages installed. No automatic distro upgrade is performed on the user's computer.

Debian-family builds extract the exact source version of the installed libspa Bluetooth package, including distribution patches. Arch initially reuses the tested PKGBUILD's upstream 1.6.12 source and exact package pins; the Arch downstream source audit remains required before public release and is performed separately from the functional build matrix. Distro jobs run independently, with fail-fast disabled. All five suites run against installed private libraries and native codecs. Filesystem rollback checks compare native codec hashes before install, after install and after removal. Physical Bluetooth radio/device tests and GUI desktop tests are separate.

Push a change to development or main, or create a version tag, to trigger CI. Download only the artifact matching your distribution and exact PipeWire dependency versions, and inspect the logs. No release is published automatically and no AUR changes are made. Run 20 passed all five targets on three consecutive attempts; release assets must be built from the final reviewed tag.

Packaging applies `patches/encoder-fixed-rates.patch` and the ABI-specific consolidated patch (`patches/pipewire-lhdc.patch` for ABI 16, `patches/pipewire-lhdc-abi12.patch` for Debian 13 ABI 12, `patches/pipewire-lhdc-abi7.patch` for Ubuntu 24.04 ABI 7) directly to the extracted sources with zero fuzz. The consolidated patch is generated against upstream PipeWire 1.6.12 from donor commit `7bd4a212127088e80570a125414e474fce58611d`, the six historical PipeWire patches (fixed-rates, live-quality, abr-probe, adaptive, recovery, early-congestion), and the existing backport and telemetry transformations. Those incremental patches and scripts remain as development history. Other distro versions must pass exact-context patch application and all compatibility tests; version-specific patch variants may be necessary. No donor repository is downloaded during packaging.

## PipeWire update monitoring

The separate **PipeWire update checks** workflow runs every six hours (UTC),
on changes to the monitoring configuration, or manually from Actions on main.
It compares repository PipeWire versions against the published versions in
`published-pipewire-versions.json`. Only changed targets are rebuilt using
all five existing functional tests and installation/removal checks. Successful
candidates are cached by target, version and project commit; failed candidates
are retried at the next check. Use **force_rebuild** to rebuild a changed target
even if a candidate previously passed. Update the baseline when replacement
binaries are published.

Arch candidates change the source tag and exact dependency pin only in the
disposable CI checkout. Debian-family builds continue using exact distribution
source. Incompatible source or ABI changes fail rather than bypassing tests.
Review the resulting artifacts, update the permanent package recipes (including
the external AUR recipe), bump package release numbers as appropriate, and
publish replacement binaries explicitly. No releases or AUR changes are automatic.
