/* SPDX-License-Identifier: GPL-2.0-or-later */
/* Exercise actual decoder code with synthetic bitbuffers and stub output.
 * Not a radio, demodulator, or end-to-end rtl_433 test. */
#include <stdarg.h>
#include <stdlib.h>
#include "decoder.h"
extern r_device const wisu;
static int pattern, emitted;
static data_t result;

data_t *data_make(const char *key, const char *pretty, ...)
{
    va_list ap;
    va_start(ap, pretty);
    while (key) {
        int type = va_arg(ap, int);
        if (type == DATA_INT) {
            int value = va_arg(ap, int);
            if (!strcmp(key, "pattern")) pattern = value;
        } else if (type == DATA_STRING) {
            (void)va_arg(ap, const char *);
        } else {
            abort();
        }
        key = va_arg(ap, const char *);
        if (key) (void)va_arg(ap, const char *);
    }
    va_end(ap);
    return &result;
}
void decoder_output_data(r_device *dev, data_t *data)
{
    (void)dev; (void)data;
    emitted++;
}
static void push(bitbuffer_t *buf, unsigned b)
{
    unsigned pos = buf->bits_per_row[0]++;
    ((unsigned char *)&buf->bb)[pos/8] |= (b & 1) << (7-pos%8);
}
int main(int argc, char **argv)
{
    if (argc != 4) return 2;
    int width = atoi(argv[1]);
    unsigned pre = (unsigned)atoi(argv[2]);
    int mode = atoi(argv[3]);
    if (width != 72 && width != 80) return 2;
    unsigned char raw[] = {0x16,0x26,0x01,0x23,0x45,0x67,0x89,0xab,0xcd,0xef};
    bitbuffer_t bits = {0};
    bits.num_rows = 1;
    for (unsigned i = 0; i < pre; i++) push(&bits, i%2);
    if (mode == 1) raw[5] ^= 1;
    for (int i = 0; i < width; i++) push(&bits, (raw[i/8] >> (7-i%8)) & 1);
    for (int i = 0; i < (mode == 2 ? 2 : 3); i++) push(&bits, 0);
    r_device dev = wisu;
    int n = dev.decode_fn(&dev, &bits);
    printf("%d %d %d\n", n, emitted, pattern);
    return 0;
}
