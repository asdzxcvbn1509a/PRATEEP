"""PRATEEP tutorial video: build step (system Python 3.12 with Pillow + fontTools, and Microsoft Edge headless).

python Tools/tutorial_build.py [--force] [--no-render] [--no-docs]

1. Resolves Tools/tutorial_script.py against the recorded takes (Tutorial/rec/<take>/take.json) into
   Tutorial/build/timeline.json: the source JPG of every output frame (30 fps), the overlays with their timing,
   pressed keys, callout tracks, cursor, sound effects, music beds and the caption/voice-over cues, all in output
   frames, for Blender/scripts/tutorial_edit.py.
2. Renders the overlays (Thai captions, cards, keys, callouts) with Edge -> Tutorial/overlays/*.png.
3. Writes Tutorial/PRATEEP_Tutorial_TH.srt, the voice-over script Tutorial/narration/VO_Script.md (+ .pdf) and the
   review sheets in Tutorial/review/ (storyboard.pdf, overlay_proof.jpg).
"""
import bisect
import json
import math
import os
import sys

from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import tutorial_overlays as O  # noqa: E402
import tutorial_script as SCRIPT  # noqa: E402

ROOT = r"C:\Code\game2"
TUT = os.path.join(ROOT, "Tutorial")
REC = os.path.join(TUT, "rec")
BUILD = os.path.join(TUT, "build")
OVL = os.path.join(TUT, "overlays")
REVIEW = os.path.join(TUT, "review")
NARR = os.path.join(TUT, "narration")
AUDIO = os.path.join(ROOT, r"Prateep\Assets\_Game\Audio")
FPS = 30
W, H = 1920, 1080
READ_CPS = 12.5           # Thai reading speed the cue lengths are checked against (characters per second)
KEY_ON, KEY_OFF, KEY_MIN = 0.35, 0.2, 4
MIX = 1.4                 # overall level of the game audio in the video (peak stays under 0.9)

warnings = []


def warn(msg):
    warnings.append(msg)
    print("  ! " + msg)


def tc(frame, fps=FPS, sep="."):
    s = frame / fps
    return f"{int(s // 60)}:{s % 60:05.2f}" if sep == "." else \
        f"{int(s // 3600):02d}:{int(s // 60) % 60:02d}:{int(s) % 60:02d},{int(round((s - int(s)) * 1000)) % 1000:03d}"


# ================================================================================================= takes
class Take:
    def __init__(self, name):
        self.name = name
        self.dir = os.path.join(REC, name)
        with open(os.path.join(self.dir, "take.json"), encoding="utf-8") as f:
            d = json.load(f)
        self.frames = d["frames"]
        self.fps = d["fps"]
        self.events = d["events"]
        self.cols = d["cols"]
        self.targets = d["targets"]
        self.ui = {k: ([c[0] for c in v], [c[1] for c in v]) for k, v in d["ui"].items()}
        self.cams = d["cams"]
        self._keys = None

    def file(self, f):
        return os.path.join(self.dir, f"f_{max(0, min(self.frames - 1, f)):05d}.jpg")

    def event(self, type_, name="", nth=0):
        hits = [e for e in self.events if e["type"] == type_ and name in e["name"]]
        if not hits:
            raise KeyError(f"{self.name}: no {type_} event matching {name!r}")
        if nth >= len(hits):
            raise KeyError(f"{self.name}: only {len(hits)} {type_} events matching {name!r} (wanted #{nth})")
        return hits[nth]

    def resolve(self, anchor):
        """Anchor -> source frame."""
        if anchor[0] == "at":
            f = anchor[1] * self.fps
        else:
            _, type_, name, nth, off = anchor
            f = self.event(type_, name, nth)["f"] + off * self.fps
        return int(round(max(0, min(self.frames - 1, f))))

    def ui_rect(self, path, f):
        if path not in self.ui:
            raise KeyError(f"{self.name}: no UI item {path}")
        fs, vals = self.ui[path]
        i = bisect.bisect_right(fs, f) - 1
        return vals[i] if i >= 0 else None

    def target_keys(self, name):
        return [k for k in self.targets if k == name or k.startswith(name + "@") or k.startswith(name + "#")]

    def target_rect(self, key, f):
        v = self.targets[key]
        return v[f] if 0 <= f < len(v) else None

    def pick_target(self, name, f):
        """The logged object for `name` at frame f: an exact key, or among several the one nearest the orb on screen."""
        keys = self.target_keys(name)
        if not keys:
            raise KeyError(f"{self.name}: no target {name}")
        if len(keys) == 1:
            return keys[0]
        pr = self.target_rect("Player", f) if "Player" in self.targets else None
        px, py = ((pr[0] + pr[2]) / 2, (pr[1] + pr[3]) / 2) if pr else (W / 2, H / 2)

        def dist(k):
            for df in range(0, 31):
                for g in (f + df, f - df):
                    r = self.target_rect(k, g)
                    if r:
                        return math.hypot((r[0] + r[2]) / 2 - px, (r[1] + r[3]) / 2 - py) + df * 50
            return 1e9
        return min(keys, key=dist)

    def key_states(self):
        """Per source frame: the set of keys held, from the bot's equivalent axis input (with hysteresis)."""
        if self._keys is not None:
            return self._keys
        h, v = self.cols["h"], self.cols["v"]
        n = len(h)
        held = {k: [False] * n for k in "WASD"}
        axis = {"W": (v, 1), "S": (v, -1), "D": (h, 1), "A": (h, -1)}
        for k, (col, sign) in axis.items():
            on = False
            for i in range(n):
                x = col[i] * sign
                on = x > KEY_ON if not on else x > KEY_OFF
                held[k][i] = on
            # drop presses shorter than KEY_MIN frames (the bot's tiny corrections)
            i = 0
            while i < n:
                if held[k][i]:
                    j = i
                    while j < n and held[k][j]:
                        j += 1
                    if j - i < KEY_MIN:
                        for t in range(i, j):
                            held[k][t] = False
                    i = j
                else:
                    i += 1
        held["SPACE"] = [False] * n
        for e in self.events:
            if e["type"] == "jump":
                for t in range(e["f"], min(n, e["f"] + 7)):
                    held["SPACE"][t] = True
        self._keys = held
        return held


TAKES = {}


def take(name):
    if name not in TAKES:
        TAKES[name] = Take(name)
    return TAKES[name]


# ================================================================================================= timeline
class Seg:
    pass


def build_segments():
    segs, cursor_frame = [], 0
    for spec in SCRIPT.SEGMENTS:
        s = Seg()
        s.spec = spec
        s.id, s.chapter, s.take = spec["id"], spec["chapter"], take(spec["take"])
        s.speed = spec.get("speed", 1)
        s.hold = spec.get("hold")
        f0 = s.take.resolve(spec["src"])
        if s.hold:
            n = int(round(s.hold * FPS))
            s.files = [f0] * n
            s.src_range = (f0, f0 + 1)
        else:
            if spec.get("to") is not None:
                f1 = s.take.resolve(spec["to"])
            else:
                f1 = min(s.take.frames, f0 + int(round(spec["dur"] * FPS)))
            if f1 <= f0:
                raise ValueError(f"{s.id}: empty range {f0}..{f1}")
            s.files = list(range(f0, f1, s.speed))
            s.src_range = (f0, f1)
        trans = spec.get("trans") or ("cut", 0)
        s.trans = trans
        overlap = trans[1] if trans[0] == "dissolve" and segs else 0
        s.start = cursor_frame - overlap
        s.length = len(s.files)
        s.end = s.start + s.length
        cursor_frame = s.end
        segs.append(s)
    return segs, cursor_frame


def out_frame(seg, src_f):
    """Output frame of a source frame inside a playing segment (None if outside)."""
    f0, f1 = seg.src_range
    if seg.hold or not (f0 <= src_f < f1):
        return None
    return seg.start + (src_f - f0) // seg.speed


def build_cues(segs):
    cues = []
    for s in segs:
        for c in s.spec.get("cues", []):
            text, t, length = c[0], c[1], c[2]
            show = c[3] if len(c) > 3 else True
            start = s.start + int(round(t * FPS))
            cues.append(dict(text=text, plain=O.plain(text), start=start, end=start + int(round(length * FPS)),
                             show=show, pos=s.spec.get("cap", "bottom"), chapter=s.chapter, segment=s.id))
    cues.sort(key=lambda c: c["start"])
    for i, c in enumerate(cues):
        c["id"] = f"VO_{i + 1:02d}"
        n = O.reading_chars(c["text"])
        secs = (c["end"] - c["start"]) / FPS
        c["cps"] = round(n / secs, 1)
        if c["cps"] > READ_CPS:
            warn(f"{c['id']} ({c['segment']}) reads at {c['cps']} chars/s in {secs:.1f}s: {c['plain']}")
        if i and cues[i - 1]["end"] > c["start"] - 2:
            warn(f"{cues[i - 1]['id']} overlaps {c['id']} by {(cues[i - 1]['end'] - c['start']) / FPS:.2f}s")
    return cues


# ================================================================================================= overlays
class Overlays:
    def __init__(self):
        self.jobs = {}       # png name -> html
        self.items = []      # placed overlay instances

    def png(self, name, html):
        if name in self.jobs and self.jobs[name] != html:
            raise ValueError(f"two different overlays named {name}")
        self.jobs[name] = html
        return os.path.join(OVL, name + ".png")

    def place(self, name, html, start, end, group, fade=(6, 6), **extra):
        if end <= start:
            return
        self.items.append(dict(png=self.png(name, html), start=int(start), end=int(end), group=group,
                               fade_in=fade[0], fade_out=fade[1], **extra))


def side_for(cx, cy):
    return ("u" if cy > 330 else "d") + ("l" if cx > 1320 else "r")


def rect_union(rects):
    rs = [r for r in rects if r]
    if not rs:
        return None
    return [min(r[0] for r in rs), min(r[1] for r in rs), max(r[2] for r in rs), max(r[3] for r in rs)]


def src_at(seg, t_out):
    """Source frame shown at output offset t_out (frames) in a segment."""
    i = max(0, min(seg.length - 1, int(t_out)))
    return seg.files[i]


def add_cards_boxes_callouts(segs, ov, thumbs):
    for s in segs:
        spec = s.spec
        for k, card in enumerate(spec.get("cards", [])):
            a = s.start + int(round(card["t"] * FPS))
            b = a + int(round(card["len"] * FPS))
            kind = card["card"]
            if kind == "plate":
                html = O.title_plate("HOW TO PLAY", "วิธีเล่น")
            elif kind == "controls":
                html = O.card_controls(SCRIPT.CONTROLS_ROWS)
            elif kind == "items":
                html = O.card_items(thumbs)
            elif kind == "tips":
                html = O.card_tips(SCRIPT.TIPS)
            elif kind == "end":
                html = O.card_end(SCRIPT.END_LINE, SCRIPT.TEAM)
            else:
                raise ValueError(kind)
            ov.place(f"card_{kind}", html, a, b, "card", fade=(10, 10), whoosh=kind != "plate")
        for k, box in enumerate(spec.get("boxes", [])):
            a = s.start + int(round(box["t"] * FPS))
            b = a + int(round(box["len"] * FPS))
            f = src_at(s, box["t"] * FPS)
            if "rect" in box:
                rect = box["rect"]
            else:
                paths = box["ui"] if isinstance(box["ui"], list) else [box["ui"]]
                rect = rect_union([s.take.ui_rect(p, f) for p in paths])
                if rect is None:
                    warn(f"{s.id}: UI {paths} not on screen")
                    continue
            ov.place(f"box_{s.id}_{k}", O.ui_box(rect[:4], box.get("label"), box.get("side", "r")), a, b, "box",
                     fade=(5, 5))
        for k, co in enumerate(spec.get("callouts", [])):
            a = s.start + int(round(co["t"] * FPS))
            b = a + int(round(co["len"] * FPS))
            if "xy" in co:  # a fixed place on a still frame
                cx, cy, r = co["xy"]
                ov.place(f"co_{s.id}_{k}", O.callout(cx, cy, r, co["label"], co.get("side") or side_for(cx, cy)),
                         a, b, "callout", fade=(5, 5))
                continue
            f_start = src_at(s, co["t"] * FPS)
            key = s.take.pick_target(co["target"], f_start)
            rect = None
            for df in range(0, 20):
                rect = s.take.target_rect(key, f_start + df) or s.take.target_rect(key, f_start - df)
                if rect:
                    break
            if not rect:
                warn(f"{s.id}: {co['target']} ({key}) not on screen at the callout")
                continue
            cx, cy = (rect[0] + rect[2]) / 2, (rect[1] + rect[3]) / 2
            r = max(34, min(150, 0.62 * max(rect[2] - rect[0], rect[3] - rect[1]) + 12))
            side = co.get("side") or side_for(cx, cy)
            follow = co.get("follow", True) and not s.hold
            if not follow:
                ov.place(f"co_{s.id}_{k}", O.callout(cx, cy, r, co["label"], side), a, b, "callout", fade=(5, 5),
                         target=key)
                continue
            # ring drawn at the canvas centre, moved every frame with the object (last known place when hidden)
            offs, last = [], (cx, cy)
            for fo in range(a, b):
                fs = src_at(s, fo - s.start)
                rr = s.take.target_rect(key, fs)
                if rr:
                    last = ((rr[0] + rr[2]) / 2, (rr[1] + rr[3]) / 2)
                offs.append([fo, round(last[0] - W / 2, 1), round(H / 2 - last[1], 1)])
            ov.place(f"co_{s.id}_{k}", O.callout(W / 2, H / 2, r, co["label"], side), a, b, "callout", fade=(5, 5),
                     offsets=offs, target=key)


def add_captions(cues, ov):
    for c in cues:
        if not c["show"]:
            continue
        ov.place(f"cap_{c['id']}", O.caption(c["text"], c["pos"]), c["start"], c["end"], "caption", fade=(5, 6))


def add_keys(segs, ov):
    """The key cluster during gameplay, lit keys from the bot's input, Esc/R flashes, the x2 badge."""
    base_html = O.keys()
    runs = []
    for s in segs:
        if s.spec.get("keys") and not s.hold:
            if runs and runs[-1][1] >= s.start - 1:
                runs[-1][1] = s.end
            else:
                runs.append([s.start, s.end])
        if s.speed == 2:
            ov.place("badge_x2", O.badge("x2"), s.start, s.end, "badge", fade=(4, 4))
    for a, b in runs:
        ov.place("keys_base", base_html, a, b, "keys", fade=(6, 6))
    for s in segs:
        if not s.spec.get("keys") or s.hold:
            continue
        held = s.take.key_states()
        for k in ("W", "A", "S", "D", "SPACE"):
            on_from = None
            for i in range(s.length + 1):
                src = s.files[i] if i < s.length else None
                if src is not None and s.speed == 2:  # a x2 frame stands for two source frames
                    on = held[k][src] or (src + 1 < len(held[k]) and held[k][src + 1])
                else:
                    on = src is not None and held[k][src]
                if on and on_from is None:
                    on_from = i
                elif not on and on_from is not None:
                    if i - on_from >= 3 or k == "SPACE":
                        ov.place(f"key_{k}", O.keys(on=k, base=False), s.start + on_from, s.start + i, "keyon",
                                 fade=(1, 2))
                    on_from = None
        if s.spec.get("flashes"):
            for e in s.take.events:
                if e["type"] == "key":
                    fo = out_frame(s, e["f"])
                    if fo is not None:
                        k = "ESC" if e["name"] == "Esc" else "R"
                        ov.place(f"key_{k}", O.keys(on=k, base=False), fo, fo + 16, "keyon", fade=(1, 4))


def add_cursor(segs, ov, sfx):
    for s in segs:
        cur = s.spec.get("cursor")
        if not cur:
            continue
        f_btn = s.files[0]
        rect = s.take.ui_rect(cur["button"], f_btn)
        bx, by = (rect[0] + rect[2]) / 2 + 40, (rect[1] + rect[3]) / 2 + 8
        sx, sy = cur["start"]
        arrive = int(round(cur["arrive"] * FPS))
        press = out_frame(s, s.take.event("press", "")["f"])
        click = out_frame(s, s.take.event("click", "")["f"])
        hide = out_frame(s, s.take.event("scene", "Stage1")["f"]) or s.end
        offs = []
        for fo in range(s.start, hide):
            t = min(1.0, (fo - s.start) / max(1, arrive))
            e = t * t * (3 - 2 * t)
            x, y = sx + (bx - sx) * e, sy + (by - sy) * e
            if press is not None and press <= fo < (click or press) + 3:
                y += 3  # the press nudges the pointer
            offs.append([fo, round(x - W / 2, 1), round(H / 2 - y, 1)])
        ov.place("cursor", O.cursor(), s.start, hide, "cursor", fade=(4, 6), offsets=offs)
        if press is not None:
            ov.place("click_ring", O.click_ring(), press, press + 14, "click", fade=(0, 8),
                     offsets=[[press, round(bx - 40 - W / 2, 1), round(H / 2 - by + 8, 1)]],
                     scale=[[press, 0.5], [press + 13, 1.7]])
            sfx.append(dict(file=os.path.join(AUDIO, "SFX", "click.wav"), frame=press, volume=0.7 * MIX, name="click"))


# ================================================================================================= sound
def attenuation(spatial, dist, min_d=6.0):
    g3 = 1.0 if dist <= min_d else min_d / dist
    return (1.0 - spatial) + spatial * g3


def build_sfx(segs, sfx):
    for s in segs:
        if s.hold or not s.spec.get("sfx", True):
            continue
        tk = s.take
        fx_dist = {(e["f"], e.get("sfx")): e.get("dist") for e in tk.events if e["type"] == "fx" and e.get("sfx")}
        last = {}
        for e in tk.events:
            if e["type"] != "audio" or e.get("loop") or e.get("vol", 0) <= 0:
                continue
            fo = out_frame(s, e["f"])
            if fo is None:
                continue
            name = e["name"]
            if name in last and fo - last[name] < 6:
                continue
            last[name] = fo
            dist = fx_dist.get((e["f"], name))
            if dist is None:  # sources that are not FX (the fireballs): estimate from the orb
                pl = tk.cols["player"][min(e["f"], len(tk.cols["player"]) - 1)]
                dist = math.hypot(math.dist(pl, e["p"]), 14.0)
            vol = e["vol"] * attenuation(e.get("spatial", 0.0), dist, 4.0 if name == "fireball" else 6.0)
            path = os.path.join(AUDIO, "SFX", name + ".wav")
            if not os.path.exists(path):
                warn(f"missing SFX {path}")
                continue
            sfx.append(dict(file=path, frame=fo, volume=round(min(1.0, vol * 0.95 * MIX), 3), name=name))
    sfx.sort(key=lambda x: x["frame"])


def build_beds(segs, total):
    """Music and ambience per chapter (the game's own loops), crossfaded at chapter changes."""
    beds = []
    spans = []
    for s in segs:
        music, amb = SCRIPT.BEDS[s.chapter]
        if spans and spans[-1][0] == (music, amb):
            spans[-1][2] = s.end
        else:
            spans.append([(music, amb), s.start, s.end])
    xf = int(1.2 * FPS)
    for i, ((music, amb), a, b) in enumerate(spans):
        a2 = max(0, a - (xf if i else 0))
        b2 = min(total, b + (xf if i < len(spans) - 1 else 0))
        fin = int(1.5 * FPS) if i == 0 else xf
        fout = int(2.5 * FPS) if i == len(spans) - 1 else xf
        beds.append(dict(kind="music", file=os.path.join(AUDIO, "Music", music + ".wav"), start=a2, end=b2,
                         volume=round(0.42 * MIX, 3), fade_in=fin, fade_out=fout))
        if amb:
            beds.append(dict(kind="amb", file=os.path.join(AUDIO, "Music", amb + ".wav"), start=a2, end=b2,
                             volume=round(0.26 * MIX, 3), fade_in=fin, fade_out=fout))
    return beds


# ================================================================================================= thumbnails
def title_alpha(tk, f):
    try:
        v = tk.ui_rect("GameUI/TitleCard", f)
    except KeyError:
        return 0
    return v[4] if v else 0


def best_view(tk, name, fa, fb):
    """Frame in [fa, fb] showing the object largest and whole, with no title card and the main camera."""
    best, best_score = None, -1.0
    main = tk.cams.index("Main Camera") if "Main Camera" in tk.cams else 0
    for f in range(fa, fb + 1, 2):
        if tk.cols["cam"][f] != main or title_alpha(tk, f) > 2:
            continue
        key = tk.pick_target(name, f)
        r = tk.target_rect(key, f)
        if not r:
            continue
        x0, y0, x1, y1 = max(0, r[0]), max(0, r[1]), min(W, r[2]), min(H, r[3])
        if x1 <= x0 or y1 <= y0:
            continue
        inside = r[0] >= 30 and r[1] >= 30 and r[2] <= W - 30 and r[3] <= H - 30
        score = (x1 - x0) * (y1 - y0) * (1.0 if inside else 0.25)
        if score > best_score:
            best, best_score = (f, key), score
    if best is None:
        raise KeyError(f"{tk.name}: {name} never seen whole between frames {fa} and {fb}")
    return best


def item_thumbs():
    os.makedirs(os.path.join(OVL, "thumbs"), exist_ok=True)
    for old in os.listdir(os.path.join(OVL, "thumbs")):
        os.remove(os.path.join(OVL, "thumbs", old))
    out = []
    for it in SCRIPT.ITEMS:
        tk = take(it["take"])
        if "win" in it:
            f, key = best_view(tk, it["target"], tk.resolve(it["win"][0]), tk.resolve(it["win"][1]))
        else:
            f = tk.resolve(it["t"])
            key = tk.pick_target(it["target"], f)
        rect = tk.target_rect(key, f)
        if not rect:
            raise KeyError(f"item {it['target']} not on screen at frame {f}")
        im = Image.open(tk.file(f))
        cx, cy = (rect[0] + rect[2]) / 2, (rect[1] + rect[3]) / 2
        z = it.get("zoom", 2.4)
        w = max(it.get("minw", 360), (rect[2] - rect[0]) * z, (rect[3] - rect[1]) * z * 300 / 190)
        w = min(w, 900)
        h = w * 190 / 300
        x0 = max(0, min(W - w, cx - w / 2))
        y0 = max(0, min(H - h, cy - h / 2))
        crop = im.crop((int(x0), int(y0), int(x0 + w), int(y0 + h))).resize((600, 380), Image.LANCZOS)
        path = os.path.join(OVL, "thumbs", f"{it['en'].replace(' ', '_').lower()}.jpg")
        crop.save(path, quality=92)
        out.append((path, it["label"], it["en"]))
    return out


# ================================================================================================= docs
def write_srt(cues, path):
    lines = []
    for i, c in enumerate(cues):
        lines += [str(i + 1), f"{tc(c['start'], sep=',')} --> {tc(c['end'], sep=',')}", c["plain"], ""]
    with open(path, "w", encoding="utf-8-sig") as f:
        f.write("\n".join(lines))


def write_vo_script(cues, segs, total, R):
    os.makedirs(os.path.join(NARR, "vo"), exist_ok=True)
    md = ["# PRATEEP — Light of Himmapan · บทพากย์วิดีโอ Tutorial", "",
          f"ความยาววิดีโอ {tc(total)} · {len(cues)} ประโยค (cue) · ข้อความเดียวกับคำบรรยายบนจอและไฟล์ซับ `.srt`", "",
          "## วิธีอัดเสียง",
          "1. เปิด `PRATEEP_Tutorial_animatic.mp4` ซึ่งแสดงรหัส cue กลางจอด้านบน และเวลาที่มุมภาพ",
          "2. อัดได้ 2 แบบ:",
          "   - **ทีละประโยค**: ตั้งชื่อไฟล์ตามรหัส เช่น `VO_01.wav`, `VO_02.wav` ระบบจะวางแต่ละไฟล์ตรงเวลาเริ่มของ cue",
          "   - **ไฟล์เดียวทั้งเรื่อง**: อัดขณะเปิดวิดีโอแล้วพูดตามคำบรรยาย บันทึกเป็น `VO_full.wav` (เริ่มอัดพร้อมเฟรมแรก)",
          "   - ใช้ได้ทั้ง .wav .mp3 .m4a .flac",
          "3. วางไฟล์ไว้ใน `Tutorial/narration/vo/` แล้วรัน `Tools/tutorial.sh edit --quality final`",
          "   - เพลงจะเบาลงเองขณะมีเสียงพากย์ และจะมีคำเตือนถ้าประโยคไหนยาวเกินช่องเวลา",
          "4. เวลา \"ยาวสุด\" คือช่วงที่คำบรรยายประโยคนั้นอยู่บนจอ ควรพูดให้จบภายในเวลานี้ (พูดเร็วกว่านั้นได้)", "",
          "| Cue | เวลา | ยาวสุด | บทพูด | ช่วงในวิดีโอ |", "|---|---|---|---|---|"]
    for c in cues:
        md.append(f"| {c['id']} | {tc(c['start'])} – {tc(c['end'])} | {(c['end'] - c['start']) / FPS:.1f} วิ | "
                  f"{c['plain']} | {SCRIPT.CHAPTERS[c['chapter']]} |")
    with open(os.path.join(NARR, "VO_Script.md"), "w", encoding="utf-8") as f:
        f.write("\n".join(md) + "\n")
    rows = "".join(f"<tr><td class='id'>{c['id']}</td><td class='t'>{tc(c['start'])}<br><span>– {tc(c['end'])}</span></td>"
                   f"<td class='t'>{(c['end'] - c['start']) / FPS:.1f} วิ</td><td class='vline'>{O.markup(c['text'])}</td>"
                   f"<td class='vch'>{SCRIPT.CHAPTERS[c['chapter']]}</td></tr>" for c in cues)
    html = O.page(f"""
<div class="doc"><h1>บทพากย์ — PRATEEP How to Play</h1>
<p class="meta">ความยาววิดีโอ {tc(total)} · {len(cues)} ประโยค · ข้อความเดียวกับคำบรรยายบนจอ</p>
<ol class="howto"><li>เปิด <b>PRATEEP_Tutorial_animatic.mp4</b> (รหัส cue อยู่กลางจอด้านบน เวลาอยู่ที่มุมภาพ) แล้วพูดตามคำบรรยาย</li>
<li>อัดทีละประโยคเป็น <b>VO_01.wav</b>, <b>VO_02.wav</b> … หรืออัดไฟล์เดียวทั้งเรื่องเป็น <b>VO_full.wav</b></li>
<li>วางไฟล์ใน <b>Tutorial/narration/vo/</b> แล้วรัน <b>Tools/tutorial.sh edit --quality final</b></li>
<li>พูดให้จบภายในเวลา "ยาวสุด" ของแต่ละประโยค</li></ol>
<table><thead><tr><th>Cue</th><th>เวลา</th><th>ยาวสุด</th><th>บทพูด</th><th>ช่วง</th></tr></thead><tbody>{rows}</tbody></table></div>""",
                  w=794, h=1123, extra_css=DOC_CSS)
    R.pdf(html, os.path.join(NARR, "VO_Script.pdf"))


DOC_CSS = """
html, body { overflow: visible; height: auto; background: #fff; }
body { width: auto; height: auto; color: #1d1626; font-weight: 400; }
@page { size: A4; margin: 14mm 12mm; }
.doc { font-size: 12.5px; line-height: 1.55; }
.doc h1 { font-size: 24px; margin: 0 0 2px; color: #2b1d3d; }
.doc .meta { margin: 0 0 8px; color: #6a5a7a; }
.doc .howto { margin: 0 0 12px; padding-left: 20px; }
.doc table { width: 100%; border-collapse: collapse; }
.doc th { text-align: left; background: #2b1d3d; color: #F2C75C; padding: 5px 6px; font-size: 12px; }
.doc td { border-bottom: 1px solid #e3dcea; padding: 5px 6px; vertical-align: top; }
.doc tr { break-inside: avoid; }
.doc td.id { font-family: "PFutura"; font-kerning: none; white-space: nowrap; color: #8a5a00; }
.doc td.t { white-space: nowrap; font-variant-numeric: tabular-nums; }
.doc td.t span { color: #8a7a96; }
.doc td.vline { font-size: 15px; font-weight: 700; }
.doc td.vch { color: #6a5a7a; white-space: nowrap; }
.doc .en { color: #8a5a00; }
.doc .kc { font-size: 0.8em; }
.sb td.img img { width: 300px; display: block; border-radius: 4px; }
"""


def write_storyboard(segs, cues, total, R):
    os.makedirs(os.path.join(REVIEW, "thumbs"), exist_ok=True)
    rows = []
    for s in segs:
        mid = s.files[len(s.files) // 2]
        thumb = os.path.join(REVIEW, "thumbs", f"{s.id}.jpg")
        Image.open(s.take.file(mid)).resize((480, 270), Image.LANCZOS).save(thumb, quality=80)
        inside = [c for c in cues if c["segment"] == s.id]
        mode = f"ภาพนิ่ง {s.length / FPS:.1f} วิ" if s.hold else (f"x{s.speed}" if s.speed != 1 else "x1")
        lines = "<br>".join(f"<b>{c['id']}</b> {O.markup(c['text'])}" for c in inside) or "—"
        rows.append(f"<tr><td class='img'><img src='{O.file_url(thumb)}'></td><td class='t'>{tc(s.start)}<br>"
                    f"<span>– {tc(s.end)}</span></td><td class='vch'>{SCRIPT.CHAPTERS[s.chapter]}<br><span>{s.id}</span><br>"
                    f"<span>{s.take.name} · {mode}</span></td><td class='vline'>{lines}</td></tr>")
    html = O.page(f"""<div class="doc sb"><h1>Storyboard — PRATEEP How to Play</h1>
<p class="meta">ความยาว {tc(total)} · {len(segs)} ช่วง · {len(cues)} cue · ภาพกลางช่วงจากเฟรมที่อัดจากเกมจริง</p>
<table><thead><tr><th>ภาพ</th><th>เวลา</th><th>ช่วง</th><th>คำบรรยาย</th></tr></thead><tbody>{''.join(rows)}</tbody>
</table></div>""", w=1123, h=794, extra_css=DOC_CSS.replace("size: A4;", "size: A4 landscape;"))
    R.pdf(html, os.path.join(REVIEW, "storyboard.pdf"))


def overlay_proof(cues, ov):
    """All caption PNGs (cropped) on a neutral sheet, to check the Thai text."""
    crops = []
    for c in cues:
        if not c["show"]:
            continue
        im = Image.open(os.path.join(OVL, f"cap_{c['id']}.png"))
        bbox = im.getchannel("A").getbbox()
        if not bbox:
            warn(f"empty caption image {c['id']}")
            continue
        crops.append((c["id"], im.crop(bbox)))
    font = ImageFont.truetype(r"C:\Windows\Fonts\arialbd.ttf", 24)
    width = max(cr.width for _, cr in crops) + 140
    height = sum(cr.height + 16 for _, cr in crops) + 20
    sheet = Image.new("RGB", (width, height), (96, 104, 112))
    d = ImageDraw.Draw(sheet)
    y = 10
    for cid, cr in crops:
        d.text((10, y + cr.height // 2 - 12), cid, font=font, fill=(255, 230, 140))
        sheet.paste(cr, (130, y), cr)
        y += cr.height + 16
    os.makedirs(REVIEW, exist_ok=True)
    sheet.save(os.path.join(REVIEW, "overlay_proof.jpg"), quality=90)


# ================================================================================================= main
def main():
    sys.stdout.reconfigure(encoding="utf-8")
    force = "--force" in sys.argv
    no_render = "--no-render" in sys.argv
    for d in (BUILD, OVL, REVIEW, NARR):
        os.makedirs(d, exist_ok=True)
    print("[TUTORIAL] resolving the script")
    segs, total = build_segments()
    cues = build_cues(segs)
    ov = Overlays()
    sfx = []
    thumbs = item_thumbs()
    add_cards_boxes_callouts(segs, ov, thumbs)
    add_captions(cues, ov)
    add_keys(segs, ov)
    add_cursor(segs, ov, sfx)
    build_sfx(segs, sfx)
    for it in ov.items:
        if it.pop("whoosh", False):
            sfx.append(dict(file=os.path.join(AUDIO, "SFX", "whoosh.wav"), frame=it["start"], volume=0.5 * MIX, name="whoosh"))
    sfx.sort(key=lambda x: x["frame"])
    beds = build_beds(segs, total)
    tail = 20
    timeline = dict(
        fps=FPS, width=W, height=H, frames=total + tail, content_frames=total,
        segments=[dict(id=s.id, chapter=s.chapter, take=s.take.name, dir=s.take.dir, start=s.start, length=s.length,
                       files=s.files, speed=s.speed, hold=bool(s.hold), trans=list(s.trans),
                       blur=s.spec.get("blur", 0)) for s in segs],
        dips=[dict(at=s.start, half=s.trans[1]) for s in segs if s.trans[0] == "dip"],
        overlays=ov.items, cues=cues, sfx=sfx, beds=beds,
        chapters=[dict(name=SCRIPT.CHAPTERS[s.chapter], start=s.start) for i, s in enumerate(segs)
                  if i == 0 or segs[i - 1].chapter != s.chapter],
        vo_dir=os.path.join(NARR, "vo"),
    )
    with open(os.path.join(BUILD, "timeline.json"), "w", encoding="utf-8") as f:
        json.dump(timeline, f, ensure_ascii=False, indent=1)
    print(f"[TUTORIAL] {len(segs)} segments, {tc(total)} ({total} frames), {len(cues)} cues, {len(ov.items)} overlay "
          f"strips ({len(ov.jobs)} images), {len(sfx)} sounds")
    for name in SCRIPT.CHAPTERS:
        ss = [s for s in segs if s.chapter == name]
        if ss:
            print(f"    {SCRIPT.CHAPTERS[name]:28s} {tc(ss[0].start)} – {tc(ss[-1].end)}  ({(ss[-1].end - ss[0].start) / FPS:5.1f}s)")
    R = O.Renderer(BUILD, workers=6, force=force)
    if not no_render:
        jobs = [(html, os.path.join(OVL, name + ".png")) for name, html in ov.jobs.items()]
        n = R.render(jobs)
        print(f"[TUTORIAL] overlays: {n} rendered, {len(jobs) - n} unchanged -> {OVL}")
        overlay_proof(cues, ov)
    write_srt(cues, os.path.join(TUT, "PRATEEP_Tutorial_TH.srt"))
    if "--no-docs" not in sys.argv:
        write_vo_script(cues, segs, total, R)
        write_storyboard(segs, cues, total, R)
        print(f"[TUTORIAL] wrote the .srt, {NARR}\\VO_Script.md/.pdf and {REVIEW}\\storyboard.pdf")
    R.cleanup()
    if warnings:
        print(f"[TUTORIAL] {len(warnings)} warnings")


if __name__ == "__main__":
    main()
