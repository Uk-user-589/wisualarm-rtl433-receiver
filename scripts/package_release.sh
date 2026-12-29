#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-2.0-or-later
# Archive tracked source only; never include local profiles or credentials.
set -euo pipefail

if [ "$#" -ne 1 ]; then
    printf 'Usage: %s OUTPUT_DIRECTORY\n' "$0" >&2
    exit 2
fi

repo="$(git rev-parse --show-toplevel)"
mkdir -p -- "$1"
out="$(cd -- "$1" && pwd)"
archive=wisualarm-rtl433-receiver.tar.gz
if [ -e "$out/$archive" ] || [ -e "$out/SHA256SUMS" ]; then
    printf 'Release output already exists; use a fresh directory.\n' >&2
    exit 1
fi

# git archive respects the committed tree, not the working directory.
git -C "$repo" archive --format=tar --prefix=wisualarm-rtl433-receiver/ HEAD |
    gzip -n > "$out/$archive"
(
    cd -- "$out"
    sha256sum "$archive" > SHA256SUMS
    sha256sum -c SHA256SUMS
)
