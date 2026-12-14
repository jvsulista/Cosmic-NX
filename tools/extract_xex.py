#!/usr/bin/env python3
"""Extract default.xex from a local Xbox 360 GOD backup, without changing it."""
import argparse
import struct
from pathlib import Path
from verify_xex import inspect

GROUP = 0xCC000
PART = 203 * GROUP
MAGIC = b"MICROSOFT*XBOX*MEDIA"

def read_at(folder, offset, length):
    if offset < 0 or length < 0:
        raise ValueError("Invalid read")
    out = bytearray()
    while length:
        part, local = divmod(offset, PART)
        group, within = divmod(local, GROUP)
        take = min(length, GROUP - within)
        with (folder / f"Data{part:04d}").open("rb") as file:
            file.seek(0x2000 + group * (GROUP + 0x1000) + within)
            chunk = file.read(take)
        if len(chunk) != take:
            raise ValueError("Truncated GOD data")
        out.extend(chunk)
        offset += take
        length -= take
    return bytes(out)

def locate(folder):
    desc = read_at(folder, 0x10000, 28)
    if desc[:20] != MAGIC:
        raise ValueError("XDVDFS volume signature missing")
    sector, size = struct.unpack_from("<II", desc, 20)
    if not 14 <= size <= 16 * 1024 * 1024:
        raise ValueError("Invalid root directory size")
    table = read_at(folder, sector * 2048, size)
    pending = [0]
    seen = set()
    while pending:
        pos = pending.pop()
        if pos in seen or pos + 14 > len(table):
            raise ValueError("Invalid directory node")
        seen.add(pos)
        left, right, file_sector, file_size, flags, name_len = struct.unpack_from("<HHIIBB", table, pos)
        if pos + 14 + name_len > len(table):
            raise ValueError("Truncated directory name")
        name = table[pos+14:pos+14+name_len]
        if name.lower() == b"default.xex" and not flags & 0x10:
            if not 24 <= file_size <= 128 * 1024 * 1024:
                raise ValueError("Unexpected XEX size")
            return file_sector * 2048, file_size
        pending.extend(x * 4 for x in (left, right) if x)
    raise ValueError("default.xex not found")

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("data_dir", type=Path, help="Directory ending in .data containing Data0000")
    p.add_argument("output", type=Path)
    args = p.parse_args()
    offset, size = locate(args.data_dir)
    data = read_at(args.data_dir, offset, size)
    if data[:4] != b"XEX2":
        raise ValueError("Invalid XEX2 magic")
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("xb") as file:
        file.write(data)
    print(inspect(args.output))

if __name__ == "__main__":
    main()
