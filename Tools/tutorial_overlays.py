"""HTML/CSS overlays for the PRATEEP tutorial video, rendered to transparent 1920x1080 PNGs by Microsoft Edge headless.

Thai needs real text shaping (tone marks stacked over upper vowels, dictionary line breaks). Pillow here has no raqm
and Blender's text strips do not shape Thai, but Edge (Chromium) does. The look follows the game's own UI: the
sliced Frame.png of the buttons and pause menu (dark plum with a gold double line), Gold #F2C75C and Cream #FFF5E0.

Futura Bold (the class font, used for every English word the game shows) is embedded as base64 because Chromium
blocks file:// fonts. It has empty glyphs for the middle dot, bullet, dashes and curly quotes and a broken kern
table, so Futura spans hold ASCII only and are drawn with kerning off.

Text markup used by the script table: [Space] is a keycap, {STRIKE THE GONG} is an in-game English term.
"""
import base64
import concurrent.futures as cf
import hashlib
import html
import math
import os
import re
import shutil
import subprocess
import threading

EDGE = r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"
ROOT = r"C:\Code\game2"
FUTURA = ROOT + r"\Prateep\Assets\Downloads\Session3\Fonts\Futura Bold.TTF"
UI = ROOT + r"\Prateep\Assets\_Game\UI"
W, H = 1920, 1080
GOLD, CREAM, INK = "#F2C75C", "#FFF5E0", "#24180C"
ASCII = re.compile(r"^[\x20-\x7E]*$")


def _b64(path, mime):
    with open(path, "rb") as f:
        return f"data:{mime};base64," + base64.b64encode(f.read()).decode("ascii")


def file_url(path):
    return "file:///" + os.path.abspath(path).replace("\\", "/").replace(" ", "%20")


_FONT = None
_FRAME = None


def futura_bytes():
    """The class Futura Bold, rebuilt in memory: Chromium's font sanitizer rejects the original file ("overlapping
    tables"), and its kern table is broken anyway. The file in the project is left untouched."""
    import io
    import logging
    from fontTools.ttLib import TTFont
    logging.getLogger("fontTools").setLevel(logging.ERROR)  # the file's timestamps are nonsense; harmless
    font = TTFont(FUTURA, recalcTimestamp=False)  # same bytes every run, so the overlay cache holds
    if "kern" in font:
        del font["kern"]
    cmap = font["cmap"]  # OTS also wants language 0 on the Unicode maps (this file has 1)
    cmap.tables = [t for t in cmap.tables if t.platformID in (0, 3)]
    for t in cmap.tables:
        t.language = 0
    buf = io.BytesIO()
    font.save(buf)
    return buf.getvalue()


def _assets():
    global _FONT, _FRAME
    if _FONT is None:
        _FONT = "data:font/ttf;base64," + base64.b64encode(futura_bytes()).decode("ascii")
        _FRAME = _b64(os.path.join(UI, "Frame.png"), "image/png")
    return _FONT, _FRAME


def icon(name):
    return file_url(os.path.join(UI, f"Icon_{name}.png"))


CSS = """
@font-face { font-family: "PFutura"; src: url("%(font)s") format("truetype"); }
* { box-sizing: border-box; }
html, body { margin: 0; padding: 0; background: transparent; overflow: hidden; }
body { width: %(w)dpx; height: %(h)dpx; position: relative; font-family: "Leelawadee UI", "Tahoma", sans-serif;
       font-weight: 700; color: %(cream)s; -webkit-font-smoothing: antialiased; }
.en { font-family: "PFutura", "Segoe UI Symbol", "Leelawadee UI"; font-kerning: none;
      font-feature-settings: "kern" 0; letter-spacing: 0.04em; color: %(gold)s; font-weight: 400; }
.kc { display: inline-block; font-family: "PFutura", "Segoe UI Symbol", "Leelawadee UI"; font-kerning: none;
      font-weight: 400; font-size: 0.74em; line-height: 1; color: %(ink)s; letter-spacing: 0.03em;
      background: linear-gradient(#FFE7A8, #ECB750); border-radius: 0.28em; padding: 0.2em 0.5em 0.12em;
      margin: 0 0.1em; box-shadow: 0 0.13em 0 #87601F, 0 0.16em 0.3em rgba(0,0,0,0.35); position: relative;
      top: -0.1em; }
.kc.sym { font-family: "Segoe UI Symbol", "Leelawadee UI"; font-weight: 700; padding: 0.16em 0.45em 0.16em; }
.frame { border: 30px solid transparent; border-image: url("%(frame)s") 48 fill / 30px stretch; }
.cap { position: absolute; left: 50%%; transform: translateX(-50%%); width: max-content; max-width: 1500px;
       padding: 8px 34px 12px; font-size: 42px; line-height: 1.5; text-align: center; text-wrap: balance;
       text-shadow: 0 2px 0 rgba(0,0,0,0.35); }
.cap.bottom { bottom: 118px; }
.cap.top { top: 150px; }
.cap.low { bottom: 26px; }
.cap.right { left: auto; right: 80px; transform: none; bottom: 150px; max-width: 860px; }
.cap.left { left: 70px; transform: none; bottom: 330px; max-width: 560px; }
.dim { position: absolute; inset: 0; background: radial-gradient(ellipse at 50%% 50%%, rgba(12,8,22,0.62) 0%%,
       rgba(12,8,22,0.84) 72%%, rgba(8,5,14,0.92) 100%%); }
.sect { position: absolute; left: 0; right: 0; top: 50%%; transform: translateY(-50%%); text-align: center; }
.sect img { width: 92px; height: 92px; display: block; margin: 0 auto 6px; filter: drop-shadow(0 0 18px rgba(242,199,92,0.55)); }
.sect .label { font-family: "PFutura"; font-kerning: none; font-weight: 400; font-size: 30px; letter-spacing: 0.55em;
               padding-left: 0.55em; color: %(gold)s; }
.sect .th { font-size: 104px; line-height: 1.3; margin-top: 4px; text-shadow: 0 4px 0 rgba(0,0,0,0.35); }
.sect .rule { width: 520px; height: 2px; margin: 18px auto 20px; background: linear-gradient(90deg, transparent,
              %(gold)s 20%%, %(gold)s 80%%, transparent); }
.sect .sub { font-size: 38px; line-height: 1.5; color: rgba(255,245,224,0.92); max-width: 1300px; margin: 0 auto; }
.keys { position: absolute; right: 64px; bottom: 100px; width: 210px; height: 206px; }
.k { position: absolute; width: 62px; height: 62px; border-radius: 12px; border: 2.5px solid rgba(255,245,224,0.86);
     background: rgba(26,21,48,0.58); font-family: "PFutura"; font-kerning: none; font-weight: 400; font-size: 27px;
     color: %(cream)s; display: flex; align-items: center; justify-content: center; letter-spacing: 0.05em;
     box-shadow: 0 4px 0 rgba(0,0,0,0.38); }
.k.on { background: linear-gradient(#FFE7A8, #ECB750); color: %(ink)s; border-color: %(cream)s;
        box-shadow: 0 0 26px rgba(242,199,92,0.95), 0 2px 0 #87601F; transform: translateY(3px); }
.k.ghost { visibility: hidden; }
.ring { position: absolute; border-radius: 50%%; border: 5px solid %(gold)s;
        box-shadow: 0 0 0 3px rgba(20,12,30,0.35), 0 0 26px rgba(242,199,92,0.85), inset 0 0 20px rgba(242,199,92,0.45); }
.box { position: absolute; border-radius: 20px; border: 5px solid %(gold)s;
       box-shadow: 0 0 0 3px rgba(20,12,30,0.35), 0 0 26px rgba(242,199,92,0.85); }
.tag { position: absolute; white-space: nowrap; font-size: 34px; line-height: 1.35; padding: 2px 22px 6px; }
.tag.frame { border-width: 22px; border-image-width: 22px; }
.line { position: absolute; height: 4px; background: %(gold)s; transform-origin: 0 50%%;
        box-shadow: 0 0 10px rgba(242,199,92,0.8); border-radius: 2px; }
.badge { position: absolute; right: 60px; top: 46px; display: flex; align-items: center; gap: 14px; padding: 0 12px; }
.badge .en { font-size: 40px; color: %(cream)s; }
.tri { width: 0; height: 0; border-top: 13px solid transparent; border-bottom: 13px solid transparent;
       border-left: 20px solid %(gold)s; margin-left: -8px; }
.panel { position: absolute; left: 50%%; top: 45%%; transform: translate(-50%%, -50%%); padding: 26px 56px 34px; }
.panel h1 { margin: 0; text-align: center; font-size: 72px; line-height: 1.25; }
.panel h2 { margin: 0 0 6px; text-align: center; font-family: "PFutura"; font-kerning: none; font-weight: 400;
            font-size: 26px; letter-spacing: 0.5em; padding-left: 0.5em; color: %(gold)s; }
.rows { display: grid; grid-template-columns: auto auto; column-gap: 40px; row-gap: 12px; margin-top: 20px;
        align-items: center; font-size: 38px; }
.rows > div { white-space: nowrap; }
.rows .ks { text-align: right; font-size: 52px; white-space: nowrap; }
.tiles { display: grid; grid-template-columns: repeat(4, 262px); gap: 16px 22px; margin-top: 16px; }
.tile { text-align: center; font-size: 27px; line-height: 1.3; white-space: nowrap; }
.panel.compact h1 { font-size: 60px; }
.tile img { width: 262px; height: 166px; object-fit: cover; border-radius: 14px; border: 3px solid %(gold)s;
            box-shadow: 0 6px 18px rgba(0,0,0,0.45); display: block; margin-bottom: 8px; }
.tile .en { display: block; font-size: 19px; letter-spacing: 0.12em; margin-top: 2px; }
.tips { margin: 26px 0 0; padding: 0; list-style: none; font-size: 40px; line-height: 1.55; }
.tips li { display: flex; align-items: center; gap: 18px; }
.tips img { width: 46px; height: 46px; }
""".strip()


def page(body, w=W, h=H, extra_css=""):
    font, frame = _assets()
    css = CSS % {"font": font, "frame": frame, "w": w, "h": h, "gold": GOLD, "cream": CREAM, "ink": INK}
    return (f'<!doctype html><html><head><meta charset="utf-8"><style>{css}\n{extra_css}</style></head>'
            f"<body>{body}</body></html>")


# ----------------------------------------------------------------------------------------------------- text markup
TOKEN = re.compile(r"\[([^\]]+)\]|\{([^}]+)\}")


def markup(text):
    """Script text -> HTML: [Key] keycaps, {ENGLISH} game terms in Futura, the rest escaped Thai."""
    out, pos = [], 0
    for m in TOKEN.finditer(text):
        out.append(html.escape(text[pos:m.start()]))
        if m.group(1) is not None:
            key = m.group(1)
            if ASCII.match(key):
                out.append(f'<span class="kc">{html.escape(key.upper())}</span>')
            else:  # arrows: Futura has blank glyphs for them, so no fallback would happen
                out.append(f'<span class="kc sym">{html.escape(key)}</span>')
        else:
            term = m.group(2)
            assert ASCII.match(term), f"Futura span must be ASCII: {term!r}"
            out.append(f'<span class="en">{html.escape(term)}</span>')
        pos = m.end()
    out.append(html.escape(text[pos:]))
    return "".join(out).replace("\n", "<br>")


def plain(text):
    """Script text -> plain text for the .srt and the VO script."""
    return TOKEN.sub(lambda m: m.group(1) or m.group(2), text).replace("\n", " ")


THAI_MARKS = set(chr(c) for c in list(range(0x0E31, 0x0E32)) + list(range(0x0E34, 0x0E3B)) + list(range(0x0E47, 0x0E4F)))


def reading_chars(text):
    """Characters a viewer reads (Thai combining marks do not add reading width)."""
    return sum(1 for ch in plain(text) if ch not in THAI_MARKS and not ch.isspace())


# ----------------------------------------------------------------------------------------------------- templates
def caption(text, pos="bottom"):
    return page(f'<div class="cap frame {pos}">{markup(text)}</div>')


def section(label, th, sub=None, lotus=True):
    img = f'<img src="{icon("Lotus")}">' if lotus else ""
    sub_html = f'<div class="sub">{markup(sub)}</div>' if sub else ""
    return page(f'<div class="dim"></div><div class="sect">{img}<div class="label">{html.escape(label)}</div>'
                f'<div class="th">{markup(th)}</div><div class="rule"></div>{sub_html}</div>')


def title_plate(label, th):
    """Intro plate over the menu footage (right side, over the sala)."""
    css = (".plate { position:absolute; right:110px; top:90px; text-align:right; }"
           ".plate .label { font-family:'PFutura'; font-kerning:none; font-weight:400; font-size:34px;"
           " letter-spacing:0.5em; color:%s; margin-bottom:-6px; }"
           ".plate .th { font-size:132px; line-height:1.25; text-shadow:0 5px 0 rgba(0,0,0,0.4),"
           " 0 0 40px rgba(12,8,22,0.8); }" % GOLD)
    return page(f'<div class="plate"><div class="label">{html.escape(label)}</div><div class="th">{markup(th)}</div></div>',
                extra_css=css)


KEY_POS = {"W": (74, 0, 62), "A": (4, 72, 62), "S": (74, 72, 62), "D": (144, 72, 62), "SPACE": (4, 144, 202),
           "ESC": (-128, 72, 108), "R": (-128, 72, 108)}


def keys(on=None, base=True):
    """The key cluster in the bottom-right corner: base = all idle keys, on = only that key, lit."""
    cells = []
    for k, (x, y, w) in KEY_POS.items():
        if k in ("ESC", "R") and k != on:
            continue
        if base and k in ("ESC", "R"):
            continue
        cls = "k on" if k == on else ("k" if base else "k ghost")
        cells.append(f'<div class="{cls}" style="left:{x}px; top:{y}px; width:{w}px">{k}</div>')
    return page(f'<div class="keys">{"".join(cells)}</div>')


def _tag_layout(cx, cy, r, side):
    """Where the label sits relative to a ring at (cx, cy) with radius r: returns (tag css, line css).
    side: "ur" up-right, "ul", "dr", "dl" (screen y points down)."""
    dx = 1 if "r" in side else -1
    dy = -1 if "u" in side else 1
    lx0 = cx + dx * r * 0.71
    ly0 = cy + dy * r * 0.71
    step = 56
    lx1, ly1 = lx0 + dx * step, ly0 + dy * step
    length = math.hypot(step, step)
    angle = math.degrees(math.atan2(dy, dx))
    line = f"left:{lx0:.0f}px; top:{ly0 - 2:.0f}px; width:{length:.0f}px; transform:rotate({angle:.0f}deg)"
    tx = f"left:{lx1 - 6:.0f}px" if dx > 0 else f"right:{W - lx1 - 6:.0f}px"
    return f"{tx}; top:{ly1:.0f}px; transform:translateY(-50%)", line


def callout(cx, cy, r, label, side="ur"):
    """A gold ring around (cx, cy) and a labelled tag on a short leader line."""
    tag, line = _tag_layout(cx, cy, r, side)
    lab = f'<div class="tag frame" style="{tag}">{markup(label)}</div>' if label else ""
    lin = f'<div class="line" style="{line}"></div>' if label else ""
    return page(f'<div class="ring" style="left:{cx - r:.0f}px; top:{cy - r:.0f}px; width:{2 * r:.0f}px; '
                f'height:{2 * r:.0f}px"></div>{lin}{lab}')


def ui_box(rect, label=None, side="r", pad=10):
    """A gold rounded box around a UI rectangle [x0, y0, x1, y1] and a tag beside it."""
    x0, y0, x1, y1 = rect[:4]
    box = (f'<div class="box" style="left:{x0 - pad}px; top:{y0 - pad}px; width:{x1 - x0 + 2 * pad}px; '
           f'height:{y1 - y0 + 2 * pad}px"></div>')
    tag = ""
    if label:
        cy = (y0 + y1) / 2
        if side == "r":
            tag = f'<div class="tag frame" style="left:{x1 + pad + 36}px; top:{cy - 40:.0f}px">{markup(label)}</div>'
        elif side == "b":
            tag = f'<div class="tag frame" style="left:{x0 - pad}px; top:{y1 + pad + 18}px">{markup(label)}</div>'
        else:  # above
            tag = f'<div class="tag frame" style="left:{x0 - pad}px; bottom:{H - y0 + pad + 18}px">{markup(label)}</div>'
    return page(box + tag)


def cursor():
    """Mouse pointer with its tip at the canvas centre (moved with strip offsets)."""
    svg = ('<svg width="64" height="64" viewBox="0 0 64 64" style="position:absolute; left:960px; top:540px; '
           'filter: drop-shadow(0 4px 6px rgba(0,0,0,0.5))"><path d="M2 2 L2 48 L14 37 L22 56 L31 52 L23 34 '
           'L40 34 Z" fill="#FFFFFF" stroke="#1A1220" stroke-width="3.5" stroke-linejoin="round"/></svg>')
    return page(svg)


def click_ring():
    return page('<div class="ring" style="left:922px; top:502px; width:76px; height:76px"></div>')


def badge(text="x2"):
    return page(f'<div class="badge frame"><span class="en">{html.escape(text)}</span>'
                f'<span class="tri"></span><span class="tri"></span></div>')


def card_controls(rows, label="CONTROLS", th="การควบคุม"):
    cells = "".join(f'<div class="ks">{markup(k)}</div><div>{markup(v)}</div>' for k, v in rows)
    return page(f'<div class="dim"></div><div class="panel frame"><h2>{html.escape(label)}</h2>'
                f'<h1>{markup(th)}</h1><div class="rows">{cells}</div></div>')


def card_items(tiles, label="WHAT TO LOOK FOR", th="รู้จักสิ่งของในเกม"):
    cells = "".join(f'<div class="tile"><img src="{file_url(img)}">{markup(t)}<span class="en">{html.escape(en)}</span></div>'
                    for img, t, en in tiles)
    return page(f'<div class="dim"></div><div class="panel frame compact"><h2>{html.escape(label)}</h2>'
                f'<h1>{markup(th)}</h1><div class="tiles">{cells}</div></div>')


def card_tips(lines, label="TIPS", th="เคล็ดลับ"):
    items = "".join(f'<li><img src="{icon("Lotus")}">{markup(t)}</li>' for t in lines)
    # shown over the ending, whose credits scroll behind: a darker veil
    return page(f'<div class="dim" style="background:rgba(10,6,18,0.72)"></div><div class="panel frame"><h2>{html.escape(label)}</h2>'
                f'<h1>{markup(th)}</h1><ul class="tips">{items}</ul></div>')


def card_end(th, names, made="MADE WITH UNITY AND BLENDER"):
    css = (".end { position:absolute; left:0; right:0; top:50%%; transform:translateY(-50%%); text-align:center; }"
           ".end .logo { font-family:'PFutura'; font-kerning:none; font-weight:400; font-size:150px; letter-spacing:0.14em;"
           " padding-left:0.14em; color:%(g)s; line-height:1.1; text-shadow:0 0 40px rgba(242,199,92,0.45); }"
           ".end .sub { font-family:'PFutura'; font-kerning:none; font-weight:400; font-size:36px; letter-spacing:0.45em;"
           " padding-left:0.45em; color:%(c)s; margin-top:6px; }"
           ".end .th { font-size:56px; margin:42px 0 34px; }"
           ".end .by { font-family:'PFutura'; font-kerning:none; font-weight:400; font-size:22px; letter-spacing:0.5em;"
           " padding-left:0.5em; color:%(g)s; margin-bottom:12px; }"
           ".end .names { font-family:'PFutura'; font-kerning:none; font-weight:400; font-size:30px; letter-spacing:0.12em;"
           " line-height:1.6; color:%(c)s; }"
           ".end .made { font-family:'PFutura'; font-kerning:none; font-weight:400; font-size:20px; letter-spacing:0.4em;"
           " padding-left:0.4em; color:rgba(255,245,224,0.7); margin-top:30px; }") % {"g": GOLD, "c": CREAM}
    names_html = "<br>".join(html.escape(n.upper()) for n in names)
    return page('<div class="dim" style="background:rgba(10,6,18,0.8)"></div><div class="end">'
                f'<img src="{icon("Lotus")}" style="width:110px;height:110px;display:block;margin:0 auto 6px">'
                '<div class="logo">PRATEEP</div><div class="sub">LIGHT OF HIMMAPAN</div>'
                f'<div class="th">{markup(th)}</div><div class="by">DEVELOPED BY</div>'
                f'<div class="names">{names_html}</div><div class="made">{html.escape(made)}</div></div>',
                extra_css=css)


# ----------------------------------------------------------------------------------------------------- rendering
class Renderer:
    """Renders (html, png) jobs with Edge headless, several at once, skipping unchanged ones."""

    def __init__(self, work_dir, workers=4, force=False):
        self.work = work_dir
        self.workers = workers
        self.force = force
        self.local = threading.local()
        self.counter = 0
        self.lock = threading.Lock()
        os.makedirs(os.path.join(work_dir, "html"), exist_ok=True)

    def _profile(self):
        if not hasattr(self.local, "profile"):
            with self.lock:
                self.counter += 1
                n = self.counter
            self.local.profile = os.path.join(self.work, f"edge_profile_{n}")
        return self.local.profile

    def _one(self, doc, out, w, h):
        key = hashlib.sha1((doc + f"|{w}x{h}").encode("utf-8")).hexdigest()
        stamp = out + ".sha1"
        if not self.force and os.path.exists(out) and os.path.exists(stamp):
            with open(stamp, encoding="ascii") as f:
                if f.read().strip() == key:
                    return False
        name = os.path.splitext(os.path.basename(out))[0]
        src = os.path.join(self.work, "html", name + ".html")
        with open(src, "w", encoding="utf-8") as f:
            f.write(doc)
        tmp = out + ".tmp.png"
        cmd = [EDGE, "--headless", "--disable-gpu", "--hide-scrollbars", "--force-device-scale-factor=1",
               "--default-background-color=00000000", f"--window-size={w},{h}", f"--user-data-dir={self._profile()}",
               "--run-all-compositor-stages-before-draw", "--virtual-time-budget=3000",
               f"--screenshot={tmp}", file_url(src)]
        for attempt in range(3):
            if os.path.exists(tmp):
                os.remove(tmp)
            subprocess.run(cmd, capture_output=True, timeout=120)
            if os.path.exists(tmp) and os.path.getsize(tmp) > 0:
                break
        else:
            raise RuntimeError(f"Edge did not render {src}")
        os.replace(tmp, out)
        with open(stamp, "w", encoding="ascii") as f:
            f.write(key)
        return True

    def render(self, jobs):
        """jobs: list of (html, out_png) or (html, out_png, w, h). Returns the number re-rendered."""
        norm = [(j[0], j[1], j[2] if len(j) > 2 else W, j[3] if len(j) > 3 else H) for j in jobs]
        done = 0
        with cf.ThreadPoolExecutor(self.workers) as ex:
            for changed in ex.map(lambda j: self._one(*j), norm):
                done += int(bool(changed))
        return done

    def pdf(self, doc, out_pdf):
        name = os.path.splitext(os.path.basename(out_pdf))[0]
        src = os.path.join(self.work, "html", name + ".html")
        with open(src, "w", encoding="utf-8") as f:
            f.write(doc)
        tmp = out_pdf + ".tmp.pdf"
        if os.path.exists(tmp):
            os.remove(tmp)
        cmd = [EDGE, "--headless", "--disable-gpu", f"--user-data-dir={self._profile()}", "--no-pdf-header-footer",
               "--print-to-pdf-no-header", "--virtual-time-budget=5000", f"--print-to-pdf={tmp}", file_url(src)]
        subprocess.run(cmd, capture_output=True, timeout=180)
        if not os.path.exists(tmp):
            raise RuntimeError(f"Edge did not print {src}")
        os.replace(tmp, out_pdf)

    def cleanup(self):
        for d in os.listdir(self.work):
            if d.startswith("edge_profile_"):
                shutil.rmtree(os.path.join(self.work, d), ignore_errors=True)
