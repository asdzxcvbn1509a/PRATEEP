"""Build PRATEEP assets headless:

blender --background --factory-startup --python build_all.py -- \
    --palette <palette.json> --out <fbx dir> --blend <blend dir> --previews <png dir> \
    [--modules assets_kit,assets_arch] [--only Name1,Name2] [--no-preview]
"""
import argparse
import importlib
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import bpy  # noqa: E402

import lib  # noqa: E402


def tri_count(objs):
    return sum(max(len(p.vertices) - 2, 0) for o in objs if o.type == "MESH" for p in o.data.polygons)


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    ap = argparse.ArgumentParser()
    ap.add_argument("--palette", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--blend", required=True)
    ap.add_argument("--previews", required=True)
    ap.add_argument("--modules", default="assets_kit")
    ap.add_argument("--only", default="")
    ap.add_argument("--no-preview", action="store_true")
    args = ap.parse_args(argv)

    lib.load_palette(args.palette)
    only = {s for s in args.only.split(",") if s}
    manifest_path = os.path.join(args.previews, "manifest.json")
    manifest = {}
    if os.path.exists(manifest_path):
        with open(manifest_path, encoding="utf-8") as fh:
            manifest = json.load(fh)

    for modname in args.modules.split(","):
        mod = importlib.import_module(modname)
        lib.reset_scene()
        cam = None if args.no_preview else lib.setup_preview_scene()
        built = []
        for name, category, fn in mod.REGISTRY:
            if only and name not in only:
                continue
            lib.begin_asset(name)
            objs = fn()
            lib.export_fbx(objs, os.path.join(args.out, name + ".fbx"))
            if cam is not None:
                lib.render_preview(objs, os.path.join(args.previews, name + ".png"), cam)
            lo, hi = lib.bounds(objs)
            size = hi - lo
            manifest[name] = {
                "category": category, "module": modname, "tris": tri_count(objs),
                "size_m": [round(size.x, 2), round(size.y, 2), round(size.z, 2)],
                "parts": [o.name for o in objs],
            }
            built.append((name, objs, size))
            print("[PRATEEP] built %s (%s) tris=%d size=%.2fx%.2fx%.2f"
                  % (name, category, manifest[name]["tris"], size.x, size.y, size.z))

        # lay the assets out on a row for the saved .blend overview
        x = 0.0
        for name, objs, size in built:
            for o in objs:
                o.location.x += x + size.x / 2
            x += size.x + 2.0
        if not only and built:
            os.makedirs(args.blend, exist_ok=True)
            bpy.ops.wm.save_as_mainfile(filepath=os.path.join(args.blend, modname + ".blend"))
            print("[PRATEEP] saved", modname + ".blend")

    os.makedirs(args.previews, exist_ok=True)
    with open(manifest_path, "w", encoding="utf-8") as fh:
        json.dump(manifest, fh, indent=1, ensure_ascii=False)


if __name__ == "__main__":
    main()
