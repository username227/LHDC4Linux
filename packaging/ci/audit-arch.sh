#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-3.0-or-later
# Match the official recipe to the installed package's embedded recipe hash.
set -euo pipefail
logs=$1
version=$(pacman -Q pipewire | cut -d' ' -f2)
filename="pipewire-${version#*:}-x86_64.pkg.tar.zst"
package="/var/cache/pacman/pkg/$filename"
if [[ ! -f "$package" ]]; then
  pacman -Sw --noconfirm pipewire
fi
test -f "$package"
bsdtar -xOf "$package" .BUILDINFO >"$logs/arch-pipewire.BUILDINFO"
expected=$(awk -F ' = ' '$1 == "pkgbuild_sha256sum" {print $2}' "$logs/arch-pipewire.BUILDINFO")
[[ "$expected" =~ ^[a-f0-9]{64}$ ]]
audit=$(mktemp -d)
git clone --quiet --filter=blob:none --no-checkout https://gitlab.archlinux.org/archlinux/packaging/packages/pipewire.git "$audit/recipe"
match=
while IFS= read -r tag; do
  if git -C "$audit/recipe" show "$tag:PKGBUILD" >"$audit/PKGBUILD" 2>/dev/null &&
      [[ "$(sha256sum "$audit/PKGBUILD" | cut -d' ' -f1)" == "$expected" ]]; then
    match=$tag
    break
  fi
done < <(git -C "$audit/recipe" tag --list "*${version#*:}")
if [[ -z "$match" ]]; then
  echo "No Arch recipe tag matches the package BUILDINFO hash $expected" >&2
  exit 1
fi
cp "$audit/PKGBUILD" "$logs/arch-pipewire.PKGBUILD"
git -C "$audit/recipe" ls-tree -r "$match" >"$logs/arch-pipewire.recipe-tree.txt"
printf 'package=%s\nrecipe_tag=%s\nrecipe_commit=%s\npkgbuild_sha256sum=%s\n' "$version" "$match" "$(git -C "$audit/recipe" rev-parse "$match^{commit}")" "$expected" >"$logs/arch-pipewire.audit.txt"
cat "$logs/arch-pipewire.audit.txt"
cat "$logs/arch-pipewire.PKGBUILD"
echo 'Exact official recipe retrieved; downstream patch and build-option review is separate.'
