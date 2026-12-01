"""Contact sheet of trailer shot thumbnails (system Python + Pillow).

usage: python Tools/trailer_sheet.py <thumbs dir> <out.jpg> [ids prefix filter]
Each shot may have <id>.jpg or <id>_0/_1/_2.jpg (start / middle / end).
"""
import os
import sys

from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
FONT = r"C:\Code\game2\Prateep\Assets\Downloads\Session3\Fonts\Futura Bold.TTF"


def main():
    src, out = sys.argv[1], sys.argv[2]
    pref = sys.argv[3] if len(sys.argv) > 3 else ""
    files = sorted(f for f in os.listdir(src) if f.endswith(".jpg") and f.startswith(pref))
    shots = {}
    for f in files:
        base = f[:-4]
        sid, _, k = base.rpartition("_") if base[-2:] in ("_0", "_1", "_2") else (base, "", "1")
        shots.setdefault(sid, {})[k] = os.path.join(src, f)
    order = sorted(shots)
    tw, th, pad, lab = 400, 225, 6, 26
    cols = 3
    W = cols * (tw + pad) + pad
    H = len(order) * (th + lab + pad) + pad
    sheet = Image.new("RGB", (W, H), (24, 22, 30))
    d = ImageDraw.Draw(sheet)
    font = ImageFont.truetype(FONT, 18)
    for r, sid in enumerate(order):
        y = pad + r * (th + lab + pad)
        d.text((pad, y + 2), sid, font=font, fill=(240, 220, 170))
        for c, k in enumerate(("0", "1", "2")):
            p = shots[sid].get(k)
            if p is None:
                continue
            im = Image.open(p).convert("RGB").resize((tw, th))
            sheet.paste(im, (pad + c * (tw + pad), y + lab))
    sheet.save(out, quality=85)
    print("sheet", out, len(order), "shots")


if __name__ == "__main__":
    main()
