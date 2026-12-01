"""PRATEEP trailer — rebuild one Unity scene in Blender from the exported layout and the recorded replay.

blender --background --factory-startup --python trailer_scene.py -- --stage Stage1_LotusDawn [--parity] [--samples 16]

Saves Trailer/scenes/<Stage>.blend: the level, every recorded movement as keyframes on a 60 fps timeline
(frame = replay frame), the game's sky/fog/post look, lights, signs, candle flames and particle FX.
With --parity it also renders the CaptureTool views and writes Trailer/review/parity_<Stage>.jpg
(Blender left, Unity right) to check that the rebuild matches the game.
"""
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import numpy as np  # noqa: E402

import bpy  # noqa: E402
from mathutils import Matrix, Vector  # noqa: E402

import trailer_common as C  # noqa: E402
import trailer_fx as FX  # noqa: E402
import trailer_grade as GR  # noqa: E402
import trailer_materials as M  # noqa: E402

LIGHT_GAIN = 1.0      # Blender W per (4 pi^2 * Unity point intensity); tuned with the parity sheets
SUN_GAIN = 1.0        # Blender sun strength per (pi * Unity directional intensity)
EMISSION_GAIN = 1.0
AMBIENT_GAIN = 1.0    # scale on Unity's ambient probe
# RenderSettings.ambientProbe holds the polynomial Unity's shaders evaluate directly (irradiance, already
# convolved); EEVEE convolves the world again, so undo the cosine lobe: L1 x 3/2, L2 x 4.
PROBE_DECONV = (1.0, 1.5, 1.5, 1.5, 4.0, 4.0, 4.0, 4.0, 4.0)
LOOK = {"saturation": 0.0, "exposure": 0.0}  # creative offsets on top of each stage's post volume (shots override)
# Measured against the Unity captures (parity sheets): Stage 2 renders ~25% greener and Stage 3 ~25% darker than
# the game even though the shader maths match; a linear gain before the grade closes the gap.
STAGE_LOOK = {"Stage2_NagaRiver": {"gain": (0.92, 0.66, 1.0)}, "Stage3_YiPeng": {"exposure": 0.3}}

ROT_X90 = Matrix.Rotation(math.radians(90), 4, "X")  # Unity-forward/up -> Blender camera / text axes


# ------------------------------------------------------------------------------------------------ scene setup
def reset():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    return sc


def setup_scene(sc, data, samples):
    C.set_engine(sc, samples=samples)
    sc.render.fps = C.REPLAY_FPS
    sc.frame_start = 0
    sc.frame_end = max(1, data.frames - 1)
    ee = sc.eevee
    for attr, val in (("use_raytracing", True), ("use_shadows", True), ("shadow_ray_count", 1), ("shadow_step_count", 6),
                      ("use_fast_gi", False), ("volumetric_end", 200.0)):
        try:
            setattr(ee, attr, val)
        except Exception:
            pass
    try:
        ee.ray_tracing_options.resolution_scale = "2"
        ee.ray_tracing_options.screen_trace_quality = 0.25
    except Exception:
        pass
    sc.render.film_transparent = True
    sc.render.use_motion_blur = False
    vl = sc.view_layers[0]
    vl.use_pass_mist = True
    vl.use_pass_environment = True
    vl.use_pass_z = True


# ------------------------------------------------------------------------------------------------ meshes
class MeshCache:
    def __init__(self, data, mats):
        self.data, self.mats, self.cache = data, mats, {}
        self.grey = bpy.data.materials.get("Missing") or bpy.data.materials.new("Missing")

    def get(self, key, mat_names):
        ck = (key, tuple(mat_names))
        if ck in self.cache:
            return self.cache[ck]
        name, pos, nrm, uv, subs = self.data.mesh_arrays(key)
        P = pos[:, [0, 2, 1]].astype(np.float64)
        faces, mat_idx = [], []
        for si, tris in enumerate(subs):
            if len(tris) == 0:
                continue
            t = tris[:, [0, 2, 1]]  # the axis swap mirrors, so the winding flips
            faces.append(t)
            mat_idx.append(np.full(len(t), si, dtype=np.int32))
        me = bpy.data.meshes.new(name)
        if faces:
            F = np.concatenate(faces)
            me.from_pydata(P.tolist(), [], F.tolist())
            me.polygons.foreach_set("material_index", np.concatenate(mat_idx))
            if uv is not None:
                uvl = me.uv_layers.new(name="UVMap")
                loops = F.ravel()
                uvl.data.foreach_set("uv", uv[loops].astype(np.float32).ravel())
            me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
            if nrm is not None:
                N = nrm[:, [0, 2, 1]]
                N = N / np.linalg.norm(N, axis=1, keepdims=True).clip(1e-8)
                me.normals_split_custom_set_from_vertices(N.tolist())
        for i in range(len(subs)):
            mn = mat_names[i] if i < len(mat_names) else (mat_names[-1] if mat_names else "")
            me.materials.append(self.mats.get(mn) or self.grey)
        me.update()
        self.cache[ck] = me
        return me


# ------------------------------------------------------------------------------------------------ animation
def animate_transforms(ob, frames, mats_b):
    """Keyframe loc/quat/scale from sampled matrices; a gap means 'unchanged', so hold keys are inserted."""
    if len(frames) == 0:
        return
    loc = np.empty((len(frames), 3))
    rot = np.empty((len(frames), 4))
    scl = np.empty((len(frames), 3))
    prev = None
    for i, m in enumerate(mats_b):
        l, q, s = Matrix(m.tolist()).decompose()
        if prev is not None and prev.dot(q) < 0:
            q.negate()
        prev = q
        loc[i], rot[i], scl[i] = l, (q.w, q.x, q.y, q.z), s
    # hold keys before each jump after a gap
    fr, idx = [], []
    for i, f in enumerate(frames):
        if i > 0 and f - frames[i - 1] > 1:
            fr.append(f - 1)
            idx.append(i - 1)
        fr.append(f)
        idx.append(i)
    fr = np.asarray(fr, dtype=np.float32)
    idx = np.asarray(idx)
    ob.rotation_mode = "QUATERNION"
    ob.matrix_world = Matrix(mats_b[0].tolist())
    if len(frames) == 1:
        return
    for k in range(3):
        C.fcurve_keys(ob, "location", k, fr, loc[idx, k], "LINEAR")
    for k in range(4):
        C.fcurve_keys(ob, "rotation_quaternion", k, fr, rot[idx, k], "LINEAR")
    if np.ptp(scl, axis=0).max() > 1e-4:
        for k in range(3):
            C.fcurve_keys(ob, "scale", k, fr, scl[idx, k], "LINEAR")


def animate_visibility(ob, vis0, spawn, changes):
    """changes: [(frame, 0|1)] ; clones are hidden before they spawn."""
    keys = []
    if spawn > 0:
        keys.append((spawn - 1, 0))
    keys.append((spawn, 1 if vis0 else 0))
    keys.extend(changes)
    if all(v == keys[0][1] for _, v in keys):
        ob.hide_render = ob.hide_viewport = not keys[0][1]
        return
    fr = np.asarray([k[0] for k in keys], dtype=np.float32)
    hv = np.asarray([0.0 if k[1] else 1.0 for k in keys])
    C.fcurve_keys(ob, "hide_render", 0, fr, hv, "CONSTANT")
    C.fcurve_keys(ob, "hide_viewport", 0, fr, hv, "CONSTANT")


# ------------------------------------------------------------------------------------------------ lights
def make_light(name, spec, coll):
    kind = spec["type"]
    if kind == "Directional":
        ld = bpy.data.lights.new(name, "SUN")
        ld.energy = math.pi * spec["intensity"] * SUN_GAIN
        ld.angle = math.radians(2.0)
    elif kind == "Spot":
        ld = bpy.data.lights.new(name, "SPOT")
        ld.energy = 4 * math.pi ** 2 * spec["intensity"] * LIGHT_GAIN
        ld.spot_size = math.radians(spec.get("spot", 30))
    else:
        ld = bpy.data.lights.new(name, "POINT")
        ld.energy = 4 * math.pi ** 2 * spec["intensity"] * LIGHT_GAIN
        ld.shadow_soft_size = 0.12
    ld.color = C.lin(spec["color"])[:3]
    try:
        ld.use_shadow = spec.get("shadows", "None") != "None"
    except Exception:
        pass
    if kind != "Directional" and spec.get("range"):
        try:
            ld.use_custom_distance = True
            ld.cutoff_distance = spec["range"] * 1.6
        except Exception:
            pass
    ob = bpy.data.objects.new(name, ld)
    coll.objects.link(ob)
    if "m" in spec:
        mb = C.u2b_rows(spec["m"])
        # a Unity light shines along its local +Z; a Blender light along its local -Z
        fwd = (mb.to_3x3() @ Vector((0, 1, 0))).normalized()  # Unity local +Z = Blender local +Y after the swap
        ob.location = mb.translation
        ob.rotation_euler = fwd.to_track_quat("-Z", "Z" if abs(fwd.z) < 0.99 else "Y").to_euler()
    ob["flicker"] = spec.get("flicker", 0.0)
    ob["unity_path"] = spec.get("path", "")
    ob["base_energy"] = ld.energy
    return ob


def add_flicker(ob, amount):
    """LightFlicker: Perlin noise on intensity -> a noise modifier on the light energy."""
    if amount <= 0:
        return
    ld = ob.data
    ad = ld.animation_data_create()
    if ad.action is None:
        ad.action = bpy.data.actions.new(ld.name + "Flicker")
    fc = ad.action.fcurve_ensure_for_datablock(ld, "energy", index=0)
    fc.keyframe_points.insert(0, ld.energy)
    mod = fc.modifiers.new("NOISE")
    mod.scale = 12.0
    mod.strength = ld.energy * amount * 2.0
    mod.phase = (hash(ob.name) % 1000) / 10.0
    mod.blend_type = "ADD"


def sun_info(layout):
    """Main light for the water shader's Blinn-Phong highlight: direction toward the light (Blender) + linear colour."""
    for l in layout["lights"]:
        if l["type"] == "Directional" and l["active"] and l["enabled"]:
            m = l["m"]
            fwd_u = (m[2], m[6], m[10])  # third column of the rotation = local +Z in Unity world
            to_light = C.u2b_vec((-fwd_u[0], -fwd_u[1], -fwd_u[2])).normalized()
            col = C.lin(l["color"])
            return {"dir": tuple(to_light), "color": tuple(c * l["intensity"] for c in col[:3])}
    return None


# ------------------------------------------------------------------------------------------------ world + look
def world_sky(sc, layout):
    env = layout["env"]
    sky = layout["materials"].get(env.get("skybox", ""), {}).get("props", {})
    w = bpy.data.worlds.new("World")
    sc.world = w
    try:
        w.use_nodes = True
    except Exception:
        pass
    nt = w.node_tree
    for n in list(nt.nodes):
        nt.nodes.remove(n)
    nb = M.NB(nt)
    tc = nb.new("ShaderNodeTexCoord")
    nrm = nb.vmath("NORMALIZE", tc.outputs["Generated"])
    sep = nb.new("ShaderNodeSeparateXYZ")
    nb.link(nrm, sep.inputs[0])
    dz = sep.outputs["Z"]  # Unity d.y

    def col(key, default):
        return C.lin(sky.get(key, default))

    # gradient (GradientSky.shader)
    hh, soft = sky.get("_HorizonHeight", 0.0), max(sky.get("_HorizonSoftness", 0.45), 1e-3)
    h = nb.math("SUBTRACT", dz, hh)
    up = nb.math("POWER", nb.math("DIVIDE", h, soft, clamp=True), 0.6)
    down = nb.math("DIVIDE", nb.math("MULTIPLY", h, -1.0), soft * 0.6, clamp=True)
    c = nb.mix("MIX", up, col("_HorizonColor", [0.97, 0.78, 0.66, 1]), col("_TopColor", [0.42, 0.66, 0.86, 1]))
    c = nb.mix("MIX", down, c, col("_BottomColor", [0.8, 0.7, 0.66, 1]))

    def disc(dir_u, size, glow, gain_disc, gain_glow, color):
        d = C.u2b_vec(dir_u[:3]).normalized() if Vector(dir_u[:3]).length > 1e-6 else Vector((0, 0, -1))
        dot = nb.vmath("DOT_PRODUCT", nrm, tuple(d)).outputs["Value"]
        dotc = nb.new("ShaderNodeMath", _operation="MAXIMUM")
        nb.link(dot, dotc.inputs[0])
        dotc.inputs[1].default_value = 0.0
        ang = nb.math("ARCCOSINE", nb.math("MINIMUM", nb.math("MAXIMUM", dot, -1.0), 1.0))
        mr = nb.new("ShaderNodeMapRange", _data_type="FLOAT", _interpolation_type="SMOOTHSTEP")
        nb.link(ang, mr.inputs["Value"])
        mr.inputs["From Min"].default_value = size
        mr.inputs["From Max"].default_value = size * 0.6
        g = nb.math("ADD", nb.math("MULTIPLY", nb.math("POWER", dotc.outputs[0], 64.0), glow),
                    nb.math("MULTIPLY", nb.math("POWER", dotc.outputs[0], 6.0), glow * 0.35))
        amount = nb.math("ADD", nb.math("MULTIPLY", mr.outputs["Result"], gain_disc), nb.math("MULTIPLY", g, gain_glow))
        return None, amount

    for prefix, glow, gdisc, gglow in (("_Sun", sky.get("_SunGlow", 1.0), 1.0, 0.15), ("_Moon", 0.4, 1.0, 0.08)):
        ccol = col(prefix + "Color", [0, 0, 0, 1])
        if max(ccol[:3]) <= 1e-4:
            continue
        csock, amt = disc(sky.get(prefix + "Dir", [0, 1, 0, 0]), sky.get(prefix + "Size", 0.012), glow, gdisc, gglow, ccol)
        add = nb.new("ShaderNodeMix", _data_type="RGBA", _blend_type="ADD")
        nb.link(amt, add.inputs[0])
        nb.link(c, add.inputs[6])
        add.inputs[7].default_value = ccol
        c = add.outputs[2]

    dens = sky.get("_StarDensity", 0.0)
    if dens > 0:
        t = nb.time()
        sc140 = nb.vmath("SCALE", nrm, scale=140.0)
        cell = nb.vmath("FLOOR", sc140)
        wn = nb.new("ShaderNodeTexWhiteNoise", _noise_dimensions="3D")
        nb.link(cell, wn.inputs["Vector"])
        r = wn.outputs["Value"]
        star = nb.math("GREATER_THAN", r, 1.0 - dens * 0.08)
        star = nb.math("MULTIPLY", star, nb.math("MULTIPLY", dz, 3.0, clamp=True))
        local = nb.vmath("SUBTRACT", nb.vmath("FRACTION", sc140), (0.5, 0.5, 0.5))
        ln = nb.vmath("LENGTH", local).outputs["Value"]
        star = nb.math("MULTIPLY", star, nb.math("SUBTRACT", 1.0, nb.math("MULTIPLY", ln, 2.6), clamp=True))
        tw = nb.math("ADD", 0.6, nb.math("MULTIPLY", nb.math("SINE", nb.math("ADD", nb.math("MULTIPLY", t, nb.math("ADD", 1.5, nb.math("MULTIPLY", r, 3.0))), nb.math("MULTIPLY", r, 40.0))), 0.4))
        star = nb.math("MULTIPLY", nb.math("MULTIPLY", star, tw), sky.get("_StarBrightness", 4.0))
        add = nb.new("ShaderNodeMix", _data_type="RGBA", _blend_type="ADD")
        nb.link(star, add.inputs[0])
        nb.link(c, add.inputs[6])
        add.inputs[7].default_value = (1.0, 0.95, 0.88, 1.0)
        c = add.outputs[2]

    # ambient for everything that is not a camera ray: Unity's own ambient probe (L2 SH in linear space,
    # coefficients on the plain polynomials 1, y, z, x, xy, yz, 3z^2-1, xz, x^2-y^2 in Unity axes)
    probe = layout.get("ambientProbe")
    if probe and len(probe) == 27:
        ux = nb.new("ShaderNodeSeparateXYZ")
        nb.link(nrm, ux.inputs[0])
        x, y, z = ux.outputs["X"], ux.outputs["Z"], ux.outputs["Y"]  # Blender (x, y, z) = Unity (x, z, y)
        basis = [None, y, z, x, nb.math("MULTIPLY", x, y), nb.math("MULTIPLY", y, z),
                 nb.math("SUBTRACT", nb.math("MULTIPLY", nb.math("MULTIPLY", z, z), 3.0), 1.0),
                 nb.math("MULTIPLY", x, z),
                 nb.math("SUBTRACT", nb.math("MULTIPLY", x, x), nb.math("MULTIPLY", y, y))]
        comb = nb.new("ShaderNodeCombineColor")
        for ch in range(3):
            mode = os.environ.get("PRATEEP_PROBE", "deconv")
            raw = probe[ch * 9:(ch + 1) * 9]
            co = ([v * k for v, k in zip(raw, PROBE_DECONV)] if mode == "deconv" else
                  raw if mode == "raw" else [raw[0]] + [0.0] * 8)
            acc = nb.value(co[0])
            for i in range(1, 9):
                if abs(co[i]) > 1e-6:
                    acc = nb.math("MULTIPLY_ADD", basis[i], co[i], c=acc)
            acc = nb.math("MULTIPLY", nb.math("MAXIMUM", acc, 0.0), AMBIENT_GAIN)
            nb.link(acc, comb.inputs[ch])
        a = comb.outputs[0]
    else:
        amb_up = nb.math("MAXIMUM", dz, 0.0)
        amb_dn = nb.math("MAXIMUM", nb.math("MULTIPLY", dz, -1.0), 0.0)
        g = AMBIENT_GAIN

        def amb(key):
            c = C.lin(env[key])
            return (c[0] * g, c[1] * g, c[2] * g, 1.0)

        a = nb.mix("MIX", amb_up, amb("ambientEquator"), amb("ambientSky"))
        a = nb.mix("MIX", amb_dn, a, amb("ambientGround"))
    lp = nb.new("ShaderNodeLightPath")
    final = nb.mix("MIX", lp.outputs["Is Camera Ray"], a, c)
    bg = nb.new("ShaderNodeBackground")
    nb.link(final, bg.inputs["Color"])
    bg.inputs["Strength"].default_value = 1.0
    out = nb.new("ShaderNodeOutputWorld")
    nb.link(bg, out.inputs["Surface"])
    ms = w.mist_settings
    ms.start = env.get("fogStart", 40.0)
    ms.depth = max(1.0, env.get("fogEnd", 180.0) - env.get("fogStart", 40.0))
    ms.falloff = "LINEAR"
    return w


def compositor(sc, layout, look=None):
    """Fog (mist) on objects only, bloom, grade and vignette — the game's per-stage post volume."""
    env, post = layout["env"], layout.get("post", {})
    look = dict(LOOK, **(look or {}))
    ng = bpy.data.node_groups.new("Look_" + sc.name, "CompositorNodeTree")
    sc.compositing_node_group = ng
    N, L = ng.nodes, ng.links
    rl = N.new("CompositorNodeRLayers")
    out = N.new("NodeGroupOutput")
    ng.interface.new_socket("Image", in_out="OUTPUT", socket_type="NodeSocketColor")

    def mix(blend, fac, a, b):
        m = N.new("ShaderNodeMix")
        m.data_type = "RGBA"
        m.blend_type = blend
        for i, v in ((0, fac), (6, a), (7, b)):
            if isinstance(v, (int, float)):
                m.inputs[i].default_value = v
            elif isinstance(v, tuple):
                m.inputs[i].default_value = v
            else:
                L.new(v, m.inputs[i])
        return m.outputs[2]

    fog_on = env.get("fog", False)
    fog_col = C.lin(look.get("fogColor", env["fogColor"]))
    img = rl.outputs["Image"]
    if fog_on:
        # fog only where something opaque is: additive/transparent surfaces (holograms, particles) write no
        # depth, so the mist under them is the sky's and would wipe their light out
        fog_amt0 = N.new("ShaderNodeMath")
        fog_amt0.operation = "MULTIPLY"
        L.new(rl.outputs["Mist"], fog_amt0.inputs[0])
        L.new(rl.outputs["Alpha"], fog_amt0.inputs[1])
        fog_amt = N.new("ShaderNodeMath")
        fog_amt.operation = "MULTIPLY"
        L.new(fog_amt0.outputs[0], fog_amt.inputs[0])
        fog_amt.inputs[1].default_value = look.get("fogGain", 1.0)
        prem = mix("MULTIPLY", 1.0, fog_col, (1, 1, 1, 1))
        fa = N.new("CompositorNodeSetAlpha")  # fog colour premultiplied by the object alpha
        L.new(prem, fa.inputs["Image"])
        L.new(rl.outputs["Alpha"], fa.inputs["Alpha"])
        set_alpha_mode(fa, "APPLY")
        img = mix("MIX", fog_amt.outputs[0], img, fa.outputs[0])
    sa = N.new("CompositorNodeSetAlpha")
    L.new(img, sa.inputs["Image"])
    L.new(rl.outputs["Alpha"], sa.inputs["Alpha"])
    set_alpha_mode(sa, "REPLACE_ALPHA")
    over = N.new("CompositorNodeAlphaOver")
    L.new(rl.outputs["Environment"], over.inputs["Background"])
    L.new(sa.outputs[0], over.inputs["Foreground"])
    img = over.outputs[0]

    bloom = post.get("Bloom", {})
    if bloom:
        gl = N.new("CompositorNodeGlare")
        for k, v in (("Type", "Bloom"), ("Quality", "High")):
            try:
                gl.inputs[k].default_value = v
            except Exception as e:
                C.log("glare", k, e)
        gl.inputs["Threshold"].default_value = max(0.6, bloom.get("threshold", 1.0) * 0.9)
        gl.inputs["Strength"].default_value = bloom.get("intensity", 0.8) * look.get("bloomGain", 0.6)
        gl.inputs["Size"].default_value = 0.75
        L.new(img, gl.inputs["Image"])
        img = gl.outputs["Image"]

    vig = post.get("Vignette", {}).get("intensity", 0.2) + look.get("vignette", 0.0)
    if vig > 0:
        ic = N.new("CompositorNodeImageCoordinates")
        uvs = ic.outputs.get("Normalized") or ic.outputs[1]
        cen = N.new("ShaderNodeVectorMath")
        cen.operation = "SUBTRACT"
        L.new(uvs, cen.inputs[0])
        cen.inputs[1].default_value = (0.5, 0.5, 0.0)
        asp = N.new("ShaderNodeVectorMath")
        asp.operation = "MULTIPLY"
        L.new(cen.outputs[0], asp.inputs[0])
        asp.inputs[1].default_value = (sc.render.resolution_x / sc.render.resolution_y, 1.0, 0.0)
        ln = N.new("ShaderNodeVectorMath")
        ln.operation = "LENGTH"
        L.new(asp.outputs[0], ln.inputs[0])
        mr = N.new("ShaderNodeMapRange")
        mr.interpolation_type = "SMOOTHSTEP"
        L.new(ln.outputs["Value"], mr.inputs["Value"])
        mr.inputs["From Min"].default_value = 0.35
        mr.inputs["From Max"].default_value = 1.0
        mr.inputs["To Min"].default_value = 1.0
        mr.inputs["To Max"].default_value = 1.0 - vig * 1.3
        vm = N.new("ShaderNodeMix")
        vm.data_type = "RGBA"
        vm.blend_type = "MULTIPLY"
        vm.inputs[0].default_value = 1.0
        L.new(img, vm.inputs[6])
        L.new(mr.outputs["Result"], vm.inputs[7])
        img = vm.outputs[2]
    if look.get("gain"):
        img = mix("MULTIPLY", 1.0, img, tuple(look["gain"]) + (1.0,))
    img = GR.unity_grade(ng, img, post, extra_saturation=look.get("saturation", 0.0))
    if look.get("tint"):
        img = mix("MULTIPLY", 1.0, img, C.lin(look["tint"]))
    if look.get("value", 1.0) != 1.0:
        img = mix("MULTIPLY", 1.0, img, (look["value"],) * 3 + (1.0,))
    # neutral per-shot hooks (trailer_shots.set_look)
    hs = N.new("CompositorNodeHueSat")
    hs.name = "ShotSat"
    L.new(img, hs.inputs["Image"])
    gm = N.new("ShaderNodeMix")
    gm.name = "ShotGain"
    gm.data_type = "RGBA"
    gm.blend_type = "MULTIPLY"
    gm.inputs[0].default_value = 1.0
    L.new(hs.outputs[0], gm.inputs[6])
    gm.inputs[7].default_value = (1.0, 1.0, 1.0, 1.0)
    img = gm.outputs[2]
    L.new(img, out.inputs[0])
    sc.render.use_compositing = True
    sc.view_settings.exposure = post.get("ColorAdjustments", {}).get("postExposure", 0.0) + look.get("exposure", 0.0)
    return ng


def set_alpha_mode(node, mode):
    """Set Alpha: APPLY multiplies RGB by alpha, REPLACE_ALPHA only swaps the alpha (5.x: menu input or property)."""
    for attr in ("mode",):
        try:
            setattr(node, attr, mode)
            return
        except Exception:
            pass
    label = {"APPLY": "Apply Mask", "REPLACE_ALPHA": "Replace Alpha"}[mode]
    for sock in node.inputs:
        if sock.type == "MENU":
            try:
                sock.default_value = label
                return
            except Exception as e:
                C.log("set alpha", e)


# ------------------------------------------------------------------------------------------------ texts
def make_text(spec, coll, mats):
    font = bpy.data.fonts.load(C.FONT, check_existing=True)
    cu = bpy.data.curves.new("Sign", "FONT")
    cu.body = spec["text"].replace("·", ".")
    cu.font = font
    cu.align_x = "CENTER"
    cu.align_y = "CENTER"
    cu.size = 1.0
    ob = bpy.data.objects.new("Text_" + spec["text"][:16], cu)
    coll.objects.link(ob)
    key = "Text_%02x%02x%02x" % tuple(int(255 * v) for v in spec["color"][:3])
    mat = mats.get(key)
    if mat is None:
        mat = M.text_material(key, spec["color"], 1.6)
        mats[key] = mat
    cu.materials.append(mat)
    bpy.context.view_layer.update()
    bx, by, bz, ex, ey, ez = spec["bounds"]
    width = max(ex * 2, 1e-3)
    dims = ob.dimensions
    s = width / max(dims.x, 1e-4)
    local = Matrix.Translation((bx, bz, by)) @ ROT_X90 @ Matrix.Diagonal((s, s, s, 1.0))
    ob.matrix_world = C.u2b_rows(spec["m"]) @ local
    ob.hide_render = not (spec["active"] and spec["enabled"])
    ob.visible_shadow = False
    return ob


# ------------------------------------------------------------------------------------------------ build
def build(stage, samples=32):
    sc = reset()
    sc.name = stage
    data = C.StageData(stage)
    lay = data.layout
    setup_scene(sc, data, samples)
    mats = M.build_all(lay, sun=sun_info(lay))
    meshes = MeshCache(data, mats)
    root = sc.collection
    c_level = C.collection("Level", root)
    c_clone = C.collection("Clones", root)
    c_light = C.collection("Lights", root)
    c_text = C.collection("Signs", root)
    c_fx = C.collection("FX", root)
    c_cam = C.collection("Cameras", root)

    # ---- game camera (replayed) + shot camera
    cam_data = bpy.data.cameras.new("GameCam")
    game_cam = bpy.data.objects.new("GameCam", cam_data)
    c_cam.objects.link(game_cam)
    shot_data = bpy.data.cameras.new("ShotCam")
    shot_data.sensor_fit = "VERTICAL"
    shot_data.clip_end = 1500
    shot_cam = bpy.data.objects.new("ShotCam", shot_data)
    c_cam.objects.link(shot_cam)
    sc.camera = shot_cam
    if data.replay is not None and len(data.camera):
        cams = data.camera
        cm = C.u2b_rows_np(cams["m"].astype(np.float64))
        rx = np.array(ROT_X90)
        cm = cm @ rx
        animate_transforms(game_cam, cams["f"], cm)
        cam_data.sensor_fit = "VERTICAL"
        cam_data.angle_y = math.radians(float(cams["fov"][0]))
        cam_data.clip_end = 1500
    elif "camera" in lay:
        game_cam.matrix_world = C.u2b_rows(lay["camera"]["m"]) @ ROT_X90
        cam_data.sensor_fit = "VERTICAL"
        cam_data.angle_y = math.radians(lay["camera"]["fov"])

    # ---- renderers from the Edit-mode layout
    by_id = {}
    for r in lay["renderers"]:
        me = meshes.get(r["mesh"], r["mats"])
        ob = bpy.data.objects.new(r["path"].split("/")[-1], me)
        c_level.objects.link(ob)
        ob.matrix_world = C.u2b_rows(r["m"])
        ob.hide_render = ob.hide_viewport = not (r["active"] and r["enabled"])
        ob.visible_shadow = r.get("shadows", True)
        if "scroll" in r:
            ob["scroll"] = (r["scroll"][0], r["scroll"][1], 0.0)
        ob["unity_path"] = r["path"]
        by_id[r["id"]] = ob

    # ---- lights from the layout
    lights_by_id = {}
    for l in lay["lights"]:
        ob = make_light(l["path"].split("/")[-1], l, c_light)
        ob.hide_render = ob.hide_viewport = not (l["active"] and l["enabled"])
        add_flicker(ob, l.get("flicker", 0.0))
        lights_by_id[l["id"]] = ob
    prefab_lights = {pl["name"]: pl for cp in lay.get("clonePrefabs", []) for pl in cp.get("lights", [])}

    # ---- replay: movement, visibility, clones
    player_track = None
    if data.replay is not None:
        rp = data.replay
        xf = data.xforms
        order = np.argsort(xf["o"], kind="stable")
        xf_sorted = xf[order]
        bounds = np.searchsorted(xf_sorted["o"], np.arange(len(rp["objects"]) + 1))
        vis_changes = {}
        for f, o, v in rp["vis"]:
            vis_changes.setdefault(o, []).append((f, v))
        n_anim = n_clone = 0
        for o in rp["objects"]:
            idx = o["idx"]
            samples = xf_sorted[bounds[idx]:bounds[idx + 1]]
            ob = None
            if o["kind"] == "renderer":
                ob = by_id.get(o["id"])
                if ob is None or o["spawn"] > 0:
                    key = data.find_mesh_key(o.get("mesh", ""), o.get("meshName", ""), o.get("verts", 0))
                    if key is None:
                        continue
                    me = meshes.get(key, o.get("mats", []))
                    ob = bpy.data.objects.new(o["path"].split("/")[-2] if "/" in o["path"] else o["path"], me)
                    c_clone.objects.link(ob)
                    n_clone += 1
            elif o["kind"] == "light":
                ob = lights_by_id.get(o["id"])
                if ob is None:
                    leaf = o["path"].split("/")[-1]
                    spec = prefab_lights.get(leaf)
                    if spec is None:
                        continue
                    ob = make_light(leaf, dict(spec, shadows="None"), c_light)
                    add_flicker(ob, spec.get("flicker", 0.0))
            elif o["kind"] == "node":
                pm = C.u2b_rows_np(samples["m"].astype(np.float64))
                player_track = (samples["f"].copy(), pm[:, :3, 3].copy())
                emp = bpy.data.objects.new("PlayerTrack", None)
                c_cam.objects.link(emp)
                emp.empty_display_size = 0.6
                # keep only the position (the root rotates with the rolling ball)
                pos = pm.copy()
                pos[:, :3, :3] = np.eye(3)
                animate_transforms(emp, samples["f"], pos)
                continue
            if ob is None:
                continue
            if len(samples):
                mb = C.u2b_rows_np(samples["m"].astype(np.float64))
                if o["kind"] == "light":
                    # lights keep their aim; only the position follows (orb glow, fireball light)
                    keep = np.array(ob.matrix_world)
                    mb[:, :3, :3] = keep[:3, :3]
                animate_transforms(ob, samples["f"], mb)
                n_anim += 1
            animate_visibility(ob, o.get("vis0", True), o["spawn"], vis_changes.get(idx, []))
        C.log(stage, "animated", n_anim, "objects,", n_clone, "clones")

        # timeline markers for planning shots
        for e in rp["events"]:
            if e["type"] in ("wp", "fx") or (e["type"] == "anim" and "KhomLoi" not in e["name"] and "Fireball" not in e["name"]):
                sc.timeline_markers.new(e["type"] + ":" + e["name"], frame=int(e["f"]))

    # ---- Unity's water shader only uses the main light: keep the point lights off the water (light linking)
    water = [o for o in c_level.objects if o.type == "MESH" and any(
        sl.material is not None and lay["materials"].get(sl.material.name, {}).get("shader") == "Prateep/ScrollingSurface"
        for sl in o.material_slots)]
    if water:
        c_nolight = bpy.data.collections.new("WaterNoPointLights")
        for o in water:
            c_nolight.objects.link(o)
        for lo in c_light.objects:
            if lo.data.type != "SUN":
                lo.light_linking.receiver_collection = c_nolight
        for o in water:
            try:
                c_nolight.collection_objects[o.name].light_linking.link_state = "EXCLUDE"
            except Exception as e:
                C.log("light link", e)
        C.log(stage, "water excluded from", sum(1 for lo in c_light.objects if lo.data.type != "SUN"), "point lights:", len(water))

    # ---- world, look
    world_sky(sc, lay)
    compositor(sc, lay, STAGE_LOOK.get(stage))

    # ---- signs, sprites
    tmats = {}
    for t in lay.get("texts", []):
        try:
            make_text(t, c_text, tmats)
        except Exception as e:
            C.log("text failed", t.get("text"), e)
    smats = {}
    for s in lay.get("sprites", []):
        FX.sprite(s, c_fx, shot_cam, smats)

    # ---- particles
    pmat = M.particle_material()
    rng = np.random.default_rng(7)
    end = data.frames
    amb = FX.Cloud()
    gravities = {}
    for ps in lay.get("particles", []):
        fx = ps["ps"]
        follow = player_track if ps["path"].startswith("Player/") else None
        if fx["loop"] and ps["active"]:
            if follow is not None:
                FX.ambient(amb, fx, ps["m"], 0, end, rng, follow=follow)
            else:
                cl = FX.Cloud()
                FX.ambient(cl, fx, ps["m"], 0, end, rng)
                cl.build("FX_" + ps["name"], c_fx, pmat, mode=1.0, gravity=fx["gravity"] * 9.81, noise=fx["noise"],
                         noise_freq=fx.get("noiseFreq", 0.35))
    amb.build("FX_OrbSparkles", c_fx, pmat, mode=1.0, gravity=-0.2 * 9.81, noise=0.4)
    if player_track is not None and lay.get("trails"):
        tr = FX.Cloud()
        FX.trail(tr, player_track, lay["trails"][0])
        tr.build("FX_OrbTrail", c_fx, pmat, mode=0.0, size_gain=0.7)
    bursts = {}
    for e in data.events:
        if e["type"] != "fx":
            continue
        fx = lay["fx"].get(e["name"])
        if fx is None:
            continue
        q = e.get("q", [0, 0, 0, 1])
        if fx["loop"]:
            cl = FX.Cloud()
            m_rows = list(np.eye(4).ravel())
            m_rows[3], m_rows[7], m_rows[11] = e["p"]
            FX.ambient(cl, fx, m_rows, e["f"], end, rng)
            cl.build("FX_" + e["name"] + "_%d" % e["f"], c_fx, pmat, mode=1.0, gravity=fx["gravity"] * 9.81,
                     noise=fx["noise"])
            continue
        g = round(fx["gravity"], 3)
        cl = bursts.setdefault(g, FX.Cloud())
        FX.burst(cl, fx, e["f"], e["p"], q, rng)
    for g, cl in bursts.items():
        cl.build("FX_Bursts_g%s" % g, c_fx, pmat, mode=0.0, gravity=g * 9.81)
    C.log(stage, "fx bursts:", sum(c.count() for c in bursts.values()))

    # pack and save
    os.makedirs(C.SCENES, exist_ok=True)
    path = os.path.join(C.SCENES, stage + ".blend")
    try:
        bpy.ops.file.pack_all()
    except Exception as e:
        C.log("pack failed", e)
    bpy.ops.wm.save_as_mainfile(filepath=path, compress=True)
    C.log("saved", path)
    return sc, data


# ------------------------------------------------------------------------------------------------ parity
VIEWS = {
    "Stage1_LotusDawn": [("01_start", (0, 7.8, -13), (0, 0.5, 6), 50), ("02_establishing", (16, 20, -22), (0, 0, 38), 55),
                         ("03_pads_gong", (0, 8.5, 25), (0, 0, 40), 50), ("04_garden", (0, 15, 50), (0, 0, 67), 50),
                         ("05_gate_altar", (0, 8.5, 66), (0, 2, 84), 50)],
    "Stage2_NagaRiver": [("01_start", (4, 10.5, -17), (0, 1, 6), 50), ("02_wind_cliff", (0, 9, 6), (0, 4, 22), 50),
                         ("03_floodgate", (0, 21, 25), (0, 7, 38), 50), ("04_fireballs", (3.5, 9, 60), (3.5, 1, 78), 50),
                         ("05_barge", (0, 8, 96), (7, 0, 110), 50), ("06_drawbridge", (4.9, 8, 118), (7, 3, 140), 50)],
    "Stage3_YiPeng": [("01_arrival", (0, 9, -13), (0, 1, 10), 50), ("02_hub_tower", (4, 13, 8), (-4, 3, 32), 50),
                      ("03_kala", (-9, 7, -6), (-17, 1.5, 6), 50), ("04_faith", (-30, 16, 8), (-35, 0, 26), 50),
                      ("05_lanterns", (26, 8, 12), (26, 1.5, 26), 50), ("06_temple", (0, 9, 26), (0, 4, 50), 50),
                      ("07_summit", (0, 10, 54), (0, 6, 76), 50)],
    "Ending": [("02_scene", (0, 6, -6), (0, 10, 40), 50)],
}


def parity(sc, stage, frame=360, res=(1600, 900)):
    os.makedirs(C.REVIEW, exist_ok=True)
    cam = bpy.data.objects["ShotCam"]
    sc.camera = cam
    sc.render.resolution_x, sc.render.resolution_y = res
    sc.frame_set(min(frame, sc.frame_end))
    rows = []
    for name, pos, tgt, fov in VIEWS.get(stage, []):
        C.unity_look(pos, tgt, fov, cam)
        out = os.path.join(C.SCRATCH, "parity", f"{stage}_{name}.png")
        os.makedirs(os.path.dirname(out), exist_ok=True)
        sc.render.filepath = out
        sc.render.image_settings.file_format = "PNG"
        bpy.ops.render.render(write_still=True)
        unity = os.path.join(C.CAPTURES, f"{stage}_{name}.png")
        rows.append((out, unity))
        C.log("parity view", name)
    sheet(rows, os.path.join(C.REVIEW, f"parity_{stage}.jpg"))


def _load_px(path, w, h):
    img = bpy.data.images.load(path)
    if img.size[0] != w or img.size[1] != h:
        img.scale(w, h)
    px = np.empty(w * h * 4, dtype=np.float32)
    img.pixels.foreach_get(px)
    bpy.data.images.remove(img)
    return px.reshape(h, w, 4)


def sheet(rows, out, w=800, h=450):
    """Side-by-side sheet (Blender | Unity), one row per view, top row first."""
    tiles = []
    for b, u in rows:
        left = _load_px(b, w, h)
        right = _load_px(u, w, h) if os.path.exists(u) else np.zeros((h, w, 4), np.float32)
        tiles.append(np.concatenate([left, np.ones((h, 8, 4), np.float32), right], axis=1))
    full = np.concatenate(tiles[::-1], axis=0)  # Blender images are stored bottom row first
    H, W = full.shape[:2]
    img = bpy.data.images.new("sheet", W, H, alpha=False)
    img.pixels.foreach_set(full.ravel())
    img.filepath_raw = out
    img.file_format = "JPEG"
    img.save()
    C.log("sheet", out)


def main():
    a = C.args()
    stage = a.get("stage", "Stage1_LotusDawn")
    sc, data = build(stage, samples=int(a.get("samples", 32)))
    if a.get("parity"):
        sc.eevee.taa_render_samples = int(a.get("parity_samples", 16))
        parity(sc, stage, frame=int(a.get("frame", 240)))


if __name__ == "__main__":
    main()
