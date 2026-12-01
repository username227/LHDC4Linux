#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Invoke binary test with all installed native codec plugins."""
import pathlib
import subprocess
import sys

def main():
    binary, lhdc, directory = sys.argv[1:]
    native = pathlib.Path(directory)
    ldac = native / "libspa-codec-bluez5-ldac.so"
    sbc = native / "libspa-codec-bluez5-sbc.so"
    extra = sorted(p for p in native.glob("libspa-codec-bluez5-*.so")
                   if p not in (ldac, sbc))
    return subprocess.call([binary, lhdc, str(ldac), str(sbc), *map(str, extra)])

if __name__ == "__main__":
    sys.exit(main())
