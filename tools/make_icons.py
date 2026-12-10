#!/usr/bin/env python3
"""Make the site icon (the little picture in the browser tab).

Usage: python3 tools/make_icons.py

Writes, at the top of the site:
  favicon.svg            sharp at any size; used by most current browsers
  favicon.ico            16, 32 and 48 px, for older browsers and /favicon.ico requests
  apple-touch-icon.png   180 px, for iPhone/iPad home screens and bookmarks

The design is a black Newsreader ExtraBold "PS" (the nameplate's typeface) on
white, with the site's amber rule under it. Needs: pip install fonttools pillow
"""
import base64, io, os, pathlib
from fontTools.ttLib import TTFont
from fontTools.varLib.instancer import instantiateVariableFont
from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.boundsPen import BoundsPen
from fontTools.pens.transformPen import TransformPen
from PIL import Image
from playwright.sync_api import sync_playwright

TOOLS = pathlib.Path(__file__).resolve().parent
ROOT = TOOLS.parent
INK, AMBER, PAPER = "#151515", "#E3A82B", "#FFFFFF"

def letters_path(text="PS", height=30, cx=32, base=42, track=-60):
    font = instantiateVariableFont(TTFont(TOOLS / "fonts/Newsreader.ttf"), {"wght": 800, "opsz": 36})
    gs = font.getGlyphSet(); cmap = font.getBestCmap()
    glyphs = [gs[cmap[ord(c)]] for c in text]
    xs, x, bounds = [], 0, []
    for g in glyphs:
        bp = BoundsPen(gs); g.draw(bp); bounds.append(bp.bounds); xs.append(x); x += g.width + track
    s = height / max(b[3] for b in bounds)       # cap height in a 64-unit box
    left, right = bounds[0][0], xs[-1] + bounds[-1][2]
    tx = cx - (left + right) / 2 * s             # centered
    pen = SVGPathPen(gs, ntos=lambda v: f"{v:.2f}".rstrip("0").rstrip("."))
    for g, x0 in zip(glyphs, xs):
        g.draw(TransformPen(pen, (s, 0, 0, -s, tx + x0 * s, base)))
    return pen.getCommands()

def svg(radius):
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64">'
            f'<rect width="64" height="64" rx="{radius}" fill="{PAPER}"/>'
            f'<path d="{letters_path()}" fill="{INK}"/>'
            f'<rect x="12" y="49" width="40" height="5" fill="{AMBER}"/></svg>\n')

def render(pg, markup, size):
    pg.set_viewport_size({"width": size, "height": size})
    pg.set_content(f'<body style="margin:0;background:transparent">'
                   f'<img src="data:image/svg+xml;base64,{base64.b64encode(markup.encode()).decode()}" width="{size}" height="{size}" style="display:block">')
    return Image.open(io.BytesIO(pg.screenshot(omit_background=True))).convert("RGBA")

def main():
    tab = svg(6)
    (ROOT / "favicon.svg").write_text(tab)
    with sync_playwright() as p:
        b = p.chromium.launch(executable_path=os.environ.get("CHROMIUM") or None); pg = b.new_page()
        small = [render(pg, tab, n) for n in (48, 32, 16)]
        render(pg, svg(0), 180).convert("RGB").save(ROOT / "apple-touch-icon.png")  # iOS rounds the corners itself
        b.close()
    small[0].save(ROOT / "favicon.ico", sizes=[(48, 48), (32, 32), (16, 16)], append_images=small[1:])
    print("wrote favicon.svg, favicon.ico, apple-touch-icon.png")

if __name__ == "__main__":
    main()
