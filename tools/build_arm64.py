#!/usr/bin/env python3
"""Cross-compile the real generated game objects, never a placeholder NRO."""
import argparse
import json
import os
import pathlib
import shutil
import struct
import subprocess
import sys

def machine(path):
    with path.open("rb") as f:
        h = f.read(20)
    if len(h) != 20 or h[:4] != b"\x7fELF" or h[4] != 2 or h[5] != 1:
        raise ValueError(f"Not a little-endian ELF64 object: {path}")
    kind, arch = struct.unpack_from("<HH", h, 16)
    if kind != 1 or arch != 183:
        raise ValueError(f"Not an ARM64 relocatable object: {path} (type={kind}, arch={arch})")

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--project", required=True, type=pathlib.Path)
    p.add_argument("--sdk", required=True, type=pathlib.Path)
    p.add_argument("--build", required=True, type=pathlib.Path)
    p.add_argument("--jobs", type=int, default=2)
    p.add_argument("--devkitpro", type=pathlib.Path, default=pathlib.Path("/opt/devkitpro"))
    a = p.parse_args()
    project, sdk, build = (v.resolve() for v in (a.project,a.sdk,a.build))
    if a.jobs < 1:
        p.error("jobs must be positive")
    sources = sorted((project / "generated/default").glob("cosmicnx_*.cpp"))
    if not sources or not (project / "generated/default/sources.cmake").is_file():
        p.error("Missing generated C++ sources or sources.cmake")
    toolchain = pathlib.Path(__file__).resolve().parents[1] / "cmake/switch-devkitA64.cmake"
    if not toolchain.is_file():
        p.error("Cosmic-NX toolchain file is missing")
    devkit = a.devkitpro.resolve()
    compiler = devkit / "devkitA64/bin/aarch64-none-elf-g++"
    if not compiler.is_file():
        p.error("devkitA64 compiler not available")
    env = dict(os.environ, DEVKITPRO=str(devkit), DEVKITA64=str(devkit/"devkitA64"))
    overlay = sdk / 'switch/overlay'
    if not overlay.is_dir():
        p.error('Missing Switch FFmpeg overlay in SDK')
    shutil.copytree(overlay, sdk / 'thirdparty', dirs_exist_ok=True)
    build.mkdir(parents=True, exist_ok=True)
    configure = ["cmake", "-S", str(project), "-B", str(build), "-G", "Ninja",
                 "-DCMAKE_TOOLCHAIN_FILE="+str(toolchain),
                 "-DREXSDK_DIR="+str(sdk), "-DCMAKE_BUILD_TYPE=Release",
                 "-DREXGLUE_PLATFORM_SWITCH=ON", "-DREXGLUE_SWITCH_DEKO3D=ON",
                 "-DREXGLUE_ENABLE_TRACY=OFF", "-DREXGLUE_BUILD_TESTS=OFF",
                 "-DREXGLUE_RECOMP_DEBUG_INFO=none"]
    subprocess.run(configure, env=env, check=True)
    result = subprocess.run(["cmake","--build",str(build),"--target","cosmicnx_recomp",
                             "--parallel",str(a.jobs)], env=env)
    objects = []
    for path in build.rglob("cosmicnx_*.cpp.*"):
        if path.suffix not in (".o", ".obj"):
            continue
        if "cosmicnx_recomp.dir" in path.parts:
            machine(path)
            objects.append(path)
    names = {x.stem for x in objects}
    expected = {s.name for s in sources}
    report = {"expected":len(expected),"verified_arm64":len(names & expected),
              "missing":sorted(expected-names),"build_exit":result.returncode,
              "playable":False}
    (build/"arm64-report.json").write_text(json.dumps(report,indent=2)+"\n")
    print(json.dumps(report,indent=2))
    return result.returncode or int(names != expected)

if __name__ == "__main__":
    try:
        sys.exit(main())
    except (ValueError,OSError,subprocess.CalledProcessError) as exc:
        print(f"error: {exc}",file=sys.stderr)
        sys.exit(2)
