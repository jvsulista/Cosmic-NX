#!/usr/bin/env python3
"""Compile individual real generated units with devkitA64 for architecture checks.
Probe objects are not a substitute for the consistent final CMake link set."""
import argparse, concurrent.futures, struct, subprocess
from pathlib import Path
def valid(p):
    try:
        with p.open("rb") as f: h=f.read(20)
        return h[:6]==b"\x7fELF\x02\x01" and struct.unpack_from("<HH",h,16)==(1,183)
    except (OSError,struct.error): return False
def main():
    p=argparse.ArgumentParser(description=__doc__)
    for name in ("generated","sdk","devkitpro","output"):
        p.add_argument("--"+name,type=Path,required=True)
    p.add_argument("--prefix",default="cosmicnx")
    p.add_argument("--start",type=int,default=0)
    p.add_argument("--end",type=int,required=True,help="Exclusive end")
    p.add_argument("--jobs",type=int,default=3)
    a=p.parse_args()
    g,s,d,o=(x.resolve() for x in (a.generated,a.sdk,a.devkitpro,a.output))
    cc=d/"devkitA64/bin/aarch64-none-elf-g++"
    if not cc.is_file() or not 1<=a.jobs<=8 or not 0<=a.start<a.end: p.error("Invalid compiler or range")
    units=[g/f"{a.prefix}_recomp.{i}.cpp" for i in range(a.start,a.end)]
    if not all(f.is_file() for f in units): p.error("Missing generated source")
    o.mkdir(parents=True,exist_ok=True)
    includes=[s/"include",s/"switch_compat",d/"libnx/include",s/"thirdparty/simde",s/"thirdparty/fmt/include",s/"thirdparty/spdlog/include",s/"thirdparty/xxHash",s/"thirdparty/utfcpp/source",s/"thirdparty/tomlplusplus/include"]
    cmd=[str(cc),"-std=gnu++23","-march=armv8-a","-mtune=cortex-a57","-mtp=soft","-ftls-model=local-exec","-fPIE","-D__SWITCH__","-D_GNU_SOURCE","-DSPDLOG_NO_TZ_OFFSET","-include","cstdarg","-O1","-g0"]+["-I"+str(x) for x in includes]
    def compile_unit(f):
        dst=o/(f.stem+".o")
        tmp=o/(f.stem+".tmp")
        with (o/(f.stem+".log")).open("w") as log:
            r=subprocess.run(cmd+["-c",str(f),"-o",str(tmp)],stdout=log,stderr=subprocess.STDOUT)
        ok=r.returncode==0 and valid(tmp)
        if ok: tmp.replace(dst)
        else: tmp.unlink(missing_ok=True)
        return f.name,ok
    with concurrent.futures.ThreadPoolExecutor(max_workers=a.jobs) as pool:
        results=list(pool.map(compile_unit,units))
    for name,ok in results: print(name,"OK" if ok else "FAIL")
    return int(not all(ok for _,ok in results))
if __name__=="__main__": raise SystemExit(main())
