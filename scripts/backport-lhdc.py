#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Add LHDC to official PipeWire 1.6.12, preserving codec ABI 16."""
import re
import shutil
import subprocess
import sys
from pathlib import Path

def change(path, old, new):
    s = path.read_text()
    if s.count(old) != 1:
        raise SystemExit(f"Unexpected source or already patched: {path}: {old!r}")
    path.write_text(s.replace(old, new, 1))

def main():
    if len(sys.argv) != 3:
        raise SystemExit("usage: backport-lhdc.py STOCK_TREE PATCHED_FORK_TREE")
    stock, fork = map(Path, sys.argv[1:])
    bluez = Path("spa/plugins/bluez5")
    headers = Path("spa/include/spa/param/bluetooth")
    a, b = stock / bluez, fork / bluez
    codec = (b / "a2dp-codec-lhdc.c").read_text()
    abr = (b / "lhdc4linux-abr.h").read_text()
    if "LHDC4Linux bitrate" not in codec or "lhdc_abr_window_band" not in abr:
        raise SystemExit("The donor must have all LHDC4Linux patches applied")
    if not re.search(r"#define SPA_VERSION_BLUEZ5_CODEC_MEDIA\s+16\b",
                     (a / "media-codecs.h").read_text()):
        raise SystemExit("Expected official Bluetooth codec ABI 16")
    # Preserve all native codec IDs and the original media_codec struct.
    change(stock / headers / "audio.h",
           "\tSPA_BLUETOOTH_AUDIO_CODEC_OPUS_G,\n",
           "\tSPA_BLUETOOTH_AUDIO_CODEC_OPUS_G,\n"
           "\tSPA_BLUETOOTH_AUDIO_CODEC_LHDC_V5,\n")
    donor_types = (fork / headers / "type-info.h").read_text()
    line = next(l for l in donor_types.splitlines(True)
                if "SPA_BLUETOOTH_AUDIO_CODEC_LHDC_V5," in l)
    types = stock / headers / "type-info.h"
    anchor = next(l for l in types.read_text().splitlines(True)
                  if "SPA_BLUETOOTH_AUDIO_CODEC_OPUS_G," in l)
    change(types, anchor, anchor + line)
    caps = (b / "a2dp-codec-caps.h").read_text()
    defines = caps[caps.index("#define LHDC_V5_VENDOR_ID"):
                   caps.index("#define FASTSTREAM_VENDOR_ID")]
    packed = re.search(r"typedef struct \{\n[^{}]*\} __attribute__ \(\(packed\)\) a2dp_lhdc_v5_t;\n",
                       caps)
    if not packed:
        raise SystemExit("Missing LHDC capability structure")
    change(a / "a2dp-codec-caps.h", "#define FASTSTREAM_VENDOR_ID",
           defines + "#define FASTSTREAM_VENDOR_ID")
    change(a / "a2dp-codec-caps.h", "} __attribute__ ((packed)) a2dp_ldac_t;\n",
           "} __attribute__ ((packed)) a2dp_ldac_t;\n\n" + packed.group(0))
    change(a / "codec-loader.c", "\t\tSPA_BLUETOOTH_AUDIO_CODEC_LDAC,\n",
           "\t\tSPA_BLUETOOTH_AUDIO_CODEC_LHDC_V5,\n"
           "\t\tSPA_BLUETOOTH_AUDIO_CODEC_LDAC,\n")
    change(a / "codec-loader.c", '\t\tMEDIA_CODEC_FACTORY_LIB("ldac"),\n',
           '\t\tMEDIA_CODEC_FACTORY_LIB("ldac"),\n'
           '\t\tMEDIA_CODEC_FACTORY_LIB("lhdc"),\n')
    for name in ("a2dp-codec-lhdc.c", "lhdc4linux-abr.h"):
        if (a / name).exists():
            raise SystemExit(f"Refusing to overwrite {a / name}")
        shutil.copyfile(b / name, a / name)
    with (a / "meson.build").open("a") as out:
        out.write("""
# LHDC4Linux extension (stock ABI-16 headers).
lhdc4linux_dep = dependency('lhdc4linux-encoder', required : true)
bluez_codec_lhdc = shared_library('spa-codec-bluez5-lhdc',
  [ 'a2dp-codec-lhdc.c', 'media-codecs.c' ],
  include_directories : [ configinc ],
  c_args : codec_args,
  dependencies : [ spa_dep, lhdc4linux_dep ],
  install : true,
  install_dir : spa_plugindir / 'bluez5')
""")
    subprocess.run([sys.executable, str(Path(__file__).with_name("add-bitrate-telemetry.py")), str(stock)], check=True)
    print("Prepared LHDC backport; official ABI and native codec IDs preserved.")

if __name__ == "__main__":
    main()
