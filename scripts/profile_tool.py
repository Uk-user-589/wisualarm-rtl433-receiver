#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-or-later
"""Convert privately held legacy entries or manually verified byte windows."""
import argparse
import os
from pathlib import Path
import re
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "receiver"))
from wisu_profile import fnv1a, parse, serialize, read

LEGACY = re.compile(r"\{\s*UINT64_C\(0x([0-9a-fA-F]{1,16})\)\s*,\s*(72|80)\s*,\s*([1-9][0-9]{0,4})\s*\}\s*,")


def convert_legacy(data):
    data = re.sub(r"/\*.*?\*/", "", data, flags=re.S)
    rows = []
    for line in data.splitlines():
        if not line.strip():
            continue
        m = LEGACY.fullmatch(line.strip())
        if not m:
            raise ValueError("Unsupported legacy entry")
        h, w, p = m.groups()
        rows.append((int(w), int(h, 16), int(p)))
    return serialize(rows)


def convert_windows(data):
    rows = []
    for line in data.splitlines():
        m = re.fullmatch(r"([1-9][0-9]{0,4}) ([0-9a-fA-F]{18}|[0-9a-fA-F]{20})", line)
        if not m:
            raise ValueError("Expected pattern number and exact window hex on each line")
        p, window = m.groups()
        raw = bytes.fromhex(window)
        rows.append((len(raw)*8, fnv1a(raw), int(p)))
    return serialize(rows)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("mode", choices=["validate", "import-legacy", "from-windows"])
    p.add_argument("source", type=Path)
    p.add_argument("destination", type=Path, nargs="?")
    a = p.parse_args()
    try:
        if a.mode == "validate":
            if a.destination:
                p.error("validate takes no destination")
            print(f"Valid profile: {len(read(a.source))} entries")
            return
        if not a.destination:
            p.error("A new destination is required")
        with a.source.open("r", encoding="ascii") as f:
            data = f.read(65537)
        if len(data) > 65536:
            raise ValueError("Input too large")
        result = (convert_legacy if a.mode == "import-legacy" else convert_windows)(data)
        fd = os.open(a.destination, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(fd, "wb") as f:
            f.write(result)
        print(f"Created local profile: {len(parse(result))} entries (contents not displayed)")
    except (ValueError, OSError) as e:
        sys.exit(f"Profile operation failed: {e}")

if __name__ == "__main__":
    main()
