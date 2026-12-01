"""PRATEEP trailer — Unity materials rebuilt as Blender node materials.

Each Unity material arrives as a generic dump of its shader properties (TrailerExport.MaterialJson). The custom
PRATEEP shaders are ported node for node:
  * Universal Render Pipeline/Lit        -> Principled BSDF (+ base/emission maps, alpha)
  * Prateep/ScrollingSurface (water, fire) -> scrolled texture * tint * detail, fresnel rim, emission
  * Prateep/Hologram (paths, portals)      -> additive emission with fresnel, scanlines, pulse, vertical fade
Time comes from a driver "frame / 60" (a simple expression, so it also runs with Python auto-exec disabled).
"""
import math
import os

import bpy

import trailer_common as C

_images = {}


def image(path):
    if not path or not os.path.exists(path):
        return None
    img = _images.get(path)
    if img is None:
        img = bpy.data.images.load(path, check_existing=True)
        _images[path] = img
    return img


# ------------------------------------------------------------------------------------------------ node helpers
class NB:
    """Tiny node-building helper."""

    def __init__(self, tree):
        self.t = tree
        self.n = tree.nodes
        self.l = tree.links
        self.x = 0

    def new(self, kind, **inputs):
        node = self.n.new(kind)
        node.location = (self.x, 0)
        self.x += 40
        for k, v in inputs.items():
            if k.startswith("_"):
                setattr(node, k[1:], v)
            else:
                self.set(node.inputs[k], v)
        return node

    def set(self, sock, v):
        if hasattr(v, "bl_idname") or hasattr(v, "is_output"):  # node or socket -> link
            self.link(v, sock)
        else:
            sock.default_value = v

    def link(self, a, b):
        a = a.outputs[0] if hasattr(a, "outputs") and not hasattr(a, "is_output") else a
        self.l.new(a, b)

    def math(self, op, a, b=0.0, clamp=False, c=None):
        m = self.new("ShaderNodeMath", _operation=op, _use_clamp=clamp)
        self.set(m.inputs[0], a)
        self.set(m.inputs[1], b)
        if c is not None:
            self.set(m.inputs[2], c)
        return m

    def vmath(self, op, a, b=None, scale=None):
        m = self.new("ShaderNodeVectorMath", _operation=op)
        self.set(m.inputs[0], a)
        if b is not None:
            self.set(m.inputs[1], b)
        if scale is not None:
            self.set(m.inputs["Scale"], scale)
        return m

    def mix(self, blend, fac, a, b):
        m = self.new("ShaderNodeMix", _data_type="RGBA", _blend_type=blend)
        self.set(m.inputs[0], fac)
        self.set(m.inputs[6], a)
        self.set(m.inputs[7], b)
        return m.outputs[2]

    def time(self, fps=C.REPLAY_FPS):
        v = self.new("ShaderNodeValue")
        d = v.outputs[0].driver_add("default_value").driver
        d.type = "SCRIPTED"
        d.expression = f"frame / {fps}"
        return v.outputs[0]

    def rgb(self, c):
        n = self.new("ShaderNodeRGB")
        n.outputs[0].default_value = c
        return n.outputs[0]

    def value(self, v):
        n = self.new("ShaderNodeValue")
        n.outputs[0].default_value = v
        return n.outputs[0]

    def tex(self, img, vector=None, extension="REPEAT", interp="Linear", alpha_mode=None):
        t = self.new("ShaderNodeTexImage", _image=img, _extension=extension, _interpolation=interp)
        if vector is not None:
            self.link(vector, t.inputs[0])
        return t


def new_material(name):
    m = bpy.data.materials.get(name)
    if m is not None:
        bpy.data.materials.remove(m)
    m = bpy.data.materials.new(name)
    try:
        m.use_nodes = True
    except Exception:
        pass
    for n in list(m.node_tree.nodes):
        m.node_tree.nodes.remove(n)
    return m


def finish(m, nb, shader_out, blended=False, cull=False, shadow=True):
    out = nb.new("ShaderNodeOutputMaterial")
    nb.link(shader_out, out.inputs["Surface"])
    if blended:
        m.surface_render_method = "BLENDED"
        try:
            m.use_transparency_overlap = True
        except Exception:
            pass
    m.use_backface_culling = cull
    if not shadow:
        try:
            m.use_transparent_shadow = True
        except Exception:
            pass
    return m


def uv_st(nb, st, extra_offset=None):
    """Unity TRANSFORM_TEX: uv * scale + offset (Blender Mapping: scale then translate)."""
    tc = nb.new("ShaderNodeTexCoord")
    mp = nb.new("ShaderNodeMapping", _vector_type="POINT")
    nb.link(tc.outputs["UV"], mp.inputs["Vector"])
    mp.inputs["Scale"].default_value = (st[0], st[1], 1.0)
    if extra_offset is None:
        mp.inputs["Location"].default_value = (st[2], st[3], 0.0)
        return mp.outputs[0]
    add = nb.vmath("ADD", mp.outputs[0], extra_offset)
    return add.outputs[0]


# ------------------------------------------------------------------------------------------------ shaders
def lit(name, p, kw, emission_gain=1.0):
    m = new_material(name)
    nb = NB(m.node_tree)
    bsdf = nb.new("ShaderNodeBsdfPrincipled")
    base = p.get("_BaseColor", p.get("_Color", [1, 1, 1, 1]))
    transparent = p.get("_Surface", 0) == 1
    col = nb.rgb(C.lin(base))
    bm = p.get("_BaseMap") or p.get("_MainTex")
    img = image(bm["path"]) if bm else None
    if img is not None:
        t = nb.tex(img, uv_st(nb, bm["st"]))
        col = nb.mix("MULTIPLY", 1.0, col, t.outputs["Color"])
    nb.link(col, bsdf.inputs["Base Color"])
    bsdf.inputs["Metallic"].default_value = p.get("_Metallic", 0.0)
    bsdf.inputs["Roughness"].default_value = max(0.03, 1.0 - p.get("_Smoothness", 0.5))
    if transparent:
        bsdf.inputs["Alpha"].default_value = base[3]
    if "_EMISSION" in kw:
        e = p.get("_EmissionColor", [0, 0, 0, 1])
        ecol = nb.rgb(C.lin(e))
        em = p.get("_EmissionMap")
        eimg = image(em["path"]) if em else None
        if eimg is not None:
            et = nb.tex(eimg, uv_st(nb, em["st"]))
            ecol = nb.mix("MULTIPLY", 1.0, ecol, et.outputs["Color"])
        nb.link(ecol, bsdf.inputs["Emission Color"])
        bsdf.inputs["Emission Strength"].default_value = emission_gain
    return finish(m, nb, bsdf, blended=transparent, cull=p.get("_Cull", 2) == 2)


def scrolling(name, p, kw, sun=None):
    """Prateep/ScrollingSurface: water and naga fire (Unity: no environment reflections, sun-only Blinn-Phong)."""
    m = new_material(name)
    nb = NB(m.node_tree)
    t = nb.time()
    # class ScrollingUVs sets the _MainTex offset to rate * time; the rate lives on the object ("scroll")
    attr = nb.new("ShaderNodeAttribute", _attribute_type="OBJECT", _attribute_name="scroll")
    scroll = nb.vmath("SCALE", attr.outputs["Vector"], scale=1.0)
    nb.link(t, scroll.inputs["Scale"])
    mt = p.get("_MainTex", {"path": "", "st": [1, 1, 0, 0]})
    uv_main = uv_st(nb, [mt["st"][0], mt["st"][1], 0, 0], scroll.outputs[0])
    img = image(mt["path"])
    tex_rgb = nb.tex(img, uv_main).outputs["Color"] if img else nb.rgb((1, 1, 1, 1))
    # detail: uv * _DetailScale + time * _DetailScroll
    det_img = image(p.get("_DetailTex", {}).get("path", ""))
    tint = nb.rgb(C.lin(p.get("_Color", [1, 1, 1, 1])))
    base = nb.mix("MULTIPLY", 1.0, tex_rgb, tint)
    if det_img is not None:
        tc = nb.new("ShaderNodeTexCoord")
        ds = p.get("_DetailScale", 1.0)
        dsc = p.get("_DetailScroll", [0, 0, 0, 0])
        d_uv = nb.vmath("SCALE", tc.outputs["UV"], scale=ds)
        d_off = nb.vmath("SCALE", (dsc[0], dsc[1], 0.0), scale=1.0)
        nb.link(t, d_off.inputs["Scale"])
        d_sum = nb.vmath("ADD", d_uv.outputs[0], d_off.outputs[0])
        det = nb.tex(det_img, d_sum.outputs[0]).outputs["Color"]
        det2 = nb.mix("MULTIPLY", 1.0, det, (2.0, 2.0, 2.0, 1.0))
        detf = nb.mix("MIX", p.get("_DetailStrength", 0.3), (1, 1, 1, 1), det2)
        base = nb.mix("MULTIPLY", 1.0, base, detf)
    bsdf = nb.new("ShaderNodeBsdfPrincipled")
    nb.link(base, bsdf.inputs["Base Color"])
    bsdf.inputs["Roughness"].default_value = max(0.05, (1.0 - p.get("_Smoothness", 0.5)) * 0.8)
    bsdf.inputs["Specular IOR Level"].default_value = 0.0
    # fresnel rim: pow(1 - n.v, power) * fresnelColor
    lw = nb.new("ShaderNodeLayerWeight", Blend=0.5)
    fpow = nb.math("POWER", lw.outputs["Facing"], p.get("_FresnelPower", 3.0))
    fres_node = nb.new("ShaderNodeMix", _data_type="RGBA", _blend_type="MIX")  # black -> fresnel colour
    nb.link(fpow, fres_node.inputs[0])
    fres_node.inputs[6].default_value = (0, 0, 0, 1)
    fres_node.inputs[7].default_value = C.lin(p.get("_FresnelColor", [0, 0, 0, 1]))
    emis = fres_node.outputs[2]
    if "_EMISSION" in kw or any(c > 0 for c in p.get("_EmissionColor", [0, 0, 0])[:3]):
        ec = nb.rgb(C.lin(p.get("_EmissionColor", [0, 0, 0, 1])))
        etex = nb.mix("MIX", p.get("_EmissionFromTex", 0.0), (1, 1, 1, 1), base)
        eterm = nb.mix("MULTIPLY", 1.0, ec, etex)
        emis = nb.mix("ADD", 1.0, emis, eterm)
    if sun is not None:
        smooth = p.get("_Smoothness", 0.5)
        geo = nb.new("ShaderNodeNewGeometry")
        h = nb.vmath("NORMALIZE", nb.vmath("ADD", geo.outputs["Incoming"], sun["dir"]))
        ndh = nb.vmath("DOT_PRODUCT", geo.outputs["Normal"], h).outputs["Value"]
        spec = nb.math("MULTIPLY", nb.math("POWER", nb.math("MAXIMUM", ndh, 0.0), 2 ** (10 * smooth + 1)), smooth)
        sc = C.lin(p.get("_SpecColor2", [1, 1, 1, 1]))
        scol = tuple(sun["color"][i] * sc[i] for i in range(3)) + (1.0,)
        sterm = nb.new("ShaderNodeMix", _data_type="RGBA", _blend_type="MIX")
        nb.link(spec, sterm.inputs[0])
        sterm.inputs[6].default_value = (0, 0, 0, 1)
        sterm.inputs[7].default_value = scol
        emis = nb.mix("ADD", 1.0, emis, sterm.outputs[2])
    nb.link(emis, bsdf.inputs["Emission Color"])
    bsdf.inputs["Emission Strength"].default_value = 1.0
    return finish(m, nb, bsdf, cull=False)


def holo(name, p, kw):
    """Prateep/Hologram: additive, unlit."""
    m = new_material(name)
    nb = NB(m.node_tree)
    t = nb.time()
    col = C.lin(p.get("_Color", [1, 1, 1, 1]))
    # fresnel
    lw = nb.new("ShaderNodeLayerWeight", Blend=0.5)
    fres = nb.math("MULTIPLY", nb.math("POWER", lw.outputs["Facing"], p.get("_FresnelPower", 2.0)), p.get("_FresnelBoost", 1.0))
    # pattern = tex.r * tex.a (white when the material has no texture)
    mt = p.get("_MainTex")
    img = image(mt["path"]) if mt else None
    if img is not None:
        tx = nb.tex(img, uv_st(nb, mt["st"]))
        sep = nb.new("ShaderNodeSeparateColor")
        nb.link(tx.outputs["Color"], sep.inputs[0])
        pattern = nb.math("MULTIPLY", sep.outputs[0], tx.outputs["Alpha"])
    else:
        pattern = nb.value(1.0)
    inten = nb.math("ADD", nb.math("ADD", nb.math("MULTIPLY", pattern, p.get("_PatternGain", 0.6)), fres), p.get("_Base", 0.25))
    # scanlines along world height (Unity y = Blender z)
    dens = p.get("_ScanDensity", 0.0)
    if dens > 0:
        geo = nb.new("ShaderNodeNewGeometry")
        sxyz = nb.new("ShaderNodeSeparateXYZ")
        nb.link(geo.outputs["Position"], sxyz.inputs[0])
        arg = nb.math("SUBTRACT", nb.math("MULTIPLY", sxyz.outputs["Z"], dens), nb.math("MULTIPLY", t, p.get("_ScanSpeed", 1.0)))
        scan = nb.math("ADD", 0.65, nb.math("MULTIPLY", nb.math("SINE", nb.math("MULTIPLY", arg, 6.2831)), 0.35))
        inten = nb.math("MULTIPLY", inten, scan)
    pulse_amt = p.get("_Pulse", 0.0)
    if pulse_amt > 0:
        s = nb.math("SINE", nb.math("MULTIPLY", t, 2.2))
        pulse = nb.math("ADD", 1.0 - pulse_amt, nb.math("MULTIPLY", nb.math("ADD", 0.5, nb.math("MULTIPLY", s, 0.5)), pulse_amt))
        inten = nb.math("MULTIPLY", inten, pulse)
    fade_v = p.get("_FadeV", 0.0)
    if fade_v > 0:
        tc = nb.new("ShaderNodeTexCoord")
        sxy = nb.new("ShaderNodeSeparateXYZ")
        nb.link(tc.outputs["UV"], sxy.inputs[0])
        fade = nb.math("SUBTRACT", 1.0, sxy.outputs["Y"], clamp=True)
        f2 = nb.new("ShaderNodeMix", _data_type="FLOAT")
        f2.inputs[0].default_value = fade_v
        f2.inputs[2].default_value = 1.0
        nb.link(fade, f2.inputs[3])
        inten = nb.math("MULTIPLY", inten, f2.outputs[0])
    em = nb.new("ShaderNodeEmission", Color=col)
    nb.link(inten, em.inputs["Strength"])
    tr = nb.new("ShaderNodeBsdfTransparent")
    add = nb.new("ShaderNodeAddShader")
    nb.link(em, add.inputs[0])
    nb.link(tr, add.inputs[1])
    return finish(m, nb, add, blended=True, cull=False, shadow=False)


def particle_material(name="PRT_FX", additive=True):
    """Glowing soft dot for the Geometry Nodes particles: colour/alpha come from instancer attributes."""
    m = new_material(name)
    nb = NB(m.node_tree)
    ac = nb.new("ShaderNodeAttribute", _attribute_type="INSTANCER", _attribute_name="pcol")
    aa = nb.new("ShaderNodeAttribute", _attribute_type="INSTANCER", _attribute_name="palpha")
    lw = nb.new("ShaderNodeLayerWeight", Blend=0.5)
    soft = nb.math("POWER", nb.math("SUBTRACT", 1.0, lw.outputs["Facing"], clamp=True), 1.5)
    strength = nb.math("MULTIPLY", nb.math("MULTIPLY", aa.outputs["Fac"], soft), 6.0)
    em = nb.new("ShaderNodeEmission")
    nb.link(ac.outputs["Color"], em.inputs["Color"])
    nb.link(strength, em.inputs["Strength"])
    tr = nb.new("ShaderNodeBsdfTransparent")
    add = nb.new("ShaderNodeAddShader")
    nb.link(em, add.inputs[0])
    nb.link(tr, add.inputs[1])
    return finish(m, nb, add, blended=True, cull=False, shadow=False)


def sprite_material(name, img, frames, tex_size, fps):
    """Class candle flame flipbook: the frames sit on a regular grid of the sprite sheet."""
    m = new_material(name)
    nb = NB(m.node_tree)
    w, h = tex_size
    fw, fh = frames[0]["rect"][2], frames[0]["rect"][3]
    cols = max(1, int(round(w / fw)))
    n = len(frames)
    t = nb.time()
    idx = nb.math("MODULO", nb.math("FLOOR", nb.math("MULTIPLY", t, fps)), n)
    # frame i at (col, row) with rows counted from the top of the sheet (rects have y from the bottom)
    first_y = frames[0]["rect"][1]
    col = nb.math("MODULO", idx, cols)
    row = nb.math("FLOOR", nb.math("DIVIDE", idx, cols))
    ox = nb.math("MULTIPLY", col, fw / w)
    oy = nb.math("SUBTRACT", first_y / h, nb.math("MULTIPLY", row, fh / h))
    comb = nb.new("ShaderNodeCombineXYZ")
    nb.link(ox, comb.inputs[0])
    nb.link(oy, comb.inputs[1])
    tc = nb.new("ShaderNodeTexCoord")
    sc = nb.vmath("MULTIPLY", tc.outputs["UV"], (fw / w, fh / h, 1.0))
    uv = nb.vmath("ADD", sc.outputs[0], comb.outputs[0])
    tx = nb.tex(img, uv.outputs[0], extension="CLIP")
    em = nb.new("ShaderNodeEmission")
    nb.link(tx.outputs["Color"], em.inputs["Color"])
    em.inputs["Strength"].default_value = 2.5
    tr = nb.new("ShaderNodeBsdfTransparent")
    mixs = nb.new("ShaderNodeMixShader")
    nb.link(tx.outputs["Alpha"], mixs.inputs[0])
    nb.link(tr, mixs.inputs[1])
    nb.link(em, mixs.inputs[2])
    return finish(m, nb, mixs, blended=True, cull=False, shadow=False)


def text_material(name, rgba, strength=1.2):
    m = new_material(name)
    nb = NB(m.node_tree)
    em = nb.new("ShaderNodeEmission", Color=C.lin(rgba), Strength=strength)
    return finish(m, nb, em)


def build(name, spec, sun=None):
    shader = spec.get("shader", "")
    p = spec.get("props", {})
    kw = spec.get("keywords", [])
    if shader == "Prateep/ScrollingSurface":
        return scrolling(name, p, kw, sun)
    if shader == "Prateep/Hologram":
        return holo(name, p, kw)
    if shader == "Prateep/GradientSky":
        return None
    if shader.startswith("Universal Render Pipeline/Particles"):
        return None
    return lit(name, p, kw)


def build_all(layout, sun=None):
    out = {}
    for name, spec in layout["materials"].items():
        try:
            m = build(name, spec, sun)
        except Exception as e:  # keep going: a grey fallback is better than no scene
            C.log("material failed", name, e)
            m = None
        if m is not None:
            out[name] = m
    return out
