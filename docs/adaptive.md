# Adaptive controller source-port plan

The Android test5 source archive's source/adaptive/test5.S and IMPLEMENTATION.md specify a 100 ms active-transmission tick. Begin at index 3 (400 kbps), climb one step after 50 low-queue ticks, hold in the middle band, fall one step after two moderate-congestion ticks or one high tick, fall two steps under severe congestion. Five recovery ticks after a reduction suppress upward movement; emergency congestion during grace drops one step without penalizing the intermediate rate. Each failed rate has an independent retry timer: 600, 1200, then 3000 active ticks. Retry tiers saturate. The floor is 400 and the ceiling 900 at 44.1/48 kHz, 1000 at 96 kHz, subject to explicit peer-capability policy. Clear all state on entering adaptive or creating the encoder session. Keep state per stream and run decisions on the encoding/data thread.

## Linux feedback calibration

PipeWire media-sink calls abr_process before sending a packet with unsent bytes. When TX completion timestamping is available, this is pending packet payload bytes; otherwise it derives socket memory occupancy from TIOCOUTQ and SO_SNDBUF. These are not directly equivalent to Android's 28-packet queue. reduce_bitpool is invoked on EAGAIN at most every 500 ms. This is a congestion notification, not a count of dropped packets.

The opt-in LHDC4LINUX_ABR_PROBE=1 diagnostic records min/mean/max unsent bytes per approximately 100 ms window and the rate-limited blocked callbacks. It never alters the rate, even when congestion occurs. Without the environment variable it emits no probe logs. Record healthy fixed-rate and congested fixed-rate windows before choosing Linux thresholds; do not change socket buffer size. Do not enable adaptive control until feedback has been calibrated.

Use the already verified live bitrate setter for adaptive decisions; the plugin owns adaptive mode and must not invoke the upstream global legacy ABR table. Preserve fixed rate behavior.
