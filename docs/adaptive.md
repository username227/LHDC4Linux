# Adaptive controller source-port plan

The Android test5 source archive's source/adaptive/test5.S and IMPLEMENTATION.md specify a 100 ms active-transmission tick. Begin at index 3 (400 kbps), climb one step after 50 low-queue ticks, hold in the middle band, fall one step after two moderate-congestion ticks or one high tick, fall two steps under severe congestion. Five recovery ticks after a reduction suppress upward movement; emergency congestion during grace drops one step without penalizing the intermediate rate. Each failed rate has an independent retry timer: 600, 1200, then 3000 active ticks. Retry tiers saturate. The floor is 400 and the ceiling 900 at 44.1/48 kHz, 1000 at 96 kHz, subject to explicit peer-capability policy. Clear all state on entering adaptive or creating the encoder session. Keep state per stream and run decisions on the encoding/data thread.

## Linux feedback calibration

PipeWire media-sink calls abr_process before sending a packet with unsent bytes. When TX completion timestamping is available, this is pending packet payload bytes; otherwise it derives socket memory occupancy from TIOCOUTQ and SO_SNDBUF. These are not directly equivalent to Android's 28-packet queue. reduce_bitpool is invoked on EAGAIN at most every 500 ms. This is a congestion notification, not a count of dropped packets.

The opt-in LHDC4LINUX_ABR_PROBE=1 diagnostic records min/mean/max unsent bytes per approximately 100 ms window and the rate-limited blocked callbacks. It never alters the rate, even when congestion occurs. Without the environment variable it emits no probe logs. Record healthy fixed-rate and congested fixed-rate windows before choosing Linux thresholds; do not change socket buffer size. The first Arch/48 kHz calibration shows typical median pending bytes below 1 KB through 800 kbps, with a transient 800 kbps bottleneck near 10 KB and sustained 900 kbps congestion near 11.5 KB.

## Experimental implementation

Quality 13 selects adaptive. The plugin owns the state and calls the fixed-rate encoder API, avoiding the legacy global ABR state. Explicitly retain the test override of peer advertised maximum for adaptive (900/1000 by sample rate), as for fixed modes; production peer-cap policy remains unresolved. Start at 400, reset state on adaptive entry, preserve fixed quality on leaving adaptive. Pending bytes are averaged over approximately 100 ms. Use these initial bands: <=2000 low; 2001–4999 hold; 5000–7499 moderate; 7500–9999 high; 10000–11499 severe; >=11500 or an EAGAIN notification emergency. During recovery grace emergency triggers one step without marking the intermediate rate failed. These are provisional thresholds, calibrated only on one Linux transport at 48 kHz, and socket memory occupancy fallback may need separate tuning. No socket buffer changes. Retry counters count active windows, not wall-clock seconds; long pauses reset the current streak without advancing the timers. Probe mode logs both windows and decisions; otherwise log decisions at info level. The SPA quality value reports selected mode, not instantaneous effective adaptive rate.

Run deterministic policy checks before hardware testing:

```sh
cc -std=c11 -Wall -Wextra -Werror -Iwork/pipewire/spa/plugins/bluez5 tests/check_abr.c -o /tmp/lhdc4linux-check-abr
/tmp/lhdc4linux-check-abr
```

## Linux recovery refinement

The first adaptive hardware test showed a second congestion burst before the queue returned to normal: 800 -> 700 at 6684 pending bytes, followed by 7074, 6310, 4153, 4207, 8603 and 12015 bytes. The original five-window grace expired and incorrectly treated the next burst as a separately established failure of 700. Require five consecutive low windows to finish a recovery episode. Any non-low window resets that countdown. Emergency congestion or five consecutive moderate-or-worse windows can still reduce one step without assigning a fresh retry penalty until recovery is complete. Preserve the original upward streak and independent retry timers. This Linux-specific change is provisional; the trace regression tests decisions on recorded bands, not counterfactual transport behavior.

## Early congestion detection

The adaptive2 48 kHz trace showed two failed 900 kbps attempts, with sustained backlog at 215 and 220 ms after the increase: minimum/mean 3468/4046 and 2890/4729 bytes. The old decisions came 430 and 435 ms after the increase. Outside recovery, promote a window to high congestion if minimum >=2500 and mean >=4000 bytes, without overriding more severe bands. This preserves timing, recovery, retry tiers and fixed-rate behavior. These thresholds are experimental; replay identifies earlier decision points but cannot prove the counterfactual packet loss outcome. Hardware verification remains required.
