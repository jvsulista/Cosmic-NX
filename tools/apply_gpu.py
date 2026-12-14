#!/usr/bin/env python3
"""Apply the GPU bridge to the generated project. Not a playable build."""
import argparse
from pathlib import Path
import shutil

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--project", type=Path, required=True)
    a = p.parse_args()
    root = Path(__file__).resolve().parents[1]
    project = a.project.resolve()
    app = project / "src/cosmicnx_app.h"
    cmake = project / "CMakeLists.txt"
    s, c = app.read_text(), cmake.read_text()
    hook = """#ifdef __SWITCH__
  void OnPreSetup(rex::RuntimeConfig& config) override {
    config.gpu_plugin.clear();
    config.graphics = cosmic::CreateGpu();
  }
#endif"""
    includes = """#include <rex/rex_app.h>
#ifdef __SWITCH__
#include "gpu/cosmic_gpu.h"
#include <rex/runtime.h>
#include <rex/filesystem.h>
#endif"""
    if hook not in s:
        if s.count("// void OnPreSetup(rex::RuntimeConfig& config) override {}") != 1:
            p.error("Unexpected application hook; merge manually")
        s = s.replace("// void OnPreSetup(rex::RuntimeConfig& config) override {}", hook)
    if includes not in s:
        if s.count("#include <rex/rex_app.h>") != 1:
            p.error("Unexpected app header layout")
        s = s.replace("#include <rex/rex_app.h>", includes)
    paths_hook = """#ifdef __SWITCH__
  void OnConfigurePaths(rex::PathConfig& paths) override {
    if (paths.game_data_root.empty())
      paths.game_data_root = rex::filesystem::GetExecutableFolder() / "game_root";
  }
#endif"""
    if paths_hook not in s:
        old = "// void OnConfigurePaths(rex::PathConfig& paths) override {}"
        if s.count(old) != 1:
            p.error("Unexpected path hook; merge manually")
        s = s.replace(old, paths_hook)
    block = """
if(REXGLUE_PLATFORM_SWITCH AND REXGLUE_SWITCH_DEKO3D)
    include(cmake/cosmic_gpu.cmake)
    cosmic_add_gpu(cosmicnx "${CMAKE_CURRENT_SOURCE_DIR}/src/gpu")
    rexglue_switch_add_nro(cosmicnx
        NAME "Cosmic-NX (Experimental)" AUTHOR "JV" VERSION "0.20.0")
endif()
"""
    if block not in c:
        if c.count("rexglue_setup_target(cosmicnx)") != 1:
            p.error("Unexpected generated CMake target")
        c += block
    (project / "src/gpu").mkdir(parents=True, exist_ok=True)
    (project / "cmake").mkdir(exist_ok=True)
    for name in ("cosmic_gpu.h", "cosmic_gpu.cpp"):
        shutil.copyfile(root / "src/gpu" / name, project / "src/gpu" / name)
    shutil.copyfile(root / "cmake/cosmic_gpu.cmake", project / "cmake/cosmic_gpu.cmake")
    app.write_text(s)
    cmake.write_text(c)
    print("GPU adapter, runtime translator and NRO packaging wired. Full build and gameplay verification pending.")

if __name__ == "__main__":
    main()
