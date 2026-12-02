#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Collect encoder and locked Cargo dependency license notices offline."""
import argparse
import json
from pathlib import Path
import re
import shutil
import subprocess

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("encoder", type=Path)
    parser.add_argument("destination", type=Path)
    args = parser.parse_args()
    encoder = args.encoder.resolve()
    destination = args.destination.resolve()
    metadata = json.loads(subprocess.check_output([
        "cargo", "metadata", "--format-version", "1", "--locked", "--offline",
        "--manifest-path", str(encoder / "aosp/Cargo.toml"),
    ], text=True))
    destination.mkdir(parents=True, exist_ok=True)
    inventory = []
    notice_name = re.compile(r"^(LICENSE|LICENCE|COPYING|COPYRIGHT|NOTICE|UNLICENSE)(?:[._-].*|$)", re.I)
    for pkg in sorted(metadata["packages"], key=lambda p: (p["name"], p["version"])):
        name, version = pkg["name"], pkg["version"]
        root = Path(pkg["manifest_path"]).parent
        expression = pkg.get("license")
        explicit = pkg.get("license_file")
        files = {p for p in root.iterdir() if p.is_file() and notice_name.match(p.name)}
        if explicit:
            file = root / explicit
            if not file.is_file():
                raise RuntimeError(f"{name} {version}: missing declared license file {explicit}")
            files.add(file)
        if pkg.get("source") is None and name == "lhdcv5" and root == encoder / "aosp":
            expression = expression or "Apache-2.0"
            files.update(p for p in encoder.iterdir() if p.is_file() and notice_name.match(p.name))
        if not expression and not explicit:
            raise RuntimeError(f"{name} {version}: no declared license")
        if not files:
            raise RuntimeError(f"{name} {version}: no license or notice text found")
        subdir = destination / f"{name}-{version}"
        subdir.mkdir(exist_ok=True)
        names = []
        for file in sorted(files):
            output = subdir / file.name
            if output.exists() and output.read_bytes() != file.read_bytes():
                raise RuntimeError(f"{name} {version}: conflicting notice names: {file.name}")
            shutil.copyfile(file, output)
            names.append(file.name)
        inventory.append({"name": name, "version": version, "source": pkg.get("source"),
                          "license": expression, "license_files": sorted(set(names))})
    (destination / "inventory.json").write_text(json.dumps(inventory, indent=2) + "\n")
    print(f"Collected license texts for {len(inventory)} locked Cargo packages.")

if __name__ == "__main__":
    main()
