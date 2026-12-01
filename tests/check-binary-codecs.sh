#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-3.0-or-later
# Usage: check-binary-codecs.sh STOCK_SOURCE LHDC_PLUGIN SYSTEM_BLUEZ_PLUGIN_DIR
# Use the matching distro-patched source and real installed native codecs.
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
cc -std=gnu11 -O2 -Wall -Wextra -Wno-unused-parameter \
    -I"$stock/spa/include" -I"$stock/spa/plugins/bluez5" \
    tests/check_binary_codecs.c -o "$tmp/check-codecs" -ldl
extra=()
for lib in "$native"/libspa-codec-bluez5-*.so; do
    case "$(basename "$lib")" in
        libspa-codec-bluez5-ldac.so|libspa-codec-bluez5-sbc.so) ;;
        *) extra+=("$lib") ;;
    esac
done
"$tmp/check-codecs" "$plugin" "$native/libspa-codec-bluez5-ldac.so" \
    "$native/libspa-codec-bluez5-sbc.so" "${extra[@]}"
cc -std=c11 -Wall -Wextra -Werror -I"$stock/spa/plugins/bluez5" \
    tests/check_abr.c -o "$tmp/check-abr"
"$tmp/check-abr"
python3 tests/check_controller.py
