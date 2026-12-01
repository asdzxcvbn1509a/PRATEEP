"""Procedural textures for PRATEEP (numpy inside Blender; no external images).

blender --background --factory-startup --python gen_textures.py -- <Assets/_Game dir>
"""
import math
import os
import sys

import bpy
import numpy as np

TAU = math.tau


def save(arr, path):
    """arr: HxWx4 float (top row first, sRGB-ish values 0..1)."""
    os.makedirs(os.path.dirname(path), exist_ok=True)
    h, w, _ = arr.shape
    img = bpy.data.images.new(os.path.basename(path), w, h, alpha=True)
    img.pixels = np.flipud(np.clip(arr, 0, 1)).astype(np.float32).ravel().tolist()
    img.filepath_raw = path
    img.file_format = "PNG"
    img.save()
    bpy.data.images.remove(img)
    print("[PRATEEP] texture", path)


def grid(n):
    y, x = np.mgrid[0:n, 0:n].astype(np.float32) / n
    return x, y


def hexc(h):
    h = h.lstrip("#")
    return np.array([int(h[i:i + 2], 16) / 255.0 for i in (0, 2, 4)], dtype=np.float32)


def smooth(e0, e1, x):
    t = np.clip((x - e0) / (e1 - e0), 0, 1)
    return t * t * (3 - 2 * t)


# ----------------------------------------------------------------------------------------------
def water(n=512):
    x, y = grid(n)
    acc = np.zeros_like(x)
    dirs = [(1, 2), (3, -1), (-2, 3), (4, 1), (1, -4), (5, 3)]
    rng = np.random.default_rng(7)
    for (fx, fy) in dirs:
        acc += np.sin(TAU * (fx * x + fy * y) + rng.uniform(0, TAU))
    ridge = 1.0 - np.abs(acc) / len(dirs) * 1.9
    ridge = np.clip(ridge, 0, 1) ** 3
    fine = np.zeros_like(x)
    for (fx, fy) in [(7, 2), (-3, 8), (9, -5)]:
        fine += np.sin(TAU * (fx * x + fy * y) + rng.uniform(0, TAU))
    fine = 0.5 + 0.5 * fine / 3
    v = 0.72 + 0.2 * ridge + 0.08 * fine
    col = np.stack([v * 0.92, v * 1.0, v * 0.98, np.ones_like(v)], axis=-1)
    return col


def glow(n=128):
    x, y = grid(n)
    r = np.hypot(x - 0.5, y - 0.5) * 2
    a = np.exp(-(r ** 2) * 5.0) * smooth(1.0, 0.7, r)
    return np.stack([np.ones_like(a), np.ones_like(a), np.ones_like(a), a], axis=-1)


def sparkle(n=128):
    x, y = grid(n)
    dx, dy = np.abs(x - 0.5) * 2, np.abs(y - 0.5) * 2
    r = np.hypot(dx, dy)
    rays = np.exp(-dx * 40) * np.exp(-dy * 2.2) + np.exp(-dy * 40) * np.exp(-dx * 2.2)
    core = np.exp(-(r ** 2) * 30)
    a = np.clip(rays * 0.9 + core, 0, 1)
    return np.stack([np.ones_like(a), np.ones_like(a), np.ones_like(a), a], axis=-1)


def prajamyam(n=512, cells=4):
    """ลายประจำยาม: four-petal flower in a diamond lattice, gold on temple red."""
    x, y = grid(n)
    u, v = (x * cells) % 1.0 - 0.5, (y * cells) % 1.0 - 0.5
    red, gold, dark = hexc("#8E1F24"), hexc("#E6B54A"), hexc("#5E1216")
    # diamond outline
    diamond = np.abs(np.abs(u) + np.abs(v) - 0.48)
    line = smooth(0.03, 0.012, diamond)
    # four petals (ellipses along the diagonals after rotating 45 deg)
    ru, rv = (u + v) / math.sqrt(2), (u - v) / math.sqrt(2)
    petals = np.zeros_like(u)
    for (cx, cy) in [(0.16, 0), (-0.16, 0), (0, 0.16), (0, -0.16)]:
        d = ((ru - cx) / (0.15 if cy == 0 else 0.075)) ** 2 + ((rv - cy) / (0.075 if cy == 0 else 0.15)) ** 2
        petals = np.maximum(petals, smooth(1.05, 0.9, d))
    center = smooth(0.075, 0.06, np.hypot(u, v))
    ring = smooth(0.012, 0.004, np.abs(np.hypot(u, v) - 0.1))
    gold_mask = np.clip(np.maximum.reduce([line, petals, center]), 0, 1)
    col = red[None, None, :] * (1 - gold_mask[..., None]) + gold[None, None, :] * gold_mask[..., None]
    col = col * (1 - ring[..., None]) + dark[None, None, :] * ring[..., None]
    return np.concatenate([col, np.ones_like(u)[..., None]], axis=-1)


def lantern_sdf(x, y, cx, cy, w, h):
    """Lanna lantern silhouette: rounded hexagonal body + cap + tassel."""
    body = np.maximum(np.abs(x - cx) / w + np.abs(y - cy) / h * 0.35, np.abs(y - cy) / h)
    cap = np.maximum(np.abs(x - cx) / (w * 0.45), np.abs(y - (cy - h * 1.05)) / (h * 0.12))
    tassel = np.maximum(np.abs(x - cx) / (w * 0.06), np.abs(y - (cy + h * 1.45)) / (h * 0.42))
    return np.minimum(np.minimum(body, cap), tassel)


def mural(w=1024, h=512):
    """Hint for the Stage 3 lantern-order puzzle: red (1) -> gold (2) -> blue (3)."""
    y, x = np.mgrid[0:h, 0:w].astype(np.float32)
    x, y = x / h, y / h  # aspect-correct units (0..2 by 0..1)
    paper, red, gold, blue = hexc("#EBDDBA"), hexc("#C8343A"), hexc("#E3A93A"), hexc("#3F6FD0")
    ink, border = hexc("#3A2A22"), hexc("#8E1F24")
    col = np.ones((h, w, 3), np.float32) * paper
    # aged paper vignette
    vig = np.hypot((x - 1.0) / 1.1, (y - 0.5) / 0.6)
    col *= (1.0 - 0.18 * np.clip(vig - 0.5, 0, 1))[..., None]
    # border band
    bx = np.minimum(np.minimum(x, 2.0 - x), np.minimum(y, 1.0 - y))
    band = smooth(0.045, 0.04, bx) * smooth(0.012, 0.017, bx)
    col = col * (1 - band[..., None]) + border * band[..., None]
    for i, (cx, c) in enumerate([(0.45, red), (1.0, gold), (1.55, blue)]):
        d = lantern_sdf(x, y, cx, 0.44, 0.17, 0.2)
        fill = smooth(1.0, 0.94, d)
        edge = smooth(0.06, 0.0, np.abs(d - 1.0))
        col = col * (1 - fill[..., None]) + c * fill[..., None]
        col = col * (1 - edge[..., None]) + ink * edge[..., None]
        # order dots under each lantern (1, 2, 3)
        for k in range(i + 1):
            dx = cx + (k - i / 2) * 0.07
            dot = smooth(0.026, 0.018, np.hypot(x - dx, y - 0.86))
            col = col * (1 - dot[..., None]) + ink * dot[..., None]
    # chevrons between lanterns
    for ax in (0.72, 1.27):
        chev = smooth(0.012, 0.004, np.abs(np.abs(y - 0.44) * 0.9 - (x - ax) * -1.0 - 0.0)) * \
               (np.abs(y - 0.44) < 0.06) * (x > ax - 0.07) * (x < ax + 0.01)
        col = col * (1 - chev[..., None]) + ink * chev[..., None]
    return np.concatenate([col, np.ones((h, w, 1), np.float32)], axis=-1)


def ui_frame(n=256, radius=0.16, border=0.018):
    """9-slice panel: translucent indigo fill with a gold double border and diamond corners."""
    x, y = grid(n)
    px, py = np.abs(x - 0.5), np.abs(y - 0.5)
    qx, qy = np.maximum(px - (0.5 - radius), 0), np.maximum(py - (0.5 - radius), 0)
    d = np.hypot(qx, qy) - radius + np.minimum(np.maximum(px - (0.5 - radius), py - (0.5 - radius)), 0)
    d = d + 0.0  # signed distance to the rounded rect edge (0 at edge, negative inside)
    inside = smooth(0.004, -0.004, d)
    gold, fill = hexc("#E6B54A"), hexc("#1A1530")
    outer = smooth(0.006, 0.0, np.abs(d + 0.03)) * 1.0
    inner = smooth(0.004, 0.0, np.abs(d + 0.06)) * 0.7
    g = np.clip(outer + inner, 0, 1)
    col = fill * (1 - g[..., None]) + gold * g[..., None]
    alpha = inside * np.maximum(0.78, g)
    return np.concatenate([col, alpha[..., None]], axis=-1)


def noise(n=256):
    rng = np.random.default_rng(3)
    acc = np.zeros((n, n), np.float32)
    for octave, amp in [(4, 0.5), (8, 0.25), (16, 0.15), (32, 0.1)]:
        base = rng.random((octave, octave)).astype(np.float32)
        rep = np.kron(base, np.ones((n // octave, n // octave), np.float32))
        # cheap blur for smoother noise (wraps -> tileable)
        for _ in range(2):
            rep = (rep + np.roll(rep, 1, 0) + np.roll(rep, -1, 0) + np.roll(rep, 1, 1) + np.roll(rep, -1, 1)) / 5
        acc += rep * amp
    acc = (acc - acc.min()) / (acc.max() - acc.min())
    return np.stack([acc, acc, acc, np.ones_like(acc)], axis=-1)


def main():
    game = sys.argv[sys.argv.index("--") + 1]
    tex = os.path.join(game, "Art", "Textures")
    ui = os.path.join(game, "UI")
    save(water(), os.path.join(tex, "Water.png"))
    save(glow(), os.path.join(tex, "Glow.png"))
    save(sparkle(), os.path.join(tex, "Sparkle.png"))
    save(prajamyam(), os.path.join(tex, "PraJamYam.png"))
    save(mural(), os.path.join(tex, "Mural_LanternOrder.png"))
    save(noise(), os.path.join(tex, "Noise.png"))
    save(ui_frame(), os.path.join(ui, "Frame.png"))
    save(glow(64), os.path.join(ui, "Dot.png"))


main()
