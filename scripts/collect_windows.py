#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-or-later
"""Offline candidate inventory for local CU8 captures at the documented RF settings.

Requires NumPy. Output is private raw-window material, not a validated profile.
Adjacent phase matches are deliberately not interpreted as unique packets.
"""
import argparse
import json
import os
from pathlib import Path
import numpy as np

RATE, SYMBOL, STEP = 2_400_000, 240, 20
SYNC = np.unpackbits(np.array([0x16, 0x26], dtype=np.uint8))


def candidates(path, chunk_symbols=4096):
    size = Path(path).stat().st_size
    if size < 2*SYMBOL*107 or size % 2:
        raise ValueError("Expected nonempty headerless interleaved CU8 IQ")
    data = np.memmap(path, dtype=np.uint8, mode="r").reshape(-1, 2)
    # Align chunks to symbol boundaries; overlap for preamble and trailer.
    stride = SYMBOL * chunk_symbols
    for start in range(0, len(data), stride):
        left = max(0, start - 130*SYMBOL)
        right = min(len(data), start + stride + 85*SYMBOL)
        right -= (right-left) % STEP
        if right - left < SYMBOL:
            continue
        iq = data[left:right].astype(np.float64) - 127.5
        z = iq[:, 0] + 1j*iq[:, 1]
        n = np.arange(len(z))
        power = []
        for f in (-1097000, -1057000):
            partial = (z*np.exp(-2j*np.pi*f*n/RATE)).reshape(-1, STEP).sum(axis=1)
            prefix = np.concatenate(([0j], np.cumsum(partial)))
            power.append(np.abs(prefix[12:] - prefix[:-12])**2)
        bits = (power[0] >= power[1]).astype(np.uint8)
        for phase in range(12):
            b = bits[phase::12]
            if len(b) < 107:
                continue
            bad = np.concatenate(([0], np.cumsum(b[1:] == b[:-1])))
            sync = np.flatnonzero(np.all(np.lib.stride_tricks.sliding_window_view(b, 16) == SYNC, axis=1))
            for pos in sync:
                sample = left + phase*STEP + int(pos)*SYMBOL
                if not start <= sample < start + stride:
                    continue
                for width, pre in ((72, 32), (80, 128)):
                    if pos < pre or pos+width+3 > len(b) or bad[pos-1] != bad[pos-pre]:
                        continue
                    yield dict(offset_samples=sample, width=width,
                               window_hex=np.packbits(b[pos:pos+width]).tobytes().hex(),
                               phase=phase)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("capture", type=Path)
    p.add_argument("output", type=Path)
    a = p.parse_args()
    if a.capture.suffix.lower() != ".cu8":
        p.error("Require a headerless .cu8 file at 2.4 MS/s, center 868.3 MHz")
    count = 0
    try:
        fd = os.open(a.output, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
        with os.fdopen(fd, "w") as f:
            for row in candidates(a.capture):
                if count >= 100000:
                    raise ValueError("Candidate limit exceeded; use shorter captures")
                f.write(json.dumps(row) + "\n")
                count += 1
    except (OSError, ValueError) as e:
        p.exit(1, f"Inventory failed (output may be incomplete): {e}\n")
    print(f"Recorded {count} candidate phase matches privately; review against idle and controlled captures.")

if __name__ == "__main__":
    main()
