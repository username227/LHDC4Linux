/* SPDX-License-Identifier: GPL-3.0-or-later */
/* Exercise shipped binary codec plugins through their real private SPA ABI.
 * No Bluetooth controller, daemon, or test-only encoder is required. */
#include <dlfcn.h>
#include <errno.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>
#include <spa/param/props.h>
#include <spa/pod/parser.h>
#include "media-codecs.h"

#define CHECK(x) do { if (!(x)) { \
	fprintf(stderr, "FAIL %s:%d: %s\n", __FILE__, __LINE__, #x); \
	exit(1); } } while (0)
#define MTU 1000
struct plugin {
	void *dl;
	struct spa_handle *handle;
	const struct media_codec *const *codecs;
};

static struct plugin open_plugin(const char *path)
{
	struct plugin p = {0};
	const struct spa_handle_factory *factory = NULL;
	uint32_t index = 0;
	void *iface = NULL;
	p.dl = dlopen(path, RTLD_NOW | RTLD_LOCAL);
	if (!p.dl) {
		fprintf(stderr, "%s: %s\n", path, dlerror());
		exit(1);
	}
	spa_handle_factory_enum_func_t enumerate =
		(spa_handle_factory_enum_func_t)dlsym(p.dl, "spa_handle_factory_enum");
	CHECK(enumerate && enumerate(&factory, &index) == 1);
	size_t size = spa_handle_factory_get_size(factory, NULL);
	CHECK(size > 0);
	p.handle = calloc(1, size);
	CHECK(p.handle);
	CHECK(spa_handle_factory_init(factory, p.handle, NULL, NULL, 0) == 0);
	CHECK(spa_handle_get_interface(p.handle, SPA_TYPE_INTERFACE_Bluez5CodecMedia,
			&iface) == 0 && iface);
	struct spa_bluez5_codec_a2dp *media = iface;
	CHECK(media->iface.version == SPA_VERSION_BLUEZ5_CODEC_MEDIA);
	p.codecs = media->codecs;
	CHECK(p.codecs && p.codecs[0]);
	printf("PASS ABI %u: %s\n", media->iface.version, path);
	return p;
}

static void close_plugin(struct plugin *p)
{
	spa_handle_clear(p->handle);
	free(p->handle);
	dlclose(p->dl);
}

static const struct media_codec *find(const struct plugin *p, const char *name,
		enum spa_bluetooth_audio_codec id)
{
	for (size_t i = 0; p->codecs[i]; i++) {
		const struct media_codec *c = p->codecs[i];
		if (c->id == id && strcmp(c->name, name) == 0)
			return c;
	}
	fprintf(stderr, "Missing codec %s (expected ID %u)\n", name, id);
	exit(1);
}

struct stream {
	const struct media_codec *c;
	void *props, *data;
	uint16_t seq;
	uint32_t timestamp;
	unsigned int rate, depth;
	unsigned int media_seq;
	int have_seq;
};

static int read_props(struct stream *s, int *bps)
{
	uint8_t buf[1024];
	struct spa_pod_builder b = SPA_POD_BUILDER_INIT(buf, sizeof(buf));
	struct spa_pod *p = NULL, *extra = NULL;
	const char *name = NULL;
	int32_t q = -999, measured = -1;
	CHECK(s->c->enum_props(s->props, NULL, SPA_PARAM_Props, 0, &b, &p) == 1);
	CHECK(spa_pod_parse_object(p, SPA_TYPE_OBJECT_Props, NULL,
		SPA_PROP_quality, SPA_POD_Int(&q),
		SPA_PROP_params, SPA_POD_OPT_Pod(&extra)) >= 0);
	if (bps) {
		CHECK(extra);
		CHECK(spa_pod_parse_struct(extra, SPA_POD_String(&name),
			SPA_POD_Int(&measured)) >= 0);
		CHECK(name && strcmp(name, "lhdc4linux.encoded-bps") == 0);
		*bps = measured;
	}
	return q;
}

static void select_quality(struct stream *s, int q)
{
	uint8_t buf[128];
	struct spa_pod_builder b = SPA_POD_BUILDER_INIT(buf, sizeof(buf));
	struct spa_pod *p = spa_pod_builder_add_object(&b,
		SPA_TYPE_OBJECT_Props, SPA_PARAM_Props, SPA_PROP_quality, SPA_POD_Int(q));
	CHECK(s->c->set_props(s->props, p) >= 0);
	CHECK(read_props(s, NULL) == q);
	if (s->data)
		CHECK(s->c->update_props(s->data, s->props) >= 0);
}

static struct stream start(const struct media_codec *c, unsigned rate,
		unsigned depth, int quality, int lhdc)
{
	struct stream s = {.c=c, .rate=rate, .depth=depth};
	uint8_t caps[A2DP_MAX_CAPS_SIZE], config[A2DP_MAX_CAPS_SIZE];
	struct media_codec_audio_info request = {.rate=rate, .channels=2};
	struct spa_audio_info info = {0};
	int n;
#if SPA_VERSION_BLUEZ5_CODEC_MEDIA == 7
	n = c->fill_caps(c, 0, caps);
#else
	n = c->fill_caps(c, 0, NULL, caps);
#endif
	CHECK(n > 0 && (size_t)n <= sizeof(caps));
	if (lhdc) {
		a2dp_lhdc_v5_t peer;
		CHECK((size_t)n == sizeof(peer));
		memcpy(&peer, caps, sizeof(peer));
		CHECK(!(peer.sampling_freq & LHDC_V5_SAMPLING_FREQ_192000));
		peer.bitrate_and_depth &= ~(LHDC_V5_BIT_FMT_16 | LHDC_V5_BIT_FMT_24);
		peer.bitrate_and_depth |= depth == 16 ? LHDC_V5_BIT_FMT_16 : LHDC_V5_BIT_FMT_24;
		memcpy(caps, &peer, sizeof(peer));
	}
#if SPA_VERSION_BLUEZ5_CODEC_MEDIA == 7 || SPA_VERSION_BLUEZ5_CODEC_MEDIA == 12
	n = c->select_config(c, 0, caps, n, &request, NULL, config);
#elif SPA_VERSION_BLUEZ5_CODEC_MEDIA == 16
	n = c->select_config(c, 0, caps, n, &request, NULL, config, NULL);
#else
#error Unsupported native codec ABI
#endif
	CHECK(n > 0 && (size_t)n <= sizeof(config));
	if (c->validate_config) {
		CHECK(c->validate_config(c, 0, config, n, &info) >= 0);
		CHECK(info.info.raw.rate == rate && info.info.raw.channels == 2);
	} else {
		info.media_type = SPA_MEDIA_TYPE_audio;
		info.media_subtype = SPA_MEDIA_SUBTYPE_raw;
		info.info.raw.rate = rate;
		info.info.raw.channels = 2;
	}
	info.info.raw.format = depth == 16 ? SPA_AUDIO_FORMAT_S16 : SPA_AUDIO_FORMAT_S24;
	CHECK(c->init_props && c->enum_props && c->set_props && c->update_props);
	s.props = c->init_props(c, 0, NULL);
	CHECK(s.props);
	uint8_t buf[1024];
	struct spa_pod_builder b = SPA_POD_BUILDER_INIT(buf, sizeof(buf));
	struct spa_pod *p = NULL;
	const char *description = NULL;
	CHECK(c->enum_props(s.props, NULL, SPA_PARAM_PropInfo, 0, &b, &p) == 1);
	CHECK(spa_pod_parse_object(p, SPA_TYPE_OBJECT_PropInfo, NULL,
		SPA_PROP_INFO_description, SPA_POD_String(&description)) >= 0);
	CHECK(description && strcmp(description, lhdc ? "LHDC4Linux bitrate" : "LDAC quality") == 0);
	select_quality(&s, quality);
	errno = 0;
	s.data = c->init(c, 0, config, n, &info, s.props, MTU);
	if (!s.data) {
		int err = errno;
		fprintf(stderr, "Codec initialization failed: %s %u Hz %u-bit quality=%d format=%u errno=%d (%s)\n",
			c->name, rate, depth, quality, (unsigned)info.info.raw.format,
			err, strerror(err));
		fprintf(stderr, "Negotiated configuration:");
		for (int i = 0; i < n; i++)
			fprintf(stderr, " %02x", config[i]);
		fputc('\n', stderr);
		exit(1);
	}
	return s;
}

/* Feed PCM until a complete RTP packet is produced. Check actual LHDC payload
 * frame count and sequence, and independently verify the exported telemetry. */
static unsigned packet(struct stream *s, int lhdc)
{
	uint8_t out[MTU];
	uint8_t pcm[8192] = {0};
	int block = s->c->get_block_size(s->data);
	CHECK(block > 0 && (size_t)block <= sizeof(pcm));
	/* Low-amplitude deterministic, nonzero signal. */
	for (int i = 0; i < block; i += s->depth / 8)
		pcm[i + s->depth/8 - 1] = (uint8_t)((i / (s->depth/8)) % 16);
	int header = s->c->start_encode(s->data, out, sizeof(out), s->seq, s->timestamp);
	CHECK(header == (lhdc ? 14 : 13));
	size_t total = header;
	for (unsigned i = 0; i < 256; i++) {
		size_t written = 0;
		int flush = NEED_FLUSH_NO;
		int used = s->c->encode(s->data, pcm, block, out + total,
			sizeof(out)-total, &written, &flush);
		CHECK(used > 0 && used <= block && written <= sizeof(out)-total);
		total += written;
		if (flush == NEED_FLUSH_NO)
			continue;
		CHECK(flush == NEED_FLUSH_ALL && total > (size_t)header);
		CHECK((out[0] >> 6) == 2 && (out[1] & 127) == 96);
		CHECK(((unsigned)out[2] << 8 | out[3]) == s->seq);
		s->seq++;
		unsigned frames = lhdc ? out[12] >> 2 : out[12] & 15;
		CHECK(frames > 0);
		unsigned bps;
		if (lhdc) {
			if (s->have_seq)
				CHECK(out[13] == (uint8_t)(s->media_seq + 1));
			s->media_seq = out[13];
			s->have_seq = 1;
			unsigned samples = block / (2 * (s->depth / 8));
			CHECK(samples == (s->rate == 96000 ? 480 : 240));
			bps = (unsigned)((uint64_t)(total - header) * 8 * s->rate /
				(samples * frames));
			int reported;
			read_props(s, &reported);
			CHECK(reported == (int)bps);
			s->timestamp += frames * samples;
		} else {
			/* LDAC at 48 kHz has 128 PCM samples per frame. */
			CHECK(s->rate == 48000);
			bps = (unsigned)((total - header) * 8 * s->rate / (128 * frames));
			s->timestamp += frames * 128;
		}
		return bps;
	}
	CHECK(!"No complete RTP packet within 256 PCM blocks");
	return 0;
}

static void expect_rate(struct stream *s, int lhdc, unsigned nominal)
{
	/* Drain pending frames at the old rate before checking the new layout. */
	for (int i = 0; i < 16; i++)
		packet(s, lhdc);
	for (int i = 0; i < 20; i++) {
		unsigned bps = packet(s, lhdc);
		if (nominal && (bps < nominal * 950 || bps > nominal * 1050)) {
			fprintf(stderr, "%s %u Hz %u-bit: %u bps, expected %u kbps\n",
				s->c->name, s->rate, s->depth, bps, nominal);
			exit(1);
		}
	}
	printf("PASS %s %u Hz %u-bit quality=%d payload target=%u kbps\n",
		s->c->name, s->rate, s->depth, read_props(s, NULL), nominal);
}

static void stop(struct stream *s, int lhdc)
{
	s->c->deinit(s->data);
	if (lhdc) {
		int bps;
		read_props(s, &bps);
		CHECK(bps == 0);
	}
	s->c->clear_props(s->props);
}

static void feedback_window(struct stream *s, size_t bytes)
{
	struct timespec ts = {.tv_nsec=110000000};
	CHECK(s->c->abr_process(s->data, bytes) >= 0);
	while (nanosleep(&ts, &ts) < 0)
		CHECK(errno == EINTR);
	CHECK(s->c->abr_process(s->data, bytes) >= 0);
}

static void test_lhdc(const struct media_codec *c)
{
	const unsigned rates[] = {44100,48000,96000};
	const unsigned nominal[] = {256,320,400,500,600,700,800,900,1000};
	for (size_t r = 0; r < 3; r++) {
		for (unsigned depth = 16; depth <= 24; depth += 8) {
			struct stream s = start(c, rates[r], depth, 1, 1);
			for (int q = 1; q <= 9; q++) {
				select_quality(&s, q);
				expect_rate(&s, 1, q == 9 && rates[r] != 96000 ? 900 : nominal[q-1]);
			}
			select_quality(&s, 4);
			expect_rate(&s, 1, 500);
			select_quality(&s, 13);
			expect_rate(&s, 1, 400);
			stop(&s, 1);
		}
	}
	/* Real clock and production ABR callback, not just the standalone state
	 * machine. Inject healthy windows, followed by a sustained queue. */
	struct stream s = start(c, 48000, 16, 13, 1);
	expect_rate(&s, 1, 400);
	CHECK(c->abr_process);
	unsigned bps = 0;
	for (int i = 0; i < 80; i++) {
		feedback_window(&s, 0);
		bps = packet(&s, 1);
		if (bps > 475000)
			break;
	}
	CHECK(bps > 475000 && bps < 525000);
	expect_rate(&s, 1, 500);
	feedback_window(&s, 6000);
	expect_rate(&s, 1, 400);
	/* Fixed mode ignores the congestion callback. */
	select_quality(&s, 7);
	feedback_window(&s, 12000);
	expect_rate(&s, 1, 800);
	stop(&s, 1);
}

static void test_ldac(const struct media_codec *c)
{
	struct stream s = start(c, 48000, 16, 1, 0);
	const int q[] = {1, 0, 2, 1, -1, 1};
	const unsigned nominal[] = {660,990,330,660,0,660};
	for (size_t i = 0; i < sizeof(q)/sizeof(q[0]); i++) {
		select_quality(&s, q[i]);
		expect_rate(&s, 0, nominal[i]);
	}
	stop(&s, 0);
}

int main(int argc, char **argv)
{
	CHECK(argc >= 4);
	struct plugin lhdc = open_plugin(argv[1]);
	struct plugin ldac = open_plugin(argv[2]);
	struct plugin sbc = open_plugin(argv[3]);
	const struct media_codec *l = find(&lhdc, "lhdc_v5", SPA_BLUETOOTH_AUDIO_CODEC_LHDC_V5);
	const struct media_codec *d = find(&ldac, "ldac", SPA_BLUETOOTH_AUDIO_CODEC_LDAC);
	find(&sbc, "sbc", SPA_BLUETOOTH_AUDIO_CODEC_SBC);
	/* Keep native plugins loaded alongside LHDC, then recreate codec sessions. */
	test_lhdc(l);
	test_ldac(d);
	struct stream again = start(l, 48000, 16, 7, 1);
	expect_rate(&again, 1, 800);
	stop(&again, 1);
	for (int i = 4; i < argc; i++) {
		struct plugin native = open_plugin(argv[i]);
		close_plugin(&native);
	}
	close_plugin(&sbc);
	close_plugin(&ldac);
	close_plugin(&lhdc);
	puts("PASS binary codec integration tests");
	return 0;
}
