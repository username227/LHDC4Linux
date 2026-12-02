#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Prepare relocatable private library copies for Meson's install target."""
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

def main():
    tool, *args = sys.argv[1:]
    if len(args) != 6:
        raise SystemExit("Expected three inputs and three outputs")
    inputs = [Path(p).resolve(strict=True) for p in args[:3]]
    outputs = [Path(p).absolute() for p in args[3:]]
    if any(p.resolve() in inputs for p in outputs):
        raise SystemExit("Refusing to modify a source library")

    def elf(*argv):
        return subprocess.check_output([tool, *map(str, argv)], text=True).strip()

    names = ("libspa-bluez5.so", "libspa-codec-bluez5-lhdc.so",
             "liblhdc4linux-encoder.so")
    if tuple(p.name for p in outputs) != names:
        raise SystemExit("Unexpected output library names")
    with tempfile.TemporaryDirectory(prefix=".install-libs-", dir=outputs[0].parent) as td:
        staged = []
        for src, dest in zip(inputs, outputs):
            temp = Path(td) / dest.name
            shutil.copyfile(src, temp)
            temp.chmod(0o755)
            # The LHDC codec depends on the encoder one directory above.
            if dest.name == names[1]:
                if names[2] not in elf("--print-needed", temp).splitlines():
                    raise SystemExit("LHDC plugin lacks the expected private encoder dependency")
                subprocess.check_call([tool, "--set-rpath", "$ORIGIN/..", str(temp)])
            else:
                subprocess.check_call([tool, "--remove-rpath", str(temp)])
            expected = "$ORIGIN/.." if dest.name == names[1] else ""
            if elf("--print-rpath", temp) != expected:
                raise SystemExit("Unexpected runtime search path: " + dest.name)
            if any("/" in n for n in elf("--print-needed", temp).splitlines()):
                raise SystemExit("Absolute or relative-path ELF dependency: " + dest.name)
            if dest.name == names[2] and elf("--print-soname", temp) != names[2]:
                raise SystemExit("Unexpected private encoder SONAME")
            staged.append(temp)
        for temp, dest in zip(staged, outputs):
            os.replace(temp, dest)

if __name__ == "__main__":
    main()
