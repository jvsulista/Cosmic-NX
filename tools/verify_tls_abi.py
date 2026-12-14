#!/usr/bin/env python3
"""Verify that the Switch compiler uses libnx's software thread-pointer accessor."""
import argparse, pathlib, re, subprocess, tempfile

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--devkitpro",type=pathlib.Path,required=True)
    a=p.parse_args()
    root=a.devkitpro.resolve()
    bin=root/"devkitA64/bin"
    def run(tool,*args):
        return subprocess.check_output([str(bin/("aarch64-none-elf-"+tool)),*map(str,args)])
    with tempfile.TemporaryDirectory() as d:
        d=pathlib.Path(d)
        for compiler,suffix,source in [
            ("gcc","c","_Thread_local int v=1; int *probe(void){return &v;}\n"),
            ("g++","cpp","thread_local int v=1; int *probe(){return &v;}\n")]:
            src=d/("probe."+suffix); src.write_text(source)
            obj=d/("probe-"+suffix+".o")
            run(compiler,"-O2","-mtp=soft","-c",src,"-o",obj)
            asm=run("objdump","-dr",obj).decode()
            if "__aarch64_read_tp" not in asm or re.search(r"\bmrs\s+x\d+,\s*tpidr_el0",asm,re.I):
                raise SystemExit("Unexpected compiler TLS code: "+compiler)
            print(compiler+": software thread-pointer call verified")
        obj=d/"readtp.o"
        obj.write_bytes(run("ar","p",root/"libnx/lib/libnx.a","readtp.o"))
        asm=run("objdump","-d",obj).decode()
        if not re.search(r"\bmrs\s+x0,\s*tpidrro_el0",asm,re.I) or not re.search(r"\bldr\s+x0,\s*\[x0,\s*#(?:504|0x1f8)\]",asm,re.I):
            raise SystemExit("Unexpected libnx TLS accessor; review target ABI")
        print("libnx: read-only thread register + 0x1f8 verified")
if __name__=="__main__": main()
