/* SPDX-License-Identifier: GPL-2.0-or-later */
#include "wisu_profile.h"
int main(int argc, char **argv)
{
    if (argc != 2) return 2;
    wisu_entry entries[WISU_PROFILE_MAX];
    unsigned count;
    FILE *f = fopen(argv[1], "rb");
    int ok = wisu_profile_read(f, entries, &count);
    if (f) fclose(f);
    if (!ok) return 1;
    printf("%u\n", count);
    return 0;
}
