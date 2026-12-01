"""Text drawing for the GDD images in the class Futura Bold.

That font maps · • — – to empty glyphs (they print as gaps), so `draw` and `width` print every "·" as a round dot
drawn by hand at half cap height, the size of the font's own period.
"""
DOT = "·"


def _parts(text):
    return text.split(DOT)


def _dot_box(font):
    size = font.size
    return 0.17 * size, 0.42 * size  # dot diameter, advance (dot plus a little air either side)


def width(d, text, font):
    diameter, advance = _dot_box(font)
    parts = _parts(text)
    return sum(d.textlength(p, font=font) for p in parts) + advance * (len(parts) - 1)


def draw(d, xy, text, font, fill):
    """Like ImageDraw.text with the default top-left anchor, but with real middle dots."""
    x, y = xy
    ascent, _ = font.getmetrics()
    diameter, advance = _dot_box(font)
    cy = y + ascent - 0.667 * font.size / 2  # half the cap height (Futura caps are 0.667 em) above the baseline
    parts = _parts(text)
    for i, part in enumerate(parts):
        if part:
            d.text((x, y), part, font=font, fill=fill)
            x += d.textlength(part, font=font)
        if i < len(parts) - 1:
            cx = x + advance / 2
            r = diameter / 2
            d.ellipse((cx - r, cy - r, cx + r, cy + r), fill=fill)
            x += advance
