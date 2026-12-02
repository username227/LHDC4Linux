#!/usr/bin/env bash
set -euo pipefail
export LC_ALL=C
target=$1
case "$target" in
  arch)
    pacman -Sy --noconfirm >&2
    version=$(pacman -Si pipewire | awk '/^Version[[:space:]]*:/ {sub(/^Version[[:space:]]*:[[:space:]]*/, ""); print; exit}')
    ;;
  ubuntu-26.04|ubuntu-24.04|debian-13|debian-13-backports)
    bash /checkout/packaging/ci/apt-sources.sh "$target"
    apt-get update >&2
    args=()
    if [[ "$target" == debian-13-backports ]]; then
      args=(-o APT::Default-Release=trixie-backports)
    fi
    version=$(apt-cache "${args[@]}" policy libspa-0.2-bluetooth | awk '/Candidate:/ {print $2; exit}')
    ;;
  *) exit 2;;
esac
[[ "$version" =~ ^[0-9][0-9A-Za-z.+:~_-]*$ ]] || {
  echo "No usable PipeWire candidate: $version" >&2; exit 1;
}
printf '%s\n' "$version"
