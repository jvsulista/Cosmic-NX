#!/usr/bin/env python3
"""Audit local generated function registrations and direct sub_ calls. No code export."""
import argparse, collections, json, re, subprocess
from pathlib import Path
def audit(root, prefix, host_runtime=None, switch_runtime=None, switch_nm=None):
    reg=(root/f"{prefix}_register.cpp").read_text()
    entries=re.findall(r'SetFunction\((0x[0-9A-Fa-f]+),\s*(\w+)\)',reg)
    bodies=collections.Counter()
    calls=collections.Counter()
    for path in root.glob(f"{prefix}_recomp.*.cpp"):
        s=path.read_text()
        bodies.update(re.findall(r'DEFINE_REX_FUNC\((\w+)\)',s))
        calls.update(re.findall(r'\b(sub_[0-9A-Fa-f]+)\(ctx,\s*base\)',s))
    registered={n for _,n in entries}
    missing=registered-set(bodies)
    imports={n for n in missing if n.startswith("__imp__")}
    result=dict(registrations=len(entries),unique_addresses=len({a for a,_ in entries}),
        generated_bodies=len(bodies),duplicate_bodies=sum(v-1 for v in bodies.values()),
        imported_symbols=len(imports),missing_nonimports=len(missing-imports),
        unregistered_bodies=len(set(bodies)-registered),missing_direct_sub_calls=len(set(calls)-set(bodies)))
    if host_runtime:
        lines=subprocess.check_output(["nm","-D","--defined-only",str(host_runtime)],text=True)
        exports={line.split()[-1] for line in lines.splitlines() if line.split()}
        result["host_imports_found"]=len(imports&exports)
    if switch_runtime:
        if not switch_nm: raise ValueError("Provide --switch-nm for the target toolchain")
        lines=subprocess.check_output([str(switch_nm),"-g","--defined-only",str(switch_runtime)],text=True)
        exports={line.split()[-1] for line in lines.splitlines() if len(line.split())>=3}
        result["switch_imports_found"]=len(imports&exports)
        result["switch_imports_missing"]=sorted(imports-exports)
    return result
if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("generated",type=Path)
    p.add_argument("--prefix",default="cosmicnx")
    p.add_argument("--host-runtime",type=Path)
    p.add_argument("--switch-runtime",type=Path)
    p.add_argument("--switch-nm",type=Path)
    a=p.parse_args()
    r=audit(a.generated,a.prefix,a.host_runtime,a.switch_runtime,a.switch_nm)
    print(json.dumps(r,indent=2))
    raise SystemExit(int(r.get("switch_imports_missing") or not r["registrations"] or not r["generated_bodies"] or any(r[k] for k in ("duplicate_bodies","missing_nonimports","unregistered_bodies","missing_direct_sub_calls"))))
