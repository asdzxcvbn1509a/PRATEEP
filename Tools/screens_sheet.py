"""In-game screens for the GDD: a 2 x 3 grid of the review captures (menu, the three stages with HUD, temple, ending).

python Tools/screens_sheet.py  ->  Docs/img/sheets/screens.png
"""
import os

from PIL import Image, ImageDraw, ImageFont

import textkit

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CAP = os.path.join(ROOT, "Docs", "img", "captures")
OUT = os.path.join(ROOT, "Docs", "img", "sheets", "screens.png")
FUTURA = os.path.join(ROOT, "Prateep", "Assets", "Downloads", "Session3", "Fonts", "Futura Bold.TTF")

SHOTS = [
    ("MainMenu_01_menu.png", "MAIN MENU"),
    ("Stage1_LotusDawn_00_hud.png", "STAGE 1 · LOTUS DAWN"),
    ("Stage2_NagaRiver_00_hud.png", "STAGE 2 · NAGA RIVER"),
    ("Stage3_YiPeng_00_hud.png", "STAGE 3 · YI PENG SKY TEMPLE"),
    ("Stage3_YiPeng_06_temple.png", "THE TEMPLE GATE"),
    ("Ending_01_ending.png", "ENDING"),
]


def main():
    cols, w, h, gap = 2, 960, 540, 16
    rows = (len(SHOTS) + cols - 1) // cols
    sheet = Image.new("RGB", (cols * w + (cols + 1) * gap, rows * h + (rows + 1) * gap), (24, 20, 32))
    d = ImageDraw.Draw(sheet)
    font = ImageFont.truetype(FUTURA, 26)
    for i, (file, label) in enumerate(SHOTS):
        im = Image.open(os.path.join(CAP, file)).convert("RGB").resize((w, h), Image.LANCZOS)
        x = gap + (i % cols) * (w + gap)
        y = gap + (i // cols) * (h + gap)
        sheet.paste(im, (x, y))
        tw = textkit.width(d, label, font)
        # caption in the top-right corner, clear of the in-game HUD (top-left) and menus (left / bottom)
        x1 = x + w - 14
        d.rounded_rectangle((x1 - tw - 28, y + 14, x1, y + 58), radius=10, fill=(24, 20, 32))
        textkit.draw(d, (x1 - tw - 14, y + 20), label, font, (245, 201, 96))
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    sheet.save(OUT, optimize=True)
    sheet.save(OUT.replace(".png", ".jpg"), quality=88, optimize=True, progressive=True)
    print("[PRATEEP] wrote", OUT)


if __name__ == "__main__":
    main()
