#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-or-later
"""Rank private candidate windows recurring across independent test recordings.

Never generates a profile or claims a signal meaning. Input must be separate
JSONL inventories from collect_windows.py using identical capture settings.
"""
import argparse
from collections import Counter
import csv
import json
import os
from pathlib import Path
import re


def inventory(path):
    counts = Counter()
    with path.open(encoding="utf-8") as f:
        for i, line in enumerate(f):
            if i >= 100000 or len(line) > 4096:
                raise ValueError("Inventory exceeds limits")
            row = json.loads(line)
            width, value = row["width"], row["window_hex"]
            if width not in (72, 80) or not isinstance(value, str) or not re.fullmatch(f"[0-9a-f]{{{width//4}}}", value):
                raise ValueError("Invalid candidate")
            counts[(width, value)] += 1
    return counts


def rank(tests, idles):
    # Count recording presence, not overlapping phase matches or packets.
    presence = Counter(k for inv in tests for k in inv)
    idle = set(k for inv in idles for k in inv)
    return sorted(((p, k[0], k[1]) for k, p in presence.items()
                   if p >= 2 and k not in idle), key=lambda x: (-x[0], x[1], x[2]))


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--test", type=Path, nargs="+", required=True)
    ap.add_argument("--idle", type=Path, nargs="+", required=True)
    ap.add_argument("--output", type=Path, required=True)
    a = ap.parse_args()
    paths = [p.resolve() for p in a.test + a.idle]
    if len(a.test) < 2 or len(set(paths)) != len(paths):
        ap.error("Use at least two distinct test inventories and one separate idle inventory")
    try:
        rows = rank([inventory(p) for p in a.test], [inventory(p) for p in a.idle])
        fd = os.open(a.output, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(fd, "w", newline="") as f:
            writer = csv.writer(f)
            writer.writerow(["test_recordings_present", "width", "window_hex"])
            writer.writerows(rows)
    except (OSError, ValueError, KeyError, TypeError) as e:
        ap.exit(1, f"Comparison failed: {type(e).__name__}\n")
    print(f"Found {len(rows)} recurring candidates absent from the supplied idle inventories.")
    print("Private review required; no profile created and no signal semantics established.")


if __name__ == "__main__":
    main()
