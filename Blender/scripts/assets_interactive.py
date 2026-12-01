"""Mechanism pieces for PRATEEP puzzles. Front = -Y (Unity +Z).
Several assets export more than one object so Unity can hide/animate parts independently."""
import math

import bmesh
from mathutils import Vector

import lib
from lib import (box, cyl, faces_by, flat, ico, join, lathe, obj_from_bmesh, petal, prism, set_origin, torus,
                 transform, tube, uvsphere)

REGISTRY = []


def asset(category):
    def deco(fn):
        REGISTRY.append((fn.__name__[len("build_"):], category, fn))
        return fn
    return deco


@asset("Interactive")
def build_PressurePlate():
    """2.4 m stone plate, top at Z=0.12, teal inlay ring."""
    o = lathe("PressurePlate", [(0, 0.0), (1.2, 0.0), (1.2, 0.08), (1.1, 0.12), (0.95, 0.12), (0.8, 0.12),
                                (0, 0.12)], n=4, material="StoneDark", rot_offset=math.pi / 4)

    def ch(c, n, _):
        if n.z > 0.9 and c.z > 0.1:
            r = max(abs(c.x), abs(c.y))
            return 1 if 0.55 < r < 0.72 else 2
        return 0
    lib.set_materials(o, ["StoneDark", "Glow_Teal", "Stone"], ch)
    flower = lathe("flower", [(0, 0.121), (0.32, 0.121), (0.32, 0.125), (0, 0.125)], n=4, material="Gold")
    return [join([o, flower], "PressurePlate")]


@asset("Interactive")
def build_LotusSwitch():
    """Small lotus button on a round base; ring glows teal. Top at Z=0.3."""
    base = lathe("base", [(0, 0), (0.75, 0), (0.75, 0.12), (0.6, 0.2), (0, 0.2)], n=16, material="Stone")
    ring = torus("ring", 0.62, 0.04, 20, 4, "Glow_Teal", 0.18)
    bud_parts = []
    for i in range(6):
        p = petal("p", length=0.38, width=0.24, cup=0.3, curl=0.5)
        transform(p, rot=(0, -55, 60 * i))
        transform(p, loc=(0, 0, 0.2))
        bud_parts.append(p)
    return [join([base, ring] + bud_parts, "LotusSwitch")]


@asset("Interactive")
def build_SilaStone():
    """Pushable 1.6 m stone block with gold lotus emblems; origin at the block centre."""
    cube = box("cube", (1.6, 1.6, 1.6), material="StoneGrey", bevel=0.12)
    emblems = []
    for (axis, sign) in (("x", 1), ("x", -1), ("y", 1), ("y", -1)):
        e = lathe("emblem", [(0, 0.0), (0.42, 0.0), (0.38, 0.04), (0.2, 0.07), (0, 0.08)], n=8, material="Gold")
        faces_by(e, lambda c, n: math.hypot(c.x, c.y) < 0.18, "Glow_Teal")
        if axis == "x":
            transform(e, rot=(0, 90 * sign, 0), loc=(0.8 * sign, 0, 0))
        else:
            transform(e, rot=(-90 * sign, 0, 0), loc=(0, 0.8 * sign, 0))
        emblems.append(e)
    return [join([cube] + emblems, "SilaStone")]


@asset("Interactive")
def build_SacredFlame():
    """Flame crystal (slot Flame_Sacred) above a small gold lotus cup; centred on the origin."""
    flame = lathe("flame", [(0, -0.3), (0.2, -0.18), (0.26, 0.0), (0.18, 0.25), (0.08, 0.45), (0, 0.62)], n=7,
                  material="Flame_Sacred")
    cup = []
    for i in range(6):
        p = petal("p", length=0.28, width=0.16, cup=0.2, curl=0.35, tip_material="Gold", base_material="Gold")
        transform(p, rot=(0, -40, 60 * i), loc=(0, 0, -0.42))
        cup.append(p)
    return [join([flame] + cup, "SacredFlame")]


@asset("Interactive")
def build_CheckpointLamp():
    """Stone lamp post (pedestal + golden lotus bowl). Its flame is a separate object (lit state)."""
    post = lathe("post", [(0, 0), (0.45, 0), (0.45, 0.15), (0.3, 0.25), (0.22, 0.3), (0.2, 0.9), (0.3, 1.0),
                          (0.42, 1.05), (0, 1.05)], n=8, material="Stone")
    bowl = lathe("bowl", [(0, 1.05), (0.12, 1.06), (0.32, 1.18), (0.38, 1.3), (0.3, 1.27), (0, 1.15)], n=12,
                 material="Gold")
    lamp = join([post, bowl], "CheckpointLamp_Base")
    flame = lathe("CheckpointLamp_Flame", [(0, 1.2), (0.11, 1.3), (0.1, 1.45), (0.05, 1.6), (0, 1.72)], n=8,
                  material="Glow_Warm")
    return [lamp, flame]


@asset("Interactive")
def build_PrateepAltar():
    """Goal altar: three stepped tiers and a golden lamp bowl (cradle) whose inner floor sits at Z=1.55."""
    tiers = [box("t1", (3.4, 3.4, 0.4), center=(0, 0, 0.2), material="StoneDark"),
             box("t2", (2.7, 2.7, 0.4), center=(0, 0, 0.6), material="Stone"),
             box("t3", (2.0, 2.0, 0.4), center=(0, 0, 1.0), material="White")]
    for z, w in ((0.42, 3.42), (0.82, 2.72), (1.22, 2.02)):
        tiers.append(box("trim", (w, w, 0.06), center=(0, 0, z), material="Gold"))
    bowl = lathe("bowl", [(0, 1.2), (0.6, 1.22), (1.05, 1.5), (1.25, 1.95), (1.15, 2.05), (0.95, 1.75),
                          (0.65, 1.58), (0, 1.55)], n=20, material="Gold")
    petals = []
    for i in range(12):
        p = petal("p", length=0.5, width=0.3, cup=0.2, curl=0.4, tip_material="Gold", base_material="GoldDark")
        transform(p, rot=(0, -35, 30 * i), loc=(0.95 * math.cos(math.radians(30 * i)),
                                               0.95 * math.sin(math.radians(30 * i)), 1.55))
        petals.append(p)
    return [join(tiers + [bowl] + petals, "PrateepAltar")]


def hull_section(y, half_w, depth, deck_z, n=6):
    """Half-ellipse hull cross-section points (x, z) for a given station."""
    pts = []
    for i in range(n + 1):
        a = math.pi * i / n
        pts.append((half_w * math.cos(a), deck_z - depth * math.sin(a)))
    return pts


@asset("Interactive")
def build_RoyalBarge():
    """Suphannahong-style royal barge, 16 m along Y, bow (swan head) at -Y.
    Deck top at Z=0.7 between low rails, with boarding gaps on both sides at both ends."""
    bm = bmesh.new()
    stations = []
    L = 16.0
    count = 17
    for i in range(count):
        t = i / (count - 1)
        y = L / 2 - t * L
        taper = math.sin(math.pi * (0.06 + 0.88 * t)) ** 0.6
        half_w = 1.5 * taper + 0.08
        depth = 0.9 * taper + 0.1
        rise = 0.9 * (max(0.0, 0.15 - t) / 0.15) ** 2 + 1.1 * (max(0.0, t - 0.85) / 0.15) ** 2
        ring = [bm.verts.new((x, y, z + rise)) for x, z in hull_section(y, half_w, depth, 0.7)]
        stations.append(ring)
    for a, b in zip(stations, stations[1:]):
        for k in range(len(a) - 1):
            bm.faces.new((a[k], a[k + 1], b[k + 1], b[k]))
        bm.faces.new((a[0], b[0], b[-1], a[-1]))  # deck strip (quad between first and last point)
    bm.faces.new(list(reversed(stations[0])))
    bm.faces.new(stations[-1])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    lib.uv_box(bm, 0.5)
    hull = obj_from_bmesh("hull", bm, "RedLacquer")
    faces_by(hull, lambda c, n: n.z > 0.95, "Wood")
    faces_by(hull, lambda c, n: n.z < 0.95 and c.z > 0.35, "Gold")
    # flat walkable deck plate (top 0.72) and rails
    parts = [hull, box("deck", (2.3, 11.0, 0.1), center=(0, 0, 0.67), material="Wood")]
    for sx in (-1, 1):
        for (y0, y1) in ((4.4, 2.4), (0.9, -0.9), (-2.4, -4.4)):
            parts.append(box("rail", (0.12, y0 - y1, 0.5), center=(sx * 1.2, (y0 + y1) / 2, 0.97), material="Gold"))
    for y in (5.4, -5.4):
        parts.append(box("endrail", (2.5, 0.12, 0.5), center=(0, y, 0.97), material="Gold"))
    # swan neck and head at the bow (-Y)
    neck = tube("neck", [(0, -7.2, 1.7), (0, -7.7, 2.6), (0, -7.4, 3.6), (0, -7.9, 4.4), (0, -8.4, 4.6)],
                [0.38, 0.3, 0.26, 0.2, 0.16], sides=9, material="Gold")
    head = ico("head", 0.32, 2, "Gold", squash=(0.8, 1.4, 0.9))
    transform(head, loc=(0, -8.55, 4.7))
    beak = lathe("beak", [(0.12, 0), (0.0, 0.45)], n=6, material="RedLacquer")
    transform(beak, rot=(90, 0, 0), loc=(0, -8.85, 4.65))
    crest = petal("crest", length=0.9, width=0.3, cup=0.1, curl=0.4, tip_material="Gold", base_material="Gold")
    transform(crest, rot=(0, -70, -90), loc=(0, -8.4, 4.9))
    tail = tube("tail", [(0, 7.6, 1.7), (0, 8.1, 2.6), (0, 7.8, 3.3)], [0.3, 0.2, 0.08], sides=7, material="Gold")
    # small pavilion (busabok) at the stern, behind the riding area
    pav = [box("pv_base", (1.6, 1.4, 0.2), center=(0, 6.2, 0.85), material="RedLacquer")]
    for x in (-0.65, 0.65):
        for y in (5.7, 6.7):
            pav.append(cyl("pv_col", 0.06, 1.4, n=6, z0=0.95, material="Gold"))
            transform(pav[-1], loc=(x, y, 0))
    pav.append(lathe("pv_roof", [(1.0, 2.35), (0.6, 2.7), (0.3, 3.0), (0.1, 3.4), (0, 3.7)], n=4,
                     material="Gold", rot_offset=math.pi / 4))
    transform(pav[-1], loc=(0, 6.2, 0))
    return [join(parts + [neck, head, beak, crest, tail] + pav, "RoyalBarge")]


@asset("Interactive")
def build_NagaWell():
    """Sunken well with a rollable bevelled rim (top 0.25 m) and a violet glow disc inside."""
    rim = lathe("rim", [(1.0, -0.6), (1.0, 0.18), (1.12, 0.25), (1.45, 0.25), (1.75, 0.0), (1.75, -0.3)], n=24,
                material="Stone", cap_bottom=False, cap_top=False)
    faces_by(rim, lambda c, n: n.z > 0.5, "StoneDark")
    glow = lathe("glow", [(0, 0.02), (1.0, 0.02), (1.0, 0.04), (0, 0.04)], n=24, material="Glow_Violet")
    coil = []
    for i in range(36):
        a = math.tau * i / 36
        coil.append((1.3 * math.cos(a), 1.3 * math.sin(a), 0.3 + 0.06 * math.sin(a * 3)))
    body = tube("coil", coil[:32], 0.12, sides=6, material="Naga")
    head = ico("head", 0.2, 1, "Naga", squash=(0.8, 1.3, 0.8))
    transform(head, loc=coil[31])
    return [join([rim, glow, body, head], "NagaWell")]


@asset("Interactive")
def build_WaterClock():
    """Kala water clock: glass column (r 1.0, 4 m) on a stone base with gold bands and water inside.
    Kala (half coconut shell) is a separate asset."""
    base = lathe("base", [(0, 0), (1.5, 0), (1.5, 0.4), (1.25, 0.55), (0, 0.55)], n=20, material="StoneDark")
    glass = lathe("glass", [(1.0, 0.55), (1.0, 4.55)], n=24, material="Glass", cap_bottom=False, cap_top=False)
    water = lathe("water", [(0, 0.56), (0.94, 0.56), (0.94, 4.0), (0, 4.0)], n=24, material="Water")
    bands = [torus("band", 1.04, 0.07, 24, 5, "Gold", z) for z in (0.6, 2.55, 4.5)]
    lid = lathe("lid", [(1.15, 4.55), (1.15, 4.7), (0.6, 5.0), (0.2, 5.3), (0, 5.6)], n=12, material="Gold")
    marks = [box("mark", (0.04, 0.02, 0.18), center=(0, -1.02, 1.0 + 0.6 * i), material="Ink") for i in range(6)]
    return [join([base, glass, water, lid] + bands + marks, "WaterClock")]


@asset("Interactive")
def build_Kala():
    """Half coconut shell (กะลา) bowl, r 0.4; origin at its centre."""
    o = lathe("Kala", [(0, -0.2), (0.25, -0.18), (0.38, -0.05), (0.4, 0.06), (0.36, 0.06), (0.33, -0.03),
                       (0.2, -0.13), (0, -0.15)], n=14, material="Coconut", smooth=True)
    return [o]


@asset("Interactive")
def build_CounterweightTower():
    """Open golden tower (2.6 m square, 10 m) holding the Golden Bell on three removable shelves.
    Exports: CounterweightTower (frame), Tower_Shelf (one shelf, instanced 3x in Unity), GoldenBell,
    BellAltar (landing plate)."""
    frame = []
    for x in (-1.3, 1.3):
        for y in (-1.3, 1.3):
            frame.append(box("pillar", (0.3, 0.3, 9.4), center=(x, y, 4.7), material="Gold"))
    for z in (0.15, 9.3):
        frame.append(box("ring_x1", (2.9, 0.3, 0.3), center=(0, -1.3, z), material="GoldDark"))
        frame.append(box("ring_x2", (2.9, 0.3, 0.3), center=(0, 1.3, z), material="GoldDark"))
        frame.append(box("ring_y1", (0.3, 2.9, 0.3), center=(-1.3, 0, z), material="GoldDark"))
        frame.append(box("ring_y2", (0.3, 2.9, 0.3), center=(1.3, 0, z), material="GoldDark"))
    roof = lathe("roof", [(2.1, 9.45), (1.6, 10.0), (1.0, 10.6), (0.6, 11.2), (0.2, 12.2), (0, 13.0)], n=4,
                 material="RoofOrange", rot_offset=math.pi / 4)
    faces_by(roof, lambda c, n: c.z > 11.0, "Gold")
    tower = join(frame + [roof], "CounterweightTower")
    shelf = box("Tower_Shelf", (2.3, 2.3, 0.18), material="StoneNight")
    trim = box("trim", (2.34, 2.34, 0.05), center=(0, 0, 0.1), material="Glow_Gold")
    shelf = join([shelf, trim], "Tower_Shelf")
    bell = lathe("GoldenBell", [(0, 0.0), (0.85, 0.0), (0.82, 0.12), (0.62, 0.4), (0.55, 0.85), (0.42, 1.12),
                               (0.2, 1.25), (0.12, 1.45), (0.0, 1.6)], n=18, material="Gold", smooth=True)
    altar = lathe("BellAltar", [(0, 0), (1.15, 0), (1.15, 0.35), (1.0, 0.4), (0, 0.4)], n=4, material="StoneDark",
                  rot_offset=math.pi / 4)
    faces_by(altar, lambda c, n: n.z > 0.9, "Glow_Gold")
    # each part keeps its pivot at its own centre/base; laid out side by side (Unity repositions them)
    shelf.location.x, bell.location.x, altar.location.x = 4.0, 6.5, 9.0
    return [tower, shelf, bell, altar]


@asset("Interactive")
def build_WindVent():
    """Garuda wind vent: round grate (top at Z=0) with a stylised wing emblem."""
    rim = lathe("rim", [(0, -0.2), (1.4, -0.2), (1.4, 0.0), (1.2, 0.0), (1.2, -0.05), (0, -0.05)], n=24,
                material="StoneDark")
    slats = []
    for i in range(12):
        s = box("slat", (1.15, 0.07, 0.08), center=(0.58, 0, -0.04), material="Gold")
        transform(s, rot=(0, 0, 30 * i))
        slats.append(s)
    wings = []
    for sx in (-1, 1):
        w = petal("wing", length=0.7, width=0.32, cup=0.05, curl=0.0, tip_material="Glow_Teal",
                  base_material="Gold", thickness=0.03)
        transform(w, rot=(0, 0, 90 - sx * 90 + sx * 20), loc=(0, 0, -0.01))
        wings.append(w)
    return [join([rim] + slats + wings, "WindVent")]


@asset("Interactive")
def build_MuralFrame():
    """Framed mural panel 3.2 x 1.6 m facing -Y; picture slot = MuralCanvas (generated texture)."""
    bm = bmesh.new()
    verts = [bm.verts.new(v) for v in ((-1.6, -0.06, 1.0), (1.6, -0.06, 1.0), (1.6, -0.06, 2.6), (-1.6, -0.06, 2.6))]
    f = bm.faces.new(verts)
    uv = bm.loops.layers.uv.new("UVMap")
    for loop, coord in zip(f.loops, ((1, 0), (0, 0), (0, 1), (1, 1))):
        loop[uv].uv = coord
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    if f.normal.y > 0:
        bmesh.ops.reverse_faces(bm, faces=[f])
    canvas = obj_from_bmesh("canvas", bm, "MuralCanvas")
    frame = [box("ft", (3.5, 0.16, 0.16), center=(0, 0, 2.68), material="Gold"),
             box("fb", (3.5, 0.16, 0.16), center=(0, 0, 0.92), material="Gold"),
             box("fl", (0.16, 0.16, 1.9), center=(-1.68, 0, 1.8), material="Gold"),
             box("fr", (0.16, 0.16, 1.9), center=(1.68, 0, 1.8), material="Gold"),
             box("back", (3.3, 0.08, 1.7), center=(0, 0.04, 1.8), material="RedLacquer")]
    for x in (-1.2, 1.2):
        frame.append(box("leg", (0.16, 0.16, 1.0), center=(x, 0.0, 0.5), material="WoodDark"))
    return [join([canvas] + frame, "MuralFrame")]


@asset("Interactive")
def build_LanternStone():
    """Seer stone (Path of Faith): round platform (top Z=0.2) with a lotus lantern post at the back (+Y)."""
    plat = lathe("plat", [(0, 0), (1.6, 0), (1.6, 0.12), (1.45, 0.2), (0, 0.2)], n=20, material="StoneNight")
    faces_by(plat, lambda c, n: n.z > 0.9 and 0.9 < math.hypot(c.x, c.y) < 1.1, "Glow_Teal")
    ring = torus("ring", 1.0, 0.03, 32, 4, "Glow_Teal", 0.205)
    post = lathe("post", [(0.18, 0.2), (0.14, 1.6), (0.3, 1.75), (0.0, 1.75)], n=8, material="Stone")
    transform(post, loc=(0, 1.25, 0))
    lamp = lathe("lamp", [(0, 1.75), (0.22, 1.85), (0.28, 2.05), (0.18, 2.25), (0, 2.35)], n=8, material="LanternPaper")
    transform(lamp, loc=(0, 1.25, 0))
    return [join([plat, ring, post, lamp], "LanternStone")]


@asset("Interactive")
def build_FlamePedestal():
    """Pedestal whose gold lotus cup holds a collected sacred flame (flame added in Unity)."""
    col = lathe("col", [(0, 0), (0.55, 0), (0.55, 0.2), (0.32, 0.3), (0.26, 1.2), (0.42, 1.3), (0, 1.3)], n=8,
                material="StoneNight")
    cup = []
    for i in range(8):
        p = petal("p", length=0.4, width=0.22, cup=0.2, curl=0.4, tip_material="Gold", base_material="GoldDark")
        transform(p, rot=(0, -40, 45 * i), loc=(0, 0, 1.3))
        cup.append(p)
    return [join([col] + cup, "FlamePedestal")]


@asset("Interactive")
def build_Seal_Emblem():
    """Lotus seal emblem (r 0.5) facing -Y; slot 'Glow_White' tinted per seal in Unity."""
    disc = lathe("disc", [(0, 0), (0.5, 0), (0.5, 0.05), (0, 0.05)], n=16, material="Gold")
    petals = []
    for i in range(8):
        p = petal("p", length=0.36, width=0.2, cup=0.1, curl=0.1, tip_material="Glow_White", base_material="Glow_White",
                  thickness=0.02)
        transform(p, rot=(0, 0, 45 * i), loc=(0, 0, 0.06))
        petals.append(p)
    o = join([disc] + petals, "Seal_Emblem")
    transform(o, rot=(90, 0, 0))
    return [o]


@asset("Interactive")
def build_Fireball():
    """Naga fireball (บั้งไฟพญานาค): lava core (slot NagaFire, scrolled by the class ScrollingUVs) in a flame shell."""
    core = uvsphere("core", 0.42, 16, 10, "NagaFire")
    shell = ico("shell", 0.6, 1, "Glow_Red", jitter=0.12, seed=4)
    flat(shell)
    tail = lathe("tail", [(0.45, -0.1), (0.3, -0.5), (0.12, -0.9), (0, -1.2)], n=8, material="Glow_Red")
    return [join([core, shell, tail], "Fireball")]


@asset("Interactive")
def build_LampChimney():
    """Glass chimney that encloses the Prateep altar bowl (the orb is enshrined inside after the goal)."""
    glass = lathe("glass", [(1.28, 1.95), (1.25, 2.6), (1.0, 3.2), (0.6, 3.55), (0.3, 3.7), (0, 3.72)], n=24,
                  material="Glass", cap_bottom=False, smooth=True)
    crown = torus("crown", 0.32, 0.06, 16, 5, "Gold", 3.7)
    finial = lathe("finial", [(0.12, 3.72), (0.08, 4.0), (0, 4.3)], n=8, material="Gold")
    return [join([glass, crown, finial], "LampChimney")]
