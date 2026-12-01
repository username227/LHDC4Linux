#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-3.0-or-later
# Compatibility entry point; all tests are registered with Meson.
set -euo pipefail
cd -- "$(dirname -- "$0")/.."
if [[ $# != 3 ]]; then
    echo "usage: $0 STOCK_SOURCE LHDC_PLUGIN SYSTEM_BLUEZ_PLUGIN_DIR" >&2
    exit 2
fi
stock=$(realpath "$1")
plugin=$(realpath "$2")
native=$(realpath "$3")
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
meson setup "$tmp/build" . \
    -Dstock_source="$stock" -Dlhdc_plugin="$plugin" -Dnative_codec_dir="$native"
meson test -C "$tmp/build" --print-errorlogs
