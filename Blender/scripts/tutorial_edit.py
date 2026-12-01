"""PRATEEP tutorial video: the edit (Blender Video Sequence Editor).

blender --background --factory-startup --python tutorial_edit.py -- [--quality animatic|final] [--no-captions]
        [--vo-dir DIR] [--no-render]

Builds the VSE timeline from Tutorial/build/timeline.json (written by Tools/tutorial_build.py):
- the recorded game frames as JPG image strips (x2 = every other frame, a still = one frame held), cut, dissolved or
  dipped to black as the script says;
- the Thai captions, cards, keys, callouts and cursor as transparent PNG strips laid over them (faded in and out;
  callouts and the cursor move with keyframed offsets);
- the game's own music and ambience per chapter, and its sound effects at the frames the game played them;
- the team's voice-over, when its files are in Tutorial/narration/vo: VO_full.* (one take of the whole video) or
  VO_01.*, VO_02.* ... placed at their cues, with the music ducked underneath and a warning for lines that overrun.
The animatic (960x540) also burns in the cue ids, the time and the chapter, for review and as the recording guide.
Saves Tutorial/PRATEEP_Tutorial_Edit.blend (or ..._Animatic.blend) and renders PRATEEP_Tutorial.mp4 (or
PRATEEP_Tutorial_animatic.mp4; PRATEEP_Tutorial_clean.mp4 with --no-captions).
"""
import json
import os
import sys
import wave

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import bpy  # noqa: E402

import trailer_common as C  # noqa: E402
import trailer_edit as TE  # noqa: E402  (key_alpha, color_strip, sound: the trailer's VSE helpers)

TUT = os.path.join(C.ROOT, "Tutorial")
TIMELINE = os.path.join(TUT, "build", "timeline.json")
VO_EXT = (".wav", ".mp3", ".m4a", ".flac", ".ogg", ".aac")

# channels, bottom to top (a group spreads over several channels when its strips overlap in time)
GROUP_CH = {"keys": (10, 2), "keyon": (12, 6), "badge": (18, 1), "box": (20, 4), "callout": (24, 6), "card": (30, 2),
            "caption": (32, 3), "cursor": (35, 1), "click": (36, 1)}
CH_DIP, CH_TAG = 38, 40
CH_MUSIC, CH_AMB, CH_SFX, CH_VO = 50, 54, 60, 80


def log(*a):
    print("[TUTORIAL]", *a, flush=True)


class Channels:
    """Hands out channels inside a group's range so that strips never overlap on one channel."""

    def __init__(self):
        self.busy = {}

    def get(self, base, count, start, end):
        for ch in range(base, base + count):
            spans = self.busy.setdefault(ch, [])
            if all(end <= a or start >= b for a, b in spans):
                spans.append((start, end))
                return ch
        raise RuntimeError(f"no free channel in {base}..{base + count - 1} for {start}-{end}")


def set_length(strip, n):
    try:
        strip.duration = n
    except Exception:
        strip.frame_final_duration = n


def strip_end(strip):
    try:
        return strip.right_handle
    except Exception:
        return strip.frame_final_end


def linear(id_data, path_prefix):
    ad = id_data.animation_data
    if not ad or not ad.action:
        return
    try:
        curves = ad.action.fcurves
    except AttributeError:  # slotted actions (Blender 5): curves live in the channelbags
        curves = [fc for layer in ad.action.layers for strip in layer.strips for bag in strip.channelbags
                  for fc in bag.fcurves]
    for fc in curves:
        if fc.data_path.startswith(path_prefix):
            for kp in fc.keyframe_points:
                kp.interpolation = "LINEAR"


def wav_seconds(path):
    try:
        with wave.open(path) as w:
            return w.getnframes() / float(w.getframerate())
    except Exception:
        return None


def build(quality, captions=True, vo_dir=None):
    with open(TIMELINE, encoding="utf-8") as f:
        tl = json.load(f)
    final = quality == "final"
    res_x, res_y = (1920, 1080) if final else (960, 540)
    k = res_x / 1920.0
    fps = tl["fps"]

    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.name = "Tutorial"
    sc.render.resolution_x, sc.render.resolution_y, sc.render.resolution_percentage = res_x, res_y, 100
    sc.render.fps = fps
    sc.frame_start, sc.frame_end = 1, tl["frames"]
    sc.view_settings.view_transform = "Standard"
    se = sc.sequence_editor_create()
    chans = Channels()

    # ------------------------------------------------------------------------------------------ footage
    prev = None
    for i, s in enumerate(tl["segments"]):
        ch = 1 + (i % 2)
        files = [f"f_{f:05d}.jpg" for f in s["files"]]
        st = se.strips.new_image(s["id"], os.path.join(s["dir"], files[0]), ch, s["start"] + 1, fit_method="FIT")
        if s["hold"]:
            set_length(st, s["length"])
        else:
            for name in files[1:]:
                st.elements.append(name)
        if s["trans"][0] == "dissolve" and prev is not None and s["trans"][1] > 0:
            d = s["trans"][1]
            se.strips.new_effect(f"x_{s['id']}", type="GAMMA_CROSS", channel=3, frame_start=s["start"] + 1, length=d,
                                 input1=prev, input2=st)
        if s.get("blur"):  # a card sits on this stretch: soften the game behind it
            b = se.strips.new_effect(f"blur_{s['id']}", type="GAUSSIAN_BLUR", channel=4, frame_start=s["start"] + 1,
                                     length=s["length"], input1=st)
            b.size_x = b.size_y = s["blur"] * k
        prev = st
    for dip in tl["dips"]:
        h = dip["half"]
        TE.color_strip(se, (0, 0, 0), dip["at"] + 1 - h, 2 * h, CH_DIP,
                       [(dip["at"] + 1 - h, 0.0), (dip["at"] + 1, 1.0), (dip["at"] + 1 + h, 0.0)])
    end = tl["content_frames"]
    TE.color_strip(se, (0, 0, 0), end - 24 + 1, tl["frames"] - end + 24, CH_DIP,
                   [(end - 24 + 1, 0.0), (end + 1, 1.0)])

    # ------------------------------------------------------------------------------------------ overlays
    n_ov = 0
    for o in tl["overlays"]:
        if o["group"] == "caption" and not captions:
            continue
        a, b = o["start"], o["end"]
        base, count = GROUP_CH[o["group"]]
        ch = chans.get(base, count, a, b)
        st = se.strips.new_image(os.path.splitext(os.path.basename(o["png"]))[0], o["png"], ch, a + 1, fit_method="FIT")
        set_length(st, b - a)
        st.blend_type = "ALPHA_OVER"
        keys = []
        if o["fade_in"] > 0:
            keys += [(a + 1, 0.0), (a + 1 + o["fade_in"], 1.0)]
        if o["fade_out"] > 0:
            keys += [(b + 1 - o["fade_out"], 1.0), (b + 1, 0.0)]
        if keys:
            TE.key_alpha(st, keys)
        if o.get("offsets"):
            for f, x, y in o["offsets"]:
                st.transform.offset_x = x * k
                st.transform.offset_y = y * k
                st.transform.keyframe_insert("offset_x", frame=f + 1)
                st.transform.keyframe_insert("offset_y", frame=f + 1)
        if o.get("scale"):
            for f, s_ in o["scale"]:
                st.transform.scale_x = st.transform.scale_y = s_
                st.transform.keyframe_insert("scale_x", frame=f + 1)
                st.transform.keyframe_insert("scale_y", frame=f + 1)
        n_ov += 1
    linear(sc, "sequence_editor.strips_all")

    # ------------------------------------------------------------------------------------------ animatic tags
    if not final:
        sc.render.use_stamp = True
        for attr in ("use_stamp_date", "use_stamp_render_time", "use_stamp_camera", "use_stamp_lens",
                     "use_stamp_scene", "use_stamp_filename", "use_stamp_memory", "use_stamp_hostname",
                     "use_stamp_frame_range", "use_stamp_sequencer_strip", "use_stamp_note"):
            if hasattr(sc.render, attr):
                setattr(sc.render, attr, False)
        sc.render.use_stamp_time = True
        sc.render.use_stamp_frame = True
        sc.render.use_stamp_marker = False
        sc.render.stamp_font_size = 14
        for c in tl["cues"]:
            t = se.strips.new_effect(name="tag_" + c["id"], type="TEXT", channel=CH_TAG, frame_start=c["start"] + 1,
                                     length=c["end"] - c["start"])
            t.text = f"{c['id']}"
            t.font = TE.font()
            t.font_size = 30
            t.color = (1.0, 0.85, 0.4, 1.0)
            t.location = (0.5, 0.93)
            for attr, val in (("anchor_x", "CENTER"), ("anchor_y", "CENTER"), ("alignment_x", "CENTER")):
                try:
                    setattr(t, attr, val)
                except Exception:
                    pass
            t.use_box = True
            t.box_color = (0.05, 0.03, 0.1, 0.8)
            t.blend_type = "ALPHA_OVER"
    for ch_ in tl["chapters"]:
        sc.timeline_markers.new(ch_["name"], frame=ch_["start"] + 1)

    # ------------------------------------------------------------------------------------------ voice-over
    vo_dir = vo_dir or tl["vo_dir"]
    vo_full, vo_lines, overruns = None, {}, []
    if os.path.isdir(vo_dir):
        for name in sorted(os.listdir(vo_dir)):
            stem, ext = os.path.splitext(name)
            if ext.lower() not in VO_EXT:
                continue
            if stem.upper() == "VO_FULL":
                vo_full = os.path.join(vo_dir, name)
            elif stem.upper().startswith("VO_"):
                vo_lines[stem.upper()] = os.path.join(vo_dir, name)
    ducks = []
    if vo_full:
        st = TE.sound(se, vo_full, 1, CH_VO, 1.0, "VO_full")
        ducks = [(c["start"] - 6, c["end"] + 9) for c in tl["cues"]]
        log("voice-over: one take", vo_full, f"{(strip_end(st) - 1) / fps:.1f}s" if st else "")
    elif vo_lines:
        for c in tl["cues"]:
            path = vo_lines.get(c["id"])
            if not path:
                continue
            st = TE.sound(se, path, c["start"] + 1 + 3, CH_VO + (len(ducks) % 2), 1.0, c["id"])
            if st is None:
                continue
            secs = (strip_end(st) - (c["start"] + 4)) / fps
            room = (c["end"] - c["start"]) / fps
            if secs > room + 0.3:
                overruns.append(f"{c['id']} {secs:.1f}s > {room:.1f}s")
            ducks.append((c["start"] - 6, c["start"] + 3 + int(secs * fps) + 9))
        missing = [c["id"] for c in tl["cues"] if c["id"] not in vo_lines]
        log(f"voice-over: {len(vo_lines)} line files, {len(missing)} cues without one")
        for o_ in overruns:
            log("  ! line longer than its cue:", o_)
    else:
        log("voice-over: none yet (put VO_full.wav or VO_01.wav ... in", vo_dir + ")")

    # ------------------------------------------------------------------------------------------ music and ambience
    def envelope(bed):
        """Gain over the bed: its own fades times the dips under the voice-over, sampled at every corner."""
        a, b, fi, fo = bed["start"], bed["end"], bed["fade_in"], bed["fade_out"]
        duck = 0.38

        def fade(fr):
            g = 1.0
            if fi and fr < a + fi:
                g = min(g, max(0.0, (fr - a) / fi))
            if fo and fr > b - fo:
                g = min(g, max(0.0, (b - fr) / fo))
            return g

        def dip(fr):
            g = 1.0
            for d0, d1 in ducks:
                if d0 <= fr <= d1:
                    edge = min(fr - d0, d1 - fr) / 8.0
                    g = min(g, 1.0 - (1.0 - duck) * min(1.0, edge))
            return g

        corners = {a, a + fi, b - fo, b}
        for d0, d1 in ducks:
            corners.update((d0, d0 + 8, d1 - 8, d1))
        return [(fr, fade(fr) * dip(fr)) for fr in sorted(corners) if a <= fr <= b]

    def lay_bed(bed, base):
        secs = wav_seconds(bed["file"])
        if not secs:
            log("missing bed", bed["file"])
            return
        loop = int(secs * fps)
        env = envelope(bed)
        f, n = bed["start"], 0
        while f < bed["end"]:
            st = TE.sound(se, bed["file"], f + 1, base + (n % 2), bed["volume"], os.path.basename(bed["file"]))
            if st is None:
                return
            stop = min(bed["end"], f + loop)
            if strip_end(st) > stop + 1:
                try:
                    st.right_handle = stop + 1
                except AttributeError:
                    st.frame_final_end = stop + 1
            for fr, g in env:
                if f - 1 <= fr <= stop + 1:
                    st.volume = bed["volume"] * g
                    st.keyframe_insert("volume", frame=fr + 1)
            # the level at the strip's own edges, so each loop starts where the envelope is
            for fr in (f, stop):
                g = interp(env, fr)
                st.volume = bed["volume"] * g
                st.keyframe_insert("volume", frame=fr + 1)
            f, n = stop, n + 1

    def interp(env, fr):
        if fr <= env[0][0]:
            return env[0][1]
        for (f0, g0), (f1, g1) in zip(env, env[1:]):
            if f0 <= fr <= f1:
                return g0 + (g1 - g0) * ((fr - f0) / max(1, f1 - f0))
        return env[-1][1]

    for i, bed in enumerate(b for b in tl["beds"] if b["kind"] == "music"):
        lay_bed(bed, CH_MUSIC + 2 * (i % 2))
    for i, bed in enumerate(b for b in tl["beds"] if b["kind"] == "amb"):
        lay_bed(bed, CH_AMB + 2 * (i % 2))

    # ------------------------------------------------------------------------------------------ sound effects
    lengths = {}
    for e in tl["sfx"]:
        if e["file"] not in lengths:
            lengths[e["file"]] = int((wav_seconds(e["file"]) or 1.0) * fps) + 1
        a = e["frame"]
        ch = chans.get(CH_SFX, 16, a, a + lengths[e["file"]])
        TE.sound(se, e["file"], a + 1, ch, e["volume"], e["name"])

    # ------------------------------------------------------------------------------------------ output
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
    sc.render.use_file_extension = False
    tag = "" if final else "_animatic"
    if not captions:
        tag += "_clean"
    out = os.path.join(TUT, f"PRATEEP_Tutorial{tag}.mp4")
    sc.render.filepath = out
    blend_name = {"": "Edit", "_animatic": "Animatic", "_clean": "Clean", "_animatic_clean": "Animatic_Clean"}[tag]
    blend = os.path.join(TUT, f"PRATEEP_Tutorial_{blend_name}.blend")
    bpy.ops.wm.save_as_mainfile(filepath=blend)
    log(f"timeline: {len(tl['segments'])} segments, {n_ov} overlays, {len(tl['sfx'])} sounds, "
        f"{tl['frames']} frames ({tl['frames'] / fps:.1f}s) at {res_x}x{res_y} -> {blend}")
    return sc, out, overruns


def main():
    a = C.args()
    quality = a.get("quality", "animatic")
    sc, out, overruns = build(quality, captions=not a.get("no-captions"), vo_dir=a.get("vo-dir"))
    if a.get("no-render"):
        return
    if os.path.exists(out):
        os.remove(out)
    bpy.ops.render.render(animation=True)
    log("rendered", out, os.path.getsize(out) // 1024, "KB")


if __name__ == "__main__":
    main()
