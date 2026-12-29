/*
 * WisuAlarm S05-R8-B experimental passive RF observer.
 * SPDX-License-Identifier: GPL-2.0-or-later
 *
 * Recognises only previously recorded windows from one alarm group.
 * Not a protocol integrity check, fire detector, or device identity decoder.
 */
#include "decoder.h"
#include <stdint.h>

#include "wisu_profile.h"
#include <stdlib.h>

static wisu_entry profile[WISU_PROFILE_MAX];
static unsigned profile_count;
static int profile_loaded;

/* rtl_433's event loop is single threaded. No fallback to another household. */
static void load_profile(void)
{
    if (profile_loaded) return;
    profile_loaded = 1;
    const char *path = getenv("WISU_PROFILE_FILE");
    FILE *f = path && *path ? fopen(path, "rb") : NULL;
    int valid = wisu_profile_read(f, profile, &profile_count);
    if (f) fclose(f);
    if (!valid)
        fprintf(stderr, "Wisu: no valid local recognition profile; observations disabled\n");
}

static unsigned read_bit(const unsigned char *bytes, unsigned pos)
{
    return (bytes[pos / 8] >> (7 - pos % 8)) & 1u;
}

/* FNV-1a is a non-cryptographic receiver-side lookup key, NOT a MIC. */
static uint64_t fingerprint(const unsigned char *bytes, unsigned pos, unsigned width)
{
    uint64_t hash = UINT64_C(14695981039346656037);
    for (unsigned i = 0; i < width; i += 8) {
        unsigned byte = 0;
        for (unsigned j = 0; j < 8; ++j)
            byte = (byte << 1) | read_bit(bytes, pos + i + j);
        hash = (hash ^ byte) * UINT64_C(1099511628211);
    }
    return hash;
}

static int wisu_decode(r_device *decoder, bitbuffer_t *bits)
{
    if (!bits || bits->num_rows > BITBUF_ROWS)
        return DECODE_ABORT_LENGTH;
    load_profile();
    if (!profile_count) return DECODE_ABORT_EARLY;
    int emitted = 0;
    for (unsigned row = 0; row < bits->num_rows; ++row) {
        unsigned length = bits->bits_per_row[row];
        unsigned capacity = (BITBUF_ROWS - row) * BITBUF_COLS * 8u;
        if (length < 32 + 72 + 3 || length > capacity)
            continue;
        /* A long PCM row can spill into contiguous backing rows. */
        const unsigned char *bytes = (const unsigned char *)&bits->bb + row * BITBUF_COLS;
        unsigned alternating = 1;
        unsigned previous = read_bit(bytes, 0);
        unsigned last_end = 0;
        for (unsigned pos = 1; pos < length; ++pos) {
            unsigned current = read_bit(bytes, pos);
            if (alternating >= 32 && pos >= last_end) {
                for (unsigned width = 72; width <= 80; width += 8) {
                    if (width == 80 && alternating < 128)
                        continue;
                    /* Require three available trailing symbol intervals.
                     * Their content and actual RF power are not checked. */
                    if (length - pos < width + 3)
                        continue;
                    uint64_t hash = fingerprint(bytes, pos, width);
                    for (unsigned j = 0; j < profile_count; ++j) {
                        if (profile[j].width != width || profile[j].fingerprint != hash)
                            continue;
                        data_t *data = data_make(
                            "model", "", DATA_STRING, "Wisu-S05-R8-B-experimental",
                            "observation", "Observation", DATA_STRING, "known_window",
                            "pattern", "Empirical pattern", DATA_INT, profile[j].pattern,
                            "frame_format", "Observed format", DATA_STRING, width == 72 ? "short" : "extended",
                            "integrity", "Integrity", DATA_STRING, "unverified",
                            NULL);
                        if (data) {
                            decoder_output_data(decoder, data);
                            ++emitted;
                        }
                        last_end = pos + width;
                        break;
                    }
                    if (last_end > pos)
                        break;
                }
            }
            alternating = current != previous ? alternating + 1 : 1;
            previous = current;
        }
    }
    return emitted ? emitted : DECODE_ABORT_EARLY;
}

static const char *const output_fields[] = {
    "model", "observation", "pattern", "frame_format", "integrity", NULL
};

r_device const wisu = {
    .name = "WisuAlarm S05-R8-B (experimental diagnostic, integrity unverified)",
    .modulation = FSK_PULSE_PCM,
    .short_width = 100,
    .long_width = 100,
    .reset_limit = 1000,
    .decode_fn = wisu_decode,
    .disabled = 1,
    .fields = output_fields,
};
