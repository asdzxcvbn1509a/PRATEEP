"""PRATEEP trailer — shared paths, beat grid, Unity data loading and Unity -> Blender conversion (Blender 5.3).

Unity is left-handed with Y up; Blender is right-handed with Z up. Swapping Y and Z (P) maps one onto the other
without mirroring the scene:  p_B = P p_U,  M_B = P M_U P,  and triangle winding must be reversed.
"""
import json
import math
import os
import sys

import numpy as np

import bpy
from mathutils import Matrix, Vector

# ------------------------------------------------------------------------------------------------ paths
ROOT = r"C:\Code\game2"
TRAILER = os.path.join(ROOT, "Trailer")
DATA = os.path.join(TRAILER, "data")
SCENES = os.path.join(TRAILER, "scenes")
SHOTS = os.path.join(TRAILER, "shots")
AUDIO = os.path.join(TRAILER, "audio")
REVIEW = os.path.join(TRAILER, "review")
ASSETS = os.path.join(ROOT, "Prateep", "Assets")
FONT = os.path.join(ASSETS, "Downloads", "Session3", "Fonts", "Futura Bold.TTF")
PALETTE = os.path.join(ASSETS, "_Game", "Art", "Materials", "palette.json")
TEXTURES = os.path.join(ASSETS, "_Game", "Art", "Textures")
SFX = os.path.join(ASSETS, "_Game", "Audio", "SFX")
MUSIC = os.path.join(ASSETS, "_Game", "Audio", "Music")
CAPTURES = os.path.join(ROOT, "Docs", "img", "captures")
SCRATCH = os.environ.get("PRATEEP_SCRATCH", os.path.join(os.environ.get("TEMP", TRAILER), "prateep_trailer"))

STAGES = ["Stage1_LotusDawn", "Stage2_NagaRiver", "Stage3_YiPeng", "Ending"]

# ------------------------------------------------------------------------------------------------ timing
REPLAY_FPS = 60          # the Unity tape and the stage scenes run at 60 frames per second
OUT_FPS = 30             # the trailer
BPM = 100
BEAT = OUT_FPS * 60 // BPM   # 18 output frames
BAR = BEAT * 4               # 72 output frames = 2.4 s


def bars(n):
    return int(round(n * BAR))


def beats(n):
    return int(round(n * BEAT))


# ------------------------------------------------------------------------------------------------ args
def args():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    out, key = {}, None
    for a in argv:
        if a.startswith("--"):
            key = a[2:]
            out[key] = True
        elif key is not None:
            out[key] = a
            key = None
    return out


def log(*a):
    print("[TRAILER]", *a, flush=True)


# ------------------------------------------------------------------------------------------------ colour
def srgb_to_linear(c):
    c = float(c)
    if c <= 0.04045:
        return c / 12.92
    return ((c + 0.055) / 1.055) ** 2.4


def lin(rgba, alpha=None):
    """Unity colour (gamma space, may be HDR) -> Blender linear RGBA."""
    r, g, b = (srgb_to_linear(x) for x in rgba[:3])
    a = rgba[3] if len(rgba) > 3 else 1.0
    return (r, g, b, a if alpha is None else alpha)


def hexlin(h, alpha=1.0):
    h = h.lstrip("#")
    return lin([int(h[i:i + 2], 16) / 255.0 for i in (0, 2, 4)], alpha)


# ------------------------------------------------------------------------------------------------ space
_PERM = [0, 2, 1, 3]


def u2b_vec(v):
    return Vector((v[0], v[2], v[1]))


def u2b_rows(rows):
    """Unity row-major 4x4 (16 floats) or 3x4 (12 floats) -> Blender Matrix."""
    m = np.zeros((4, 4))
    m[:3, :] = np.asarray(rows[:12], dtype=np.float64).reshape(3, 4)
    m[3, :] = rows[12:16] if len(rows) >= 16 else (0, 0, 0, 1)
    m = m[_PERM][:, _PERM]
    return Matrix(m.tolist())


def u2b_rows_np(arr):
    """(N, 12) rows-0..2 matrices -> (N, 4, 4) Blender matrices (numpy)."""
    n = arr.shape[0]
    m = np.zeros((n, 4, 4))
    m[:, :3, :] = arr.reshape(n, 3, 4)
    m[:, 3, 3] = 1.0
    return m[:, _PERM][:, :, _PERM]


def unity_look(pos, target, fov_deg, cam_obj):
    """Place a Blender camera like a Unity camera at pos looking at target with vertical fov."""
    p, t = u2b_vec(pos), u2b_vec(target)
    d = (t - p).normalized()
    cam_obj.location = p
    cam_obj.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()
    cam_obj.data.sensor_fit = "VERTICAL"
    cam_obj.data.angle_y = math.radians(fov_deg)


# ------------------------------------------------------------------------------------------------ data
class StageData:
    """Layout (Edit mode export) + replay tape (Play mode) of one Unity scene."""

    def __init__(self, scene):
        self.scene = scene
        self.dir = os.path.join(DATA, scene)
        with open(os.path.join(self.dir, "layout.json"), encoding="utf-8") as fh:
            self.layout = json.load(fh)
        with open(os.path.join(self.dir, "meshes.json"), encoding="utf-8") as fh:
            self.mesh_index = json.load(fh)
        self.mesh_bin = np.fromfile(os.path.join(self.dir, "meshes.bin"), dtype=np.uint8)
        rp = os.path.join(self.dir, "replay.json")
        self.replay = None
        if os.path.exists(rp):
            with open(rp, encoding="utf-8") as fh:
                self.replay = json.load(fh)
            xf = np.fromfile(os.path.join(self.dir, "xforms.bin"), dtype=np.uint8)
            rec = np.dtype([("f", "<i4"), ("o", "<i4"), ("m", "<f4", (12,))])
            self.xforms = xf.view(rec)
            cam = np.fromfile(os.path.join(self.dir, "camera.bin"), dtype=np.uint8)
            crec = np.dtype([("f", "<i4"), ("m", "<f4", (12,)), ("fov", "<f4")])
            self.camera = cam.view(crec)
        self.events = self.replay["events"] if self.replay else []
        self.frames = self.replay["frames"] if self.replay else 1

    # -------------------------------------------------------------------------- meshes
    def mesh_arrays(self, key):
        e = self.mesh_index[key]
        n = e["verts"]
        pos = self.mesh_bin[e["pos"]:e["pos"] + n * 12].view("<f4").reshape(n, 3)
        nrm = self.mesh_bin[e["nrm"]:e["nrm"] + n * 12].view("<f4").reshape(n, 3) if "nrm" in e else None
        uv = self.mesh_bin[e["uv"]:e["uv"] + n * 8].view("<f4").reshape(n, 2) if "uv" in e else None
        subs = []
        for off, count in e["subs"]:
            if off < 0:
                subs.append(np.zeros((0, 3), dtype=np.int32))
            else:
                off = int(off)
                subs.append(self.mesh_bin[off:off + int(count) * 4].view("<i4").reshape(-1, 3))
        return e["name"], pos, nrm, uv, subs

    def find_mesh_key(self, key, name="", verts=0):
        if key in self.mesh_index:
            return key
        for k, e in self.mesh_index.items():
            if e["name"] == name and (not verts or e["verts"] == verts):
                return k
        return None

    # -------------------------------------------------------------------------- events
    def event(self, type_, name=None, nth=0, after=0):
        """Replay frame (60 Hz) of the nth event of a type whose name contains `name`."""
        hits = [e for e in self.events if e["type"] == type_ and (name is None or name in e["name"]) and e["f"] >= after]
        if not hits:
            raise KeyError(f"{self.scene}: no event {type_} {name}")
        return hits[min(nth, len(hits) - 1)]

    def player_track(self):
        """(frames, (N,3) Blender positions) of the player root, or None."""
        if not self.replay:
            return None
        objs = [o for o in self.replay["objects"] if o["kind"] == "node"]
        if not objs:
            return None
        sel = self.xforms[self.xforms["o"] == objs[0]["idx"]]
        m = u2b_rows_np(sel["m"].astype(np.float64))
        return sel["f"].copy(), m[:, :3, 3].copy()


def player_pos_at(track, frame):
    frames, pos = track
    i = int(np.searchsorted(frames, frame))
    i = max(0, min(i, len(frames) - 1))
    return Vector(pos[i])


# ------------------------------------------------------------------------------------------------ blender helpers
def collection(name, parent=None):
    c = bpy.data.collections.get(name)
    if c is None:
        c = bpy.data.collections.new(name)
        (parent or bpy.context.scene.collection).children.link(c)
    return c


def fcurve_keys(obj_or_id, data_path, index, frames, values, interp=None):
    """Write many keyframes at once (slotted actions, Blender 4.4+)."""
    ad = obj_or_id.animation_data or obj_or_id.animation_data_create()
    if ad.action is None:
        ad.action = bpy.data.actions.new(obj_or_id.name + "Action")
    fc = ad.action.fcurve_ensure_for_datablock(obj_or_id, data_path, index=index)
    n = len(frames)
    fc.keyframe_points.add(n)
    co = np.empty(n * 2, dtype=np.float32)
    co[0::2] = frames
    co[1::2] = values
    fc.keyframe_points.foreach_set("co", co)
    if interp:
        fc.keyframe_points.foreach_set("interpolation", [bpy.types.Keyframe.bl_rna.properties["interpolation"]
                                                         .enum_items[interp].value] * n)
    fc.update()
    return fc


def set_engine(scene, samples=32, res=(1920, 1080), fps=OUT_FPS):
    scene.render.engine = "BLENDER_EEVEE"
    scene.render.resolution_x, scene.render.resolution_y = res
    scene.render.resolution_percentage = 100
    scene.render.fps = fps
    scene.eevee.taa_render_samples = samples
    scene.view_settings.view_transform = os.environ.get("PRATEEP_VIEW", "ACES 1.3")
    try:
        scene.view_settings.look = "None"
    except Exception:
        pass
