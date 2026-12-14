#!/usr/bin/env python3
"""Check local ELF64 AArch64 objects and optionally perform a partial link."""
import argparse, json, struct, subprocess
from pathlib import Path
def valid(p):
    try:
        with p.open("rb") as f: h=f.read(20)
        return h[:6]==b"\x7fELF\x02\x01" and struct.unpack_from("<HH",h,16)==(1,183)
    except (OSError,struct.error): return False
def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--objects",type=Path,required=True)
    p.add_argument("--partitions",type=int,required=True)
    p.add_argument("--bin",type=Path)
    p.add_argument("--partial",type=Path)
    a=p.parse_args()
    if a.partitions<1: p.error("Expected a positive partition count")
    expected=[f"recomp.{i}.o" for i in range(a.partitions)]+["init.o","register.o"]
    found=[a.objects/n for n in expected if (a.objects/n).is_file()]
    bad=[f.name for f in found if not valid(f)]
    missing=[n for n in expected if not (a.objects/n).is_file()]
    result=dict(expected=len(expected),valid=len(found)-len(bad),invalid=bad,missing=missing,bytes=sum(f.stat().st_size for f in found),playable=False)
    if a.partial:
        if not a.bin or bad or not found: p.error("Partial link needs target bin and valid objects")
        if a.partial.resolve() in {f.resolve() for f in found}: p.error("Partial output must not overwrite inputs")
        subprocess.run([str(a.bin/"aarch64-none-elf-ld"),"-r","-o",str(a.partial),*map(str,found)],check=True)
        if not valid(a.partial): p.error("Unexpected partial output architecture")
        lines=subprocess.check_output([str(a.bin/"aarch64-none-elf-nm"),"-u",str(a.partial)],text=True).splitlines()
        result.update(partial_bytes=a.partial.stat().st_size,undefined_symbols=len(lines),undefined_sub_refs=sum("sub_" in x for x in lines))
    print(json.dumps(result,indent=2))
    return int(bool(bad))
if __name__=="__main__": raise SystemExit(main())
