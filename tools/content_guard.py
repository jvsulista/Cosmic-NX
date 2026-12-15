#!/usr/bin/env python3
"""Read-only game resource inventory and strict update-package validation."""
import argparse
import hashlib
import json
from pathlib import Path
import zipfile

XEX_SHA256 = "4e8c3b121081ce26fd3ec61f28e935951a755d7015ae42e23a2c7899b730dd89"

def inventory(root):
    root = Path(root).resolve(strict=True)
    if not root.is_dir():
        raise ValueError("game_root is not a directory")
    records = {}
    for path in sorted(root.rglob("*")):
        if path.is_symlink():
            raise ValueError(f"Symlink is not supported: {path}")
        if path.is_dir():
            continue
        if not path.is_file():
            raise ValueError(f"Not a regular resource: {path}")
        with path.open("rb") as stream:
            digest = hashlib.file_digest(stream, "sha256").hexdigest()
        records[path.relative_to(root).as_posix()] = {
            "size": path.stat().st_size, "sha256": digest
        }
    if not records:
        raise ValueError("No game resources")
    return records

def compare(before, after):
    return {
        "missing": sorted(before.keys() - after.keys()),
        "added": sorted(after.keys() - before.keys()),
        "changed": sorted(k for k in before.keys() & after.keys()
                          if before[k] != after[k])
    }

def verify_update(path):
    with zipfile.ZipFile(path) as archive:
        expected = {"Cosmic-NX.nro", "cosmicnx.toml"}
        names = archive.namelist()
        if len(names) != len(expected) or set(names) != expected:
            raise ValueError("Update must contain only Cosmic-NX.nro and cosmicnx.toml")
        if archive.testzip() is not None:
            raise ValueError("Update CRC failed")
        with archive.open("Cosmic-NX.nro") as nro:
            if nro.read(20)[16:20] != b"NRO0":
                raise ValueError("Invalid NRO header")
        return {"update": str(path), "files": names}

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    for cmd in ("snapshot", "verify"):
        p = sub.add_parser(cmd)
        p.add_argument("game_root", type=Path)
        p.add_argument("manifest", type=Path)
    sub.add_parser("update").add_argument("zip", type=Path)
    args = parser.parse_args()
    if args.command == "update":
        print(json.dumps(verify_update(args.zip), indent=2))
        return 0
    root = args.game_root.resolve(strict=True)
    manifest = args.manifest.resolve()
    if manifest == root or root in manifest.parents:
        parser.error("Manifest must be outside game_root")
    records = inventory(root)
    if records.get("default.xex", {}).get("sha256") != XEX_SHA256:
        parser.error("Original supported default.xex was not verified")
    if args.command == "snapshot":
        with manifest.open("x", encoding="utf-8") as stream:
            json.dump({"format": 1, "files": records}, stream, indent=2)
        print(f"Recorded {len(records)} local resource files; no game files modified.")
        return 0
    baseline = json.loads(manifest.read_text(encoding="utf-8"))
    if baseline.get("format") != 1:
        parser.error("Unsupported manifest format")
    result = compare(baseline["files"], records)
    print(json.dumps(result, indent=2))
    return int(any(result.values()))

if __name__ == "__main__":
    raise SystemExit(main())
