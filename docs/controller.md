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

The controller checks for the custom LHDC4Linux PropInfo marker before writing bitrate indices. It reports requested quality, not instantaneous adaptive bitrate. 1000 kbps is clamped at lower sample rates. Bitrate requests are not persisted across node recreation. Codec changes may briefly interrupt playback and do not automatically change default routing; use the Make default output action if necessary. Other codecs can be selected but their own bitrate controls are not included yet. No root, automatic startup, codec rebuild or service restart required. Hardware/tray integration testing pending.
