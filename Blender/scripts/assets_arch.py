"""Thai architecture for PRATEEP: sala, gate, prang, temple hall, naga balustrade/head, hongsa pole,
bridges, floodgate, walls and floating islands. Front = -Y (Unity +Z)."""
import math

import bmesh
from mathutils import Vector

import lib
from lib import (box, cyl, faces_by, flat, ico, join, lathe, petal, prism, set_materials, set_origin, torus,
                 transform, tube, uvsphere)

REGISTRY = []


def asset(category):
    def deco(fn):
        REGISTRY.append((fn.__name__[len("build_"):], category, fn))
        return fn
    return deco


# ------------------------------------------------------------------------------------------ helpers
def extrude_xz(name, outline, y0, y1, material):
    """Extrude an XZ outline (list of (x, z)) along Y from y0 to y1."""
    bm = bmesh.new()
    a = [bm.verts.new((x, y0, z)) for x, z in outline]
    b = [bm.verts.new((x, y1, z)) for x, z in outline]
    n = len(outline)
    for i in range(n):
        j = (i + 1) % n
        bm.faces.new((a[i], a[j], b[j], b[i]))
    fa = bm.faces.new(a)
    fb = bm.faces.new(list(reversed(b)))
    bmesh.ops.triangulate(bm, faces=[fa, fb], quad_method="BEAUTY", ngon_method="EAR_CLIP")
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    lib.uv_box(bm, 0.5)
    return lib.obj_from_bmesh(name, bm, material)


def roof_plane(width, slope_h, length, thickness, z_eave, side, material, y=0.0, x_ridge=0.0):
    """One sloped roof slab from the eave (x = ±width) up to the ridge (x = x_ridge)."""
    run = width - x_ridge
    slope = math.hypot(run, slope_h)
    ang = math.degrees(math.atan2(slope_h, run))
    p = box("roof", (slope, length, thickness), material=material)
    transform(p, rot=(0, side * ang, 0))
    cx = side * (x_ridge + run / 2)
    transform(p, loc=(cx, y, z_eave + slope_h / 2))
    return p


def chofa(x, y, z, height=1.1, outward=-1, material="Gold"):
    """Slender upswept finial (ช่อฟ้า) at a ridge end; curls toward `outward` (-1 = -Y front)."""
    pts = [(x, y, z), (x, y + outward * 0.15, z + height * 0.45), (x, y + outward * 0.05, z + height * 0.8),
           (x, y - outward * 0.25, z + height), (x, y - outward * 0.4, z + height * 0.9)]
    return tube("chofa", pts, [0.12, 0.09, 0.07, 0.05, 0.03], sides=6, material=material)


def bai_raka(p0, p1, count, size=0.28, material="Gold", y_out=0.0):
    """Row of small upright fins (ใบระกา) along a gable's barge board from p0 to p1."""
    parts = []
    p0, p1 = Vector(p0), Vector(p1)
    for i in range(count):
        t = (i + 0.5) / count
        c = p0.lerp(p1, t)
        fin = extrude_xz("fin", [(-size * 0.35, 0), (size * 0.35, 0), (0.05, size)], -0.03, 0.03, material)
        transform(fin, loc=(c.x, c.y + y_out, c.z))
        parts.append(fin)
    return parts


def thai_gable_roof(length, width, z_eave, rise, thickness=0.16, ridge_mat="Gold", tile="RoofOrange",
                    trim="RoofGreen", gable="RedLacquer", skirts=True, finials=True):
    """Thai gable roof, ridge along Y, gables at ±Y with chofa, bai raka and a lower skirt tier."""
    parts = []
    half_l = length / 2
    for side in (-1, 1):
        parts.append(roof_plane(width / 2, rise, length, thickness, z_eave, side, tile))
        # green border band along the eave
        band = box("band", (0.35, length + 0.02, thickness + 0.04), material=trim)
        transform(band, loc=(side * (width / 2 - 0.15), 0, z_eave + 0.12))
        parts.append(band)
        if skirts:
            sk = roof_plane(width / 2 + 1.0, 0.55, length * 0.92, thickness, z_eave - 0.75, side, tile,
                            x_ridge=width / 2 - 0.25)
            parts.append(sk)
    ridge = box("ridge", (0.28, length + 0.3, 0.22), material=ridge_mat)
    transform(ridge, loc=(0, 0, z_eave + rise + 0.05))
    parts.append(ridge)
    for gy in (-half_l, half_l):
        out = -1 if gy < 0 else 1
        tri = extrude_xz("gable", [(-width / 2 + 0.3, z_eave + 0.05), (width / 2 - 0.3, z_eave + 0.05),
                                   (0, z_eave + rise - 0.1)], gy - 0.04, gy + 0.04, gable)
        parts.append(tri)
        # gold barge boards
        for side in (-1, 1):
            a = Vector((side * (width / 2 + 0.05), gy + out * 0.08, z_eave + 0.1))
            b = Vector((0, gy + out * 0.08, z_eave + rise + 0.12))
            mid, d = (a + b) / 2, (b - a)
            board = box("board", (d.length, 0.12, 0.16), material="Gold")
            transform(board, rot=(0, -math.degrees(math.atan2(d.z, d.x)), 0), loc=mid)
            parts.append(board)
            parts += bai_raka(a + Vector((0, 0, 0.08)), b + Vector((0, 0, 0.08)), 6, material="Gold")
            # หางหงส์: upturned tip at the lower end of each barge board
            parts.append(tube("hanghong", [a, a + Vector((side * 0.25, 0, 0.15)), a + Vector((side * 0.3, 0, 0.45))],
                              [0.08, 0.06, 0.03], sides=5, material="Gold"))
        if finials:
            parts.append(chofa(0, gy + out * 0.1, z_eave + rise + 0.1, height=1.2, outward=out))
    return parts


# ------------------------------------------------------------------------------------------ buildings
@asset("Architecture")
def build_Sala():
    """Thai pavilion 5 x 5 m: stone base (top at Z=0.5), red columns, two-tier gable roof with chofa."""
    parts = [box("base", (5.6, 5.6, 0.5), center=(0, 0, 0.25), material="Stone"),
             box("trim", (5.8, 5.8, 0.12), center=(0, 0, 0.06), material="StoneDark")]
    for x in (-2.1, 2.1):
        for y in (-2.1, 2.1):
            parts.append(cyl("col", 0.17, 3.1, n=10, z0=0.5, material="RedLacquer"))
            transform(parts[-1], loc=(x, y, 0))
            cap = lathe("cap", [(0.17, 3.45), (0.3, 3.62), (0.26, 3.75), (0, 3.75)], n=10, material="Gold")
            transform(cap, loc=(x, y, 0))
            parts.append(cap)
            base = lathe("cbase", [(0, 0.5), (0.28, 0.5), (0.24, 0.72), (0.17, 0.8), (0, 0.8)], n=10, material="Gold")
            transform(base, loc=(x, y, 0))
            parts.append(base)
    for y in (-2.1, 2.1):
        parts.append(box("beamx", (4.6, 0.22, 0.3), center=(0, y, 3.72), material="RedLacquer"))
    for x in (-2.1, 2.1):
        parts.append(box("beamy", (0.22, 4.6, 0.3), center=(x, 0, 3.72), material="RedLacquer"))
    parts += thai_gable_roof(length=6.4, width=5.8, z_eave=3.85, rise=2.6)
    return [join(parts, "Sala")]


@asset("Architecture")
def build_SumPratu():
    """Ornate gate (ซุ้มประตู). Opening 3.2 m wide x 4.2 m high, centred on X; crown spire on top."""
    parts = []
    for x in (-2.25, 2.25):
        parts.append(box("pier", (1.3, 1.3, 4.4), center=(x, 0, 2.2), material="White"))
        parts.append(box("plinth", (1.6, 1.6, 0.5), center=(x, 0, 0.25), material="StoneDark"))
        for z in (1.2, 3.2):
            parts.append(box("band", (1.36, 1.36, 0.12), center=(x, 0, z), material="Gold"))
        top = lathe("pinnacle", [(0.55, 4.4), (0.45, 4.8), (0.28, 5.2), (0.12, 5.6), (0, 6.0)], n=8, material="Gold")
        transform(top, loc=(x, 0, 0))
        parts.append(top)
    parts.append(box("lintel", (5.8, 1.4, 0.8), center=(0, 0, 4.6), material="White"))
    parts.append(box("lintel_trim", (5.9, 1.46, 0.12), center=(0, 0, 4.25), material="Gold"))
    # stepped crown (tiers shrinking upward) + spire
    z = 5.0
    for i, w in enumerate((3.6, 2.8, 2.1, 1.5)):
        parts.append(box("tier", (w, 1.2 - i * 0.12, 0.42), center=(0, 0, z + 0.21),
                         material="Gold" if i % 2 else "White"))
        z += 0.42
    sp = lathe("spire", [(0.5, z), (0.42, z + 0.4), (0.3, z + 0.9), (0.22, z + 1.3), (0.12, z + 2.0), (0, z + 2.8)],
               n=8, material="Gold")
    parts.append(sp)
    # arch inside the opening (pointed Thai arch outline in front)
    arch_pts = [(-1.6, 3.6), (-1.2, 4.05), (-0.6, 4.2), (0, 4.45), (0.6, 4.2), (1.2, 4.05), (1.6, 3.6),
                (1.6, 4.2), (-1.6, 4.2)]
    parts.append(extrude_xz("arch", arch_pts, -0.72, 0.72, "Gold"))
    return [join(parts, "SumPratu")]


@asset("Architecture")
def build_Seal_Barrier():
    """Glowing membrane that fills the SumPratu opening (one per seal)."""
    pts = [(-1.6, 0.0), (1.6, 0.0), (1.6, 3.6), (1.2, 4.0), (0.0, 4.35), (-1.2, 4.0), (-1.6, 3.6)]
    return [extrude_xz("Seal_Barrier", pts, -0.04, 0.04, "Glow_Teal")]


@asset("Architecture")
def build_Prang():
    """Corn-cob tower (ปรางค์), 20 m: stepped base, bulging tiers with gold rings, trident finial."""
    prof = [(5.0, 0), (5.0, 1.0), (4.2, 1.0), (4.2, 2.0), (3.6, 2.0), (3.6, 3.0), (3.2, 3.0), (3.3, 3.4)]
    z, r = 3.4, 3.3
    for i in range(7):
        prof += [(r * 1.04, z + 0.6), (r * 0.92, z + 1.2), (r * 0.95, z + 1.35)]
        z += 1.35
        r *= 0.86
    prof += [(r * 0.8, z + 0.4), (0.35, z + 1.2), (0.25, z + 2.6), (0.0, z + 3.6)]
    o = lathe("Prang", [(0, 0)] + prof, n=16, material="White")

    def chooser(c, n, _):
        if c.z > z + 0.3:
            return 1
        frac = (c.z - 3.4) % 1.35 if c.z > 3.4 else 9
        if frac < 0.18 or (c.z < 3.4 and n.z > 0.9):
            return 2 if c.z > 3.4 else 1
        return 0
    return [set_materials(o, ["White", "Gold", "Glow_Gold"], chooser)]


@asset("Architecture")
def build_TempleHall():
    """Vihara gatehouse 12 x 8 m with a through-passage (3 m wide, 4 m high) and two door leaves.
    Floor at Z=0. Door leaves pivot on their hinges for the opening clip."""
    parts = []
    W, D, H = 12.0, 8.0, 5.0
    # walls left/right of the passage + back wall halves
    for side in (-1, 1):
        parts.append(box("wall", (W / 2 - 1.5, D, H), center=(side * (1.5 + (W / 2 - 1.5) / 2), 0, H / 2),
                         material="White"))
        parts.append(box("dado", (W / 2 - 1.5 + 0.02, D + 0.02, 0.6), center=(side * (1.5 + (W / 2 - 1.5) / 2), 0, 0.3),
                         material="StoneDark"))
    parts.append(box("lintel", (3.2, D, H - 4.0), center=(0, 0, 4.0 + (H - 4.0) / 2), material="White"))
    parts.append(box("passage_floor", (3.0, D, 0.05), center=(0, 0, -0.02), material="Stone"))
    # door frame (gold) at the front opening
    for x in (-1.6, 1.6):
        parts.append(box("jamb", (0.3, 0.4, 4.2), center=(x, -D / 2 - 0.1, 2.1), material="Gold"))
    parts.append(box("head", (3.6, 0.4, 0.5), center=(0, -D / 2 - 0.1, 4.3), material="Gold"))
    # window panels with lai thai (gold) on the facade
    for x in (-4.2, 4.2):
        parts.append(box("window", (1.4, 0.12, 2.0), center=(x, -D / 2 - 0.05, 2.6), material="RedLacquer"))
        parts.append(box("wframe", (1.7, 0.1, 2.3), center=(x, -D / 2 - 0.02, 2.6), material="Gold"))
    parts += thai_gable_roof(length=D + 1.2, width=W + 0.6, z_eave=H + 0.1, rise=4.2, tile="RoofOrange")
    upper = thai_gable_roof(length=D * 0.6, width=W * 0.55, z_eave=H + 2.4, rise=2.6, skirts=False)
    parts += upper
    hall = join(parts, "TempleHall")
    leaves = []
    for side, name in ((-1, "TempleDoor_L"), (1, "TempleDoor_R")):
        leaf = box(name, (1.5, 0.18, 4.0), center=(side * 0.75, -D / 2 - 0.1, 2.0), material="RedLacquer")
        deco = box("deco", (1.1, 0.05, 3.2), center=(side * 0.75, -D / 2 - 0.22, 2.0), material="Gold")
        knob = uvsphere("knob", 0.08, 8, 6, "Gold")
        transform(knob, loc=(side * 0.2, -D / 2 - 0.25, 2.0))
        lj = join([leaf, deco, knob], name)
        set_origin(lj, side * 1.5, -D / 2 - 0.1, 0)  # hinge at the outer edge
        leaves.append(lj)
    return [hall] + leaves


@asset("Architecture")
def build_TempleWall_4():
    """Low enclosure wall 4 m (1 m high) with sema-leaf merlons — low enough not to hide the orb."""
    parts = [box("wall", (4.0, 0.45, 0.85), center=(0, 0, 0.425), material="White"),
             box("cap", (4.06, 0.55, 0.1), center=(0, 0, 0.9), material="RoofOrange")]
    for i in range(5):
        x = -1.6 + 0.8 * i
        leaf = extrude_xz("sema", [(-0.18, 0), (0.18, 0), (0.12, 0.22), (0, 0.42), (-0.12, 0.22)], -0.06, 0.06, "Gold")
        transform(leaf, loc=(x, 0, 0.95))
        parts.append(leaf)
    return [join(parts, "TempleWall_4")]


@asset("Architecture")
def build_Pillar_Thai():
    parts = [box("shaft", (0.5, 0.5, 3.6), center=(0, 0, 1.8), material="RedLacquer"),
             box("base", (0.75, 0.75, 0.35), center=(0, 0, 0.175), material="Gold")]
    cap = lathe("cap", [(0.25, 3.6), (0.45, 3.85), (0.38, 4.05), (0, 4.05)], n=8, material="Gold")
    parts.append(cap)
    for z in (1.0, 2.6):
        parts.append(box("band", (0.54, 0.54, 0.1), center=(0, 0, z), material="Gold"))
    return [join(parts, "Pillar_Thai")]


# ------------------------------------------------------------------------------------------ naga
def naga_body_points(length=8.0, rise=2.0, lift=0.65, waves=2.5, amp=0.14):
    pts = []
    n = 28
    for i in range(n + 1):
        t = i / n
        y = length / 2 - t * length
        z = lift + rise * t + amp * math.sin(t * waves * math.tau)
        x = 0.08 * math.sin(t * waves * math.tau + 1.2)
        pts.append((x, y, z))
    # tail curls up at the top (-Y) end
    x, y, z = pts[-1]
    pts += [(x, y - 0.35, z + 0.25), (x, y - 0.45, z + 0.65), (x, y - 0.3, z + 0.95)]
    return pts


@asset("Architecture")
def build_NagaBalustrade():
    """Serpent railing for an 8 m ramp rising 2 m toward -Y (matches Ramp_4x8)."""
    pts = naga_body_points()
    radii = [0.22] * (len(pts) - 3) + [0.17, 0.12, 0.06]
    body = tube("body", pts, radii, sides=8, material="Naga")
    faces_by(body, lambda c, n: n.z < -0.35, "NagaBelly")
    posts = []
    for i in range(0, 29, 7):
        x, y, z = pts[i]
        posts.append(box("post", (0.28, 0.28, z), center=(0, y, z / 2), material="StoneDark"))
    # scale ridge (gold dorsal fins)
    fins = []
    for i in range(1, len(pts) - 4, 2):
        x, y, z = pts[i]
        fin = extrude_xz("fin", [(-0.06, 0), (0.06, 0), (0, 0.22)], -0.08, 0.08, "Gold")
        transform(fin, loc=(x, y, z + 0.18))
        fins.append(fin)
    return [join([body] + posts + fins, "NagaBalustrade")]


@asset("Architecture")
def build_NagaHead():
    """Rearing naga head and neck facing -Y (Unity +Z). Pivot at the neck base for LookAtTarget."""
    neck_pts = [(0, 0.3, 0.0), (0, 0.25, 0.5), (0, 0.05, 1.0), (0, -0.05, 1.45), (0, -0.1, 1.75)]
    neck = tube("neck", neck_pts, [0.32, 0.3, 0.27, 0.25, 0.23], sides=10, material="Naga")
    faces_by(neck, lambda c, n: n.y < -0.4, "NagaBelly")
    head = ico("head", r=0.42, subdiv=2, material="Naga", jitter=0.0, squash=(0.8, 1.25, 0.72))
    flat(head)
    transform(head, loc=(0, -0.45, 1.85))
    jaw = box("jaw", (0.42, 0.62, 0.14), center=(0, -0.62, 1.58), material="NagaBelly")
    transform(jaw, rot=(-14, 0, 0))
    snout = box("snout", (0.36, 0.3, 0.22), center=(0, -0.92, 1.82), material="Naga")
    eyes = []
    for sx in (-0.2, 0.2):
        e = uvsphere("eye", 0.07, 8, 6, "Glow_Red")
        transform(e, loc=(sx, -0.72, 1.98))
        eyes.append(e)
    crest = []
    for i, (h, ang) in enumerate(((0.7, -40), (0.85, -20), (0.95, 0), (0.85, 20), (0.7, 40))):
        p = petal("crest", length=h, width=0.22, cup=0.1, curl=0.2, tip_material="Gold", base_material="Gold")
        transform(p, rot=(0, -80, 90 + ang))
        transform(p, loc=(0, -0.1, 2.0))
        crest.append(p)
    whisk = [tube("wh", [(sx * 0.15, -1.0, 1.78), (sx * 0.45, -1.15, 1.7), (sx * 0.7, -1.05, 1.85)],
                  0.025, sides=4, material="Gold") for sx in (-1, 1)]
    return [join([neck, head, jaw, snout] + eyes + crest + whisk, "NagaHead")]


@asset("Architecture")
def build_HongsaPole():
    """Pole topped by a golden hongsa (sacred swan) facing -Y."""
    parts = [cyl("pole", 0.12, 5.6, n=8, material="RedLacquer"),
             box("base", (0.9, 0.9, 0.5), center=(0, 0, 0.25), material="Stone")]
    for z in (1.5, 3.0, 4.5):
        parts.append(torus("ring", 0.13, 0.04, 10, 4, "Gold", z))
    body = ico("body", 0.35, 2, "Gold", squash=(0.75, 1.3, 0.6))
    transform(body, loc=(0, 0.05, 5.85))
    neck = tube("neck", [(0, -0.25, 5.9), (0, -0.4, 6.25), (0, -0.3, 6.6), (0, -0.45, 6.8)],
                [0.09, 0.07, 0.06, 0.05], sides=6, material="Gold")
    head = ico("head", 0.11, 1, "Gold", squash=(0.8, 1.3, 0.9))
    transform(head, loc=(0, -0.5, 6.82))
    beak = lathe("beak", [(0.04, 0), (0.0, 0.18)], n=6, material="RoofOrange")
    transform(beak, rot=(90, 0, 0), loc=(0, -0.6, 6.8))
    wings = []
    for sx in (-1, 1):
        w = petal("wing", length=0.6, width=0.3, cup=0.1, curl=0.35, tip_material="Gold", base_material="Gold")
        transform(w, rot=(0, -25, 90 + sx * 70))
        transform(w, loc=(sx * 0.12, 0.1, 5.95))
        wings.append(w)
    tail = tube("tail", [(0, 0.45, 5.85), (0, 0.65, 6.05), (0, 0.6, 6.35)], [0.08, 0.05, 0.02], sides=5,
                material="Gold")
    return [join(parts + [body, neck, head, beak, tail] + wings, "HongsaPole")]


# ------------------------------------------------------------------------------------------ bridges / water
@asset("Architecture")
def build_Bridge_Wood():
    """Plank bridge 10 m long (Y) x 3 m wide; deck top at Z=0; low rails at 0.85 m."""
    parts = []
    y = -5.0
    while y < 5.0 - 1e-6:
        parts.append(box("plank", (3.0, 0.38, 0.12), center=(0, y + 0.2, -0.06), material="Wood"))
        y += 0.42
    for x in (-1.3, 1.3):
        parts.append(box("beam", (0.24, 10.2, 0.3), center=(x, 0, -0.27), material="WoodDark"))
    for x in (-1.45, 1.45):
        for py in (-4.8, -2.4, 0.0, 2.4, 4.8):
            parts.append(box("post", (0.14, 0.14, 0.95), center=(x, py, 0.38), material="WoodDark"))
        parts.append(box("rail", (0.12, 9.9, 0.1), center=(x, 0, 0.85), material="Wood"))
    return [join(parts, "Bridge_Wood")]


@asset("Architecture")
def build_Bridge_Naga():
    """Stone bridge 10 m x 3.2 m with naga rails; pivot at its centre (Stage 2 rotating bridge)."""
    parts = [box("deck", (3.2, 10.0, 0.5), center=(0, 0, -0.25), material="Stone"),
             box("under", (2.6, 9.6, 0.6), center=(0, 0, -0.75), material="StoneDark")]
    for sx in (-1, 1):
        pts = [(sx * 1.45, 4.9 - i * 0.7, 0.45 + 0.1 * math.sin(i)) for i in range(15)]
        parts.append(tube("rail", pts, 0.16, sides=7, material="Naga"))
        for i in range(0, 15, 4):
            x, y, z = pts[i]
            parts.append(box("post", (0.22, 0.22, z), center=(x, y, z / 2), material="StoneDark"))
    return [join(parts, "Bridge_Naga")]


@asset("Architecture")
def build_Floodgate():
    """Stone frame (opening 4.4 x 3.4 m) with a separate wooden panel that slides up."""
    frame = []
    for x in (-2.7, 2.7):
        frame.append(box("pillar", (1.0, 1.2, 7.0), center=(x, 0, 3.5), material="StoneDark"))
        cap = lathe("cap", [(0.6, 7.0), (0.5, 7.4), (0.2, 7.8), (0, 8.1)], n=8, material="Gold")
        transform(cap, loc=(x, 0, 0))
        frame.append(cap)
    frame.append(box("top", (6.4, 1.2, 0.6), center=(0, 0, 7.0), material="Stone"))
    fr = join(frame, "Floodgate_Frame")
    panel = [box("panel", (4.4, 0.32, 3.4), center=(0, 0, 1.7), material="Wood")]
    for z in (0.5, 1.7, 2.9):
        panel.append(box("strap", (4.45, 0.36, 0.16), center=(0, 0, z), material="Bronze"))
    emblem = lathe("emblem", [(0, 0.06), (0.45, 0.06), (0.5, 0.0), (0, 0.0)], n=12, material="Gold")
    transform(emblem, rot=(90, 0, 0), loc=(0, -0.17, 1.7))
    panel.append(emblem)
    return [fr, join(panel, "Floodgate_Panel")]


@asset("Environment")
def build_Pier_Wood():
    """Wooden pier deck 4 x 6 m, top at Z=0, posts going down into the water."""
    parts = []
    for i in range(14):
        parts.append(box("plank", (4.0, 0.4, 0.12), center=(0, -2.9 + i * 0.445, -0.06), material="Wood"))
    for x in (-1.8, 1.8):
        for y in (-2.7, 0, 2.7):
            parts.append(cyl("post", 0.13, 2.6, n=8, z0=-2.4, material="WoodDark"))
            transform(parts[-1], loc=(x, y, 0))
    return [join(parts, "Pier_Wood")]


@asset("Environment")
def build_StepStone():
    """Round stepping stone, radius 1.3 m, flat top at Z=0, rocky sides to -1.2 m."""
    o = lathe("StepStone", [(0, -1.2), (1.0, -1.2), (1.35, -0.6), (1.3, -0.08), (1.2, 0.0), (0, 0.0)], n=14,
              material="Rock")
    lib.displace_noise(o, 0.08, 2.0, seed=4, only_below=-0.1)
    faces_by(o, lambda c, n: n.z > 0.9, "StoneGrey")
    return [flat(o)]


def island(name, r, depth, seed):
    """Floating island: flat grass top (Z=0), grassy rim, rocky underside cone with noise."""
    prof = [(0, 0.0), (r * 0.94, 0.0), (r, -0.25), (r * 0.97, -0.7), (r * 0.8, -depth * 0.3),
            (r * 0.55, -depth * 0.6), (r * 0.28, -depth * 0.85), (0, -depth)]
    o = lathe(name, prof, n=max(12, int(r * 3)), material="Earth")
    lib.displace_noise(o, r * 0.06, 0.9, seed=seed, only_below=-0.6)
    flat(o)

    def chooser(c, n, _):
        if n.z > 0.9 and c.z > -0.05:
            return 0
        if c.z > -0.75:
            return 1
        return 2 if (int((c.z * 3 + c.x) * 7) % 3) else 3
    return set_materials(o, ["Grass", "GrassDark", "Earth", "Rock"], chooser)


@asset("Environment")
def build_Island_S():
    return [island("Island_S", 4.0, 5.0, 3)]


@asset("Environment")
def build_Island_M():
    return [island("Island_M", 7.0, 8.0, 5)]


@asset("Environment")
def build_Island_L():
    return [island("Island_L", 11.0, 11.0, 9)]
