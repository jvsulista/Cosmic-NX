#!/usr/bin/env python3
"""Read XEX2 import metadata without modifying or executing the binary."""
import argparse
import json
import struct
from pathlib import Path

def inspect(data):
    if len(data) < 24 or data[:4] != b'XEX2':
        raise ValueError('Invalid XEX2 header')
    count = struct.unpack_from('>I', data, 20)[0]
    if count > (len(data)-24)//8:
        raise ValueError('Truncated optional headers')
    headers = dict(struct.unpack_from('>II', data, 24+8*i) for i in range(count))
    offset = headers.get(0x103ff)
    if offset is None or offset > len(data)-12:
        raise ValueError('Import header not found')
    size, string_size, library_count = struct.unpack_from('>III', data, offset)
    end = offset + size
    pos = offset + 12 + string_size
    if end > len(data) or pos > end or library_count > (end-pos)//40:
        raise ValueError('Invalid import bounds')
    strings = data[offset+12:pos]
    libraries = []
    for _ in range(library_count):
        if pos + 40 > end:
            raise ValueError('Truncated import library')
        length = struct.unpack_from('>I', data, pos)[0]
        index, entries = struct.unpack_from('>HH', data, pos+36)
        if length != 40+entries*4 or pos+length > end:
            raise ValueError('Invalid import record length')
        libraries.append({'name_index':index, 'entries':entries})
        pos += length
    if pos != end:
        raise ValueError('Unexpected trailing import data')
    return {'name_table':[s.decode('ascii',errors='replace') for s in strings.split(b'\0') if s], 'libraries':libraries, 'total_entries':sum(x['entries'] for x in libraries)}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('xex',type=Path)
    args=p.parse_args()
    try:
        print(json.dumps(inspect(args.xex.read_bytes()),indent=2))
    except (ValueError,OSError,struct.error) as exc:
        p.exit(2,f'error: {exc}\n')

if __name__=='__main__':
    main()
