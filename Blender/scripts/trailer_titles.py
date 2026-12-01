"""PRATEEP trailer — title scenes, built from the game's own Blender asset functions.

blender --background --factory-startup --python trailer_titles.py
Saves Trailer/scenes/Titles.blend with one 30 fps timeline and three cameras:
  Cam_Orb   the orb ignites in darkness (prologue "one light remains")
  Cam_Logo  3D gold "PRATEEP" + "LIGHT OF HIMMAPAN", light sweep, gold dust (the gong hit is frame 1)
  Cam_End   the same set framed higher for the end card (credits are VSE text over it)
"""
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import numpy as np  # noqa: E402

import bpy  # noqa: E402
from mathutils import Matrix, Vector  # noqa: E402

import lib  # noqa: E402
import trailer_common as C  # noqa: E402
import trailer_fx as FX  # noqa: E402
import trailer_materials as M  # noqa: E402

ORB_SET = Vector((0, 0, 0))
LOGO_SET = Vector((100, 0, 0))
END_FRAMES = 300


def build_asset(module, name, at, rot_z=0.0, scale=1.0):
    mod = __import__(module)
    fn = dict((n, f) for n, _, f in mod.REGISTRY)[name]
    lib.begin_asset(name)
    objs = fn()
    m = Matrix.Translation(at) @ Matrix.Rotation(rot_z, 4, "Z") @ Matrix.Diagonal((scale, scale, scale, 1.0))
    for o in objs:
        o.matrix_world = m @ o.matrix_world
    return objs


def key(idb, path, frames_values, index=-1, interp="BEZIER"):
    for f, v in frames_values:
        if index >= 0:
            getattr(idb, path)[index] = v
            idb.keyframe_insert(path, index=index, frame=f)
        else:
            setattr(idb, path, v)
            idb.keyframe_insert(path, frame=f)


def key_socket(sock, frames_values):
    for f, v in frames_values:
        sock.default_value = v
        sock.keyframe_insert("default_value", frame=f)


def glass():
    m = M.new_material("TitleGlass")
    nb = M.NB(m.node_tree)
    b = nb.new("ShaderNodeBsdfPrincipled")
    b.inputs["Base Color"].default_value = (0.75, 0.9, 0.96, 1)
    b.inputs["Roughness"].default_value = 0.04
    b.inputs["Alpha"].default_value = 0.2
    b.inputs["Specular IOR Level"].default_value = 0.9
    return M.finish(m, nb, b, blended=True, cull=True)


def emissive(name, color, strength_keys):
    m = M.new_material(name)
    nb = M.NB(m.node_tree)
    em = nb.new("ShaderNodeEmission", Color=color)
    key_socket(em.inputs["Strength"], strength_keys)
    return M.finish(m, nb, em)


def gold_text_material():
    m = M.new_material("TitleGold")
    nb = M.NB(m.node_tree)
    b = nb.new("ShaderNodeBsdfPrincipled")
    b.inputs["Base Color"].default_value = C.hexlin("#E9B44C")
    b.inputs["Metallic"].default_value = 1.0
    b.inputs["Roughness"].default_value = 0.22
    b.inputs["Emission Color"].default_value = C.hexlin("#FFB347")
    key_socket(b.inputs["Emission Strength"], [(1, 0.0), (6, 0.9), (24, 0.12)])
    return M.finish(m, nb, b)


def text(body, size, at, extrude, mat, bevel=0.0, spacing=1.0, name=None):
    cu = bpy.data.curves.new(name or body, "FONT")
    cu.body = body
    cu.font = bpy.data.fonts.load(C.FONT, check_existing=True)
    cu.size = size
    cu.align_x = "CENTER"
    cu.align_y = "CENTER"
    cu.extrude = extrude
    cu.bevel_depth = bevel
    cu.bevel_resolution = 2
    cu.space_character = spacing
    cu.materials.append(mat)
    ob = bpy.data.objects.new(name or body, cu)
    bpy.context.scene.collection.objects.link(ob)
    ob.location = at
    ob.rotation_euler = (math.radians(90), 0, 0)  # stand up, facing -Y (toward the cameras)
    return ob


def camera(name, keys, fstop, shift_y=0.0):
    cd = bpy.data.cameras.new(name)
    cd.sensor_fit = "VERTICAL"
    cd.sensor_height = 24.0
    cd.clip_end = 400
    cd.shift_y = shift_y
    cd.dof.use_dof = True
    cd.dof.aperture_fstop = fstop
    ob = bpy.data.objects.new(name, cd)
    bpy.context.scene.collection.objects.link(ob)
    for f, loc, tgt, lens in keys:
        ob.location = loc
        ob.rotation_euler = (Vector(tgt) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
        cd.lens = lens
        cd.dof.focus_distance = (Vector(tgt) - Vector(loc)).length
        ob.keyframe_insert("location", frame=f)
        ob.keyframe_insert("rotation_euler", frame=f)
        cd.keyframe_insert("lens", frame=f)
        cd.dof.keyframe_insert("focus_distance", frame=f)
    return ob


def dust(center, radius, count, f0, f1, rng, color=(1.0, 0.86, 0.55, 1.0), rise=0.05, size=(0.01, 0.03), life=(3, 6)):
    cl = FX.Cloud()
    p = center + (rng.random((count, 3)) - 0.5) * 2 * np.asarray(radius)
    v = (rng.random((count, 3)) - 0.5) * 0.06 + np.array([0, 0, rise])
    life_s = rng.uniform(life[0], life[1], count)
    birth = rng.uniform(f0 - life[1] * C.OUT_FPS, f1, count)
    col = np.tile(np.asarray(color), (count, 1))
    cl.add(p, v, birth, life_s, rng.uniform(size[0], size[1], count), col)
    return cl


def world():
    w = bpy.data.worlds.new("TitlesWorld")
    bpy.context.scene.world = w
    try:
        w.use_nodes = True
    except Exception:
        pass
    nt = w.node_tree
    for n in list(nt.nodes):
        nt.nodes.remove(n)
    nb = M.NB(nt)
    tc = nb.new("ShaderNodeTexCoord")
    sep = nb.new("ShaderNodeSeparateXYZ")
    nb.link(nb.vmath("NORMALIZE", tc.outputs["Generated"]), sep.inputs[0])
    t = nb.math("MULTIPLY_ADD", sep.outputs["Z"], 0.5, c=0.5)
    c = nb.mix("MIX", t, C.hexlin("#07060f"), C.hexlin("#1a1438"))
    # what gold reflects: a warm horizon band under a deep blue dome (the camera never sees it)
    band = nb.new("ShaderNodeMapRange", _data_type="FLOAT", _interpolation_type="SMOOTHSTEP")
    nb.link(nb.math("ABSOLUTE", sep.outputs["Z"]), band.inputs["Value"])
    band.inputs["From Min"].default_value = 0.35
    band.inputs["From Max"].default_value = 0.0
    env = nb.mix("MIX", band.outputs["Result"], (0.05, 0.06, 0.14, 1), (1.6, 0.9, 0.45, 1))
    lp = nb.new("ShaderNodeLightPath")
    c = nb.mix("MIX", lp.outputs["Is Camera Ray"], env, c)
    bg = nb.new("ShaderNodeBackground")
    nb.link(c, bg.inputs["Color"])
    bg.inputs["Strength"].default_value = 1.0
    out = nb.new("ShaderNodeOutputWorld")
    nb.link(bg, out.inputs["Surface"])


def compositor(sc):
    ng = bpy.data.node_groups.new("TitlesLook", "CompositorNodeTree")
    sc.compositing_node_group = ng
    N, L = ng.nodes, ng.links
    ng.interface.new_socket("Image", in_out="OUTPUT", socket_type="NodeSocketColor")
    rl = N.new("CompositorNodeRLayers")
    gl = N.new("CompositorNodeGlare")
    gl.inputs["Type"].default_value = "Bloom"
    gl.inputs["Quality"].default_value = "High"
    gl.inputs["Threshold"].default_value = 0.7
    gl.inputs["Strength"].default_value = 0.9
    gl.inputs["Size"].default_value = 0.85
    L.new(rl.outputs["Image"], gl.inputs["Image"])
    out = N.new("NodeGroupOutput")
    L.new(gl.outputs["Image"], out.inputs[0])
    sc.render.use_compositing = True


def build():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.name = "Titles"
    C.set_engine(sc, samples=40)
    sc.render.fps = C.OUT_FPS
    sc.frame_start, sc.frame_end = 1, END_FRAMES
    try:
        sc.eevee.use_raytracing = True
    except Exception:
        pass
    lib.load_palette(C.PALETTE)
    world()
    compositor(sc)
    rng = np.random.default_rng(3)
    pmat = M.particle_material("PRT_Titles")

    # ---------------------------------------------------------------- set 1: the orb ignites
    ped = build_asset("assets_props", "Pedestal", ORB_SET + Vector((0, 0, -1.25)), scale=0.6)
    orb = build_asset("assets_kit", "PlayerOrb", ORB_SET)[0]
    core = emissive("TitleCore", C.hexlin("#FFB347"), [(1, 0.0), (22, 0.15), (34, 4.0), (52, 14.0), (68, 30.0), (84, 60.0)])
    inner = emissive("TitleInner", C.hexlin("#FFF1D6"), [(1, 0.0), (26, 0.4), (40, 8.0), (70, 40.0), (84, 80.0)])
    for slot in orb.material_slots:
        n = slot.material.name if slot.material else ""
        if n.startswith("Glass"):
            slot.material = glass()
        elif n.startswith("Glow_Gold"):
            slot.material = core
        elif n.startswith("Glow_White"):
            slot.material = inner
    for o in ped:
        o.visible_shadow = True
    fl = bpy.data.lights.new("OrbFlame", "POINT")
    fl.color = (1.0, 0.72, 0.38)
    fl.shadow_soft_size = 0.05
    flo = bpy.data.objects.new("OrbFlame", fl)
    sc.collection.objects.link(flo)
    flo.location = ORB_SET + Vector((0, 0, 0.02))
    key(fl, "energy", [(1, 0.0), (24, 2.0), (40, 60.0), (60, 160.0), (84, 400.0)])
    rim = bpy.data.lights.new("OrbRim", "AREA")
    rim.energy = 40.0
    rim.size = 2.0
    rim.color = (0.55, 0.62, 1.0)
    rimo = bpy.data.objects.new("OrbRim", rim)
    sc.collection.objects.link(rimo)
    rimo.location = ORB_SET + Vector((1.4, 2.2, 1.6))
    rimo.rotation_euler = (Vector(ORB_SET) - rimo.location).to_track_quat("-Z", "Y").to_euler()
    dust(np.array(ORB_SET), (1.8, 1.8, 1.2), 220, 1, 90, rng, size=(0.003, 0.009), rise=0.08).build(
        "OrbDust", sc.collection, pmat, mode=1.0, gravity=0.0, noise=0.05, size_gain=1.0)
    for ob in bpy.data.objects:
        if ob.name == "OrbDust":
            FX.set_input(ob.modifiers[0], next(s.identifier for s in ob.modifiers[0].node_group.interface.items_tree
                                               if getattr(s, "name", "") == "Fps"), float(C.OUT_FPS))
    camera("Cam_Orb", [(1, ORB_SET + Vector((0.9, -3.4, 0.55)), ORB_SET + Vector((0, 0, -0.05)), 70),
                       (84, ORB_SET + Vector((0.45, -2.3, 0.3)), ORB_SET + Vector((0, 0, -0.02)), 70)], fstop=2.8)

    # ---------------------------------------------------------------- set 2: logo (and end card)
    gold = gold_text_material()
    text("PRATEEP", 1.55, LOGO_SET + Vector((0, 0, 0.35)), 0.11, gold, bevel=0.016, spacing=1.08, name="LogoText")
    sub = emissive("SubtitleCream", C.hexlin("#F4E3C1"), [(1, 0.0), (30, 0.0), (52, 1.6)])
    text("LIGHT OF HIMMAPAN", 0.34, LOGO_SET + Vector((0, 0, -0.62)), 0.0, sub, spacing=1.35, name="Subtitle")
    lotus = build_asset("assets_kit", "LotusBloom", LOGO_SET + Vector((0, 0.9, -1.75)), scale=1.25)
    small = build_asset("assets_kit", "PlayerOrb", LOGO_SET + Vector((0, 0.3, 1.55)), scale=0.32)[0]
    for slot in small.material_slots:
        n = slot.material.name if slot.material else ""
        if n.startswith("Glass"):
            slot.material = bpy.data.materials["TitleGlass"]
        elif n.startswith("Glow_Gold"):
            slot.material = emissive("LogoCore", C.hexlin("#FFB347"), [(1, 60.0), (10, 12.0), (40, 10.0)])
        elif n.startswith("Glow_White"):
            slot.material = emissive("LogoInner", C.hexlin("#FFF1D6"), [(1, 80.0), (10, 20.0)])
    glow = bpy.data.lights.new("LogoGlow", "POINT")
    glow.color = (1.0, 0.75, 0.42)
    glo = bpy.data.objects.new("LogoGlow", glow)
    sc.collection.objects.link(glo)
    glo.location = LOGO_SET + Vector((0, 0.3, 1.55))
    key(glow, "energy", [(1, 2500.0), (8, 400.0), (30, 140.0)])
    sweep = bpy.data.lights.new("Sweep", "AREA")
    sweep.size = 1.2
    sweep.energy = 900.0
    sweep.color = (1.0, 0.92, 0.8)
    swo = bpy.data.objects.new("Sweep", sweep)
    sc.collection.objects.link(swo)
    for f, x in ((10, -7.0), (70, 7.0)):
        swo.location = LOGO_SET + Vector((x, -3.2, 1.6))
        swo.rotation_euler = (LOGO_SET + Vector((x * 0.4, 0, 0.3)) - swo.location).to_track_quat("-Z", "Y").to_euler()
        swo.keyframe_insert("location", frame=f)
        swo.keyframe_insert("rotation_euler", frame=f)
    keyl = bpy.data.lights.new("LogoKey", "AREA")
    keyl.size = 4.0
    keyl.energy = 450.0
    keyl.color = (1.0, 0.85, 0.65)
    kyo = bpy.data.objects.new("LogoKey", keyl)
    sc.collection.objects.link(kyo)
    kyo.location = LOGO_SET + Vector((-3.5, -5.5, 4.5))
    kyo.rotation_euler = (LOGO_SET + Vector((0, 0, 0.3)) - kyo.location).to_track_quat("-Z", "Y").to_euler()
    fill = bpy.data.lights.new("LogoFill", "AREA")
    fill.size = 6.0
    fill.energy = 120.0
    fill.color = (0.6, 0.62, 1.0)
    fio = bpy.data.objects.new("LogoFill", fill)
    sc.collection.objects.link(fio)
    fio.location = LOGO_SET + Vector((0, -6, 4))
    fio.rotation_euler = (LOGO_SET - fio.location).to_track_quat("-Z", "Y").to_euler()
    # sky lanterns rising far behind, out of focus
    lan_src = build_asset("assets_props", "KhomLoi", LOGO_SET + Vector((0, 60, 0)))
    for i in range(18):
        x = rng.uniform(-22, 22)
        y = rng.uniform(14, 40)
        z0 = rng.uniform(-9, 5)
        for o in lan_src:
            dup = o.copy()
            sc.collection.objects.link(dup)
            dup.matrix_world = Matrix.Translation(LOGO_SET + Vector((x, y, z0))) @ Matrix.Diagonal((0.8, 0.8, 0.8, 1))
            dup.keyframe_insert("location", frame=1)
            dup.location.z += 0.012 * END_FRAMES * rng.uniform(0.6, 1.2)
            dup.keyframe_insert("location", frame=END_FRAMES)
            for fc in (dup.animation_data.action.layers[0].strips[0].channelbag(dup.animation_data.action_slot).fcurves
                       if dup.animation_data else []):
                for kp in fc.keyframe_points:
                    kp.interpolation = "LINEAR"
    for o in lan_src:
        bpy.data.objects.remove(o, do_unlink=True)
    lant_light = bpy.data.lights.new("LanternGlow", "AREA")
    lant_light.size = 30
    lant_light.energy = 300
    lant_light.color = (1.0, 0.6, 0.3)
    llo = bpy.data.objects.new("LanternGlow", lant_light)
    sc.collection.objects.link(llo)
    llo.location = LOGO_SET + Vector((0, 26, -6))
    llo.rotation_euler = (math.radians(-90), 0, 0)
    # burst of gold at the gong hit + drifting dust
    burst = FX.Cloud()
    n = 140
    d = rng.normal(size=(n, 3))
    d /= np.linalg.norm(d, axis=1, keepdims=True)
    burst.add(np.tile(np.asarray(LOGO_SET + Vector((0, 0.3, 1.55))), (n, 1)), d * rng.uniform(1.5, 4.5, (n, 1)),
              np.full(n, 1.0), rng.uniform(0.8, 1.8, n), rng.uniform(0.02, 0.06, n),
              np.tile(np.asarray(C.hexlin("#FFD27A")), (n, 1)))
    burst.build("LogoBurst", sc.collection, pmat, mode=0.0, gravity=0.6)
    dust(np.asarray(LOGO_SET + Vector((0, 1.5, 0.5))), (7, 4, 3.5), 700, 1, END_FRAMES, rng, size=(0.012, 0.035),
         rise=0.12).build("LogoDust", sc.collection, pmat, mode=1.0, noise=0.08)
    for ob in bpy.data.objects:
        if ob.name in ("OrbDust", "LogoBurst", "LogoDust"):
            mod = ob.modifiers[0]
            fps_id = next(s.identifier for s in mod.node_group.interface.items_tree if getattr(s, "name", "") == "Fps")
            FX.set_input(mod, fps_id, float(C.OUT_FPS))
    camera("Cam_Logo", [(1, LOGO_SET + Vector((0, -9.2, 0.55)), LOGO_SET + Vector((0, 0, 0.2)), 50),
                        (156, LOGO_SET + Vector((0, -8.2, 0.45)), LOGO_SET + Vector((0, 0, 0.2)), 50)], fstop=4.0)
    camera("Cam_End", [(1, LOGO_SET + Vector((0, -15.5, 0.3)), LOGO_SET + Vector((0, 0, -0.2)), 50),
                       (END_FRAMES, LOGO_SET + Vector((0, -14.8, 0.25)), LOGO_SET + Vector((0, 0, -0.2)), 50)],
           fstop=5.6, shift_y=-0.17)
    sc.camera = bpy.data.objects["Cam_Logo"]

    os.makedirs(C.SCENES, exist_ok=True)
    path = os.path.join(C.SCENES, "Titles.blend")
    try:
        bpy.ops.file.pack_all()
    except Exception as e:
        C.log("pack failed", e)
    bpy.ops.wm.save_as_mainfile(filepath=path, compress=True)
    C.log("saved", path)


if __name__ == "__main__":
    build()
