#!/usr/bin/env python3
"""Relocatable link audit of all local game units; not a final NRO linker."""
import argparse, json, subprocess
from pathlib import Path
from audit_objects import valid

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for key in ("objects","bin","runtime","output"):
        p.add_argument("--"+key,required=True,type=Path)
    p.add_argument("--partitions",required=True,type=int)
    p.add_argument("--app",type=Path)
    p.add_argument("--libraries",type=Path,nargs="*",default=[])
    a=p.parse_args()
    if a.partitions<1: p.error("Invalid partition count")
    objects=[a.objects/f"recomp.{i}.o" for i in range(a.partitions)]+[a.objects/"init.o",a.objects/"register.o"]
    if not all(valid(f) for f in objects): p.error("All game objects must exist and be AArch64 relocatables")
    if a.app and not valid(a.app): p.error("Invalid app object")
    a.output.mkdir(parents=True,exist_ok=True)
    ld=str(a.bin/"aarch64-none-elf-ld")
    nm=str(a.bin/"aarch64-none-elf-nm")
    def link(name,args):
        dst=a.output/name
        if dst.resolve() in {f.resolve() for f in objects}: p.error("Refusing to overwrite input")
        subprocess.run([ld,"-r","-o",str(dst),*map(str,args)],check=True)
        if not valid(dst): raise ValueError("Unexpected output architecture")
        lines=subprocess.check_output([nm,"-u",str(dst)],text=True).splitlines()
        return dst,dict(bytes=dst.stat().st_size,undefined=len(lines),guest_functions=sum("sub_" in x for x in lines),guest_imports=sum("__imp__" in x for x in lines))
    game,g=link("game.o",objects)
    combined,r=link("game_runtime.o",[game,"--whole-archive",a.runtime,"--no-whole-archive"])
    report=dict(units=len(objects),game=g,runtime=r,playable=False)
    if a.app:
        _,app=link("game_app_runtime.o",[combined,a.app,"--start-group",*a.libraries,"--end-group"])
        report["app"]=app
    print(json.dumps(report,indent=2))
    return int(bool(g["guest_functions"] or r["guest_imports"]))
if __name__=="__main__": raise SystemExit(main())
