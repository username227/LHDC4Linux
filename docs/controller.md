# Experimental controller

Python 3, pactl, pw-dump and pw-cli are required. The tray additionally needs GTK 3 and PyGObject. On Arch, install missing dependencies with `sudo pacman -S --needed python-gobject gtk3 libpulse`.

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

Click the headphones tray icon on Cinnamon/X11. If a desktop cannot embed GTK StatusIcon, a small fallback control window opens. The menu discovers devices and A2DP profiles when opened and resolves the current sink for each operation. With multiple devices the CLI selects the default Bluetooth sink or requires `--device CARD_NAME` before the command.

The controller checks for the custom LHDC4Linux PropInfo marker before writing bitrate indices. It reports requested quality, not instantaneous adaptive bitrate. 1000 kbps is clamped at lower sample rates. Bitrate requests are not persisted across node recreation. Codec changes may briefly interrupt playback and do not automatically change default routing; use the Make default output action if necessary. Other codecs can be selected but their own bitrate controls are not included yet. No root, automatic startup, codec rebuild or service restart required. Hardware/tray integration testing pending.
