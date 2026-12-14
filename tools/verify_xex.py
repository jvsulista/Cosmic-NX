#!/usr/bin/env python3
"""Validate a locally supplied Cosmic Destruction XEX without modifying it."""
import argparse
import hashlib
import json
import struct
from pathlib import Path

EXPECTED_SHA = "4e8c3b121081ce26fd3ec61f28e935951a755d7015ae42e23a2c7899b730dd89"
EXPECTED_TITLE = 0x445007F7

def inspect(path):
    data = Path(path).read_bytes()
    if len(data) < 24 or data[:4] != b"XEX2":
        raise ValueError("Not an XEX2 executable")
    _, flags, pe_offset, _, security, count = struct.unpack_from(">6I", data)
    if count > (len(data)-24)//8:
        raise ValueError("Truncated optional headers")
    headers = dict(struct.unpack_from(">II", data, 24+i*8) for i in range(count))
    execution = headers.get(0x40006)
    if execution is None or execution + 24 > len(data):
        raise ValueError("Missing execution ID")
    media, version, base_version, title = struct.unpack_from(">4I", data, execution)
    return {
        "size": len(data), "sha256": hashlib.sha256(data).hexdigest(),
        "title_id": f"{title:08X}", "media_id": f"{media:08X}",
        "version": version, "base_version": base_version,
        "image_base": f"{headers.get(0x10201, 0):08X}",
        "entry_point": f"{headers.get(0x10100, 0):08X}",
        "known_build": title == EXPECTED_TITLE and hashlib.sha256(data).hexdigest() == EXPECTED_SHA
    }

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("xex", type=Path)
    args = parser.parse_args()
    try:
        result = inspect(args.xex)
    except (OSError, ValueError, struct.error) as exc:
        parser.exit(2, f"error: {exc}\n")
    print(json.dumps(result, indent=2))
    raise SystemExit(0 if result["known_build"] else 1)
