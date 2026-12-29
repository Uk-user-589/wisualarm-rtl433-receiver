/* SPDX-License-Identifier: GPL-2.0-or-later
 * Experimental, opt-in matched-tone diagnostic receiver. Single rtl_433 event loop.
 * The conventional decoder and per-group profile are shared; no inferred alarm state.
 */
#include "decoder.h"
#include <math.h>
extern r_device const wisu;
enum { W_RATE=2400000, W_N=240, W_STEP=20, W_P=W_N/W_STEP, W_PERIOD=2400 };
typedef struct { double a,b,c,d; } w_tones;
static struct {
    w_tones ring[W_P], sum, partial;
    unsigned char history[W_P][256];
    uint16_t shift16[W_P][256];
    int64_t total, block_end, sync_at, last;
    int active, events, warned;
} wr;
static w_tones w_lut[W_PERIOD];
static int w_lut_ready;

static void wisu_rx_reset(void)
{
    memset(&wr, 0, sizeof wr);
    wr.last = -W_RATE;
}
static void wisu_rx_observe(r_device *dev, data_t *event)
{
    r_cfg_t *cfg = dev->output_ctx;
    unsigned saved = cfg->demod->fsk_pulse_data.start_ago;
    cfg->demod->fsk_pulse_data.start_ago = (unsigned)(wr.block_end - wr.sync_at);
    wr.last = wr.sync_at;
    ++wr.events;
    event = data_str(event, "receiver_path", "Receiver path", NULL, "matched_tones");
    data_acquired_handler(dev, event);
    cfg->demod->fsk_pulse_data.start_ago = saved;
}
static void wisu_rx_candidate(r_device *dev, unsigned ph, unsigned pos, unsigned width, int64_t end)
{
    unsigned off = width + 3;
    unsigned start = (pos + 1 - off) & 255;
    if (wr.shift16[ph][(start + 15) & 255] != 0x1626)
        return;
    int pre = width == 72 ? 32 : 128;
    wr.sync_at = end - (int64_t)off * W_N;
    if (wr.sync_at < pre * W_N || wr.sync_at - wr.last <= W_RATE / 1000)
        return;
    for (int j = 1; j < pre; ++j)
        if (wr.history[ph][(start-j)&255] == wr.history[ph][(start-j-1)&255])
            return;
    bitbuffer_t bits = {0};
    for (int i = -pre; i < (int)off; ++i)
        bitbuffer_add_bit(&bits, wr.history[ph][(start+i)&255]);
    dev->decode_fn(dev, &bits);
}

static int wisu_rx_feed(r_cfg_t *cfg, unsigned char const *buf, uint32_t len)
{
    const char *mode = getenv("WISU_RX_PROFILE");
    if (!mode || strcmp(mode, "matched-tones-v1")) {
        if (wr.active) wisu_rx_reset();
        return 0;
    }
    if (!len) return 0;
    struct dm_state *d = cfg->demod;
    r_device *source = d->r_devs.len == 1 ? d->r_devs.elems[0] : NULL;
    if (!source || source->decode_fn != wisu.decode_fn || d->sample_size != 2 ||
        (d->load_info.format && d->load_info.format != CU8_IQ) ||
        d->samp_rate != W_RATE || d->center_frequency != 868300000 ||
        cfg->report_meta || (len & 1)) {
        if (wr.active) wisu_rx_reset();
        if (!wr.warned) {
            print_log(LOG_WARNING, "Wisu", "Extra receiver path inactive: requires CU8 2.4 MS/s, 868.3 MHz, Wisu only, no RF level metadata");
            wr.warned = 1;
        }
        return 0;
    }
    if (!wr.active) {
        wisu_rx_reset();
        wr.active = 1;
        print_log(LOG_NOTICE, "Wisu", "Experimental matched-tones-v1 receiver enabled; matched observations carry receiver_path");
    }
    if (!w_lut_ready) {
        for (int j = 0; j < W_PERIOD; ++j) {
            double a = -2*acos(-1.0)*j/W_PERIOD;
            w_lut[j] = (w_tones){cos(a*-1097), sin(a*-1097), cos(a*-1057), sin(a*-1057)};
        }
        w_lut_ready = 1;
    }
    wr.block_end = wr.total + len/2;
    wr.events = 0;
    r_device dev = *source;
    dev.output_fn = wisu_rx_observe;
    for (uint32_t j = 0; j < len/2; ++j) {
        int64_t n = wr.total + j;
        const w_tones *l = &w_lut[n % W_PERIOD];
        double i = buf[2*j] - 127.5, q = buf[2*j+1] - 127.5;
        wr.partial.a += i*l->a - q*l->b;
        wr.partial.b += i*l->b + q*l->a;
        wr.partial.c += i*l->c - q*l->d;
        wr.partial.d += i*l->d + q*l->c;
        if ((n+1) % W_STEP) continue;
        int64_t at = n+1-W_STEP;
        unsigned ph = (at/W_STEP) % W_P, pos = (at/W_N) & 255;
        w_tones old = wr.ring[ph], v = wr.partial;
        wr.ring[ph] = v;
        wr.sum.a += v.a-old.a; wr.sum.b += v.b-old.b;
        wr.sum.c += v.c-old.c; wr.sum.d += v.d-old.d;
        wr.partial = (w_tones){0};
        unsigned bit = (wr.sum.c*wr.sum.c + wr.sum.d*wr.sum.d > wr.sum.a*wr.sum.a + wr.sum.b*wr.sum.b) ^ 1;
        wr.history[ph][pos] = bit;
        wr.shift16[ph][pos] = (wr.shift16[ph][(pos-1)&255]<<1)|bit;
        wisu_rx_candidate(&dev, ph, pos, 72, at+W_STEP);
        wisu_rx_candidate(&dev, ph, pos, 80, at+W_STEP);
    }
    wr.total = wr.block_end;
    return wr.events;
}
