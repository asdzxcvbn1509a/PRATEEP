"""Storyboard sheet of the trailer: one row per shot in edit order (start / middle / end frames), timecode,
scene, speed and on-screen captions. System Python + Pillow.

usage: python Tools/trailer_storyboard.py [--animatic]
reads Trailer/review/timeline.json + Trailer/review/thumbs[_animatic]/<id>_0/_1/_2.jpg
writes Trailer/storyboard.jpg (or Trailer/review/storyboard_animatic.jpg)
"""
import json
import os
import sys

from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import textkit  # noqa: E402  (draws the middle dot Futura Bold lacks)

ROOT = r"C:\Code\game2\Trailer"
FONT = r"C:\Code\game2\Prateep\Assets\Downloads\Session3\Fonts\Futura Bold.TTF"


def tc(frame, fps):
    s = frame / fps
    return "%d:%04.1f" % (s // 60, s % 60)


def main():
    animatic = "--animatic" in sys.argv
    tl = json.load(open(os.path.join(ROOT, "review", "timeline.json"), encoding="utf-8"))
    thumbs = os.path.join(ROOT, "review", "thumbs_animatic" if animatic else "thumbs")
    fps = tl["fps"]
    tw, th, pad, info = 384, 216, 8, 330
    rows = tl["shots"]
    W = info + 3 * (tw + pad) + pad
    H = 70 + len(rows) * (th + pad) + pad
    img = Image.new("RGB", (W, H), (18, 16, 26))
    d = ImageDraw.Draw(img)
    f_title = ImageFont.truetype(FONT, 34)
    f_id = ImageFont.truetype(FONT, 19)
    f_small = ImageFont.truetype(FONT, 15)
    textkit.draw(d, (pad, 16), "PRATEEP · LIGHT OF HIMMAPAN · TRAILER STORYBOARD (%s)" % ("ANIMATIC" if animatic else "FINAL"),
                 f_title, (240, 205, 130))
    for r, s in enumerate(rows):
        y = 70 + r * (th + pad)
        d.text((pad, y + 6), "%02d  %s" % (r + 1, s["id"]), font=f_id, fill=(245, 225, 180))
        d.text((pad, y + 36), "%s - %s   (%.1fs)" % (tc(s["start"], fps), tc(s["start"] + s["length"], fps), s["length"] / fps),
               font=f_small, fill=(200, 200, 215))
        sp = s["speed"]
        d.text((pad, y + 58), "%s%s" % (s["scene"], "" if sp == 1.0 else "   x%g speed" % sp), font=f_small, fill=(160, 170, 200))
        for i, cap in enumerate(s["captions"][:6]):
            d.text((pad, y + 86 + 19 * i), cap[:34], font=f_small, fill=(255, 240, 200))
        for k in range(3):
            p = os.path.join(thumbs, "%s_%d.jpg" % (s["id"], k))
            if os.path.exists(p):
                img.paste(Image.open(p).convert("RGB").resize((tw, th)), (info + pad + k * (tw + pad), y))
    out = os.path.join(ROOT, "review", "storyboard_animatic.jpg") if animatic else os.path.join(ROOT, "storyboard.jpg")
    img.save(out, quality=88)
    print("storyboard", out, len(rows), "shots")


if __name__ == "__main__":
    main()
