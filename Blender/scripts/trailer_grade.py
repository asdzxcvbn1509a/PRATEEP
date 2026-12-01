"""PRATEEP trailer — the game's URP colour grading, rebuilt as compositor nodes.

Same order as URP's LutBuilderHdr (before the ACES tonemap, which Blender's "ACES 1.3" view transform does):
white balance (LMS) -> contrast in LogC around ACEScc mid grey -> colour filter -> split toning (in gamma 2.2,
soft light) -> saturation around Rec.709 luminance. Constants come from Unity's Color.hlsl / ColorUtils.
"""
import numpy as np

import trailer_common as C

LUMA = (0.2126729, 0.7151522, 0.0721750)
LIN_2_LMS = np.array([[3.90405e-1, 5.49941e-1, 8.92632e-3],
                      [7.08416e-2, 9.63172e-1, 1.35775e-3],
                      [2.31082e-2, 1.28021e-1, 9.36245e-1]])
LMS_2_LIN = np.array([[2.85847e+0, -1.62879e+0, -2.48910e-2],
                      [-2.10182e-1, 1.15820e+0, 3.24281e-4],
                      [-4.18120e-2, -1.18169e-1, 1.06867e+0]])
LOGC = dict(cut=0.011361, a=5.555556, b=0.047996, c=0.244161, d=0.386036, e=5.301883, f=0.092819)
ACESCC_MIDGRAY = 0.4135884


def wb_matrix(temperature, tint):
    t1, t2 = temperature / 65.0, tint / 65.0
    x = 0.31271 - t1 * (0.1 if t1 < 0 else 0.05)
    y = 2.87 * x - 3 * x * x - 0.27509507 + t2 * 0.05
    X, Y, Z = x / y, 1.0, (1 - x - y) / y
    lms = np.array([0.7328 * X + 0.4296 * Y - 0.1624 * Z,
                    -0.7036 * X + 1.6975 * Y + 0.0061 * Z,
                    0.0030 * X + 0.0136 * Y + 0.9834 * Z])
    coeff = np.array([0.949237, 1.03542, 1.08728]) / lms
    return LMS_2_LIN @ np.diag(coeff) @ LIN_2_LMS


class G:
    """Float math on compositor images (one node per operation)."""

    def __init__(self, ng):
        self.ng, self.N, self.L = ng, ng.nodes, ng.links

    def _in(self, sock, v):
        if isinstance(v, (int, float)):
            sock.default_value = float(v)
        else:
            self.L.new(v, sock)

    def m(self, op, a, b=0.0, c=None, clamp=False):
        n = self.N.new("ShaderNodeMath")
        n.operation = op
        n.use_clamp = clamp
        self._in(n.inputs[0], a)
        self._in(n.inputs[1], b)
        if c is not None:
            self._in(n.inputs[2], c)
        return n.outputs[0]

    def add(self, *xs):
        out = xs[0]
        for x in xs[1:]:
            out = self.m("ADD", out, x)
        return out

    def dot(self, chans, w):
        out = self.m("MULTIPLY", chans[0], w[0])
        for ch, k in zip(chans[1:], w[1:]):
            out = self.m("MULTIPLY_ADD", ch, k, out)
        return out

    def lerp(self, a, b, t):
        # a + (b - a) * t
        return self.m("MULTIPLY_ADD", self.m("SUBTRACT", b, a), t, a)

    def logc(self, x):
        k = LOGC
        hi = self.m("ADD", self.m("MULTIPLY", self.m("LOGARITHM", self.m("MAXIMUM", self.m("MULTIPLY_ADD", x, k["a"], k["b"]), 1e-6), 10.0), k["c"]), k["d"])
        lo = self.m("MULTIPLY_ADD", x, k["e"], k["f"])
        return self.lerp(lo, hi, self.m("GREATER_THAN", x, k["cut"]))

    def inv_logc(self, y):
        k = LOGC
        hi = self.m("DIVIDE", self.m("SUBTRACT", self.m("POWER", 10.0, self.m("DIVIDE", self.m("SUBTRACT", y, k["d"]), k["c"])), k["b"]), k["a"])
        lo = self.m("DIVIDE", self.m("SUBTRACT", y, k["f"]), k["e"])
        cut_y = k["e"] * k["cut"] + k["f"]
        return self.lerp(lo, hi, self.m("GREATER_THAN", y, cut_y))

    def soft_light(self, a, b):
        two_b = self.m("MULTIPLY", b, 2.0)
        r1 = self.add(self.m("MULTIPLY", self.m("MULTIPLY", a, b), 2.0),
                      self.m("MULTIPLY", self.m("MULTIPLY", a, a), self.m("SUBTRACT", 1.0, two_b)))
        r2 = self.add(self.m("MULTIPLY", self.m("SQRT", a), self.m("SUBTRACT", two_b, 1.0)),
                      self.m("MULTIPLY", self.m("MULTIPLY", a, 2.0), self.m("SUBTRACT", 1.0, b)))
        return self.lerp(r1, r2, self.m("GREATER_THAN", b, 0.4999))


def unity_grade(ng, img, post, extra_saturation=0.0):
    """Return the graded image socket."""
    g = G(ng)
    N, L = ng.nodes, ng.links
    sep = N.new("CompositorNodeSeparateColor")
    L.new(img, sep.inputs[0])
    ch = [sep.outputs[i] for i in range(3)]
    alpha = sep.outputs[3]

    wb = post.get("WhiteBalance", {})
    if wb.get("temperature", 0) or wb.get("tint", 0):
        M = wb_matrix(wb.get("temperature", 0.0), wb.get("tint", 0.0))
        ch = [g.dot(ch, M[i]) for i in range(3)]

    ca = post.get("ColorAdjustments", {})
    k = 1.0 + ca.get("contrast", 0.0) / 100.0
    if abs(k - 1.0) > 1e-4:
        ch = [g.inv_logc(g.m("MULTIPLY_ADD", g.m("SUBTRACT", g.logc(c), ACESCC_MIDGRAY), k, ACESCC_MIDGRAY)) for c in ch]

    cf = ca.get("colorFilter")
    if cf:
        lin = C.lin(cf)
        ch = [g.m("MULTIPLY", c, lin[i]) for i, c in enumerate(ch)]
    ch = [g.m("MAXIMUM", c, 0.0) for c in ch]

    st = post.get("SplitToning")
    if st:
        S, H = st.get("shadows", [0.5] * 3), st.get("highlights", [0.5] * 3)
        if any(abs(v - 0.5) > 1e-3 for v in S[:3] + H[:3]):
            gam = [g.m("POWER", c, 1 / 2.2) for c in ch]
            luma = g.m("ADD", g.dot([g.m("MINIMUM", x, 1.0) for x in gam], LUMA), st.get("balance", 0.0) / 100.0, clamp=True)
            inv = g.m("SUBTRACT", 1.0, luma)
            out = []
            for i, x in enumerate(gam):
                bs = g.m("MULTIPLY_ADD", inv, S[i] - 0.5, 0.5)
                bh = g.m("MULTIPLY_ADD", luma, H[i] - 0.5, 0.5)
                x = g.soft_light(g.soft_light(x, bs), bh)
                out.append(g.m("POWER", g.m("MAXIMUM", x, 0.0), 2.2))
            ch = out

    s = 1.0 + (ca.get("saturation", 0.0) + extra_saturation) / 100.0
    if abs(s - 1.0) > 1e-4:
        luma = g.dot(ch, LUMA)
        ch = [g.m("MULTIPLY_ADD", g.m("SUBTRACT", c, luma), s, luma) for c in ch]

    comb = N.new("CompositorNodeCombineColor")
    for i in range(3):
        L.new(ch[i], comb.inputs[i])
    L.new(alpha, comb.inputs[3])
    return comb.outputs[0]
