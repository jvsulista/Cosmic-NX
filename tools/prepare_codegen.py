#!/usr/bin/env python3
"""Initialize and run ReXGlue locally on the verified Cosmic XEX."""
import argparse, pathlib, shutil, subprocess
from verify_xex import inspect
def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--game", required=True, type=pathlib.Path)
    p.add_argument("--project", required=True, type=pathlib.Path)
    p.add_argument("--rexglue",default="rexglue")
    a=p.parse_args()
    game,project=a.game.resolve(),a.project.resolve()
    xex=game/"default.xex"
    if not inspect(xex)["known_build"]: p.error("Unrecognized game build")
    exe=shutil.which(a.rexglue)
    if not exe: p.error("ReXGlue host executable not found")
    exe=str(pathlib.Path(exe).resolve())
    if project.exists() or game==project or game in project.parents or project in game.parents:
        p.error("Choose a new project separate from game_root")
    project.mkdir(parents=True)
    def run(args,log):
        with (project/log).open("wb") as f:
            subprocess.run([exe,*args],cwd=project,stdout=f,stderr=subprocess.STDOUT,check=True)
    run(["init","--project-name","CosmicNX","--xex-path",str(xex),"--game-root",str(game),"--project-root",str(project)],"init.log")
    manifests=list(project.glob("*_manifest.toml"))
    if len(manifests)!=1: p.error("Expected one manifest")
    hints=pathlib.Path(__file__).resolve().parents[1]/"config/functions.toml"
    shutil.copyfile(hints,project/"functions.toml")
    manifest=manifests[0]
    content=manifest.read_text(encoding="utf-8")
    if content.count("includes = []")!=1: p.error("Unexpected manifest layout")
    manifest.write_text(content.replace("includes = []",'includes = ["functions.toml"]'),encoding="utf-8")
    run(["codegen",str(manifest)],"codegen.log")
    files=list((project/"generated").rglob("*.cpp"))
    if not files: p.error("No generated C++")
    print(f"Generated {len(files)} C++ files; not a playable build")
if __name__=="__main__": main()
