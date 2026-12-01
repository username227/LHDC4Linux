#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-3.0-or-later
set -euo pipefail
cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.."
mkdir -p work
for target in work/encoder work/pipewire; do
    if [[ -e "$target" ]]; then
        printf 'Refusing to overwrite %s\n' "$target" >&2
        exit 1
    fi
done
prepare() {
    local url=$1 ref=$2 dir=$3 patch=$4
    git clone --no-checkout "$url" "$dir"
    git -C "$dir" checkout --detach "$ref"
    git -C "$dir" apply --check "$PWD/$patch"
    git -C "$dir" apply "$PWD/$patch"
}
prepare https://github.com/DBeidachazi/liblhdcv5.git 0df76b08196dc26e460404189279b17a7101af74 work/encoder patches/encoder-fixed-rates.patch
prepare https://github.com/DBeidachazi/pipewire.git 7bd4a212127088e80570a125414e474fce58611d work/pipewire patches/pipewire-fixed-rates.patch
git -C work/pipewire apply --check "$PWD/patches/pipewire-live-quality.patch"
git -C work/pipewire apply "$PWD/patches/pipewire-live-quality.patch"
git -C work/pipewire apply --check "$PWD/patches/pipewire-abr-probe.patch"
git -C work/pipewire apply "$PWD/patches/pipewire-abr-probe.patch"
git -C work/pipewire apply --check "$PWD/patches/pipewire-adaptive.patch"
git -C work/pipewire apply "$PWD/patches/pipewire-adaptive.patch"
git -C work/pipewire apply --check "$PWD/patches/pipewire-recovery.patch"
git -C work/pipewire apply "$PWD/patches/pipewire-recovery.patch"
git -C work/pipewire apply --check "$PWD/patches/pipewire-early-congestion.patch"
git -C work/pipewire apply "$PWD/patches/pipewire-early-congestion.patch"
printf 'Prepared pinned sources. Nothing installed.\n'
