"""PRATEEP trailer — particle FX and sprite billboards.

Particles are analytic: Python precomputes every particle's birth frame, start position, velocity, life, size and
colour from the Unity ParticleSystem settings (exported by TrailerExport) and the replay's FX events; a Geometry
Nodes group evaluates position = p0 + v*age + 1/2 g age^2 (+ gentle noise) at the current frame. No caches, so any
frame of any shot renders the same way, in any order.
"""
import math

import numpy as np

import bpy
from mathutils import Euler, Quaternion, Vector

import trailer_common as C
import trailer_materials as M

GROUP = "PRT_Particles"


# ------------------------------------------------------------------------------------------------ GN group
def particle_group(material):
    ng = bpy.data.node_groups.get(GROUP)
    if ng is not None:
        return ng
    ng = bpy.data.node_groups.new(GROUP, "GeometryNodeTree")
    io = ng.interface
    io.new_socket("Geometry", in_out="INPUT", socket_type="NodeSocketGeometry")
    for name, default in (("Mode", 0.0), ("Gravity", 0.0), ("Noise", 0.0), ("NoiseFreq", 0.35), ("Fps", 60.0),
                          ("SizeGain", 1.0)):
        s = io.new_socket(name, in_out="INPUT", socket_type="NodeSocketFloat")
        s.default_value = default
    io.new_socket("Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry")
    N, L = ng.nodes, ng.links
    gi = N.new("NodeGroupInput")
    go = N.new("NodeGroupOutput")

    def node(kind, **props):
        n = N.new(kind)
        for k, v in props.items():
            setattr(n, k, v)
        return n

    def attr(name, dtype="FLOAT"):
        a = node("GeometryNodeInputNamedAttribute", data_type=dtype)
        a.inputs["Name"].default_value = name
        return a.outputs["Attribute"]

    def math(op, a, b=None):
        m = node("ShaderNodeMath", operation=op)
        for i, v in enumerate((a, b)):
            if v is None:
                continue
            if isinstance(v, (int, float)):
                m.inputs[i].default_value = v
            else:
                L.new(v, m.inputs[i])
        return m.outputs[0]

    def vmath(op, a, b=None, scale=None):
        m = node("ShaderNodeVectorMath", operation=op)
        for i, v in enumerate((a, b)):
            if v is None:
                continue
            if isinstance(v, (tuple, list)):
                m.inputs[i].default_value = v
            else:
                L.new(v, m.inputs[i])
        if scale is not None:
            if isinstance(scale, (int, float)):
                m.inputs["Scale"].default_value = scale
            else:
                L.new(scale, m.inputs["Scale"])
        return m.outputs["Vector"] if op != "LENGTH" else m.outputs["Value"]

    def smooth(x, lo, hi):
        mr = node("ShaderNodeMapRange", data_type="FLOAT", interpolation_type="SMOOTHSTEP")
        L.new(x, mr.inputs["Value"])
        mr.inputs["From Min"].default_value = lo
        mr.inputs["From Max"].default_value = hi
        return mr.outputs["Result"]

    def mixf(fac, a, b):
        m = node("ShaderNodeMix", data_type="FLOAT")
        L.new(fac, m.inputs[0])
        for idx, v in ((2, a), (3, b)):
            if isinstance(v, (int, float)):
                m.inputs[idx].default_value = v
            else:
                L.new(v, m.inputs[idx])
        return m.outputs[0]

    t = node("GeometryNodeInputSceneTime")
    age = math("DIVIDE", math("SUBTRACT", t.outputs["Frame"], attr("birth")), gi.outputs["Fps"])
    life = attr("life")
    tl = math("DIVIDE", age, life)
    dead = math("MAXIMUM", math("LESS_THAN", age, 0.0), math("GREATER_THAN", tl, 1.0))
    delete = node("GeometryNodeDeleteGeometry", domain="POINT")
    L.new(gi.outputs["Geometry"], delete.inputs["Geometry"])
    L.new(dead, delete.inputs["Selection"])

    # motion
    vel = attr("vel", "FLOAT_VECTOR")
    move = vmath("SCALE", vel, scale=age)
    g = math("MULTIPLY", math("MULTIPLY", math("MULTIPLY", age, age), gi.outputs["Gravity"]), -0.5)
    gz = node("ShaderNodeCombineXYZ")
    L.new(g, gz.inputs["Z"])
    move = vmath("ADD", move, gz.outputs[0])
    pos = node("GeometryNodeInputPosition")
    noise = node("ShaderNodeTexNoise", noise_dimensions="4D")
    L.new(vmath("SCALE", pos.outputs[0], scale=gi.outputs["NoiseFreq"]), noise.inputs["Vector"])
    L.new(math("MULTIPLY", t.outputs["Seconds"], 0.2), noise.inputs["W"])
    noise.inputs["Scale"].default_value = 1.0
    nz = vmath("SUBTRACT", noise.outputs["Color"], (0.5, 0.5, 0.5))
    nz = vmath("SCALE", nz, scale=math("MULTIPLY", gi.outputs["Noise"], 2.0))
    move = vmath("ADD", move, nz)
    setpos = node("GeometryNodeSetPosition")
    L.new(delete.outputs[0], setpos.inputs["Geometry"])
    L.new(move, setpos.inputs["Offset"])

    # size and alpha over life: Mode 0 = one-shot burst (shrink + fade out), 1 = ambient (fade in/out)
    size_one = math("SUBTRACT", 1.0, math("MULTIPLY", smooth(tl, 0.0, 1.0), 0.85))
    size_t = mixf(gi.outputs["Mode"], size_one, 1.0)
    size = math("MULTIPLY", math("MULTIPLY", attr("psize"), size_t), gi.outputs["SizeGain"])
    a_one = math("SUBTRACT", 1.0, math("POWER", tl, 3.0))
    a_amb = math("MULTIPLY", smooth(tl, 0.0, 0.2), math("SUBTRACT", 1.0, smooth(tl, 0.7, 1.0)))
    alpha = mixf(gi.outputs["Mode"], a_one, a_amb)
    store = node("GeometryNodeStoreNamedAttribute", data_type="FLOAT", domain="POINT")
    store.inputs["Name"].default_value = "palpha"
    L.new(setpos.outputs[0], store.inputs["Geometry"])
    L.new(alpha, store.inputs["Value"])

    ico = node("GeometryNodeMeshIcoSphere")
    ico.inputs["Radius"].default_value = 0.5
    ico.inputs["Subdivisions"].default_value = 1
    smooth_sh = node("GeometryNodeSetShadeSmooth")
    L.new(ico.outputs["Mesh"], smooth_sh.inputs["Geometry"])
    setmat = node("GeometryNodeSetMaterial")
    L.new(smooth_sh.outputs[0], setmat.inputs["Geometry"])
    setmat.inputs["Material"].default_value = material
    inst = node("GeometryNodeInstanceOnPoints")
    L.new(store.outputs[0], inst.inputs["Points"])
    L.new(setmat.outputs[0], inst.inputs["Instance"])
    sc = node("ShaderNodeCombineXYZ")
    for k in ("X", "Y", "Z"):
        L.new(size, sc.inputs[k])
    L.new(sc.outputs[0], inst.inputs["Scale"])
    L.new(inst.outputs[0], go.inputs[0])
    return ng


def set_input(mod, identifier, value):
    """Geometry Nodes modifier input (Blender 5.x: mod.properties.inputs.<Socket_n>.value; older: id property)."""
    try:
        getattr(mod.properties.inputs, identifier).value = value
    except AttributeError:
        mod[identifier] = value


# ------------------------------------------------------------------------------------------------ emitters
def _unit(rng, n):
    v = rng.normal(size=(n, 3))
    return v / np.linalg.norm(v, axis=1, keepdims=True).clip(1e-6)


def _shape_points(fx, rng, n):
    """Start offsets and directions in the emitter's Unity-local space."""
    shape, r = fx["shape"], fx["radius"]
    rot = Euler([math.radians(a) for a in fx["shapeRot"]], "ZXY").to_matrix()
    if shape in ("Sphere", "Hemisphere"):
        d = _unit(rng, n)
        if shape == "Hemisphere":
            d[:, 2] = np.abs(d[:, 2])  # Unity hemisphere opens toward local +Z, then shapeRot turns it
        p = d * (r * rng.random((n, 1)) ** (1 / 3))
    elif shape == "Circle":
        a = rng.random(n) * math.tau
        d = np.stack([np.cos(a), np.sin(a), np.zeros(n)], axis=1)
        p = d * (r * rng.random((n, 1)))
    elif shape == "Cone":
        ang = math.radians(max(fx["angle"], 1.0))
        a = rng.random(n) * math.tau
        tilt = rng.random(n) * ang
        d = np.stack([np.sin(tilt) * np.cos(a), np.sin(tilt) * np.sin(a), np.cos(tilt)], axis=1)
        p = np.stack([np.cos(a), np.sin(a), np.zeros(n)], axis=1) * (r * rng.random((n, 1)))
    elif shape == "Box":
        s = np.asarray(fx["shapeScale"])
        p = (rng.random((n, 3)) - 0.5) * s
        d = np.tile([0.0, 0.0, 1.0], (n, 1)) if abs(fx["shapeRot"][0]) > 45 else _unit(rng, n)
    else:
        p = np.zeros((n, 3))
        d = _unit(rng, n)
    rm = np.array(rot)
    return p @ rm.T, d @ rm.T


def _to_world(local, q_u, origin_u):
    """Unity-local (n,3) rotated by Unity quaternion (x,y,z,w) + origin -> Blender world (n,3)."""
    qx, qy, qz, qw = q_u
    m = np.array(Quaternion((qw, qx, qy, qz)).to_matrix())  # same formula, Unity's axes
    w = local @ m.T + np.asarray(origin_u)
    return w[:, [0, 2, 1]]


def _dir_world(local, q_u):
    qx, qy, qz, qw = q_u
    m = np.array(Quaternion((qw, qx, qy, qz)).to_matrix())
    w = local @ m.T
    return w[:, [0, 2, 1]]


class Cloud:
    """Accumulates particles for one Geometry Nodes object."""

    def __init__(self):
        self.p, self.v, self.birth, self.life, self.size, self.col = [], [], [], [], [], []

    def add(self, p, v, birth, life, size, col):
        self.p.append(p)
        self.v.append(v)
        self.birth.append(birth)
        self.life.append(life)
        self.size.append(size)
        self.col.append(col)

    def count(self):
        return sum(len(x) for x in self.p)

    def build(self, name, coll, material, mode, gravity=0.0, noise=0.0, noise_freq=0.35, size_gain=1.0):
        if not self.p:
            return None
        P = np.concatenate(self.p).astype(np.float32)
        me = bpy.data.meshes.new(name)
        me.vertices.add(len(P))
        me.vertices.foreach_set("co", P.ravel())
        for an, data, dt in (("vel", np.concatenate(self.v), "FLOAT_VECTOR"), ("birth", np.concatenate(self.birth), "FLOAT"),
                             ("life", np.concatenate(self.life), "FLOAT"), ("psize", np.concatenate(self.size), "FLOAT"),
                             ("pcol", np.concatenate(self.col), "FLOAT_COLOR")):
            a = me.attributes.new(an, dt, "POINT")
            key = "vector" if dt == "FLOAT_VECTOR" else "color" if dt == "FLOAT_COLOR" else "value"
            a.data.foreach_set(key, np.asarray(data, dtype=np.float32).ravel())
        me.update()
        ob = bpy.data.objects.new(name, me)
        coll.objects.link(ob)
        mod = ob.modifiers.new("Particles", "NODES")
        mod.node_group = particle_group(material)
        for sock in mod.node_group.interface.items_tree:
            if getattr(sock, "in_out", "") != "INPUT" or sock.socket_type != "NodeSocketFloat":
                continue
            val = {"Mode": mode, "Gravity": gravity, "Noise": noise, "NoiseFreq": noise_freq, "Fps": float(C.REPLAY_FPS),
                   "SizeGain": size_gain}[sock.name]
            set_input(mod, sock.identifier, float(val))
        ob.visible_shadow = False
        return ob


def _colors(fx, rng, n, alpha_gain=1.0):
    c0 = np.asarray(C.lin(fx["c0"]))
    c1 = np.asarray(C.lin(fx["c1"]))
    k = rng.random((n, 1))
    c = c0 * (1 - k) + c1 * k
    c[:, 3] = alpha_gain
    return c


def burst(cloud, fx, frame, pos_u, q_u, rng):
    n = max(1, int(fx["burst"]))
    p_local, d_local = _shape_points(fx, rng, n)
    p = _to_world(p_local, q_u, pos_u)
    speed = rng.uniform(fx["speed"][0], fx["speed"][1], (n, 1))
    v = _dir_world(d_local, q_u) * speed
    life = rng.uniform(fx["life"][0], fx["life"][1], n)
    size = rng.uniform(fx["size"][0], fx["size"][1], n)
    cloud.add(p, v, np.full(n, float(frame)), life, size, _colors(fx, rng, n))


def ambient(cloud, fx, m_u_rows, start_frame, end_frame, rng, follow=None):
    """A looping emitter: `rate` particles per second from start to end (plus prewarm)."""
    rate = fx["rate"]
    if rate <= 0:
        return
    lmax = fx["life"][1]
    t0 = start_frame / C.REPLAY_FPS - (lmax if fx.get("prewarm") or start_frame == 0 else 0.0)
    t1 = end_frame / C.REPLAY_FPS
    n = int(rate * (t1 - t0))
    if n <= 0:
        return
    births = np.sort(rng.uniform(t0, t1, n)) * C.REPLAY_FPS
    p_local, d_local = _shape_points(fx, rng, n)
    M_u = np.asarray(m_u_rows, dtype=np.float64).reshape(4, 4)
    if follow is not None:  # emitter rides on a moving object: origin at its tracked position
        frames, track = follow
        idx = np.clip(np.searchsorted(frames, births), 0, len(frames) - 1)
        base = track[idx]
        rot = M_u[:3, :3]
        p = (p_local @ rot.T)[:, [0, 2, 1]] + base
    else:
        w = p_local @ M_u[:3, :3].T + M_u[:3, 3]
        p = w[:, [0, 2, 1]]
    speed = rng.uniform(fx["speed"][0], fx["speed"][1], (n, 1))
    d = (d_local @ M_u[:3, :3].T)
    d /= np.linalg.norm(d, axis=1, keepdims=True).clip(1e-6)
    v = d[:, [0, 2, 1]] * speed
    life = rng.uniform(fx["life"][0], fx["life"][1], n)
    size = rng.uniform(fx["size"][0], fx["size"][1], n)
    cloud.add(p, v, births, life, size, _colors(fx, rng, n))


def trail(cloud, track, trail_spec, every=1):
    """The orb's TrailRenderer as a ribbon of glowing points (one per replay frame)."""
    frames, pos = track
    sel = slice(None, None, every)
    f = frames[sel].astype(np.float32)
    p = pos[sel]
    n = len(f)
    c0 = np.asarray(C.lin(trail_spec["c0"]))
    col = np.tile(c0, (n, 1))
    col[:, 3] = 1.0
    cloud.add(p, np.zeros((n, 3)), f, np.full(n, trail_spec["time"]), np.full(n, trail_spec["width"] * 0.9), col)


# ------------------------------------------------------------------------------------------------ sprites
def sprite(spec, coll, camera_target, mats_cache):
    img = M.image(spec["tex"])
    if img is None:
        return None
    key = spec["tex"]
    mat = mats_cache.get(key)
    if mat is None:
        frames = spec["frames"] or [{"t": 0, "rect": spec["rect"]}]
        mat = M.sprite_material("Sprite_" + spec["path"].split("/")[-1].split(" ")[0], img, frames, spec["texSize"], spec["fps"])
        mats_cache[key] = mat
    x, y, w, h = spec["rect"]
    ppu = spec["ppu"]
    px, py = spec["pivot"]
    x0, x1 = -px / ppu, (w - px) / ppu
    z0, z1 = -py / ppu, (h - py) / ppu
    me = bpy.data.meshes.new("SpriteQuad")
    # Unity sprite plane = local XY facing -Z; in Blender local space that is the XZ plane facing -Y
    me.from_pydata([(x0, 0, z0), (x1, 0, z0), (x1, 0, z1), (x0, 0, z1)], [], [(0, 1, 2, 3)])
    uv = me.uv_layers.new(name="UVMap")
    for i, co in enumerate(((0, 0), (1, 0), (1, 1), (0, 1))):
        uv.data[i].uv = co
    me.materials.append(mat)
    ob = bpy.data.objects.new(spec["path"].split("/")[-1], me)
    coll.objects.link(ob)
    ob.matrix_world = C.u2b_rows(spec["m"])
    if spec.get("facing") and camera_target is not None:
        con = ob.constraints.new("LOCKED_TRACK")
        con.target = camera_target
        con.track_axis = "TRACK_NEGATIVE_Y"
        con.lock_axis = "LOCK_Z"
    ob.visible_shadow = False
    ob.hide_render = not (spec["active"] and spec["enabled"])
    return ob
