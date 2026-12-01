"""Numbered beat pins on the GDD level maps.

python Tools/annotate_maps.py
Reads Docs/img/maps/<Scene>_docmap.png + .json (written by CaptureTool.DocMaps in Unity: pixel positions of
each beat) and writes Docs/img/maps/<Scene>_map.png. Pin label "6a" prints as "6" (several wells share beat 6).
"""
import json
import os

from PIL import Image, ImageDraw, ImageFont

import textkit

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MAPS = os.path.join(ROOT, "Docs", "img", "maps")
FUTURA = os.path.join(ROOT, "Prateep", "Assets", "Downloads", "Session3", "Fonts", "Futura Bold.TTF")

INK = (42, 34, 48)
GOLD = (245, 184, 61)
WHITE = (255, 250, 240)
GEMS = {"gem-blue": (47, 107, 255), "gem-green": (34, 181, 74), "gem-pink": (242, 63, 135)}
TEAL = (79, 240, 220)

TITLES = {
    "Stage1_LotusDawn": "STAGE 1 · LOTUS DAWN",
    "Stage2_NagaRiver": "STAGE 2 · NAGA RIVER",
    "Stage3_YiPeng": "STAGE 3 · YI PENG SKY TEMPLE",
}
# per-pin offset of the badge from its point (pixels); default straight up
OFFSETS = {
    "Stage1_LotusDawn": {"5": (70, -84), "s": (-56, -40)},
    "Stage2_NagaRiver": {},
    "Stage3_YiPeng": {"4": (-70, -84), "6c": (64, -64)},
}
DEFAULT_OFFSET = (0, -78)


def badge(d, cx, cy, text, r, fill, font):
    d.ellipse((cx - r - 4, cy - r - 4, cx + r + 4, cy + r + 4), fill=INK)
    d.ellipse((cx - r, cy - r, cx + r, cy + r), fill=fill)
    w = d.textlength(text, font=font)
    d.text((cx - w / 2, cy - font.size * 0.62), text, font=font, fill=INK)


def stem(d, x, y, cx, cy):
    d.line((x, y, cx, cy), fill=INK, width=5)
    d.line((x, y, cx, cy), fill=WHITE, width=2)
    d.ellipse((x - 8, y - 8, x + 8, y + 8), fill=INK)
    d.ellipse((x - 5, y - 5, x + 5, y + 5), fill=WHITE)


def annotate(scene):
    src = os.path.join(MAPS, scene + "_docmap.png")
    meta = os.path.join(MAPS, scene + "_docmap.json")
    if not (os.path.exists(src) and os.path.exists(meta)):
        print("[PRATEEP] skip", scene, "(no docmap yet)")
        return
    im = Image.open(src).convert("RGBA")
    with open(meta, encoding="utf-8") as f:
        data = json.load(f)
    over = Image.new("RGBA", im.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(over)
    scale = im.width / 2000.0
    num_font = ImageFont.truetype(FUTURA, int(34 * scale))
    small_font = ImageFont.truetype(FUTURA, int(24 * scale))
    offsets = OFFSETS.get(scene, {})
    # gems and switches first so the numbered badges stay on top
    pins = sorted(data["pins"], key=lambda p: p["kind"] == "beat")
    for p in pins:
        x, y = p["x"], p["y"]
        dx, dy = offsets.get(p["label"], DEFAULT_OFFSET if p["kind"] == "beat" else (0, -46))
        cx, cy = x + dx * scale, y + dy * scale
        stem(d, x, y, cx, cy)
        if p["kind"] == "beat":
            badge(d, cx, cy, p["label"].rstrip("abcdef"), int(30 * scale), GOLD, num_font)
        elif p["kind"] in GEMS:
            s = 20 * scale
            d.polygon([(cx, cy - s - 5), (cx + s + 5, cy), (cx, cy + s + 5), (cx - s - 5, cy)], fill=INK)
            d.polygon([(cx, cy - s), (cx + s, cy), (cx, cy + s), (cx - s, cy)], fill=GEMS[p["kind"]])
        else:  # switch
            badge(d, cx, cy, "S", int(22 * scale), TEAL, small_font)
    title = TITLES.get(scene, scene)
    tf = ImageFont.truetype(FUTURA, int(40 * scale))
    tw = textkit.width(d, title, tf)
    pad = int(22 * scale)
    d.rounded_rectangle((pad, pad, pad + tw + 2 * pad, pad + tf.size + int(1.4 * pad)), radius=int(14 * scale),
                        fill=(42, 34, 48, 200))
    textkit.draw(d, (2 * pad, pad + int(0.5 * pad)), title, tf, WHITE)
    out = Image.alpha_composite(im, over).convert("RGB")
    path = os.path.join(MAPS, scene + "_map.png")
    out.save(path, optimize=True)
    print("[PRATEEP] wrote", path)


def main():
    for scene in TITLES:
        annotate(scene)


if __name__ == "__main__":
    main()
