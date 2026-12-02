#!/usr/bin/env bash
# Shared signed repositories for builds and update checks.
set -euo pipefail
target=$1
case "$target" in
  ubuntu-26.04|ubuntu-24.04|debian-13|debian-13-backports) ;;
  *) exit 2;;
esac
# Explicit signed distro binary AND source repositories; never use an
# upstream tarball in lieu of the installed Debian-family source package.
rm -f /etc/apt/sources.list /etc/apt/sources.list.d/*.sources /etc/apt/sources.list.d/*.list
if [[ "$target" == ubuntu-* ]]; then
  if [[ "$target" == ubuntu-26.04 ]]; then suite=resolute; else suite=noble; fi
  for s in "$suite" "$suite-updates"; do
    printf 'deb http://archive.ubuntu.com/ubuntu %s main universe\ndeb-src http://archive.ubuntu.com/ubuntu %s main universe\n' "$s" "$s"
  done >/etc/apt/sources.list
  printf 'deb http://security.ubuntu.com/ubuntu %s-security main universe\ndeb-src http://security.ubuntu.com/ubuntu %s-security main universe\n' "$suite" "$suite" >>/etc/apt/sources.list
else
  for s in trixie trixie-updates; do
    printf 'deb http://deb.debian.org/debian %s main\ndeb-src http://deb.debian.org/debian %s main\n' "$s" "$s"
  done >/etc/apt/sources.list
  printf 'deb http://deb.debian.org/debian-security trixie-security main\ndeb-src http://deb.debian.org/debian-security trixie-security main\n' >>/etc/apt/sources.list
  if [[ "$target" == debian-13-backports ]]; then
    printf 'deb http://deb.debian.org/debian trixie-backports main\ndeb-src http://deb.debian.org/debian trixie-backports main\n' >>/etc/apt/sources.list
  fi
fi
