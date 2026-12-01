"""Vegetation, lanterns and decorative props for PRATEEP. Front = -Y (Unity +Z)."""
import math
import random

import lib
from lib import (box, cyl, faces_by, flat, ico, join, lathe, petal, prism, set_origin, torus, transform, tube,
                 uvsphere)

REGISTRY = []


def asset(category):
    def deco(fn):
        REGISTRY.append((fn.__name__[len("build_"):], category, fn))
        return fn
    return deco


def blob_cluster(name, centers, material_a="Leaf", material_b="LeafLight", seed=1, soft=False):
    """Faceted foliage blobs; soft=True gives rounder, smooth-shaded puffs (clouds)."""
    rnd = random.Random(seed)
    parts = []
    for (x, y, z, r) in centers:
        b = ico("blob", r=r, subdiv=2 if soft else 1, material=material_a if rnd.random() < 0.6 else material_b,
                jitter=0.08 if soft else 0.18, seed=rnd.randint(0, 999), squash=(1.0, 1.0, 0.78), smooth=soft)
        transform(b, loc=(x, y, z))
        parts.append(b if soft else flat(b))
    return join(parts, name)


@asset("Nature")
def build_Tree_Bodhi():
    """Sacred fig (ต้นโพธิ์) ~7.5 m with a broad layered canopy."""
    trunk = tube("trunk", [(0, 0, 0), (0.1, 0, 1.6), (-0.1, 0.1, 3.0), (0.05, 0, 3.8)], [0.55, 0.38, 0.32, 0.28],
                 sides=9, material="WoodDark")
    branches = [tube("br", [(0, 0, 3.0), (sx * 1.3, sy * 0.9, 4.4), (sx * 2.0, sy * 1.2, 5.0)], [0.22, 0.14, 0.08],
                     sides=6, material="WoodDark") for sx, sy in ((1, 0.3), (-1, -0.2), (0.2, 1), (-0.3, -1))]
    roots = [tube("root", [(0, 0, 0.6), (sx * 0.7, sy * 0.7, 0.1), (sx * 1.0, sy * 1.0, -0.1)], [0.25, 0.15, 0.08],
                  sides=5, material="WoodDark") for sx, sy in ((1, 0), (-0.7, 0.7), (-0.5, -0.9), (0.6, -0.8))]
    canopy = blob_cluster("canopy", [(0, 0, 5.6, 2.0), (1.8, 0.6, 5.1, 1.6), (-1.7, -0.4, 5.2, 1.6),
                                     (0.4, 1.7, 5.0, 1.5), (-0.5, -1.6, 5.0, 1.5), (0.8, -0.9, 6.4, 1.3),
                                     (-0.9, 0.8, 6.5, 1.3), (0, 0, 7.0, 1.1)], seed=3)
    return [join([trunk] + branches + roots + [canopy], "Tree_Bodhi")]


@asset("Nature")
def build_Tree_Frangipani():
    """ลีลาวดี: forked grey trunk, leaf rosettes and cream flowers at the tips (~4.2 m)."""
    parts = [tube("trunk", [(0, 0, 0), (0, 0, 1.4)], [0.22, 0.18], sides=7, material="StoneGrey")]
    tips = []
    rnd = random.Random(5)
    for i in range(5):
        a = math.tau * i / 5 + 0.3
        p1 = (0.6 * math.cos(a), 0.6 * math.sin(a), 2.4)
        p2 = (1.3 * math.cos(a), 1.3 * math.sin(a), 3.4 + rnd.uniform(-0.2, 0.3))
        parts.append(tube("br", [(0, 0, 1.4), p1, p2], [0.15, 0.1, 0.07], sides=6, material="StoneGrey"))
        tips.append(p2)
    for (x, y, z) in tips:
        for k in range(6):
            leaf = petal("leaf", length=0.7, width=0.26, cup=0.1, curl=-0.1, tip_material="Leaf", base_material="Leaf")
            transform(leaf, rot=(0, -25, k * 60))
            transform(leaf, loc=(x, y, z))
            parts.append(leaf)
        for k in range(3):
            fl = lathe("flower", [(0, 0), (0.09, 0.02), (0.13, 0.06), (0, 0.04)], n=5, material="Frangipani")
            faces_by(fl, lambda c, n: math.hypot(c.x, c.y) < 0.04, "Gold")
            transform(fl, loc=(x + 0.18 * math.cos(k * 2.1), y + 0.18 * math.sin(k * 2.1), z + 0.12))
            parts.append(fl)
    return [join(parts, "Tree_Frangipani")]


@asset("Nature")
def build_Bush():
    return [blob_cluster("Bush", [(0, 0, 0.55, 0.75), (0.7, 0.2, 0.45, 0.55), (-0.6, -0.1, 0.42, 0.55),
                                  (0.1, 0.55, 0.4, 0.5)], "Leaf", "GrassDark", seed=7)]


@asset("Nature")
def build_Reeds():
    parts = []
    rnd = random.Random(11)
    for i in range(11):
        x, y = rnd.uniform(-0.5, 0.5), rnd.uniform(-0.5, 0.5)
        h = rnd.uniform(1.0, 1.9)
        lean = (rnd.uniform(-0.25, 0.25), rnd.uniform(-0.25, 0.25))
        parts.append(tube("blade", [(x, y, 0), (x + lean[0] * 0.4, y + lean[1] * 0.4, h * 0.6),
                                    (x + lean[0], y + lean[1], h)], [0.035, 0.025, 0.004], sides=4,
                          material="GrassDark" if i % 3 else "Bamboo"))
        if i % 4 == 0:
            cat = cyl("cattail", 0.05, 0.28, n=6, z0=h * 0.8, material="WoodDark")
            transform(cat, loc=(x + lean[0] * 0.8, y + lean[1] * 0.8, 0))
            parts.append(cat)
    return [join(parts, "Reeds")]


@asset("Nature")
def build_Bamboo_Clump():
    parts = []
    rnd = random.Random(21)
    for i in range(8):
        x, y = rnd.uniform(-0.7, 0.7), rnd.uniform(-0.7, 0.7)
        h = rnd.uniform(4.0, 7.0)
        lx, ly = rnd.uniform(-0.6, 0.6), rnd.uniform(-0.6, 0.6)
        pts = [(x + lx * t * t, y + ly * t * t, h * t) for t in (0, 0.35, 0.7, 1.0)]
        parts.append(tube("culm", pts, 0.08, sides=6, material="Bamboo"))
        for t in (0.25, 0.5, 0.75):
            ring = torus("node", 0.085, 0.02, 8, 3, "GrassDark", 0)
            transform(ring, loc=(x + lx * t * t, y + ly * t * t, h * t))
            parts.append(ring)
        tip = blob_cluster("leaves", [(x + lx, y + ly, h, 0.6)], "LeafLight", "Leaf", seed=i)
        parts.append(tip)
    return [join(parts, "Bamboo_Clump")]


@asset("Nature")
def build_Bamboo_Wall():
    """Secret bamboo screen 4 m x 2.6 m (hidden by a lotus switch in Stage 1)."""
    parts = []
    for i in range(22):
        x = -1.95 + i * 0.185
        h = 2.4 + 0.25 * math.sin(i * 1.7)
        parts.append(cyl("pole", 0.085, h, n=6, material="Bamboo"))
        transform(parts[-1], loc=(x, 0, 0))
    for z in (0.7, 1.8):
        parts.append(box("tie", (4.1, 0.12, 0.1), center=(0, -0.1, z), material="WoodDark"))
    return [join(parts, "Bamboo_Wall")]


@asset("Nature")
def build_Grass_Tuft():
    parts = []
    for i in range(9):
        a = math.tau * i / 9
        r = 0.12
        parts.append(tube("g", [(r * math.cos(a), r * math.sin(a), 0),
                                (r * 2.6 * math.cos(a), r * 2.6 * math.sin(a), 0.45 + 0.1 * (i % 3))],
                          [0.03, 0.004], sides=3, material="Grass" if i % 2 else "GrassDark"))
    return [join(parts, "Grass_Tuft")]


@asset("Environment")
def build_Cloud_A():
    return [blob_cluster("Cloud_A", [(0, 0, 0, 2.6), (2.6, 0.3, -0.4, 2.0), (-2.5, -0.2, -0.5, 2.0),
                                     (1.2, 1.2, 0.6, 1.6), (-1.0, -1.1, 0.4, 1.7)], "Cloud", "Cloud", seed=2, soft=True)]


@asset("Environment")
def build_Cloud_B():
    return [blob_cluster("Cloud_B", [(0, 0, 0, 1.8), (1.9, 0, -0.3, 1.4), (-1.8, 0.2, -0.3, 1.3)],
                         "Cloud", "Cloud", seed=8, soft=True)]


# ------------------------------------------------------------------------------------------ lanterns & offerings
@asset("Props")
def build_KhomLoi():
    """Sky lantern (โคมลอย) 0.95 m tall, glowing paper, bamboo ring at the open bottom."""
    body = lathe("paper", [(0.34, 0.0), (0.42, 0.45), (0.46, 0.8), (0.38, 0.95), (0, 0.98)], n=10,
                 material="LanternPaper", cap_bottom=False)
    ring = torus("ring", 0.34, 0.025, 12, 4, "WoodDark", 0.0)
    fuel = uvsphere("fuel", 0.07, 8, 6, "Glow_Gold")
    transform(fuel, loc=(0, 0, 0.1))
    return [join([body, ring, fuel], "KhomLoi")]


@asset("Props")
def build_KhomLanna():
    """Lanna hanging lantern (โคมล้านนา) with cap, hook and three tassels; body slot = LanternPaper."""
    body = lathe("body", [(0.0, -0.45), (0.14, -0.42), (0.3, -0.25), (0.36, 0.0), (0.3, 0.25), (0.14, 0.42),
                          (0.0, 0.45)], n=8, material="LanternPaper")
    caps = [lathe("capT", [(0.16, 0.42), (0.2, 0.5), (0.08, 0.58), (0, 0.6)], n=8, material="Gold"),
            lathe("capB", [(0, -0.6), (0.08, -0.58), (0.2, -0.5), (0.16, -0.42)], n=8, material="Gold")]
    hook = torus("hook", 0.06, 0.015, 8, 4, "Gold", 0)
    transform(hook, rot=(90, 0, 0), loc=(0, 0, 0.68))
    tassels = [tube("tassel", [(x, y, -0.6), (x * 1.3, y * 1.3, -1.1)], [0.025, 0.012], sides=4, material="Gold")
               for x, y in ((0.1, 0), (-0.05, 0.09), (-0.05, -0.09))]
    return [join([body] + caps + [hook] + tassels, "KhomLanna")]


@asset("Props")
def build_Krathong():
    """Banana-leaf float (กระทง) with marigolds and a candle."""
    base = cyl("base", 0.36, 0.14, n=12, z0=0.0, material="LeafLight")
    petals = []
    for i in range(10):
        p = petal("leaf", length=0.32, width=0.18, cup=0.25, curl=0.6, tip_material="LotusPad",
                  base_material="LotusPad")
        transform(p, rot=(0, -40, 36 * i))
        transform(p, loc=(0.25 * math.cos(math.radians(36 * i)), 0.25 * math.sin(math.radians(36 * i)), 0.12))
        petals.append(p)
    flowers = []
    for i in range(6):
        f = ico("marigold", 0.07, 1, "Gold", jitter=0.2, seed=i)
        transform(f, loc=(0.16 * math.cos(i), 0.16 * math.sin(i), 0.2))
        flowers.append(f)
    candle = cyl("candle", 0.03, 0.26, n=6, z0=0.14, material="White")
    flame = lathe("flame", [(0, 0.4), (0.03, 0.43), (0.02, 0.48), (0, 0.53)], n=6, material="Glow_Warm")
    return [join([base] + petals + flowers + [candle, flame], "Krathong")]


@asset("Props")
def build_Signboard():
    """Thai-style wooden sign, board 1.8 x 1.0 m facing -Y; Unity adds the text."""
    parts = [box("board", (1.8, 0.1, 1.0), center=(0, 0, 1.25), material="Wood"),
             box("frame_t", (2.0, 0.14, 0.1), center=(0, 0, 1.8), material="Gold"),
             box("frame_b", (2.0, 0.14, 0.1), center=(0, 0, 0.72), material="Gold")]
    for x in (-0.95, 0.95):
        parts.append(box("post", (0.14, 0.14, 1.95), center=(x, 0.05, 0.97), material="WoodDark"))
    roof = []
    for side in (-1, 1):  # build at the origin, tilt so the outer edge drops, then move into place
        plank = box("roof", (1.25, 0.5, 0.06), material="RoofOrange")
        transform(plank, rot=(0, side * 18, 0))
        transform(plank, loc=(side * 0.57, 0.05, 2.12))
        roof.append(plank)
    roof.append(box("ridge", (0.1, 0.56, 0.1), center=(0, 0.05, 2.32), material="Gold"))
    return [join(parts + roof, "Signboard")]


@asset("Props")
def build_Tung():
    """Lanna prayer flag (ตุง): bamboo pole 5.5 m with a long hanging banner."""
    parts = [cyl("pole", 0.07, 5.6, n=6, material="Bamboo")]
    parts.append(box("arm", (1.0, 0.06, 0.06), center=(0.45, 0, 5.4), material="Bamboo"))
    mats = ["RedLacquer", "Gold", "LanternPaper", "RedLacquer", "Gold", "RedLacquer"]
    for i, m in enumerate(mats):
        z = 5.3 - i * 0.5
        sway = 0.05 * math.sin(i * 1.3)
        parts.append(box("strip", (0.5, 0.03, 0.46), center=(0.85 + sway, 0, z - 0.23), material=m))
    parts.append(tube("tassel", [(0.85, 0, 2.3), (0.9, 0, 1.6)], [0.05, 0.01], sides=4, material="Gold"))
    return [join(parts, "Tung")]


@asset("Props")
def build_Pedestal():
    """Gallery plinth 1.2 m with gold trim; top at Z=1.2."""
    parts = [box("body", (1.2, 1.2, 1.0), center=(0, 0, 0.6), material="Stone"),
             box("foot", (1.45, 1.45, 0.15), center=(0, 0, 0.075), material="StoneDark"),
             box("top", (1.4, 1.4, 0.12), center=(0, 0, 1.14), material="Gold")]
    return [join(parts, "Pedestal")]


@asset("Props")
def build_Portal_Ring():
    """Upright gold ring (r 1.6 m) with an inner glowing disc (slot Portal_Violet). Faces -Y."""
    ring = torus("ring", 1.6, 0.16, 32, 8, "Gold", 0)
    disc = lathe("disc", [(0, 0.0), (1.5, 0.0), (1.5, 0.02), (0, 0.02)], n=32, material="Portal_Violet")
    lotus = []
    for i in range(8):
        p = petal("petal", length=0.5, width=0.24, cup=0.1, curl=0.2, tip_material="Gold", base_material="Gold")
        transform(p, rot=(0, -10, 0), loc=(1.6, 0, 0))
        transform(p, rot=(0, 0, 45 * i))
        lotus.append(p)
    o = join([ring, disc] + lotus, "Portal_Ring")
    transform(o, rot=(90, 0, 0), loc=(0, 0, 1.9))
    return [o]
