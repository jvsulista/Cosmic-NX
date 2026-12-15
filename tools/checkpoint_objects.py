#!/usr/bin/env python3
"""Local-only checkpoints of ARM64 game objects. Never upload these archives."""
import argparse
import hashlib
import json
import pathlib
import struct
import tempfile
import zipfile

def digest(data):
    return hashlib.sha256(data).hexdigest()

def arm64(data):
    return (len(data) >= 20 and data[:6] == b"\x7fELF\x02\x01"
            and struct.unpack_from("<HH", data, 16) == (1, 183))

def save(root, archive, identity, expected):
    root = root.resolve()
    archive = archive.resolve()
    if archive.exists() or root in archive.parents:
        raise ValueError("Choose a new archive outside the object directory")
    paths = sorted(p for p in root.rglob("*") if p.suffix in (".o", ".obj") and p.is_file())
    if not paths or len(paths) != expected or any(p.is_symlink() for p in paths):
        raise ValueError("Unexpected object count or symbolic link")
    manifest = {"format": 1, "identity": identity, "objects": {}}
    archive.parent.mkdir(parents=True, exist_ok=True)
    try:
        with tempfile.NamedTemporaryFile(dir=archive.parent, delete=False) as temp:
            tmp = pathlib.Path(temp.name)
        with zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED) as z:
            for p in paths:
                if root not in p.resolve().parents:
                    raise ValueError("Object outside root")
                data = p.read_bytes()
                if not arm64(data):
                    raise ValueError(f"Not an ARM64 relocatable: {p}")
                name = p.relative_to(root).as_posix()
                manifest["objects"][name] = {"sha256": digest(data), "bytes": len(data)}
                z.writestr("objects/" + name, data)
            z.writestr("manifest.json", json.dumps(manifest, indent=2))
        tmp.rename(archive)
    finally:
        if "tmp" in locals():
            tmp.unlink(missing_ok=True)
    return len(paths)

def restore(archive, root, identity, expected):
    root = root.resolve()
    if root.exists():
        raise ValueError("Restore to a new directory")
    root.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(archive) as z:
        names = z.namelist()
        if len(names) != len(set(names)):
            raise ValueError("Duplicate archive member")
        m = json.loads(z.read("manifest.json"))
        objects = m["objects"]
        if m["format"] != 1 or m["identity"] != identity or len(objects) != expected:
            raise ValueError("Checkpoint identity or object count mismatch")
        if set(names) != {"manifest.json"} | {"objects/" + n for n in objects}:
            raise ValueError("Unexpected archive members")
        with tempfile.TemporaryDirectory(dir=root.parent) as tmp:
            stage = pathlib.Path(tmp) / "objects"
            stage.mkdir()
            for name, info in objects.items():
                path = pathlib.PurePosixPath(name)
                if path.is_absolute() or ".." in path.parts or "\\" in name or path.suffix not in (".o", ".obj"):
                    raise ValueError("Unsafe object path")
                data = z.read("objects/" + name)
                if not arm64(data) or len(data) != info["bytes"] or digest(data) != info["sha256"]:
                    raise ValueError("Invalid object or checksum")
                dest = stage / path
                dest.parent.mkdir(parents=True, exist_ok=True)
                dest.write_bytes(data)
            stage.rename(root)
    return len(objects)

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("action", choices=("save", "restore"))
    p.add_argument("--objects", required=True, type=pathlib.Path)
    p.add_argument("--archive", required=True, type=pathlib.Path)
    p.add_argument("--identity", required=True, help="Exact game/SDK/compiler/flags build identity")
    p.add_argument("--expected", type=int, default=108)
    a = p.parse_args()
    if a.expected < 1 or not a.identity.strip():
        p.error("Invalid expected count or identity")
    try:
        n = (save(a.objects, a.archive, a.identity, a.expected) if a.action == "save"
             else restore(a.archive, a.objects, a.identity, a.expected))
    except (ValueError, OSError, KeyError, zipfile.BadZipFile) as exc:
        p.exit(1, f"Checkpoint error: {exc}\n")
    print(f"{n} ARM64 objects verified; keep the checkpoint private and local")

if __name__ == "__main__":
    main()
