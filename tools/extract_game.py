#!/usr/bin/env python3
"""Extract a local GOD game filesystem or list its root entries."""
import argparse
import json
import struct
from pathlib import Path
from extract_xex import read_at, MAGIC

def directory(folder, sector, size):
    if not 14 <= size <= 16*1024*1024:
        raise ValueError('Invalid directory size')
    table = read_at(folder, sector*2048, size)
    todo, seen, names = [0], set(), set()
    while todo:
        pos = todo.pop()
        if pos in seen or pos+14 > len(table):
            raise ValueError('Invalid directory tree')
        seen.add(pos)
        left,right,start,length,flags,n = struct.unpack_from('<HHIIBB',table,pos)
        if pos+14+n > len(table):
            raise ValueError('Truncated name')
        name = table[pos+14:pos+14+n].decode('ascii')
        if not name or name in ('.','..') or any(x in name for x in ('/','\\',':','\0')):
            raise ValueError('Unsafe filename')
        if name.casefold() in names:
            raise ValueError('Duplicate filename')
        names.add(name.casefold())
        yield name,start,length,bool(flags&0x10)
        todo.extend(x*4 for x in (left,right) if x)

def root(folder):
    desc = read_at(folder,0x10000,28)
    if desc[:20] != MAGIC:
        raise ValueError('Invalid volume signature')
    return struct.unpack_from('<II',desc,20)

def extract(folder, output):
    start,size = root(folder)
    pending = [(output,start,size)]
    seen = set()
    count = 0
    while pending:
        dest,sector,length = pending.pop()
        if length == 0:
            dest.mkdir(parents=True,exist_ok=False)
            continue
        if (sector,length) in seen:
            raise ValueError('Repeated directory')
        seen.add((sector,length))
        dest.mkdir(parents=True,exist_ok=False)
        for name,file_sector,file_size,is_dir in directory(folder,sector,length):
            path = dest/name
            if is_dir:
                pending.append((path,file_sector,file_size))
                continue
            offset,remaining = file_sector*2048,file_size
            with path.open('xb') as f:
                while remaining:
                    n = min(4*1024*1024,remaining)
                    f.write(read_at(folder,offset,n))
                    offset += n
                    remaining -= n
            count += 1
    return count

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('data_dir',type=Path)
    p.add_argument('--output',type=Path)
    args = p.parse_args()
    if args.output:
        print('Extracted files:',extract(args.data_dir,args.output))
    else:
        print(json.dumps(list(directory(args.data_dir,*root(args.data_dir))),indent=2))

if __name__=='__main__':
    main()
