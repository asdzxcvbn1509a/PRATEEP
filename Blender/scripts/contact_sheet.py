"""Tile preview PNGs into one contact sheet (Blender's bundled numpy, no extra deps).

blender --background --factory-startup --python contact_sheet.py -- <out.png> <cols> <thumb px> <png>...
"""
import sys

import bpy
import numpy as np


def load_rgba(path, size):
    img = bpy.data.images.load(path)
    w, h = img.size
    px = np.array(img.pixels[:], dtype=np.float32).reshape(h, w, 4)
    bpy.data.images.remove(img)
    # nearest-neighbour resample to size x size
    ys = (np.arange(size) * h / size).astype(int)
    xs = (np.arange(size) * w / size).astype(int)
    return px[ys][:, xs]


def main():
    args = sys.argv[sys.argv.index("--") + 1:]
    out, cols, size, paths = args[0], int(args[1]), int(args[2]), args[3:]
    rows = (len(paths) + cols - 1) // cols
    sheet = np.zeros((rows * size, cols * size, 4), dtype=np.float32)
    # checker-free neutral background so transparent previews read clearly
    sheet[..., 0:3] = (0.80, 0.83, 0.88)
    sheet[..., 3] = 1.0
    for i, p in enumerate(paths):
        r, c = divmod(i, cols)
        tile = load_rgba(p, size)
        a = tile[..., 3:4]
        y0 = (rows - 1 - r) * size  # Blender images are bottom-up
        region = sheet[y0:y0 + size, c * size:(c + 1) * size, :3]
        sheet[y0:y0 + size, c * size:(c + 1) * size, :3] = tile[..., :3] * a + region * (1 - a)
    img = bpy.data.images.new("sheet", cols * size, rows * size, alpha=True)
    img.pixels = sheet.ravel().tolist()
    img.filepath_raw = out
    img.file_format = "PNG"
    img.save()
    print("[PRATEEP] sheet", out, rows, "x", cols)


main()
