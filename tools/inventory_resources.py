#!/usr/bin/env python3
"""Summarize local resources; no proprietary data is exported."""
from pathlib import Path
from collections import Counter
import argparse, json
def inspect(root):
    suffixes, shader_headers, audio_headers = Counter(), Counter(), Counter()
    for path in root.rglob("*"):
        if not path.is_file(): continue
        suffix=path.suffix.lower()
        suffixes[suffix]+=1
        if suffix in (".psc",".vsc",".fsb"):
            with path.open("rb") as f: magic=f.read(4).hex()
            (audio_headers if suffix==".fsb" else shader_headers)[suffix+":"+magic]+=1
    return {"extensions":dict(sorted(suffixes.items())), "shader_headers":dict(shader_headers),"audio_headers":dict(audio_headers)}
if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("game",type=Path)
    a=p.parse_args()
    if not (a.game/"default.xex").is_file(): p.error("Missing default.xex")
    print(json.dumps(inspect(a.game),indent=2))
