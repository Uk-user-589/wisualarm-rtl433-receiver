# SPDX-License-Identifier: GPL-2.0-or-later
"""Strict local profile serialization; fingerprints are lookup keys, not authentication."""
import re
from pathlib import Path

HEADER = b"wisu-profile-v1\n"
ROW = re.compile(rb"(72|80) ([0-9a-f]{16}) ([1-9][0-9]{0,4})\n")
MAX_ROWS = 256
MAX_BYTES = len(HEADER) + MAX_ROWS * 26


def parse(data):
    if not data.startswith(HEADER) or len(data) > MAX_BYTES:
        raise ValueError("Invalid profile header or size")
    rows = []
    keys = set()
    for row in data[len(HEADER):].splitlines(keepends=True):
        match = ROW.fullmatch(row)
        if not match:
            raise ValueError("Invalid profile row")
        width, fingerprint, pattern = match.groups()
        entry = (int(width), int(fingerprint, 16), int(pattern))
        if entry[2] > 65535 or entry[:2] in keys:
            raise ValueError("Duplicate or out-of-range profile row")
        keys.add(entry[:2])
        rows.append(entry)
    if not 1 <= len(rows) <= MAX_ROWS:
        raise ValueError("Invalid profile entry count")
    return rows


def read(path):
    with Path(path).open("rb") as f:
        return parse(f.read(MAX_BYTES + 1))


def serialize(rows):
    data = HEADER + b"".join(f"{w} {h:016x} {p}\n".encode("ascii") for w, h, p in rows)
    parse(data)
    return data


def fnv1a(window):
    if len(window) not in (9, 10):
        raise ValueError("Expected exactly 9 or 10 bytes")
    h = 14695981039346656037
    for byte in window:
        h = ((h ^ byte) * 1099511628211) & ((1 << 64) - 1)
    return h
