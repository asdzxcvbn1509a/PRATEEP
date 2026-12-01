"""Contact sheets of the Blender preview renders for the GDD.

python Tools/asset_sheet.py            -> Docs/img/sheets/assets_all.png (every model, grouped by category)
                                          Docs/img/sheets/assets_hero.png (key models, large)
Reads Docs/img/assets/manifest.json (written by Blender/scripts/build_all.py) and the transparent preview PNGs.
"""
import json
import os

from PIL import Image, ImageDraw, ImageFont

import textkit

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, "Docs", "img", "assets")
OUT = os.path.join(ROOT, "Docs", "img", "sheets")
FONT_NAME = os.path.join(ROOT, "Prateep", "Assets", "Downloads", "Session3", "Fonts", "Futura Bold.TTF")
FONT_THAI = r"C:\Windows\Fonts\leelawdb.ttf"

PAPER = (246, 239, 228)
CARD = (255, 251, 244)
INK = (42, 34, 48)
MUTED = (128, 112, 104)
GOLD = (201, 150, 46)

CATEGORIES = [
    ("Architecture", "สถาปัตยกรรมไทย"),
    ("Interactive", "วัตถุกลไก"),
    ("Environment", "สภาพแวดล้อม"),
    ("Nature", "พืชพรรณ"),
    ("Props", "ของตกแต่งและตัวผู้เล่น"),
]
HERO = ["PlayerOrb", "TempleHall", "Prang", "Sala", "SumPratu", "Chedi_Large",
        "RoyalBarge", "CounterweightTower", "WaterClock", "Gong", "NagaHead", "Bridge_Naga",
        "LotusBloom", "Tree_Bodhi", "KhomLanna", "Krathong", "SacredFlame", "PrateepAltar"]


def font(path, size):
    return ImageFont.truetype(path, size)


def thumb(name, size):
    im = Image.open(os.path.join(SRC, name + ".png")).convert("RGBA")
    bbox = im.getbbox() or (0, 0, im.width, im.height)
    im = im.crop(bbox)
    scale = min(size * 0.86 / im.width, size * 0.86 / im.height)
    return im.resize((max(1, int(im.width * scale)), max(1, int(im.height * scale))), Image.LANCZOS)


def card(sheet, draw, name, x, y, size, label_font, tris=None):
    draw.rounded_rectangle((x, y, x + size, y + size + 34), radius=14, fill=CARD)
    t = thumb(name, size)
    sheet.alpha_composite(t, (x + (size - t.width) // 2, y + (size - t.height) // 2 + 4))
    label = name.replace("_", " ")
    w = draw.textlength(label, font=label_font)
    draw.text((x + (size - w) / 2, y + size + 4), label, font=label_font, fill=INK)


def sheet_all(manifest):
    cols, size, gap, pad = 10, 176, 14, 40
    head_h = 64
    groups = []
    for cat, thai in CATEGORIES:
        names = [k for k, v in manifest.items() if v["category"] == cat or (cat == "Props" and v["category"] == "Characters")]
        groups.append((cat, thai, names))
    rows = sum((len(n) + cols - 1) // cols for _, _, n in groups)
    width = pad * 2 + cols * size + (cols - 1) * gap
    height = pad * 2 + 90 + len(groups) * head_h + rows * (size + 34 + gap)
    sheet = Image.new("RGBA", (width, height), PAPER + (255,))
    d = ImageDraw.Draw(sheet)
    total_tris = sum(v["tris"] for v in manifest.values())
    textkit.draw(d, (pad, pad - 6), "PRATEEP · Blender assets", font(FONT_NAME, 40), INK)
    d.text((pad, pad + 46), f"{len(manifest)} โมเดล · {total_tris:,} สามเหลี่ยม · ปั้นด้วยสคริปต์ bpy ใน Blender 5.3",
           font=font(FONT_THAI, 24), fill=MUTED)
    y = pad + 90
    label_font = font(FONT_NAME, 15)
    for cat, thai, names in groups:
        d.text((pad, y + 14), f"{thai}  ({len(names)})", font=font(FONT_THAI, 28), fill=GOLD)
        y += head_h
        for i, n in enumerate(names):
            r, c = divmod(i, cols)
            card(sheet, d, n, pad + c * (size + gap), y + r * (size + 34 + gap), size, label_font)
        y += ((len(names) + cols - 1) // cols) * (size + 34 + gap)
    return sheet


def sheet_hero():
    cols, size, gap, pad = 6, 300, 20, 40
    rows = (len(HERO) + cols - 1) // cols
    width = pad * 2 + cols * size + (cols - 1) * gap
    height = pad * 2 + rows * (size + 34 + gap) - gap
    sheet = Image.new("RGBA", (width, height), PAPER + (255,))
    d = ImageDraw.Draw(sheet)
    label_font = font(FONT_NAME, 20)
    for i, n in enumerate(HERO):
        r, c = divmod(i, cols)
        card(sheet, d, n, pad + c * (size + gap), pad + r * (size + 34 + gap), size, label_font)
    return sheet


def main():
    os.makedirs(OUT, exist_ok=True)
    with open(os.path.join(SRC, "manifest.json"), encoding="utf-8") as f:
        manifest = json.load(f)
    sheet_all(manifest).convert("RGB").save(os.path.join(OUT, "assets_all.png"), optimize=True)
    sheet_hero().convert("RGB").save(os.path.join(OUT, "assets_hero.png"), optimize=True)
    print("[PRATEEP] wrote", os.path.join(OUT, "assets_all.png"), "and assets_hero.png")


if __name__ == "__main__":
    main()
