# Experimental controller

Python 3, pactl, pw-dump and pw-cli are required. The tray additionally needs GTK 3, PyGObject and Ayatana AppIndicator. On Arch, install missing dependencies with `sudo pacman -S --needed python-gobject gtk3 libpulse libayatana-appindicator`.

Run from the repository, with the matching experimental plugin already loaded:

```sh
./scripts/lhdc4linux devices
./scripts/lhdc4linux profiles
./scripts/lhdc4linux codec lhdc
./scripts/lhdc4linux set adaptive
./scripts/lhdc4linux set 800
./scripts/lhdc4linux status
./scripts/lhdc4linux tray
```

Click the headphones tray icon in a panel supporting StatusNotifierItem/AppIndicator (such as Cinnamon's XApp Status Applet). The controller refreshes the menu every three seconds when visible state changes, and resolves the current sink for each operation. It no longer opens a fallback window. With multiple devices the CLI selects the default Bluetooth sink or requires `--device CARD_NAME` before the command.

The controller checks for the custom LHDC4Linux PropInfo marker before writing bitrate indices. It reports requested quality separately from the live LHDC encoded payload bitrate. With the minimal telemetry-enabled backend, the measurement is calculated from actual encoded bytes divided by the PCM frame duration (240 samples at 44.1/48 kHz; 480 at 96 kHz), excluding packet headers. The main loop refreshes changed values once per second; the tray polls every three seconds. Brief excursions may not appear. Idle is not a bitrate. This is not an over-the-air delivery measurement; native LDAC instantaneous rate is not exposed. 1000 kbps is clamped at lower sample rates. Bitrate preferences are stored by Bluetooth card and codec in `$XDG_STATE_HOME/lhdc4linux/bitrates.json` (default `~/.local/state/lhdc4linux/bitrates.json`). Explicitly selected LHDC and LDAC modes are saved after the requested SPA quality is confirmed. The tray restores them on startup and on new sinks, including reconnects and external codec changes. CLI codec changes also restore the saved mode. Reconnect restoration requires the tray running; automatic login startup is planned for packaging. Initial reported modes are adopted only when no preference exists. Adaptive saves the mode, not the instantaneous bitrate. Codec changes may briefly interrupt playback and do not automatically change default routing; use the Make default output action if necessary. Native LDAC supports adaptive, 330/303, 660/606, and 990/909 kbps (48/44.1 kHz families). Other codecs can be selected, but no unsupported bitrate controls are invented. No root, automatic startup, codec rebuild or service restart required. Hardware/tray integration testing pending.
