/* SPDX-License-Identifier: GPL-2.0-or-later */
#ifndef WISU_PROFILE_H
#define WISU_PROFILE_H
#include <stdint.h>
#include <stdio.h>
#include <string.h>

#define WISU_PROFILE_MAX 256
typedef struct { uint64_t fingerprint; unsigned width; int pattern; } wisu_entry;

/* Strict canonical format; invalid or duplicate entries invalidate the entire file.
 * Only the caller's table is populated; count remains zero on any error. */
static int wisu_profile_read(FILE *f, wisu_entry *entries, unsigned *count)
{
    char line[64];
    unsigned n = 0;
    *count = 0;
    if (!f || !fgets(line, sizeof line, f) || strcmp(line, "wisu-profile-v1\n"))
        return 0;
    while (fgets(line, sizeof line, f)) {
        size_t len = strlen(line);
        if (n == WISU_PROFILE_MAX || len < 22 || len > 26 || line[len-1] != '\n' ||
                line[2] != ' ' || line[19] != ' ' ||
                (memcmp(line, "72", 2) && memcmp(line, "80", 2)))
            return 0;
        unsigned width = line[0] == '7' ? 72 : 80;
        uint64_t h = 0;
        for (unsigned i = 3; i < 19; ++i) {
            const char *hex = "0123456789abcdef";
            const char *p = strchr(hex, line[i]);
            if (!p || !*p) return 0;
            h = (h << 4) | (uint64_t)(p - hex);
        }
        unsigned pattern = 0;
        if (line[20] < '1' || line[20] > '9') return 0;
        for (size_t i = 20; i < len - 1; ++i) {
            if (line[i] < '0' || line[i] > '9') return 0;
            pattern = pattern * 10 + (unsigned)(line[i] - '0');
        }
        if (pattern > 65535) return 0;
        for (unsigned i = 0; i < n; ++i)
            if (entries[i].width == width && entries[i].fingerprint == h) return 0;
        entries[n++] = (wisu_entry){h, width, (int)pattern};
    }
    if (ferror(f) || !n) return 0;
    *count = n;
    return 1;
}
#endif
