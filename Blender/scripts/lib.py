"""PRATEEP — Blender asset library helpers (Blender 5.x, run headless).

Conventions shared with Unity:
  * metres, Blender Z up. The FBX exporter maps Blender -Y (model "front")
    to Unity +Z, and Blender +Z to Unity +Y.
  * walkable pieces have their top surface at Z = 0; props have their base
    at Z = 0; floating pickups are centred on the origin.
  * material slots are named after entries in palette.json; Unity remaps
    each slot to the URP material of the same name.
"""
import json
import math
import os
import random

import bmesh
import bpy
from mathutils import Matrix, Vector

PALETTE = {}
TAU = math.tau


# --------------------------------------------------------------------------- palette / materials
def load_palette(path):
    with open(path, encoding="utf-8") as fh:
        for m in json.load(fh)["materials"]:
            PALETTE[m["name"]] = m


def _lin(c):
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def rgba(hex_color, alpha=1.0):
    h = hex_color.lstrip("#")
    r, g, b = (int(h[i:i + 2], 16) / 255.0 for i in (0, 2, 4))
    return (_lin(r), _lin(g), _lin(b), alpha)


def mat(name):
    """Get or create the palette material `name` (Principled BSDF)."""
    m = bpy.data.materials.get(name)
    if m is not None:
        return m
    spec = PALETTE.get(name)
    if spec is None:
        raise KeyError("material not in palette: " + name)
    m = bpy.data.materials.new(name)
    try:
        m.use_nodes = True
    except Exception:
        pass
    bsdf = m.node_tree.nodes.get("Principled BSDF")
    alpha = spec.get("alpha", 1.0)
    bsdf.inputs["Base Color"].default_value = rgba(spec["color"])
    bsdf.inputs["Metallic"].default_value = spec.get("metal", 0.0)
    bsdf.inputs["Roughness"].default_value = 1.0 - spec.get("smooth", 0.3)
    if "emit" in spec:
        bsdf.inputs["Emission Color"].default_value = rgba(spec["emit"])
        bsdf.inputs["Emission Strength"].default_value = spec.get("emitStrength", 1.0)
    if alpha < 1.0:
        bsdf.inputs["Alpha"].default_value = alpha
        for attr, value in (("surface_render_method", "BLENDED"), ("blend_method", "BLEND")):
            try:
                setattr(m, attr, value)
                break
            except Exception:
                pass
    m.diffuse_color = rgba(spec["color"], alpha)
    return m


# --------------------------------------------------------------------------- scene helpers
def reset_scene():
    for obj in list(bpy.data.objects):
        bpy.data.objects.remove(obj, do_unlink=True)
    for coll in list(bpy.data.collections):
        bpy.data.collections.remove(coll)
    for block in (bpy.data.meshes, bpy.data.cameras, bpy.data.lights):
        for item in list(block):
            block.remove(item)


_active_collection = None


def begin_asset(name):
    """Start a new collection; objects created afterwards go into it."""
    global _active_collection
    coll = bpy.data.collections.new(name)
    bpy.context.scene.collection.children.link(coll)
    _active_collection = coll
    return coll


def link(obj):
    (_active_collection or bpy.context.scene.collection).objects.link(obj)
    return obj


def obj_from_bmesh(name, bm, material=None, smooth=False):
    me = bpy.data.meshes.new(name)
    if not bm.loops.layers.uv:
        bm.loops.layers.uv.new("UVMap")
    bm.normal_update()
    bm.to_mesh(me)
    bm.free()
    for poly in me.polygons:
        poly.use_smooth = smooth
    if material is not None:
        me.materials.append(mat(material) if isinstance(material, str) else material)
    return link(bpy.data.objects.new(name, me))


def set_materials(obj, names, chooser):
    """Assign several palette materials; chooser(face_center, face_normal, index) -> slot index."""
    me = obj.data
    me.materials.clear()
    for n in names:
        me.materials.append(mat(n))
    for i, poly in enumerate(me.polygons):
        poly.material_index = chooser(poly.center, poly.normal, i)
    return obj


def transform(obj, loc=(0, 0, 0), rot=(0, 0, 0), scale=(1, 1, 1)):
    """Bake a transform into the mesh data (object stays at identity)."""
    m = (Matrix.Translation(Vector(loc))
         @ Matrix.Rotation(math.radians(rot[2]), 4, "Z")
         @ Matrix.Rotation(math.radians(rot[1]), 4, "Y")
         @ Matrix.Rotation(math.radians(rot[0]), 4, "X")
         @ Matrix.Diagonal(Vector((*scale, 1.0))))
    obj.data.transform(m)
    obj.data.update()
    return obj


def join(parts, name):
    """Merge objects into one mesh, keeping per-face materials and smoothing."""
    mats, bm = [], bmesh.new()
    for p in parts:
        me = p.data.copy()
        me.transform(p.matrix_world)
        local = [s.material for s in p.material_slots] or [None]
        remap = []
        for m in local:
            if m not in mats:
                mats.append(m)
            remap.append(mats.index(m))
        for poly in me.polygons:
            poly.material_index = remap[min(poly.material_index, len(remap) - 1)]
        if not me.uv_layers:
            me.uv_layers.new(name="UVMap")
        bm.from_mesh(me)
        bpy.data.meshes.remove(me)
    out = bpy.data.meshes.new(name)
    bm.to_mesh(out)
    bm.free()
    for m in mats:
        out.materials.append(m)
    for p in parts:
        bpy.data.objects.remove(p, do_unlink=True)
    return link(bpy.data.objects.new(name, out))


def set_origin(obj, x=0.0, y=0.0, z=0.0):
    """Move the object's pivot to (x, y, z) in its current local space."""
    obj.data.transform(Matrix.Translation(Vector((-x, -y, -z))))
    obj.location = Vector((x, y, z)) + obj.location
    return obj


def bounds(objs):
    pts = [o.matrix_world @ Vector(c) for o in objs for c in o.bound_box]
    lo = Vector((min(p.x for p in pts), min(p.y for p in pts), min(p.z for p in pts)))
    hi = Vector((max(p.x for p in pts), max(p.y for p in pts), max(p.z for p in pts)))
    return lo, hi


def add_solidify(obj, thickness=0.02, offset=0.0):
    mod = obj.modifiers.new("Solidify", "SOLIDIFY")
    mod.thickness = thickness
    mod.offset = offset
    return obj


def apply_modifiers(obj):
    dg = bpy.context.evaluated_depsgraph_get()
    ev = obj.evaluated_get(dg)
    me = bpy.data.meshes.new_from_object(ev)
    old = obj.data
    obj.modifiers.clear()
    obj.data = me
    bpy.data.meshes.remove(old)
    return obj


# --------------------------------------------------------------------------- uv helpers
def uv_box(bm, scale=1.0):
    uv = bm.loops.layers.uv.verify()
    for f in bm.faces:
        n = f.normal
        ax = max(range(3), key=lambda i: abs(n[i]))
        for loop in f.loops:
            co = loop.vert.co
            if ax == 0:
                loop[uv].uv = (co.y * scale, co.z * scale)
            elif ax == 1:
                loop[uv].uv = (co.x * scale, co.z * scale)
            else:
                loop[uv].uv = (co.x * scale, co.y * scale)


# --------------------------------------------------------------------------- primitives (bmesh)
def box(name, size, center=(0, 0, 0), material="Stone", bevel=0.0, uv_scale=1.0):
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.scale(bm, vec=Vector(size), verts=bm.verts)
    bmesh.ops.translate(bm, vec=Vector(center), verts=bm.verts)
    if bevel > 0:
        bmesh.ops.bevel(bm, geom=list(bm.edges), offset=bevel, segments=1, affect="EDGES", profile=0.5)
    uv_box(bm, uv_scale)
    return obj_from_bmesh(name, bm, material)


def lathe(name, profile, n=24, material="Stone", smooth=False, cap_bottom=True, cap_top=True,
          rot_offset=0.0):
    """Revolve a (radius, z) profile around Z. Points with radius 0 become poles."""
    bm = bmesh.new()
    rings = []
    for (r, z) in profile:
        if r <= 1e-6:
            rings.append([bm.verts.new((0, 0, z))])
        else:
            rings.append([bm.verts.new((r * math.cos(TAU * i / n + rot_offset),
                                        r * math.sin(TAU * i / n + rot_offset), z)) for i in range(n)])
    for a, b in zip(rings, rings[1:]):
        if len(a) == 1 and len(b) == 1:
            continue
        for i in range(n):
            j = (i + 1) % n
            if len(a) == 1:
                bm.faces.new((a[0], b[i], b[j]))
            elif len(b) == 1:
                bm.faces.new((a[i], b[0], a[j]))
            else:
                bm.faces.new((a[i], b[i], b[j], a[j]))
    if cap_bottom and len(rings[0]) > 1:
        bm.faces.new(list(reversed(rings[0])))
    if cap_top and len(rings[-1]) > 1:
        bm.faces.new(rings[-1])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    uv_box(bm, 0.5)
    return obj_from_bmesh(name, bm, material, smooth)


def cyl(name, r, h, n=16, z0=0.0, material="Stone", r_top=None, smooth=False):
    rt = r if r_top is None else r_top
    return lathe(name, [(0, z0), (r, z0), (rt, z0 + h), (0, z0 + h)], n, material, smooth,
                 cap_bottom=False, cap_top=False)


def ico(name, r=1.0, subdiv=2, material="Rock", jitter=0.0, seed=1, squash=(1, 1, 1), smooth=False):
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=subdiv, radius=r)
    rnd = random.Random(seed)
    for v in bm.verts:
        k = 1.0 + rnd.uniform(-jitter, jitter)
        v.co = Vector((v.co.x * k * squash[0], v.co.y * k * squash[1], v.co.z * k * squash[2]))
    uv_box(bm, 0.5)
    return obj_from_bmesh(name, bm, material, smooth)


def uvsphere(name, r=1.0, seg=24, rings=16, material="Glass", smooth=True):
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=seg, v_segments=rings, radius=r)
    uv_box(bm, 1.0)
    return obj_from_bmesh(name, bm, material, smooth)


def torus(name, R=1.0, r=0.1, nR=24, nr=8, material="Gold", z=0.0, smooth=False):
    bm = bmesh.new()
    rings = []
    for i in range(nR):
        a = TAU * i / nR
        c, s = math.cos(a), math.sin(a)
        ring = []
        for j in range(nr):
            b = TAU * j / nr
            rr = R + r * math.cos(b)
            ring.append(bm.verts.new((rr * c, rr * s, z + r * math.sin(b))))
        rings.append(ring)
    for i in range(nR):
        a, b = rings[i], rings[(i + 1) % nR]
        for j in range(nr):
            k = (j + 1) % nr
            bm.faces.new((a[j], b[j], b[k], a[k]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    uv_box(bm, 1.0)
    return obj_from_bmesh(name, bm, material, smooth)


def prism(name, outline, z0, z1, material="Stone", uv_scale=1.0):
    """Extrude a 2D outline (counter-clockwise, may be concave) between z0 and z1."""
    bm = bmesh.new()
    bottom = [bm.verts.new((x, y, z0)) for x, y in outline]
    top = [bm.verts.new((x, y, z1)) for x, y in outline]
    n = len(outline)
    for i in range(n):
        j = (i + 1) % n
        bm.faces.new((bottom[i], bottom[j], top[j], top[i]))
    fb = bm.faces.new(list(reversed(bottom)))
    ft = bm.faces.new(top)
    bmesh.ops.triangulate(bm, faces=[fb, ft], quad_method="BEAUTY", ngon_method="EAR_CLIP")
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    uv_box(bm, uv_scale)
    return obj_from_bmesh(name, bm, material)


def tube(name, points, radii, sides=8, material="Naga", smooth=False, cap=True):
    """Sweep a circle along a polyline; radii is a float or a per-point list."""
    pts = [Vector(p) for p in points]
    if isinstance(radii, (int, float)):
        radii = [radii] * len(pts)
    bm = bmesh.new()
    rings = []
    tangent = (pts[1] - pts[0]).normalized()
    ref = Vector((0, 0, 1)) if abs(tangent.z) < 0.9 else Vector((1, 0, 0))
    normal = tangent.cross(ref).normalized()
    for i, p in enumerate(pts):
        if i < len(pts) - 1:
            t_new = (pts[i + 1] - p).normalized()
        else:
            t_new = (p - pts[i - 1]).normalized()
        if i > 0:
            t_mid = (tangent + t_new).normalized() if (tangent + t_new).length > 1e-6 else t_new
        else:
            t_mid = t_new
        # parallel transport of the frame
        axis = tangent.cross(t_mid)
        if axis.length > 1e-6:
            ang = tangent.angle(t_mid)
            normal = (Matrix.Rotation(ang, 3, axis.normalized()) @ normal).normalized()
        tangent = t_mid
        binormal = tangent.cross(normal).normalized()
        r = radii[i]
        rings.append([bm.verts.new(p + r * (math.cos(TAU * k / sides) * normal
                                            + math.sin(TAU * k / sides) * binormal))
                      for k in range(sides)])
    for a, b in zip(rings, rings[1:]):
        for k in range(sides):
            m = (k + 1) % sides
            bm.faces.new((a[k], a[m], b[m], b[k]))
    if cap:
        bm.faces.new(list(reversed(rings[0])))
        bm.faces.new(rings[-1])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    uv_box(bm, 1.0)
    return obj_from_bmesh(name, bm, material, smooth)


def petal(name, length=0.6, width=0.3, cup=0.35, curl=0.25, nu=7, nv=5,
          tip_material="LotusPink", base_material="LotusWhite", tip_from=0.55, thickness=0.02):
    """A pointed, cupped petal lying along +X from the origin (base) with its face up (+Z)."""
    bm = bmesh.new()
    grid = []
    for iu in range(nu):
        u = iu / nu
        w = width * (math.sin(math.pi * max(u, 0.04)) ** 0.75) * (1.0 - 0.25 * u)
        row = []
        for iv in range(nv + 1):
            v = -1.0 + 2.0 * iv / nv
            row.append(bm.verts.new((length * u, v * w * 0.5,
                                     cup * (v * v) * w + curl * length * u * u)))
        grid.append(row)
    tip = bm.verts.new((length, 0.0, curl * length))
    for iu in range(nu - 1):
        for iv in range(nv):
            bm.faces.new((grid[iu][iv], grid[iu][iv + 1], grid[iu + 1][iv + 1], grid[iu + 1][iv]))
    for iv in range(nv):
        bm.faces.new((grid[nu - 1][iv], grid[nu - 1][iv + 1], tip))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    # make the petal's inner face point up (+Z) so solidify/culling behave predictably
    if sum(f.normal.z for f in bm.faces) < 0:
        bmesh.ops.reverse_faces(bm, faces=bm.faces)
    obj = obj_from_bmesh(name, bm, None, smooth=True)
    obj.data.materials.append(mat(base_material))
    obj.data.materials.append(mat(tip_material))
    for poly in obj.data.polygons:
        u = poly.center.x / length
        poly.material_index = 1 if u >= tip_from else 0
    if thickness > 0:
        add_solidify(obj, thickness, 0.0)
        apply_modifiers(obj)
    return obj


def displace_noise(obj, amount=0.2, scale=1.5, seed=0, axis_mask=(1, 1, 1), only_below=None):
    """Cheap value-noise displacement along vertex normals (deterministic)."""
    rnd = random.Random(seed)
    phase = [rnd.uniform(0, 100) for _ in range(9)]
    me = obj.data
    for v in me.vertices:
        if only_below is not None and v.co.z > only_below:
            continue
        p = v.co * scale
        n = (math.sin(p.x + phase[0]) * math.cos(p.y * 1.3 + phase[1])
             + 0.5 * math.sin(p.y * 2.1 + phase[2]) * math.cos(p.z * 1.7 + phase[3])
             + 0.25 * math.sin(p.z * 3.7 + phase[4] + p.x * 2.3))
        d = v.normal * (n * amount)
        v.co += Vector((d.x * axis_mask[0], d.y * axis_mask[1], d.z * axis_mask[2]))
    me.update()
    return obj


def faces_by(obj, predicate, material_name):
    """Put faces matching predicate(center, normal) onto palette material (adds slot if needed)."""
    m = mat(material_name)
    me = obj.data
    if m.name not in [x.name for x in me.materials if x]:
        me.materials.append(m)
    idx = [x.name if x else "" for x in me.materials].index(m.name)
    for poly in me.polygons:
        if predicate(poly.center, poly.normal):
            poly.material_index = idx
    return obj


def flat(obj):
    for poly in obj.data.polygons:
        poly.use_smooth = False
    return obj


def smooth_shade(obj):
    for poly in obj.data.polygons:
        poly.use_smooth = True
    return obj


def radial(make, count, radius=0.0, z=0.0, phase=0.0, name="radial"):
    """Call make(i) -> object (built at origin facing +X) and copy it around Z."""
    parts = []
    for i in range(count):
        o = make(i)
        a = phase + 360.0 * i / count
        transform(o, loc=(radius * math.cos(math.radians(a)), radius * math.sin(math.radians(a)), z),
                  rot=(0, 0, a))
        parts.append(o)
    return join(parts, name)


# --------------------------------------------------------------------------- export & preview
def export_fbx(objs, path):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    bpy.ops.object.select_all(action="DESELECT")
    for o in objs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    bpy.ops.export_scene.fbx(
        filepath=path, use_selection=True, object_types={"MESH", "EMPTY"},
        apply_unit_scale=True, apply_scale_options="FBX_SCALE_ALL",
        axis_forward="-Z", axis_up="Y", bake_space_transform=True,
        use_mesh_modifiers=True, mesh_smooth_type="FACE", add_leaf_bones=False,
        use_tspace=False, embed_textures=False, path_mode="STRIP", bake_anim=False)


def _engine():
    items = bpy.types.RenderSettings.bl_rna.properties["engine"].enum_items.keys()
    for e in ("BLENDER_EEVEE", "BLENDER_EEVEE_NEXT", "BLENDER_WORKBENCH"):
        if e in items:
            return e
    return items[0]


def setup_preview_scene():
    scene = bpy.context.scene
    scene.render.engine = _engine()
    scene.render.resolution_x = 640
    scene.render.resolution_y = 640
    scene.render.film_transparent = True
    try:
        scene.eevee.taa_render_samples = 32
    except Exception:
        pass
    world = scene.world or bpy.data.worlds.new("World")
    scene.world = world
    try:
        world.use_nodes = True
    except Exception:
        pass
    bg = world.node_tree.nodes.get("Background")
    if bg:
        bg.inputs[0].default_value = rgba("#C9D6E8")
        bg.inputs[1].default_value = 0.9
    sun = bpy.data.lights.new("PreviewSun", "SUN")
    sun.energy = 3.2
    sun.angle = math.radians(8)
    sun_obj = bpy.data.objects.new("PreviewSun", sun)
    sun_obj.rotation_euler = (math.radians(50), math.radians(10), math.radians(-35))
    scene.collection.objects.link(sun_obj)
    fill = bpy.data.lights.new("PreviewFill", "SUN")
    fill.energy = 0.9
    fill_obj = bpy.data.objects.new("PreviewFill", fill)
    fill_obj.rotation_euler = (math.radians(70), 0, math.radians(150))
    scene.collection.objects.link(fill_obj)
    cam = bpy.data.cameras.new("PreviewCam")
    cam.lens = 60
    cam_obj = bpy.data.objects.new("PreviewCam", cam)
    scene.collection.objects.link(cam_obj)
    scene.camera = cam_obj
    return cam_obj


def render_preview(objs, path, cam_obj, direction=(-0.85, -1.25, 0.75)):
    """Frame objs from the front-left-above (front = -Y) and render a transparent PNG."""
    os.makedirs(os.path.dirname(path), exist_ok=True)
    scene = bpy.context.scene
    keep = {o.name for o in objs}
    hidden = []
    for o in scene.objects:
        if o.type == "MESH" and o.name not in keep and not o.hide_render:
            o.hide_render = True
            hidden.append(o)
    lo, hi = bounds(objs)
    center = (lo + hi) * 0.5
    radius = max((hi - lo).length * 0.5, 0.2)
    fov = cam_obj.data.angle
    dist = radius / math.sin(fov * 0.5) * 1.05
    d = Vector(direction).normalized()
    cam_obj.location = center + d * dist
    cam_obj.rotation_euler = (-d).to_track_quat("-Z", "Y").to_euler()
    cam_obj.data.clip_end = dist * 4 + 100
    scene.render.filepath = path
    bpy.ops.render.render(write_still=True)
    for o in hidden:
        o.hide_render = False
