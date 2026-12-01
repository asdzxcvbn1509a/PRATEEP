"""PRATEEP trailer — the shot list, camera rigs and shot rendering.

blender -b Trailer/scenes/<Scene>.blend --python trailer_shots.py -- [--quality animatic|final] [--only A4,A5a]
Renders every shot of the open scene to Trailer/shots/<id>.mp4 (30 fps; a 12-frame tail handle for dissolves) and a
mid-shot thumbnail to Trailer/review/thumbs/<id>.jpg, and keeps one camera per shot (Cam_<id>) in the .blend.

Shots are anchored to recorded gameplay events (waypoints, FX bursts, animation clips), so they stay on the action
if the stage is re-recorded. Positions are given in Unity coordinates (x, y up, z forward), like the game's levels.
Stage timelines run at 60 fps: speed 1.0 renders every 2nd frame, 0.5 every frame (slow motion), 2.0 every 4th.
"""
import json
import math
import os
import shutil
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import numpy as np  # noqa: E402

import bpy  # noqa: E402
from mathutils import Vector  # noqa: E402

import trailer_common as C  # noqa: E402

BAR, BEAT = C.BAR, C.BEAT
HANDLE = 12  # extra output frames after every shot (used by dissolves)


def K(u, pos, tgt, fov=45.0):
    return (u, pos, tgt, fov)


def ev(type_, name, nth=0, offset=0.0):
    return ("event", type_, name, nth, offset)


# ------------------------------------------------------------------------------------------------ the shot list
# length is in output frames (30 fps); the edit places the shots back to back in this order.
SHOTS = [
    # ---- prologue (bars 1-5) + title (6-7)
    dict(id="P1_summit_dark", scene="Stage3_YiPeng", start=("frame", 60), length=2 * BAR, speed=1.0,
         cam=dict(kind="keys", keys=[K(0, (5.5, 9.0, 51.0), (0, 8.0, 74), 38), K(1, (3.0, 8.2, 57.0), (0, 8.0, 74), 34)]),
         look=dict(exposure=-0.7, saturation=-30), hide=["player", "lanterns"], fstop=5.6),
    dict(id="P2_pond_shadow", scene="Stage1_LotusDawn", start=("frame", 0), length=2 * BAR, speed=1.0,
         cam=dict(kind="keys", keys=[K(0, (24, 30, -28), (0, 0, 46), 48), K(1, (15, 17, -15), (0, 0, 42), 48)]),
         look=dict(exposure=-2.0, saturation=-55, gain=(0.62, 0.66, 1.0)), hide=["player"], fstop=11),
    dict(id="P3_orb_ignite", scene="Titles", camera="Cam_Orb", start=("frame", 1), length=BAR),
    dict(id="T1_logo", scene="Titles", camera="Cam_Logo", start=("frame", 1), length=2 * BAR),
    # ---- act I: Lotus Dawn (bars 8-15)
    dict(id="A1_dawn_crane", scene="Stage1_LotusDawn", start=("frame", 30), length=2 * BAR, speed=1.0,
         cam=dict(kind="keys", keys=[K(0, (11, 21, -13), (0, 2, 32), 46), K(1, (4.5, 5.5, -5.5), (0, 1.0, 10), 46)]),
         fstop=8),
    dict(id="A2_pier_roll", scene="Stage1_LotusDawn", start=("frame", 150), length=BAR, speed=1.0,
         cam=dict(kind="follow", offset=(2.4, 1.1, -3.2), target=(0, 0.2, 2.5), smooth=0.35, fov=42), fstop=2.8),
    dict(id="A3_pad_jumps", scene="Stage1_LotusDawn", start=ev("wp", "WP06 jump", 0, -0.5), length=BAR, speed=0.5,
         cam=dict(kind="follow", offset=(4.6, 1.0, 0.8), target=(0, 0.3, 0.6), smooth=0.5, fov=40), fstop=2.8),
    dict(id="A4_gong_bridge", scene="Stage1_LotusDawn", start=ev("fx", "FX_Gong", 0, -0.45), length=BAR, speed=1.0,
         cam=dict(kind="keys", keys=[K(0, (7.5, 4.2, 36.0), (0, 0.8, 46.0), 46), K(1, (6.5, 3.6, 38.0), (0.6, 0.3, 47.5), 46)]),
         fstop=5.6),
    dict(id="A5a_jewel_blue", scene="Stage1_LotusDawn", start=ev("fx", "FX_Collect", 0, -0.75), length=2 * BEAT, speed=1.0,
         cam=dict(kind="track", pos=(6.8, 2.2, 55.8), target=(0, 0.4, 0), smooth=0.25, fov=36), fstop=2.4),
    dict(id="A5b_jewel_green", scene="Stage1_LotusDawn", start=ev("fx", "FX_Collect", 1, -0.75), length=2 * BEAT, speed=1.0,
         cam=dict(kind="track", pos=(11.8, 3.8, 62.4), target=(0, 0.4, 0), smooth=0.25, fov=36), fstop=2.4),
    dict(id="A5c_jewel_pink", scene="Stage1_LotusDawn", start=ev("fx", "FX_Collect", 2, -0.75), length=2 * BEAT, speed=1.0,
         cam=dict(kind="track", pos=(-6.6, 6.2, 66.8), target=(0, 0.3, 0), smooth=0.25, fov=38), fstop=4),
    dict(id="A5d_gate_seals", scene="Stage1_LotusDawn", start=ev("fx", "FX_Collect", 2, -0.35), length=2 * BEAT, speed=1.0,
         cam=dict(kind="keys", keys=[K(0, (0.6, 2.4, 71.6), (0, 2.6, 79.2), 40), K(1, (0.3, 2.5, 72.6), (0, 2.6, 79.2), 40)]),
         fstop=4),
    dict(id="A6_altar_ignite", scene="Stage1_LotusDawn", start=ev("wp", "WP35 through gate", 0, -0.2), length=BAR, speed=1.0,
         cam=dict(kind="keys", keys=[K(0, (3.5, 2.6, 80.5), (0, 2.0, 88.6), 44), K(1, (2.6, 2.2, 82.0), (0, 2.6, 88.6), 42)]),
         fstop=4),
    # ---- act II: Naga River (bars 16-23)
    dict(id="B1_river_wide", scene="Stage2_NagaRiver", start=("frame", 40), length=2 * BAR, speed=1.0,
         cam=dict(kind="keys", keys=[K(0, (-17, 10, 42), (6, 0, 88), 46), K(1, (-12.5, 7.5, 60), (6, 0, 100), 46)]),
         fstop=8),
    dict(id="B2_wind_vent", scene="Stage2_NagaRiver", start=ev("fx", "FX_Wind", 0, -0.55), length=BAR, speed=1.0,
         cam=dict(kind="track", pos=(3.0, 6.5, 8.0), target=(0, 1.0, 1.5), smooth=0.35, fov=52), fstop=5.6),
    dict(id="B3_stone_floodgate", scene="Stage2_NagaRiver", start=ev("anim", "Floodgate_Open", 0, -2.0), length=2 * BAR,
         speed=1.0, cam=dict(kind="keys", keys=[K(0, (-11, 12.5, 29.5), (-1, 7.5, 40.5), 44), K(1, (-9, 11.5, 33.5), (1, 8.0, 42.5), 44)]),
         fstop=5.6),
    dict(id="B4_fireballs", scene="Stage2_NagaRiver", start=ev("wp", "WP22 jump", 0, -0.5), length=BAR, speed=0.5,
         cam=dict(kind="track", pos=(-3.5, 2.6, 69.0), target=(0, 0.4, 0), smooth=0.4, fov=44), fstop=4),
    dict(id="B5_royal_barge", scene="Stage2_NagaRiver", start=ev("wp", "WP31 ride 12", 0, 1.5), length=BAR, speed=1.0,
         cam=dict(kind="follow", offset=(-7.5, 6.5, -6.0), target=(0, 0, 2.0), smooth=0.6, fov=46), fstop=8),
    dict(id="B6_naga_bridge", scene="Stage2_NagaRiver", start=ev("anim", "Drawbridge_Lower", 0, -0.6), length=BAR, speed=1.0,
         cam=dict(kind="keys", keys=[K(0, (-3.5, 4.2, 125.0), (7, 3.0, 136), 46), K(1, (-2.5, 4.6, 126.5), (7, 3.4, 137), 46)]),
         fstop=5.6),
    # ---- act III: Yi Peng Sky Temple (bars 24-31)
    dict(id="C1_lantern_sky", scene="Stage3_YiPeng", start=("frame", 700), length=2 * BAR, speed=1.0,
         cam=dict(kind="keys", keys=[K(0, (11, 1.2, -7), (0, 9, 40), 50), K(1, (7.5, 4.5, 3), (0, 8, 40), 50)]),
         fstop=8),
    dict(id="C2a_path_reveal", scene="Stage3_YiPeng", start=ev("fx", "FX_Correct", 0, -0.25), length=2 * BEAT, speed=1.0,
         cam=dict(kind="keys", keys=[K(0, (-35.0, 33, 20.5), (-35.5, 0, 26.0), 52), K(1, (-35.0, 31, 21.5), (-35.5, 0, 26.0), 52)]),
         hide=["lanterns"], fstop=11),
    dict(id="C2b_path_walk", scene="Stage3_YiPeng", start=ev("wp", "WP15 precise corner 2", 0, -0.4), length=2 * BEAT, speed=1.0,
         cam=dict(kind="track", pos=(-27.5, 9.5, 37.0), target=(0, 0.3, 0), smooth=0.4, fov=44), hide=["lanterns"], fstop=5.6),
    dict(id="C3_three_lanterns", scene="Stage3_YiPeng", start=ev("fx", "FX_Correct", 1, -0.35), length=BAR, speed=2.0,
         cam=dict(kind="keys", keys=[K(0, (26, 7.5, 11.5), (26, 1.6, 25), 46), K(1, (26, 6.5, 13.0), (26, 1.6, 25), 46)]),
         fstop=5.6),
    dict(id="C4_kala_gong", scene="Stage3_YiPeng", start=ev("fx", "FX_Gong", 0, -0.5), length=BAR, speed=1.0,
         cam=dict(kind="keys", keys=[K(0, (-6.0, 4.0, -4.5), (-16, 1.8, 6.0), 46), K(1, (-8.0, 3.6, -3.8), (-18, 1.6, 6.0), 46)]),
         fstop=5.6),
    dict(id="C5_naga_well", scene="Stage3_YiPeng", start=ev("fx", "FX_Teleport", 0, -0.45), length=BAR, speed=0.5,
         cam=dict(kind="keys", keys=[K(0, (-23.5, 3.2, 11.8), (-29, 0.8, 8.3), 42), K(1, (-24.2, 3.0, 11.2), (-29, 0.8, 8.3), 42)]),
         fstop=4),
    dict(id="C6_bell_doors", scene="Stage3_YiPeng", start=ev("anim", "TempleDoors_Open", 0, -1.0), length=2 * BAR, speed=1.0,
         cam=dict(kind="keys", keys=[K(0, (7.5, 5.5, 23.0), (-3, 4.5, 38), 46), K(1, (5.0, 4.6, 27.0), (-2, 4.2, 39), 46)]),
         fstop=5.6),
    # ---- climax (bars 32-33)
    dict(id="D1_summit_ascent", scene="Stage3_YiPeng", start=ev("wp", "WP35 ascent", 0, -0.6), length=BAR, speed=0.5,
         cam=dict(kind="follow", offset=(0.9, 0.8, -3.4), target=(0, 1.6, 4.0), smooth=0.5, fov=46), fstop=2.8),
    dict(id="D2_prateep_lit", scene="Stage3_YiPeng", start=ev("fx", "FX_StageClear", 1, -1.2), length=BAR, speed=1.0,
         cam=dict(kind="keys", keys=[K(0, (4.6, 7.6, 59.5), (0, 6.6, 69), 40), K(1, (3.4, 7.0, 61.5), (0, 6.8, 69), 38)]),
         fstop=4),
    # ---- dawn + end card (bars 34-38)
    dict(id="E1_dawn", scene="Ending", start=("frame", 120), length=2 * BAR, speed=1.0,
         cam=dict(kind="keys", keys=[K(0, (0, 8.5, 6), (0, 10, 40), 50), K(1, (0, 7.0, -8), (0, 10.5, 40), 52)]),
         look=dict(exposure=-0.45, saturation=10), fstop=11),
    dict(id="E2_end_card", scene="Titles", camera="Cam_End", start=("frame", 70), length=3 * BAR),
]


def shot_table():
    """Edit positions (output frames) of every shot, back to back."""
    t = 0
    out = []
    for s in SHOTS:
        out.append((s, t))
        t += s["length"]
    return out, t


# ------------------------------------------------------------------------------------------------ data helpers
def start_frame(data, shot):
    a = shot["start"]
    if a[0] == "frame":
        return int(a[1])
    _, type_, name, nth, offset = a
    e = data.event(type_, name, nth)
    return int(round(e["f"] + offset * C.REPLAY_FPS))


def dense_track(data):
    tr = data.player_track()
    if tr is None:
        return None
    frames, pos = tr
    full = np.arange(0, data.frames)
    out = np.stack([np.interp(full, frames, pos[:, k]) for k in range(3)], axis=1)
    return out


def smoothed(track, sigma_s):
    if sigma_s <= 0:
        return track
    sig = sigma_s * C.REPLAY_FPS
    r = int(3 * sig)
    k = np.exp(-0.5 * (np.arange(-r, r + 1) / sig) ** 2)
    k /= k.sum()
    pad = np.pad(track, ((r, r), (0, 0)), mode="edge")
    return np.stack([np.convolve(pad[:, i], k, mode="valid") for i in range(3)], axis=1)


def ub(v):
    return C.u2b_vec(v)


def ease(u):
    return u * u * (3 - 2 * u)


def lerp(a, b, t):
    return a + (b - a) * t


def cam_path(shot, data, frames):
    """[(location, target, fov)] in Blender space for every rendered timeline frame."""
    cam = shot["cam"]
    n = len(frames)
    out = []
    track = None
    if cam["kind"] in ("follow", "track"):
        track = smoothed(dense_track(data), cam.get("smooth", 0.4))
    for i, f in enumerate(frames):
        u = i / max(1, n - 1)
        if cam["kind"] == "keys":
            keys = cam["keys"]
            ue = ease(u)
            j = 0
            while j < len(keys) - 2 and ue > keys[j + 1][0]:
                j += 1
            a, b = keys[j], keys[j + 1]
            t = (ue - a[0]) / max(1e-6, b[0] - a[0])
            loc = lerp(ub(a[1]), ub(b[1]), t)
            tgt = lerp(ub(a[2]), ub(b[2]), t)
            fov = lerp(a[3], b[3], t)
        else:
            p = Vector(track[min(int(f), len(track) - 1)])
            off = ub(cam.get("offset", (0, 0, 0)))
            orbit = math.radians(cam.get("orbit", 0.0)) * (u - 0.5)
            if orbit:
                off = Vector((off.x * math.cos(orbit) - off.y * math.sin(orbit),
                              off.x * math.sin(orbit) + off.y * math.cos(orbit), off.z))
            loc = p + off if cam["kind"] == "follow" else ub(cam["pos"])
            tgt = p + ub(cam.get("target", (0, 0, 0)))
            fov = cam.get("fov", 45.0)
        out.append((loc, tgt, fov))
    return out


# ------------------------------------------------------------------------------------------------ scene helpers
def iter_fcurves(idb):
    ad = idb.animation_data
    if ad is None or ad.action is None:
        return []
    out = []
    for layer in ad.action.layers:
        for strip in layer.strips:
            cb = strip.channelbag(ad.action_slot) if ad.action_slot else None
            if cb is not None:
                out.extend(cb.fcurves)
    return out


class Hider:
    """Temporarily hide object groups for a shot (keyframed visibility is muted, then restored)."""

    def __init__(self):
        self.undo = []

    def hide(self, ob):
        for fc in iter_fcurves(ob):
            if fc.data_path in ("hide_render", "hide_viewport") and not fc.mute:
                fc.mute = True
                self.undo.append(("mute", fc))
        self.undo.append(("hide", ob, ob.hide_render))
        ob.hide_render = True
        if ob.type == "LIGHT":
            self.undo.append(("light", ob.data, ob.data.diffuse_factor, ob.data.specular_factor))
            ob.data.diffuse_factor = 0.0
            ob.data.specular_factor = 0.0

    def restore(self):
        for u in reversed(self.undo):
            if u[0] == "mute":
                u[1].mute = False
            elif u[0] == "hide":
                u[1].hide_render = u[2]
            elif u[0] == "light":
                u[1].diffuse_factor, u[1].specular_factor = u[2], u[3]
        self.undo = []


def group_objects(group):
    if group == "player":
        return [o for o in bpy.data.objects if str(o.get("unity_path", "")).startswith("Player/")
                or o.name in ("FX_OrbTrail", "FX_OrbSparkles")]
    if group == "lanterns":
        return [o for o in bpy.data.objects if o.type == "MESH" and o.data and "KhomLoi" in o.data.name]
    return []


def make_camera(shot, path, frames, fstop):
    name = "Cam_" + shot["id"]
    old = bpy.data.objects.get(name)
    if old is not None:
        bpy.data.objects.remove(old, do_unlink=True)
    cd = bpy.data.cameras.new(name)
    cd.sensor_fit = "VERTICAL"
    cd.sensor_height = 24.0
    cd.clip_start = 0.1
    cd.clip_end = 1500
    cd.dof.use_dof = True
    cd.dof.aperture_fstop = fstop
    ob = bpy.data.objects.new(name, cd)
    coll = bpy.data.collections.get("Cameras") or bpy.context.scene.collection
    coll.objects.link(ob)
    ob.rotation_mode = "QUATERNION"
    fr = np.asarray(frames, dtype=np.float32)
    loc = np.array([[p[0].x, p[0].y, p[0].z] for p in path])
    quats, prev = [], None
    for p in path:
        d = (p[1] - p[0]).normalized()
        q = d.to_track_quat("-Z", "Y")
        if prev is not None and prev.dot(q) < 0:
            q.negate()
        prev = q
        quats.append((q.w, q.x, q.y, q.z))
    quats = np.array(quats)
    lens = np.array([12.0 / math.tan(math.radians(p[2]) / 2) for p in path])
    focus = np.array([(p[1] - p[0]).length for p in path])
    for k in range(3):
        C.fcurve_keys(ob, "location", k, fr, loc[:, k], "LINEAR")
    for k in range(4):
        C.fcurve_keys(ob, "rotation_quaternion", k, fr, quats[:, k], "LINEAR")
    C.fcurve_keys(cd, "lens", 0, fr, lens, "LINEAR")
    C.fcurve_keys(cd, "dof.focus_distance", 0, fr, focus, "LINEAR")
    return ob


def retarget_billboards(cam):
    for o in bpy.data.objects:
        for con in o.constraints:
            if con.type in ("LOCKED_TRACK", "TRACK_TO", "DAMPED_TRACK"):
                con.target = cam


def set_look(sc, look, base_exposure):
    sc.view_settings.exposure = base_exposure + look.get("exposure", 0.0)
    ng = sc.compositing_node_group
    if ng is None:
        return
    sat = ng.nodes.get("ShotSat")
    if sat is not None:
        sat.inputs["Saturation"].default_value = 1.0 + look.get("saturation", 0.0) / 100.0
    gain = ng.nodes.get("ShotGain")
    if gain is not None:
        g = look.get("gain", (1.0, 1.0, 1.0))
        gain.inputs[7].default_value = (g[0], g[1], g[2], 1.0)


def configure(sc, quality):
    if quality == "final":
        sc.render.resolution_x, sc.render.resolution_y = 1920, 1080
        sc.eevee.taa_render_samples = int(os.environ.get("PRATEEP_SAMPLES", "40"))
        sc.render.use_motion_blur = True
    else:
        sc.render.resolution_x, sc.render.resolution_y = 960, 540
        sc.eevee.taa_render_samples = 6
        sc.render.use_motion_blur = False
    sc.render.resolution_percentage = 100
    sc.render.image_settings.file_format = "PNG"
    sc.render.image_settings.color_mode = "RGB"
    sc.render.image_settings.compression = 15
    sc.render.use_file_extension = True


# ------------------------------------------------------------------------------------------------ encode
def encode(frames_dir, out_path, fps=C.OUT_FPS):
    """PNG sequence -> H.264 MP4 through a throwaway sequencer scene."""
    files = sorted(f for f in os.listdir(frames_dir) if f.endswith(".png"))
    if not files:
        raise RuntimeError("no frames in " + frames_dir)
    first = bpy.data.images.load(os.path.join(frames_dir, files[0]))
    w, h = first.size
    bpy.data.images.remove(first)
    enc = bpy.data.scenes.new("Encode")
    enc.render.resolution_x, enc.render.resolution_y = w, h
    enc.render.resolution_percentage = 100
    enc.render.fps = fps
    enc.frame_start, enc.frame_end = 1, len(files)
    se = enc.sequence_editor_create()
    strip = se.strips.new_image("frames", os.path.join(frames_dir, files[0]), 1, 1)
    for f in files[1:]:
        strip.elements.append(f)
    strip.frame_final_duration = len(files)
    enc.view_settings.view_transform = "Standard"
    im = enc.render.image_settings
    im.media_type = "VIDEO"
    im.file_format = "FFMPEG"
    ff = enc.render.ffmpeg
    ff.format = "MPEG4"
    ff.codec = "H264"
    ff.constant_rate_factor = "PERC_LOSSLESS"
    ff.ffmpeg_preset = "GOOD"
    ff.audio_codec = "NONE"
    enc.render.use_sequencer = True
    enc.render.use_compositing = False
    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    if os.path.exists(out_path):
        os.remove(out_path)
    enc.render.filepath = out_path
    enc.render.use_file_extension = False
    bpy.ops.render.render(animation=True, scene=enc.name)
    bpy.data.scenes.remove(enc)


def thumbnail(frames_dir, out_jpg, length):
    """Start / middle / end (of the cut, not the handle) as <id>_0/_1/_2.jpg."""
    files = sorted(f for f in os.listdir(frames_dir) if f.endswith(".png"))
    if not files:
        return
    os.makedirs(os.path.dirname(out_jpg), exist_ok=True)
    last = min(length, len(files)) - 1
    for k, idx in enumerate((0, last // 2, last)):
        img = bpy.data.images.load(os.path.join(frames_dir, files[idx]))
        img.scale(640, 360)
        img.filepath_raw = out_jpg[:-4] + "_%d.jpg" % k
        img.file_format = "JPEG"
        img.save()
        bpy.data.images.remove(img)


# ------------------------------------------------------------------------------------------------ render
def render_stage_shots(quality, only=None, keep_frames=False, limit=0):
    sc = bpy.context.scene
    stage = os.path.splitext(os.path.basename(bpy.data.filepath))[0]
    shots = [s for s in SHOTS if s["scene"] == stage and (not only or s["id"] in only)]
    if not shots:
        C.log("no shots for", stage)
        return
    data = C.StageData(stage) if stage != "Titles" else None
    configure(sc, quality)
    base_exposure = sc.view_settings.exposure
    suffix = "" if quality == "final" else "_animatic"
    for shot in shots:
        t0 = time.time()
        n = shot["length"] + HANDLE
        if limit:
            n = min(n, limit)
        if stage == "Titles":
            step = 1
            f0 = shot["start"][1]
            cam = bpy.data.objects[shot["camera"]]
            sc.render.fps = C.OUT_FPS
        else:
            step = {0.5: 1, 1.0: 2, 2.0: 4}[shot.get("speed", 1.0)]
            f0 = start_frame(data, shot)
            frames = [f0 + i * step for i in range(n)]
            last = data.frames - 1
            if frames[-1] > last:  # clamp at the end of the recording
                f0 = max(0, last - (n - 1) * step)
                frames = [f0 + i * step for i in range(n)]
            path = cam_path(shot, data, frames)
            cam = make_camera(shot, path, frames, shot.get("fstop", 5.6))
            sc.render.motion_blur_shutter = 0.5 * step
        sc.camera = cam
        retarget_billboards(cam)
        sc.frame_start = f0
        sc.frame_end = f0 + (n - 1) * step
        sc.frame_step = step
        hider = Hider()
        for g in shot.get("hide", []):
            for o in group_objects(g):
                hider.hide(o)
        set_look(sc, shot.get("look", {}), base_exposure)
        tmp = os.path.join(C.SCRATCH, "frames" + suffix, shot["id"])
        shutil.rmtree(tmp, ignore_errors=True)
        os.makedirs(tmp, exist_ok=True)
        sc.render.filepath = os.path.join(tmp, "f_")
        bpy.ops.render.render(animation=True)
        hider.restore()
        set_look(sc, {}, base_exposure)
        if limit:  # timing test only
            C.log("timing", shot["id"], "%d frames %.2fs/frame" % (n, (time.time() - t0) / n))
            continue
        out = os.path.join(C.SHOTS + suffix, shot["id"] + ".mp4")
        encode(tmp, out)
        thumbnail(tmp, os.path.join(C.REVIEW, "thumbs" + suffix, shot["id"] + ".jpg"), shot["length"])
        if not keep_frames:
            shutil.rmtree(tmp, ignore_errors=True)
        C.log("shot", shot["id"], "frames", n, "step", step, "replay", f0, "->", sc.frame_end,
              "%.1fs (%.2fs/frame)" % (time.time() - t0, (time.time() - t0) / n))
    # keep the shot cameras in the scene file (evidence + re-renders from the GUI)
    sc.frame_start, sc.frame_step = 0, 1
    if data is not None:
        sc.frame_end = data.frames - 1
    bpy.ops.wm.save_mainfile(compress=True)


def main():
    a = C.args()
    quality = a.get("quality", "animatic")
    only = set(a["only"].split(",")) if a.get("only") else None
    render_stage_shots(quality, only, keep_frames=bool(a.get("keep_frames")), limit=int(a.get("limit", 0)))


if __name__ == "__main__":
    main()
