"""Environment kit + pilot props for PRATEEP (stone paving, ramps, lotus, orb, gong, jewel, chedi)."""
import math

import bmesh
from mathutils import Vector

import lib
from lib import (box, cyl, faces_by, flat, ico, join, lathe, mat, obj_from_bmesh, petal, prism,
                 set_materials, set_origin, torus, transform, tube, uvsphere)

REGISTRY = []


def asset(category):
    def deco(fn):
        REGISTRY.append((fn.__name__[len("build_"):], category, fn))
        return fn
    return deco


# --------------------------------------------------------------------------- paving
def _coords(size, slab, grout, border):
    half = size / 2.0
    cuts = {-half, half, -half + border, half - border}
    inner = size - 2 * border
    n = max(1, round(inner / slab))
    step = inner / n
    for i in range(1, n):
        c = -half + border + i * step
        cuts.update((c - grout / 2, c + grout / 2))
    return sorted(cuts)


def paving_slab(name, w, d, h=0.6, slab=2.0, grout=0.07, border=0.24,
                top="Stone", line="StoneDark", side="StoneDark"):
    """Flat-topped paving block (top at Z=0). Grout lines are coplanar faces, so rolling stays smooth."""
    xs, ys = _coords(w, slab, grout, border), _coords(d, slab, grout, border)
    bm = bmesh.new()
    grid = [[bm.verts.new((x, y, 0.0)) for y in ys] for x in xs]
    for i in range(len(xs) - 1):
        for j in range(len(ys) - 1):
            bm.faces.new((grid[i][j], grid[i + 1][j], grid[i + 1][j + 1], grid[i][j + 1]))
    boundary = [e for e in bm.edges if e.is_boundary]
    ext = bmesh.ops.extrude_edge_only(bm, edges=boundary)
    new_verts = [g for g in ext["geom"] if isinstance(g, bmesh.types.BMVert)]
    bmesh.ops.translate(bm, vec=Vector((0, 0, -h)), verts=new_verts)
    bottom_edges = [e for e in bm.edges if e.is_boundary]
    bmesh.ops.edgeloop_fill(bm, edges=bottom_edges)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    lib.uv_box(bm, 0.5)
    obj = obj_from_bmesh(name, bm, None)
    half_w, half_d = w / 2 - border, d / 2 - border
    grout_x = {round(c, 4) for c in xs}
    grout_y = {round(c, 4) for c in ys}

    def is_grout(lo, hi, cuts_sorted):
        return (hi - lo) <= grout * 1.01

    def chooser(center, normal, _):
        if normal.z < 0.9:
            return 2
        if abs(center.x) > half_w or abs(center.y) > half_d:
            return 1
        # find the cell extents of this face from the grid coordinates
        xi = max(i for i in range(len(xs) - 1) if xs[i] <= center.x)
        yi = max(j for j in range(len(ys) - 1) if ys[j] <= center.y)
        if is_grout(xs[xi], xs[xi + 1], xs) or is_grout(ys[yi], ys[yi + 1], ys):
            return 1
        return 0

    return set_materials(obj, [top, line, side], chooser)


@asset("Environment")
def build_Tile_2x2():
    return [paving_slab("Tile_2x2", 2, 2, slab=2.0, border=0.16)]


@asset("Environment")
def build_Tile_4x4():
    return [paving_slab("Tile_4x4", 4, 4)]


@asset("Environment")
def build_Tile_4x8():
    return [paving_slab("Tile_4x8", 4, 8)]


@asset("Environment")
def build_Tile_8x8():
    return [paving_slab("Tile_8x8", 8, 8, slab=2.0)]


@asset("Environment")
def build_Platform_Round():
    """Round stone terrace, radius 3 m, gold inlay ring; top at Z=0."""
    prof = [(0, -0.7), (2.75, -0.7), (3.0, -0.5), (3.0, 0.0), (2.78, 0.0), (2.62, 0.0), (0, 0.0)]
    o = lathe("Platform_Round", prof, n=32, material="StoneDark")

    def chooser(c, n, _):
        r = math.hypot(c.x, c.y)
        if n.z > 0.9:
            if 2.6 < r < 2.8:
                return 1
            return 0 if r < 2.6 else 2
        return 2
    set_materials(o, ["Stone", "Gold", "StoneDark"], chooser)
    # lotus-petal moulding around the rim (decorative, below the walking surface)
    def mk(i):
        p = box("tab", (0.42, 0.12, 0.32), center=(0, 0, 0), material="StoneDark")
        transform(p, loc=(3.02, 0, -0.42))
        return p
    ring = lib.radial(mk, 28, name="tabs")
    return [join([o, ring], "Platform_Round")]


def ramp(name, w=4.0, length=8.0, rise=2.0, h=0.6, stripe=1.0, line=0.14,
         top="Stone", line_mat="StoneDark", side="StoneDark"):
    """Sloped walkway, low end at +Y (Unity -Z), high end at -Y (Unity +Z); stripes read as steps."""
    ys = []
    y = length / 2
    while y > -length / 2 + 1e-6:
        ys.extend([y, max(y - (stripe - line), -length / 2)])
        y -= stripe
    ys.append(-length / 2)
    ys = sorted(set(round(v, 5) for v in ys), reverse=True)
    z = lambda yy: (length / 2 - yy) / length * rise
    bm = bmesh.new()
    left = [bm.verts.new((-w / 2, yy, z(yy))) for yy in ys]
    right = [bm.verts.new((w / 2, yy, z(yy))) for yy in ys]
    lb = [bm.verts.new((-w / 2, yy, -h)) for yy in ys]
    rb = [bm.verts.new((w / 2, yy, -h)) for yy in ys]
    for i in range(len(ys) - 1):
        bm.faces.new((left[i], right[i], right[i + 1], left[i + 1]))
        bm.faces.new((lb[i], left[i], left[i + 1], lb[i + 1]))
        bm.faces.new((right[i], rb[i], rb[i + 1], right[i + 1]))
        bm.faces.new((rb[i], lb[i], lb[i + 1], rb[i + 1]))
    bm.faces.new((left[0], lb[0], rb[0], right[0]))
    bm.faces.new((left[-1], right[-1], rb[-1], lb[-1]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    lib.uv_box(bm, 0.5)
    o = obj_from_bmesh(name, bm, None)
    stripes = []
    yy = length / 2
    while yy > -length / 2:
        stripes.append((yy - stripe, yy - stripe + line))
        yy -= stripe

    def chooser(c, n, _):
        if n.z > 0.5:
            for lo, hi in stripes:
                if lo - 1e-4 <= c.y <= hi + 1e-4:
                    return 1
            return 0
        return 2
    return set_materials(o, [top, line_mat, side], chooser)


@asset("Environment")
def build_Ramp_4x8():
    return [ramp("Ramp_4x8")]


@asset("Environment")
def build_Ramp_4x8_Steep():
    return [ramp("Ramp_4x8_Steep", rise=2.8)]


@asset("Environment")
def build_Curb_4():
    """Low lotus-capped curb that keeps the orb on the path (0.4 m)."""
    wall = box("wall", (4.0, 0.34, 0.4), center=(0, 0, 0.2), material="StoneDark")
    cap = box("cap", (4.0, 0.4, 0.06), center=(0, 0, 0.43), material="Stone")
    parts = [wall, cap]
    for x in (-1.85, 1.85):
        parts.append(box("post", (0.42, 0.42, 0.55), center=(x, 0, 0.275), material="Stone"))
        bud = lathe("bud", [(0, 0.55), (0.14, 0.58), (0.17, 0.68), (0.1, 0.8), (0, 0.88)], n=8,
                    material="Gold")
        transform(bud, loc=(x, 0, 0))
        parts.append(bud)
    return [join(parts, "Curb_4")]


@asset("Environment")
def build_Water_Plane():
    """40 x 40 m surface for the ScrollingSurface water shader (UV repeats every 4 m)."""
    bm = bmesh.new()
    n, size = 16, 40.0
    vs = [[bm.verts.new((-size / 2 + size * i / n, -size / 2 + size * j / n, 0)) for j in range(n + 1)]
          for i in range(n + 1)]
    for i in range(n):
        for j in range(n):
            bm.faces.new((vs[i][j], vs[i + 1][j], vs[i + 1][j + 1], vs[i][j + 1]))
    uv = bm.loops.layers.uv.new("UVMap")
    for f in bm.faces:
        for loop in f.loops:
            loop[uv].uv = (loop.vert.co.x / 4.0, loop.vert.co.y / 4.0)
    return [obj_from_bmesh("Water_Plane", bm, "Water")]


def rock(name, seed, squash, r=1.0):
    o = ico(name, r=r, subdiv=2, material="Rock", jitter=0.22, seed=seed, squash=squash)
    flat(o)
    faces_by(o, lambda c, n: n.z > 0.55, "StoneGrey")
    lo, _ = lib.bounds([o])
    transform(o, loc=(0, 0, -lo.z - 0.15 * r))
    return o


@asset("Environment")
def build_Rock_A():
    return [rock("Rock_A", 3, (1.2, 1.0, 0.75))]


@asset("Environment")
def build_Rock_B():
    return [rock("Rock_B", 11, (0.9, 1.3, 1.1))]


@asset("Environment")
def build_Rock_C():
    return [rock("Rock_C", 27, (1.6, 1.1, 0.55), r=1.3)]


# --------------------------------------------------------------------------- lotus
def lotus_pad_outline(r, notch_deg=24, notch_r=0.38, pts=40):
    out = []
    half = math.radians(notch_deg) / 2
    for i in range(pts + 1):
        a = half + (math.tau - 2 * half) * i / pts
        out.append((r * math.cos(a), r * math.sin(a)))
    out.append((notch_r * r, 0.0))
    return out


@asset("Nature")
def build_LotusPad():
    """Walkable lotus leaf, radius 1.6 m, top at Z=0."""
    o = prism("LotusPad", lotus_pad_outline(1.6), -0.14, 0.0, "LotusPad")
    faces_by(o, lambda c, n: n.z < 0.5, "GrassDark")
    return [o]


@asset("Nature")
def build_LotusPad_Small():
    o = prism("LotusPad_Small", lotus_pad_outline(0.8), -0.06, 0.0, "LotusPad")
    faces_by(o, lambda c, n: n.z < 0.5, "GrassDark")
    return [o]


def lotus_head(name, layers, pod=True):
    parts = []
    for (count, length, width, elev, curl, phase) in layers:
        for i in range(count):
            p = petal("p", length=length, width=width, cup=0.32, curl=curl)
            transform(p, loc=(0, 0, 0), rot=(0, -elev, 0))
            az = phase + 360.0 * i / count
            transform(p, loc=(0.06 * math.cos(math.radians(az)), 0.06 * math.sin(math.radians(az)), 0.02),
                      rot=(0, 0, az))
            parts.append(p)
    if pod:
        pd = lathe("pod", [(0, 0.04), (0.13, 0.04), (0.16, 0.12), (0.11, 0.18), (0, 0.18)], n=10,
                   material="Gold")
        faces_by(pd, lambda c, n: n.z > 0.9, "Glow_Gold")
        parts.append(pd)
    for i in range(4):
        s = petal("sepal", length=0.32, width=0.2, cup=0.2, curl=0.1, tip_material="LotusPad",
                  base_material="LotusPad")
        transform(s, rot=(0, 12, 45 + 90 * i))
        parts.append(s)
    return join(parts, name)


@asset("Nature")
def build_LotusBloom():
    """Open lotus facing -Y (Unity +Z) so LookAtTarget can turn it toward the orb. Pivot = stem joint."""
    head = lotus_head("LotusBloom", [
        (10, 0.62, 0.36, 18, 0.32, 0.0),
        (8, 0.56, 0.32, 42, 0.30, 22.0),
        (6, 0.44, 0.27, 66, 0.25, 8.0),
    ])
    transform(head, rot=(90, 0, 0))
    return [head]


@asset("Nature")
def build_LotusBud():
    head = lotus_head("LotusBud", [
        (6, 0.55, 0.36, 72, 0.55, 0.0),
        (5, 0.5, 0.32, 80, 0.6, 30.0),
    ], pod=False)
    return [head]


@asset("Nature")
def build_LotusStem():
    pts = [(0, 0, -0.4), (0.05, 0, 0.5), (0.12, 0.02, 1.1), (0.08, 0.03, 1.7), (0.0, 0.0, 2.1)]
    return [tube("LotusStem", pts, [0.06, 0.055, 0.05, 0.045, 0.045], sides=6, material="Leaf")]


# --------------------------------------------------------------------------- player
@asset("Characters")
def build_PlayerOrb():
    """The Prateep orb: glass shell r=0.5, golden lotus petals cupping a flame core."""
    shell = uvsphere("Shell", r=0.5, seg=28, rings=18, material="Glass")
    parts = []
    phi_max = 1.3
    for k in range(8):
        theta0 = math.tau * k / 8
        bm = bmesh.new()
        rows = []
        steps = 9
        for s in range(steps + 1):
            phi = 0.05 + phi_max * s / steps
            half = 0.30 * (math.sin(math.pi * min(s / steps, 0.98)) ** 0.7)
            row = []
            for t in (-1.0, -0.5, 0.0, 0.5, 1.0):
                th = theta0 + t * half
                rr = 0.508
                row.append(bm.verts.new((rr * math.sin(phi) * math.cos(th),
                                         rr * math.sin(phi) * math.sin(th),
                                         -rr * math.cos(phi))))
            rows.append(row)
        for a, b in zip(rows, rows[1:]):
            for t in range(4):
                bm.faces.new((a[t], b[t], b[t + 1], a[t + 1]))
        bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-4)
        p = obj_from_bmesh("petal", bm, "Gold", smooth=True)
        lib.add_solidify(p, 0.014, -1.0)
        lib.apply_modifiers(p)
        parts.append(p)
    band = torus("band", R=0.5, r=0.014, nR=40, nr=6, material="Gold", z=0.08)
    core = lathe("Core", [(0, -0.2), (0.12, -0.15), (0.17, -0.03), (0.13, 0.1), (0.06, 0.2), (0, 0.3)],
                 n=12, material="Glow_Gold", smooth=True)
    inner = uvsphere("Inner", r=0.075, seg=10, rings=6, material="Glow_White")
    petals = join(parts + [band], "Petals")
    flame = join([core, inner], "Flame")
    return [join([shell, petals, flame], "PlayerOrb")]


# --------------------------------------------------------------------------- interactive pilots
@asset("Interactive")
def build_Gong():
    """Bronze gong on a red-lacquer frame. Gong_Disc pivots at its rope top (for the swing clip)."""
    frame_parts = []
    for x in (-1.2, 1.2):
        frame_parts.append(box("post", (0.18, 0.18, 2.8), center=(x, 0, 1.4), material="RedLacquer"))
        frame_parts.append(box("foot", (0.7, 0.55, 0.16), center=(x, 0, 0.08), material="WoodDark"))
        frame_parts.append(box("cap", (0.26, 0.26, 0.1), center=(x, 0, 2.85), material="Gold"))
    frame_parts.append(box("beam", (3.0, 0.22, 0.22), center=(0, 0, 2.7), material="RedLacquer"))
    for sx in (-1, 1):
        horn = tube("horn", [(sx * 1.5, 0, 2.7), (sx * 1.75, 0, 2.85), (sx * 1.85, 0, 3.1)],
                    [0.1, 0.08, 0.04], sides=6, material="Gold")
        frame_parts.append(horn)
    frame = join(frame_parts, "Gong_Frame")

    disc = lathe("disc", [(0, 0.11), (0.16, 0.1), (0.22, 0.05), (0.74, 0.03), (0.8, 0.0),
                          (0.8, -0.045), (0, -0.045)], n=28, material="Bronze")
    faces_by(disc, lambda c, n: math.hypot(c.x, c.y) < 0.2 and n.z > 0.2, "Gold")
    transform(disc, rot=(90, 0, 0))        # disc face (boss) toward -Y = Unity +Z
    transform(disc, loc=(0, 0, 1.45))
    ropes = [tube("rope", [(x, 0, 2.6), (x * 0.7, 0, 2.21)], 0.025, sides=5, material="WoodDark")
             for x in (-0.45, 0.45)]
    ring = torus("ring", R=0.08, r=0.02, nR=10, nr=4, material="Gold", z=0)
    transform(ring, rot=(90, 0, 0), loc=(0, 0, 2.2))
    disc_obj = join([disc, ring] + ropes, "Gong_Disc")
    set_origin(disc_obj, 0, 0, 2.6)
    return [frame, disc_obj]


@asset("Interactive")
def build_Jewel():
    """Kaew Manee (sacred jewel) — 8-sided brilliant cut, centred on the origin."""
    o = lathe("Jewel", [(0, -0.42), (0.33, -0.02), (0.34, 0.03), (0.22, 0.17), (0, 0.19)], n=8,
              material="Crystal")
    return [o]


# --------------------------------------------------------------------------- architecture pilot
def chedi(name, scale=1.0, n=20):
    prof = [(1.7, 0.0), (1.7, 0.32), (1.45, 0.32), (1.45, 0.62), (1.22, 0.62), (1.22, 0.9),
            (1.04, 0.9), (1.1, 1.02), (1.0, 1.12), (1.14, 1.24), (1.2, 1.6), (1.1, 2.1),
            (0.9, 2.5), (0.6, 2.82), (0.38, 2.96), (0.44, 2.98), (0.44, 3.28), (0.3, 3.3),
            (0.32, 3.42), (0.24, 3.5), (0.26, 3.62), (0.19, 3.72), (0.2, 3.84), (0.14, 3.94),
            (0.15, 4.06), (0.09, 4.18), (0.08, 4.9), (0.04, 5.4), (0.0, 6.0)]
    prof = [(r * scale, z * scale) for r, z in prof]
    base = [(0, 0)] + prof
    o = lathe(name, base, n=n, material="White")

    def chooser(c, nrm, _):
        z = c.z / scale
        if z > 2.95:
            return 1 if z < 5.6 else 2
        if 0.88 < z < 1.26 or 0.3 < z < 0.34 or 0.6 < z < 0.64:
            return 1
        return 0
    return set_materials(o, ["White", "Gold", "Glow_Gold"], chooser)


@asset("Architecture")
def build_Chedi_Small():
    return [chedi("Chedi_Small", 1.0)]


@asset("Architecture")
def build_Chedi_Large():
    return [chedi("Chedi_Large", 2.2, n=24)]


@asset("Environment")
def build_Decal_Strip():
    """Thin quad 1.2 x 3.6 m just above the floor (Z=0.02); UV v runs 0..3 along -Y for scrolling arrows."""
    bm = bmesh.new()
    vs = [bm.verts.new(v) for v in ((-0.6, 1.8, 0.02), (0.6, 1.8, 0.02), (0.6, -1.8, 0.02), (-0.6, -1.8, 0.02))]
    f = bm.faces.new(vs)
    uv = bm.loops.layers.uv.new("UVMap")
    for loop, c in zip(f.loops, ((0, 0), (1, 0), (1, 3), (0, 3))):
        loop[uv].uv = c
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    if f.normal.z < 0:
        bmesh.ops.reverse_faces(bm, faces=[f])
    return [obj_from_bmesh("Decal_Strip", bm, "Glow_Teal")]
