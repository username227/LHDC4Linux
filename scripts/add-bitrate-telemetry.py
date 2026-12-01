#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Add read-only encoded payload bitrate telemetry to the minimal overlay."""
import sys
from pathlib import Path

def correct_frame_duration(c):
    """Use the encoder's actual PCM frame length, including 44.1 kHz."""
    old = "(int32_t)((uint64_t)written * 1600 / frames)"
    new = ("(int32_t)((uint64_t)written * 8 * this->rate /\n"
           "\t\t\t (frames * this->telemetry_frame_samples))")
    if new in c:
        return c
    anchors = [
        ("\tstruct props *telemetry;\n",
         "\tstruct props *telemetry;\n\tuint32_t telemetry_frame_samples;\n"),
        ("\tthis->telemetry = props;\n",
         "\tthis->telemetry = props;\n\tthis->telemetry_frame_samples = block_samples;\n"),
        ("/* LHDCv5 is negotiated with 5 ms frames. Measure encoded payload,",
         "/* Measure encoded payload over the actual PCM frame duration,"),
        (old, new),
    ]
    for before, after in anchors:
        if c.count(before) != 1:
            raise SystemExit("Unexpected frame-duration correction anchor: " + repr(before))
        c = c.replace(before, after, 1)
    return c

def add_telemetry(root):
    base = Path(root) / "spa/plugins/bluez5"
    codec = base / "a2dp-codec-lhdc.c"
    sink = base / "media-sink.c"
    c, s = codec.read_text(), sink.read_text()
    marker = "lhdc4linux.encoded-bps"
    if marker in c and marker in s:
        corrected = correct_frame_duration(c)
        if corrected != c:
            codec.write_text(corrected)
            print("Corrected encoded bitrate for actual PCM frame duration")
        else:
            print("Bitrate telemetry already present and corrected")
        return
    if marker in c or marker in s:
        raise SystemExit("Partially applied telemetry; restore sources first")
    def change(src, old, new):
        if src.count(old) != 1:
            raise SystemExit("Unexpected telemetry patch anchor: " + repr(old))
        return src.replace(old, new, 1)
    c = change(c, "struct props {\n\tuint32_t quality;\n};",
        "struct props {\n\tuint32_t quality;\n\tint32_t encoded_bps;\n};")
    c = change(c, "\tHANDLE_LHDC_BT lhdc;\n",
        "\tHANDLE_LHDC_BT lhdc;\n\tstruct props *telemetry;\n")
    c = change(c, "\tthis->active_quality = quality;\n\tthis->adaptive = adaptive;",
        "\tthis->telemetry = props;\n"
        "\tif (this->telemetry)\n"
        "\t\t__atomic_store_n(&this->telemetry->encoded_bps, 0, __ATOMIC_RELAXED);\n"
        "\tthis->active_quality = quality;\n\tthis->adaptive = adaptive;")
    c = change(c, "static void codec_deinit(void *data)\n{\n\tstruct impl *this = data;\n",
        "static void codec_deinit(void *data)\n{\n\tstruct impl *this = data;\n"
        "\tif (this->telemetry)\n"
        "\t\t__atomic_store_n(&this->telemetry->encoded_bps, 0, __ATOMIC_RELAXED);\n")
    c = change(c, "\t*dst_out = written;\n\t*need_flush = NEED_FLUSH_ALL;",
        "\t/* LHDCv5 is negotiated with 5 ms frames. Measure encoded payload,\n"
        "\t * excluding RTP/LHDC transport headers. No I/O on the data thread. */\n"
        "\tif (this->telemetry)\n"
        "\t\t__atomic_store_n(&this->telemetry->encoded_bps,\n"
        "\t\t\t(int32_t)((uint64_t)written * 1600 / frames), __ATOMIC_RELAXED);\n"
        "\t*dst_out = written;\n\t*need_flush = NEED_FLUSH_ALL;")
    c = change(c, "\t\t*param = spa_pod_builder_add_object(b, SPA_TYPE_OBJECT_Props, id,\n"
        "\t\t\t\tSPA_PROP_quality, SPA_POD_Int(p->quality));",
        "\t\tspa_pod_builder_push_object(b, &f[0], SPA_TYPE_OBJECT_Props, id);\n"
        "\t\tspa_pod_builder_prop(b, SPA_PROP_quality, 0);\n"
        "\t\tspa_pod_builder_int(b, p->quality);\n"
        "\t\tspa_pod_builder_prop(b, SPA_PROP_params, SPA_POD_PROP_FLAG_READONLY);\n"
        "\t\tspa_pod_builder_push_struct(b, &f[1]);\n"
        "\t\tspa_pod_builder_string(b, \"lhdc4linux.encoded-bps\");\n"
        "\t\tspa_pod_builder_int(b, __atomic_load_n(&p->encoded_bps, __ATOMIC_RELAXED));\n"
        "\t\tspa_pod_builder_pop(b, &f[1]);\n"
        "\t\t*param = spa_pod_builder_pop(b, &f[0]);")
    s = change(s, "\tstruct spa_source *update_delay_event;\n",
        "\tstruct spa_source *update_delay_event;\n"
        "\tstruct spa_source *lhdc_telemetry_timer;\n"
        "\tint32_t lhdc_last_bps;\n")
    s = change(s, "static void update_delay_event(void *data, uint64_t count)",
        """/* Main-loop-only: invalidate cached Props when the measured rate changes.
 * The existing codec ABI is untouched. Native codecs never use this timer. */
static void lhdc_telemetry_changed(void *data, uint64_t expirations)
{
	struct impl *this = data;
	uint8_t buffer[1024];
	struct spa_pod_builder b = SPA_POD_BUILDER_INIT(buffer, sizeof(buffer));
	struct spa_pod *param = NULL, *extra = NULL;
	const char *key = NULL;
	int32_t bps = 0;

	if (this->codec_props && this->transport && this->codec->enum_props &&
	    this->codec->enum_props(this->codec_props,
			this->transport->device->settings, SPA_PARAM_Props, 0,
			&b, &param) == 1 &&
	    spa_pod_parse_object(param, SPA_TYPE_OBJECT_Props, NULL,
			SPA_PROP_params, SPA_POD_Pod(&extra)) >= 0 &&
	    extra && spa_pod_parse_struct(extra, SPA_POD_String(&key),
			SPA_POD_Int(&bps)) >= 0 &&
	    key && spa_streq(key, "lhdc4linux.encoded-bps")) {
		/* bps is the last complete encoded packet's payload rate. */
	} else {
		bps = 0;
	}
	if (bps != this->lhdc_last_bps) {
		this->lhdc_last_bps = bps;
		this->info.change_mask |= SPA_NODE_CHANGE_MASK_PARAMS;
		this->params[IDX_Props].flags ^= SPA_PARAM_INFO_SERIAL;
		emit_node_info(this, false);
	}
}

static void lhdc_telemetry_start(struct impl *this)
{
	struct timespec period = { .tv_sec = 1 };
	if (this->codec->id != SPA_BLUETOOTH_AUDIO_CODEC_LHDC_V5)
		return;
	this->lhdc_telemetry_timer = spa_loop_utils_add_timer(this->loop_utils,
			lhdc_telemetry_changed, this);
	if (this->lhdc_telemetry_timer &&
	    spa_loop_utils_update_timer(this->loop_utils,
			this->lhdc_telemetry_timer, &period, &period, false) < 0) {
		spa_loop_utils_destroy_source(this->loop_utils, this->lhdc_telemetry_timer);
		this->lhdc_telemetry_timer = NULL;
	}
}

static void lhdc_telemetry_stop(struct impl *this)
{
	if (this->lhdc_telemetry_timer) {
		spa_loop_utils_destroy_source(this->loop_utils, this->lhdc_telemetry_timer);
		this->lhdc_telemetry_timer = NULL;
	}
	if (this->codec->id == SPA_BLUETOOTH_AUDIO_CODEC_LHDC_V5) {
		this->lhdc_last_bps = -1;
		lhdc_telemetry_changed(this, 0);
	}
}

static void update_delay_event(void *data, uint64_t count)""")
    s = change(s, "\tset_latency(this, true);\n\n\treturn 0;\n\nfail:",
        "\tset_latency(this, true);\n\tlhdc_telemetry_start(this);\n\n\treturn 0;\n\nfail:")
    s = change(s, "\tthis->codec_data = NULL;\n}\n\nstatic int do_stop",
        "\tthis->codec_data = NULL;\n\tlhdc_telemetry_stop(this);\n}\n\nstatic int do_stop")
    # Write only after all anchors have been checked.
    codec.write_text(correct_frame_duration(c))
    sink.write_text(s)
    print("Added LHDC-only encoded bitrate telemetry")

if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit("usage: add-bitrate-telemetry.py PIPEWIRE_STOCK_TREE")
    add_telemetry(sys.argv[1])
