#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Run real PipeWire/WirePlumber against a private mock BlueZ service."""
import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import time

ROOT = Path(__file__).resolve().parents[1]
CARD = "bluez_card.02_00_00_00_00_02"

def run(*args, timeout=10):
    p = subprocess.run(args, text=True, stdout=subprocess.PIPE,
                       stderr=subprocess.STDOUT, timeout=timeout)
    if p.returncode:
        raise RuntimeError(f"{args}: {p.stdout}")
    return p.stdout.strip()

class ServiceExited(Exception):
    pass

def wait_for(label, fn, timeout=20):
    until = time.monotonic() + timeout
    last = None
    while time.monotonic() < until:
        try:
            value = fn()
            if value:
                return value
        except (RuntimeError, OSError, ValueError, KeyError) as e:
            last = e
        time.sleep(.2)
    raise RuntimeError(f"Timed out: {label}; last error: {last}")

def stop(p):
    if p.poll() is None:
        p.terminate()
        try:
            p.wait(5)
        except subprocess.TimeoutExpired:
            p.kill()
            p.wait()

def inner(args):
    if not os.environ.get("DBUS_SESSION_BUS_ADDRESS"):
        raise RuntimeError("No isolated D-Bus session")
    with tempfile.TemporaryDirectory(prefix="lhdc4linux-integration-") as td:
        base = Path(td)
        bus = os.environ["DBUS_SESSION_BUS_ADDRESS"]
        # Do not inherit a desktop's audio sockets, policy or saved settings.
        for key in list(os.environ):
            if key.startswith(("PIPEWIRE_", "WIREPLUMBER_", "PULSE_")):
                os.environ.pop(key)
        for key, name in (("HOME", "home"), ("XDG_RUNTIME_DIR", "run"),
                          ("XDG_CONFIG_HOME", "config"), ("XDG_STATE_HOME", "state"),
                          ("XDG_CACHE_HOME", "cache"), ("XDG_DATA_HOME", "data")):
            directory = base / name
            directory.mkdir(mode=0o700)
            os.environ[key] = str(directory)
        overlay = base / "spa"
        (overlay / "bluez5").mkdir(parents=True)
        for path in (args.backend, args.plugin):
            p = Path(path).resolve()
            (overlay / "bluez5" / p.name).symlink_to(p)
        # Match the packaged codec RUNPATH ($ORIGIN/..) when dlopen follows
        # the temporary plugin path, rather than the real symlink target.
        (overlay / "liblhdc4linux-encoder.so").symlink_to(Path(args.encoder).resolve(strict=True))
        runtime = base / "run"
        os.environ.update(DBUS_SYSTEM_BUS_ADDRESS=bus, LHDC4LINUX_TEST_BUS=bus,
            PIPEWIRE_RUNTIME_DIR=str(runtime), PIPEWIRE_REMOTE="pipewire-0",
            PULSE_SERVER="unix:" + str(runtime / "pulse/native"),
            SPA_PLUGIN_DIR=str(overlay) + ":" + str(Path(args.native).resolve().parent),
            LC_ALL="C", GIO_USE_VFS="local", PYTHONFAULTHANDLER="1")
        import re
        wp_version = run("wireplumber", "--version")
        match = re.search(r"(?:wireplumber|libwireplumber)[^\n]*?\b(0\.\d+\.\d+)", wp_version, re.I)
        if not match:
            raise RuntimeError("Cannot determine WirePlumber version: " + wp_version)
        if match[1].startswith("0.4."):
            wp = base / "config/wireplumber"
            bt = wp / "bluetooth.lua.d"
            bt.mkdir(parents=True)
            (bt / "80-virtual-peer.lua").write_text("""
bluez_monitor.properties["with-logind"] = false
bluez_monitor.properties["bluez5.roles"] = "[ a2dp_sink a2dp_source ]"
bluez_monitor.properties["bluez5.codecs"] = "[ lhdc_v5 ldac sbc ]"
bluez_monitor.properties["bluez5.default.rate"] = 48000
""")
            main = wp / "main.lua.d"
            main.mkdir()
            (main / "80-virtual-peer.lua").write_text("""
alsa_monitor.enabled = false
v4l2_monitor.enabled = false
libcamera_monitor.enabled = false
""")
        else:
            wp = base / "config/wireplumber/wireplumber.conf.d"
            wp.mkdir(parents=True)
            (wp / "99-virtual-peer.conf").write_text("""
wireplumber.profiles = { main = {
  monitor.bluez.seat-monitoring = disabled
  monitor.alsa = disabled
  monitor.libcamera = disabled
  monitor.v4l2 = disabled
} }
monitor.bluez.properties = {
  bluez5.roles = [ a2dp_sink a2dp_source ]
  bluez5.codecs = [ lhdc_v5 ldac sbc ]
  bluez5.default.rate = 48000
}
""")
        children = []
        logs = {}
        stats = base / "packets.json"
        player = None

        def spawn(name, *cmd):
            log = base / (name + ".log")
            with log.open("w") as out:
                p = subprocess.Popen(cmd, stdout=out, stderr=subprocess.STDOUT)
            children.append(p)
            logs[name] = log
            return p

        def check_processes():
            for p in children[:4]:
                if p.poll() is not None:
                    raise ServiceExited(f"Service exited: {p.args}: {p.returncode}")

        def cards():
            check_processes()
            return json.loads(run("pactl", "-f", "json", "list", "cards"))

        def card():
            return next((c for c in cards() if c["name"] == CARD), None)

        def current_sink(codec):
            check_processes()
            for s in json.loads(run("pactl", "-f", "json", "list", "sinks")):
                if (s["name"].startswith("bluez_output.02_00_00_00_00_02.") and
                    s["properties"].get("api.bluez5.codec") == codec):
                    return s["name"]
            return None

        def ctl(*cmd):
            return run(sys.executable, str(ROOT / "scripts/lhdc4linux"),
                       "--device", CARD, *cmd, timeout=30)

        def metrics(codec):
            try:
                return json.loads(stats.read_text()).get(codec, {})
            except FileNotFoundError:
                return {}

        def rate_packets(codec, nominal):
            return sum(n for rate, n in metrics(codec).get("rates", {}).items()
                       if nominal * 950 <= int(rate) <= nominal * 1050)

        def play(codec):
            nonlocal player
            if player is not None:
                stop(player)
            sink = wait_for(codec + " sink", lambda: current_sink(codec))
            player = spawn("play-" + codec, "paplay", "--raw", "--rate=48000",
                           "--format=s16le", "--channels=2", "--device=" + sink,
                           "/dev/zero")

        def assert_rate(codec, nominal, set_mode=None):
            before = rate_packets(codec, nominal)
            if set_mode is not None:
                ctl("set", str(set_mode))
            wait_for(f"{codec} {nominal} kbps packets",
                     lambda: rate_packets(codec, nominal) >= before + 20)
            if codec == "lhdc_v5":
                import re
                def live():
                    m = re.search(r"Encoded bitrate: ([0-9.]+) kbps", ctl("status"))
                    return m and abs(float(m[1]) - nominal) <= nominal * .05
                wait_for("live PipeWire telemetry", live, 4)
            print("PASS", codec, nominal, "kbps via real audio graph", flush=True)

        def profile_for(c, codec):
            if not c:
                return None
            raw = c["profiles"]
            raw = raw if isinstance(raw, dict) else {p["name"]: p for p in raw}
            needle = {"lhdc_v5": "lhdc", "ldac": "ldac", "sbc": "sbc"}[codec]
            choices = []
            for n, p in raw.items():
                label = (n + " " + p.get("description", "")).lower()
                if (n.startswith("a2dp-sink") and needle in label
                        and "sbc-xq" not in label and "sbc_xq" not in label
                        and str(p.get("available", "unknown")).lower() != "no"):
                    choices.append(n)
            if len(choices) > 1:
                raise RuntimeError("Ambiguous profile for " + codec + ": " + repr(choices))
            return choices[0] if choices else None

        def switch(codec):
            if player is not None:
                stop(player)
            profile = wait_for(codec + " profile", lambda: profile_for(card(), codec))
            result = ctl("codec", profile)
            if "Codec: " + codec not in result.splitlines():
                raise RuntimeError("Controller did not confirm requested codec: " + result)
            play(codec)

        try:
            mock = spawn("bluez", sys.executable, str(ROOT / "tests/virtual_bluez.py"), str(stats))
            def bluez_ready():
                check_processes()
                # busctl list also includes activatable names with no owner.
                return run("busctl", "--address=" + bus, "call",
                           "org.freedesktop.DBus", "/org/freedesktop/DBus",
                           "org.freedesktop.DBus", "NameHasOwner", "s",
                           "org.bluez") == "b true"
            wait_for("mock BlueZ bus owner", bluez_ready)
            owner = run("busctl", "--address=" + bus, "call",
                        "org.freedesktop.DBus", "/org/freedesktop/DBus",
                        "org.freedesktop.DBus", "GetConnectionUnixProcessID",
                        "s", "org.bluez")
            if owner != "u " + str(mock.pid):
                raise RuntimeError("Unexpected owner of org.bluez: " + owner)
            # Exercise ObjectManager serialization before starting any audio
            # daemon; a fixture crash here is not a codec failure.
            check_processes()
            run("busctl", "--address=" + bus, "call", "org.bluez", "/",
                "org.freedesktop.DBus.ObjectManager", "GetManagedObjects")
            print("PASS isolated BlueZ ObjectManager", flush=True)
            spawn("pipewire", "pipewire")
            wait_for("PipeWire socket", lambda: (runtime / "pipewire-0").exists())
            spawn("pulse", "pipewire-pulse")
            wait_for("Pulse socket", lambda: (runtime / "pulse/native").exists())
            spawn("wireplumber", "wireplumber")
            wait_for("Bluetooth card", card)
            def all_profiles():
                c = card()
                return all(profile_for(c, codec) for codec in ("lhdc_v5", "ldac", "sbc"))
            wait_for("A2DP codec profiles", all_profiles)
            print("PASS A2DP profiles:", {codec: profile_for(card(), codec)
                  for codec in ("lhdc_v5", "ldac", "sbc")}, flush=True)
            switch("lhdc_v5")
            assert_rate("lhdc_v5", 800, 800)
            assert_rate("lhdc_v5", 600, 600)
            assert_rate("lhdc_v5", 400, "adaptive")
            # AF_UNIX socket queue accounting is not Bluetooth TX completion
            # accounting. Do not require an adaptive ramp on this transport.
            # The binary integration suite separately injects healthy and
            # congested queue samples into the production ABR callback.
            assert_rate("lhdc_v5", 500, 500)
            assert_rate("lhdc_v5", 800, 800)
            switch("ldac")
            assert_rate("ldac", 660, 660)
            assert_rate("ldac", 330, 330)
            switch("sbc")
            before = metrics("sbc").get("packets", 0)
            wait_for("SBC payload", lambda: metrics("sbc").get("packets", 0) >= before + 20)
            switch("lhdc_v5")
            assert_rate("lhdc_v5", 800)  # Controller must restore saved quality.
            switch("ldac")
            assert_rate("ldac", 330)
            for codec in ("sbc", "ldac", "lhdc_v5"):
                if metrics(codec).get("bad", 0):
                    raise RuntimeError("Malformed RTP packets: " + codec)
            print("PASS virtual A2DP profiles, playback, switching, persistence and telemetry")
        except Exception:
            # Preserve the actual profile names/descriptions and sink state,
            # rather than guessing why a readiness assertion timed out.
            for what in ("cards", "sinks"):
                try:
                    print("\n--- pactl " + what + " ---\n" +
                          run("pactl", "-f", "json", "list", what), file=sys.stderr)
                except Exception as exc:
                    print("Could not capture " + what + ": " + str(exc), file=sys.stderr)
            for name, log in logs.items():
                print(f"\n--- {name} ---\n{log.read_text()[-20000:]}", file=sys.stderr)
            if stats.exists():
                print(stats.read_text(), file=sys.stderr)
            raise
        finally:
            for p in reversed(children):
                stop(p)

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--backend", required=True)
    parser.add_argument("--plugin", required=True)
    parser.add_argument("--encoder", required=True)
    parser.add_argument("--native", required=True)
    parser.add_argument("--inside", action="store_true", help=argparse.SUPPRESS)
    args = parser.parse_args()
    if args.inside:
        if os.environ.get("LHDC4LINUX_PRIVATE_SESSION") != "1":
            raise RuntimeError("Invoke the test without --inside")
        inner(args)
        return 0
    for cmd in ("dbus-run-session", "busctl", "pipewire", "pipewire-pulse",
                "wireplumber", "pactl", "pw-cli", "pw-dump", "paplay"):
        if not shutil.which(cmd):
            raise RuntimeError("Missing test prerequisite: " + cmd)
    import dbus
    from gi.repository import GLib
    # Always start a new bus, even if invoked inside a desktop session.
    return subprocess.call(["dbus-run-session", "--", sys.executable,
                            str(Path(__file__).resolve()), *sys.argv[1:], "--inside"],
                           env={**os.environ, "LHDC4LINUX_PRIVATE_SESSION": "1"})

if __name__ == "__main__":
    sys.exit(main())
