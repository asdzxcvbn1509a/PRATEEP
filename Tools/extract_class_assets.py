"""Selective, GUID-preserving import of assets from a .unitypackage.

Unity's own importer copies every file in a package. The create_world package
is 442 MB, but the game only needs its candle set. This tool resolves the
dependency closure of the requested root assets (by following `guid:`
references in YAML assets and .meta files) and writes exactly those files,
with their original .meta (same GUIDs), into the Unity project. Unity then
imports them exactly as if they came through Assets > Import Package.

Usage:
  python -I extract_class_assets.py <package> <unity_project_dir> [--dry-run] <root asset path>...
"""
import os
import re
import sys
import tarfile

GUID_RE = re.compile(rb"guid: ([0-9a-f]{32})")
YAML_EXT = (".prefab", ".mat", ".anim", ".controller", ".unity", ".asset",
            ".overrideController", ".mask", ".physicMaterial")


def scan(package):
    """Pass 1: pathnames, sizes and dependency references for every entry."""
    entries = {}
    with tarfile.open(package, "r|gz") as tar:
        for member in tar:
            parts = member.name.strip("./").split("/")
            if len(parts) != 2:
                continue
            guid, kind = parts
            entry = entries.setdefault(guid, {"refs": set(), "size": 0})
            if kind == "pathname":
                entry["path"] = tar.extractfile(member).read().decode("utf-8").split("\n")[0]
            elif kind == "asset.meta":
                entry["refs"].update(GUID_RE.findall(tar.extractfile(member).read()))
            elif kind == "asset":
                entry["size"] = member.size
                entry["has_asset"] = True
                # Only YAML assets can reference other assets; never read big binaries.
                entry["_member_needs_refs"] = member.size < 4_000_000
                if member.size < 4_000_000:
                    data = tar.extractfile(member).read()
                    if data.startswith(b"%YAML"):
                        entry["refs"].update(GUID_RE.findall(data))
    for entry in entries.values():
        entry["refs"] = {r.decode() for r in entry["refs"]}
    return entries


def closure(entries, roots):
    by_path = {e.get("path"): g for g, e in entries.items()}
    missing = [r for r in roots if r not in by_path]
    if missing:
        raise SystemExit("Not in package: " + ", ".join(missing))
    todo = [by_path[r] for r in roots]
    chosen = set()
    while todo:
        guid = todo.pop()
        if guid in chosen or guid not in entries:
            continue  # references to built-in or external assets are skipped
        chosen.add(guid)
        todo.extend(entries[guid]["refs"])
    # Also take every parent folder so folder .meta files keep their GUIDs.
    folders = {e.get("path"): g for g, e in entries.items() if not e.get("has_asset")}
    for guid in list(chosen):
        path = entries[guid]["path"]
        while "/" in path:
            path = path.rsplit("/", 1)[0]
            if path in folders:
                chosen.add(folders[path])
    return chosen


def extract(package, project, entries, chosen):
    written = 0
    with tarfile.open(package, "r|gz") as tar:
        for member in tar:
            parts = member.name.strip("./").split("/")
            if len(parts) != 2 or parts[0] not in chosen:
                continue
            guid, kind = parts
            rel = entries[guid]["path"]
            if not rel.startswith("Assets/") or ".." in rel.split("/"):
                raise SystemExit("Refusing unsafe path: " + rel)
            target = os.path.join(project, *rel.split("/"))
            if kind == "asset":
                os.makedirs(os.path.dirname(target), exist_ok=True)
                with open(target, "wb") as out:
                    out.write(tar.extractfile(member).read())
                written += 1
            elif kind == "asset.meta":
                os.makedirs(os.path.dirname(target), exist_ok=True)
                if not entries[guid].get("has_asset"):
                    os.makedirs(target, exist_ok=True)
                with open(target + ".meta", "wb") as out:
                    out.write(tar.extractfile(member).read())
    return written


def main():
    args = sys.argv[1:]
    dry = "--dry-run" in args
    args = [a for a in args if a != "--dry-run"]
    package, project, roots = args[0], args[1], args[2:]
    entries = scan(package)
    chosen = closure(entries, roots)
    total = 0
    for guid in sorted(chosen, key=lambda g: entries[g]["path"]):
        e = entries[guid]
        total += e["size"]
        print(f"{e['size']:>12}  {e['path']}")
    print(f"{len(chosen)} entries, {total / 1e6:.1f} MB")
    if not dry:
        print("files written:", extract(package, project, entries, chosen))


if __name__ == "__main__":
    main()
