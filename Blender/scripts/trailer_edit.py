"""PRATEEP trailer — the edit (Blender Video Sequence Editor).

blender --background --factory-startup --python trailer_edit.py -- [--quality animatic|final] [--no-render]
Builds the VSE timeline from the shot list (trailer_shots.SHOTS, back to back on the 100 BPM grid): shot clips,
dissolves and flashes, title/caption text in the class Futura Bold, music, ambience, and sound effects placed
automatically from the gameplay events recorded in each shot. Saves Trailer/PRATEEP_Trailer_Edit.blend (or
..._Animatic.blend) and renders Trailer/PRATEEP_Trailer.mp4 (or PRATEEP_Trailer_animatic.mp4).

Futura Bold has empty glyphs for . - quotes etc. and a broken kern table, so every caption is plain ASCII caps.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import bpy  # noqa: E402

import trailer_common as C  # noqa: E402
import trailer_shots as S  # noqa: E402

TEAM = ["Phathanasan Phoemthongchoochai", "Jirasit Wongthumchai", "Chanpum Meechoonuk", "Padasai Kanpocha",
        "Ratthaphum Ratriwang"]

# dissolve (frames) INTO the shot with this id; flashes are white overlays around a cut
DISSOLVE = {"P2_pond_shadow": 12, "P3_orb_ignite": 10, "A1_dawn_crane": 10, "B1_river_wide": 12, "C1_lantern_sky": 12,
            "E1_dawn": 12, "E2_end_card": 12}
FLASH = {"T1_logo": (6, 14), "E1_dawn": (8, 16), "A1_dawn_crane": (4, 10)}   # id: (frames before, frames after)

# captions: (shot id, offset frames, duration, [(text, size, y)])
CAPTIONS = [
    ("P1_summit_dark", 16, 118, [("ATOP MOUNT MERU", 40, 0.20), ("THE SACRED LAMP HAS GONE DARK", 58, 0.13)]),
    ("P2_pond_shadow", 16, 118, [("AND HIMMAPAN FELL INTO SHADOW", 58, 0.13)]),
    ("P3_orb_ignite", 6, 56, [("ONE LIGHT REMAINS", 62, 0.13)]),
    ("A1_dawn_crane", 14, 112, [("C H A P T E R   I", 30, 0.56), ("LOTUS DAWN", 96, 0.46)]),
    ("A6_altar_ignite", 8, 60, [("ROLL THROUGH A MYTHIC LAND", 58, 0.13)]),
    ("B1_river_wide", 14, 112, [("C H A P T E R   I I", 30, 0.56), ("NAGA RIVER", 96, 0.46)]),
    ("B6_naga_bridge", 8, 60, [("WAKE THE GUARDIANS OF THE RIVER", 54, 0.13)]),
    ("C1_lantern_sky", 14, 112, [("C H A P T E R   I I I", 30, 0.56), ("YI PENG SKY TEMPLE", 90, 0.46)]),
    ("C6_bell_doors", 40, 96, [("SOLVE THE PUZZLES OF THE SKY", 56, 0.13)]),
    ("E1_dawn", 24, 110, [("BRING BACK THE LIGHT", 70, 0.15)]),
    ("E2_end_card", 22, 200, [("A PUZZLE GAME MADE WITH UNITY AND BLENDER", 32, 0.335), ("D E V E L O P E D   B Y", 22, 0.285)]
     + [(name.upper(), 31, 0.235 - 0.042 * i) for i, name in enumerate(TEAM)]
     + [("W I N D O W S", 20, 0.03)]),
]

# FX prefab -> (sfx file, volume)
SFX = {"FX_Gong": ("gong", 0.65), "FX_Collect": ("collect", 0.55), "FX_StageClear": ("stage_clear", 0.5),
       "FX_Door": ("stone_door", 0.6), "FX_Teleport": ("teleport", 0.5), "FX_Respawn": ("whoosh", 0.25),
       "FX_Wind": ("wind_gust", 0.55), "FX_Splash": ("splash", 0.35), "FX_Checkpoint": ("checkpoint", 0.3),
       "FX_Correct": ("bell", 0.45), "FX_BellToll": ("bell_low", 0.75), "FX_Magic": ("teleport", 0.3),
       "FX_Click": ("click", 0.4), "NagaFireball_Rise": ("fireball", 0.28)}
AMBIENCE = [("amb_water.wav", "A1_dawn_crane", "B6_naga_bridge", 0.22), ("amb_night.wav", "C1_lantern_sky", "D2_prateep_lit", 0.3)]


def font():
    return bpy.data.fonts.load(C.FONT, check_existing=True)


def key_alpha(strip, keys):
    for f, a in keys:
        strip.blend_alpha = a
        strip.keyframe_insert("blend_alpha", frame=f)


def caption(se, text, size, y, f0, dur, channel, res_y):
    st = se.strips.new_effect(name=text[:20], type="TEXT", channel=channel, frame_start=f0, length=dur)
    st.text = text
    st.font = font()
    st.font_size = size * res_y / 1080.0
    st.color = (1.0, 0.95, 0.86, 1.0)
    st.location = (0.5, y)
    for attr, val in (("anchor_x", "CENTER"), ("anchor_y", "CENTER"), ("alignment_x", "CENTER")):
        try:
            setattr(st, attr, val)
        except Exception:
            pass
    st.use_shadow = True
    st.shadow_color = (0, 0, 0, 0.75)
    try:
        st.shadow_blur = 0.6
        st.shadow_offset = 0.04
    except Exception:
        pass
    st.blend_type = "ALPHA_OVER"
    fade = min(10, dur // 4)
    key_alpha(st, [(f0, 0.0), (f0 + fade, 1.0), (f0 + dur - fade, 1.0), (f0 + dur, 0.0)])
    return st


def color_strip(se, color, f0, dur, channel, keys, blend="ALPHA_OVER"):
    st = se.strips.new_effect(name="col", type="COLOR", channel=channel, frame_start=f0, length=dur)
    st.color = color
    st.blend_type = blend
    key_alpha(st, keys)
    return st


def sound(se, path, f0, channel, volume, name=None):
    if not os.path.exists(path):
        C.log("missing sound", path)
        return None
    st = se.strips.new_sound(name or os.path.basename(path), path, channel, f0)
    st.volume = volume
    return st


def stage_events(stage_cache, shot):
    """Gameplay sound cues inside a stage shot: [(edit frame offset, sfx name, volume)]."""
    stage = shot["scene"]
    if stage not in stage_cache:
        stage_cache[stage] = C.StageData(stage)
    data = stage_cache[stage]
    step = {0.5: 1, 1.0: 2, 2.0: 4}[shot.get("speed", 1.0)]
    f0 = S.start_frame(data, shot)
    last = data.frames - 1
    n = shot["length"]
    if f0 + (n + S.HANDLE - 1) * step > last:
        f0 = max(0, last - (n + S.HANDLE - 1) * step)
    f1 = f0 + (n - 1) * step
    out, seen = [], set()
    for e in data.events:
        key = e["name"] if e["type"] == "fx" else (e["name"] if e["type"] == "anim" else None)
        if key not in SFX or not (f0 <= e["f"] <= f1):
            continue
        off = int(round((e["f"] - f0) / step))
        if (key, off // 6) in seen:  # one per kind per 0.2 s
            continue
        seen.add((key, off // 6))
        name, vol = SFX[key]
        out.append((off, name, vol))
    return out


def build(quality):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.name = "Edit"
    final = quality == "final"
    res = (1920, 1080) if final else (960, 540)
    sc.render.resolution_x, sc.render.resolution_y = res
    sc.render.resolution_percentage = 100
    sc.render.fps = C.OUT_FPS
    sc.view_settings.view_transform = "Standard"
    table, total = S.shot_table()
    tail = 30
    sc.frame_start, sc.frame_end = 1, total + tail
    se = sc.sequence_editor_create()
    suffix = "" if final else "_animatic"
    by_id = {}

    # ---- picture: alternate channels 1/2 so dissolves can overlap
    for k, (shot, t) in enumerate(table):
        path = os.path.join(C.SHOTS + suffix, shot["id"] + ".mp4")
        ch = 1 + (k % 2)
        st = se.strips.new_movie(shot["id"], path, ch, t + 1)
        try:
            st.fit_method = "FIT"
        except Exception:
            pass
        nxt = table[k + 1][0]["id"] if k + 1 < len(table) else None
        extra = DISSOLVE.get(nxt, 0)
        st.frame_final_duration = min(shot["length"] + extra, shot["length"] + S.HANDLE)
        if k + 1 == len(table):
            st.frame_final_duration = shot["length"] + min(S.HANDLE, tail)
        by_id[shot["id"]] = (st, t)
    for k, (shot, t) in enumerate(table[1:], start=1):
        d = DISSOLVE.get(shot["id"])
        if not d:
            continue
        a = by_id[table[k - 1][0]["id"]][0]
        b = by_id[shot["id"]][0]
        fx = se.strips.new_effect(name="x_" + shot["id"], type="GAMMA_CROSS", channel=3, frame_start=t + 1, length=d,
                                  input1=a, input2=b)
    # ---- flashes, fade in/out
    for sid, (pre, post) in FLASH.items():
        t = by_id[sid][1] + 1
        color_strip(se, (1.0, 0.97, 0.9), t - pre, pre + post, 6, [(t - pre, 0.0), (t, 1.0), (t + post, 0.0)])
    color_strip(se, (0, 0, 0), 1, 24, 7, [(1, 1.0), (24, 0.0)])
    color_strip(se, (0, 0, 0), total - 40, 40 + tail, 7, [(total - 40, 0.0), (total, 1.0)])
    # ---- captions
    chan = 8
    for sid, off, dur, lines in CAPTIONS:
        t = by_id[sid][1] + 1 + off
        for i, (text, size, y) in enumerate(lines):
            delay = 0 if sid != "E2_end_card" else (0 if i < 2 else 8 + 4 * i)
            caption(se, text, size, y, t + delay, dur - delay, chan + (i % 6), res[1])

    # ---- sound
    music = os.path.join(C.AUDIO, "trailer_theme.wav")
    sound(se, music, 1, 20, 0.9, "music")
    for fname, a, b, vol in AMBIENCE:
        t0 = by_id[a][1] + 1
        t1 = by_id[b][1] + 1 + [s for s, _ in table if s["id"] == b][0]["length"]
        st = sound(se, os.path.join(C.MUSIC, fname), t0, 21, vol, fname)
        if st is not None:
            loops = []
            pos = t0
            while pos < t1:  # the ambience loops are 24 s; chain copies
                if pos == t0:
                    s2 = st
                else:
                    s2 = sound(se, os.path.join(C.MUSIC, fname), pos, 21 if len(loops) % 2 == 0 else 22, vol, fname)
                s2.frame_final_end = min(s2.frame_final_end, t1)
                loops.append(s2)
                pos = s2.frame_final_end
            first, last_s = loops[0], loops[-1]
            for s2 in loops:
                s2.volume = vol
            first.volume = 0.0
            first.keyframe_insert("volume", frame=t0)
            first.volume = vol
            first.keyframe_insert("volume", frame=t0 + 24)
            last_s.volume = vol
            last_s.keyframe_insert("volume", frame=t1 - 24)
            last_s.volume = 0.0
            last_s.keyframe_insert("volume", frame=t1)
    cache, n_sfx = {}, 0
    for shot, t in table:
        if shot["scene"] == "Titles":
            continue
        for off, name, vol in stage_events(cache, shot):
            sound(se, os.path.join(C.SFX, name + ".wav"), t + 1 + off, 23 + (n_sfx % 4), vol, name)
            n_sfx += 1
    # the orb ignition whoosh in the prologue
    sound(se, os.path.join(C.SFX, "whoosh.wav"), by_id["P3_orb_ignite"][1] + 30, 27, 0.45)
    C.log("edit:", len(table), "shots,", total, "frames (%.1fs)," % (total / C.OUT_FPS), n_sfx, "sfx")
    # timeline for the storyboard (Tools/trailer_storyboard.py)
    import json
    caps = {sid: [l[0] for l in lines] for sid, _, _, lines in CAPTIONS}
    os.makedirs(C.REVIEW, exist_ok=True)
    with open(os.path.join(C.REVIEW, "timeline.json"), "w", encoding="utf-8") as fh:
        json.dump({"fps": C.OUT_FPS, "total": total, "shots": [
            {"id": sh["id"], "scene": sh["scene"], "start": t, "length": sh["length"], "speed": sh.get("speed", 1.0),
             "captions": caps.get(sh["id"], [])} for sh, t in table]}, fh, indent=1)

    # ---- output
    im = sc.render.image_settings
    im.media_type = "VIDEO"
    im.file_format = "FFMPEG"
    ff = sc.render.ffmpeg
    ff.format = "MPEG4"
    ff.codec = "H264"
    ff.constant_rate_factor = "HIGH" if final else "MEDIUM"
    ff.ffmpeg_preset = "GOOD"
    ff.audio_codec = "AAC"
    ff.audio_bitrate = 192
    ff.audio_mixrate = 48000
    ff.audio_channels = "STEREO"
    sc.render.use_sequencer = True
    sc.render.use_compositing = False
    out = os.path.join(C.TRAILER, "PRATEEP_Trailer.mp4" if final else "PRATEEP_Trailer_animatic.mp4")
    sc.render.filepath = out
    sc.render.use_file_extension = False
    blend = os.path.join(C.TRAILER, "PRATEEP_Trailer_Edit.blend" if final else "PRATEEP_Trailer_Animatic.blend")
    bpy.ops.wm.save_as_mainfile(filepath=blend)
    try:
        bpy.ops.file.make_paths_relative()
        bpy.ops.wm.save_mainfile()
    except Exception as e:
        C.log("relative paths", e)
    C.log("saved", blend)
    return sc, out


def main():
    a = C.args()
    quality = a.get("quality", "animatic")
    sc, out = build(quality)
    if not a.get("no-render"):
        if os.path.exists(out):
            os.remove(out)
        bpy.ops.render.render(animation=True)
        C.log("rendered", out, os.path.getsize(out) // 1024, "KB")


if __name__ == "__main__":
    main()
