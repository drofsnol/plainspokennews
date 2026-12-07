#!/usr/bin/env python3
"""Render a Plain Spoken News Instagram carousel (1080x1350 PNG slides).

Usage: python3 tools/make_carousel.py carousel.json carousels/<article-id>/

carousel.json fields:
  label     short section label, e.g. "U.S. SENATE"
  date      e.g. "Dec. 7, 2026"
  headline  short headline (aim for under ~60 characters)
  deck      one plain sentence of context (aim for under ~130 characters)
  slides    4 to 8 entries of {"title": "What happened", "text": "..."}; each
            text is 1 to 3 plain sentences (aim for under ~260 characters)

Writes 01.png (cover: label, headline, amber bar, deck, "Swipe for the facts"),
one numbered slide per entry, and a last slide pointing to plainspokennews.com
(link in bio). Slides are 4:5, Instagram's tallest feed shape; text stays clear
of the edges so profile-grid crops don't cut it. Exits with code 2 and a warning
if text overflows a slide.
"""
import html, json, pathlib, sys, tempfile
from playwright.sync_api import sync_playwright

ROOT = pathlib.Path(__file__).resolve().parent
FONTS = (ROOT / "fonts").as_uri()
W, H = 1080, 1350

def esc(s): return html.escape(str(s))

CSS = f"""
@font-face{{font-family:Newsreader;src:url('{FONTS}/Newsreader.ttf');font-style:normal;font-weight:200 800}}
@font-face{{font-family:Newsreader;src:url('{FONTS}/Newsreader-Italic.ttf');font-style:italic;font-weight:200 800}}
@font-face{{font-family:Archivo;src:url('{FONTS}/Archivo.ttf');font-weight:100 900}}
body{{margin:0}}
.s{{width:{W}px;height:{H}px;box-sizing:border-box;background:#fff;padding:84px 104px 0;display:flex;flex-direction:column}}
.top{{display:flex;justify-content:space-between;align-items:baseline;padding-bottom:18px;border-bottom:2px solid #D9D6D0;font:700 26px Archivo,sans-serif;letter-spacing:3px;color:#5B5B5B}}
.box{{height:1120px;display:flex;flex-direction:column;justify-content:center;overflow:hidden}}
.foot{{display:flex;justify-content:space-between;align-items:center;border-top:2px solid #151515;padding-top:22px}}
.mark{{display:flex;align-items:center;gap:16px}}
.ps{{font:800 44px/1 Newsreader,serif;letter-spacing:-2px;color:#151515}}
.nw{{font:700 20px Archivo,sans-serif;letter-spacing:6px;color:#151515}}
.pg{{font:700 22px Archivo,sans-serif;letter-spacing:3px;color:#5B5B5B}}
h1{{text-wrap:balance;margin:0;font-family:Newsreader,serif;font-weight:800;line-height:1.02;letter-spacing:-3px;color:#151515}}
.bar{{margin-top:40px;width:120px;height:7px;background:#E3A82B}}
.deck{{margin:40px 0 0;font:italic 400 46px/1.3 Newsreader,serif;color:#3A3A3A;text-wrap:pretty}}
.swipe{{margin-top:48px;font:700 26px Archivo,sans-serif;letter-spacing:4px;color:#5B5B5B}}
.num{{font:800 120px/1 Newsreader,serif;color:#E3A82B}}
.st{{margin:18px 0 0;font:700 30px Archivo,sans-serif;letter-spacing:4px;color:#5B5B5B;text-transform:uppercase}}
.tx{{margin:30px 0 0;font:500 58px/1.25 Newsreader,serif;color:#151515;text-wrap:pretty}}
.out1{{margin:0;font:italic 400 58px/1.25 Newsreader,serif;color:#3A3A3A;text-wrap:balance}}
.out2{{margin:24px 0 0;font:800 88px/1.05 Newsreader,serif;letter-spacing:-2px;color:#151515}}
.out3{{margin:36px 0 0;font:700 28px Archivo,sans-serif;letter-spacing:4px;color:#5B5B5B}}
.tag{{margin-top:40px;font:italic 400 40px/1.3 Newsreader,serif;color:#5B5B5B}}
"""

def page(inner, label, date, n, total):
    return (f'<!doctype html><html><head><meta charset="utf-8"><style>{CSS}</style></head><body><div class="s">'
            f'<div class="top"><span>{esc(label).upper()}</span><span>{esc(date).upper()}</span></div>'
            f'<div class="box"><div>{inner}</div></div>'
            f'<div class="foot"><span class="mark"><span class="ps">PS</span><span class="nw">NEWS</span></span>'
            f'<span class="pg">{n} / {total}</span></div></div></body></html>')

def slides(c):
    total = len(c["slides"]) + 2
    n = len(c["headline"])
    hs = 120 if n <= 30 else 104 if n <= 45 else 92 if n <= 62 else 80
    out = [page(f'<h1 style="font-size:{hs}px">{esc(c["headline"])}</h1><div class="bar"></div>'
                f'<p class="deck">{esc(c["deck"])}</p><div class="swipe">SWIPE FOR THE FACTS &rarr;</div>',
                c["label"], c["date"], 1, total)]
    for i, s in enumerate(c["slides"], 1):
        out.append(page(f'<div class="num">{i}</div><p class="st">{esc(s["title"])}</p><p class="tx">{esc(s["text"])}</p>',
                        c["label"], c["date"], i + 1, total))
    out.append(page('<p class="out1">Full story, both sides and every source at</p>'
                    '<p class="out2">plainspoken<wbr>news.com</p><div class="bar"></div>'
                    '<p class="out3">LINK IN BIO</p><div class="tag">Say what we mean. Mean what we say.</div>',
                    c["label"], c["date"], total, total))
    return out

def main():
    if len(sys.argv) != 3: sys.exit(__doc__)
    c = json.loads(pathlib.Path(sys.argv[1]).read_text())
    if not 4 <= len(c.get("slides", [])) <= 8: sys.exit("carousel.json needs 4 to 8 slides")
    out = pathlib.Path(sys.argv[2]); out.mkdir(parents=True, exist_ok=True)
    for old in out.glob("*.png"): old.unlink()
    over, written = [], []
    with tempfile.TemporaryDirectory() as td, sync_playwright() as p:
        td = pathlib.Path(td); b = p.chromium.launch(); pg = b.new_page(viewport={"width": W, "height": H})
        for i, h in enumerate(slides(c), 1):
            f = td / f"s{i}.html"; f.write_text(h)
            pg.goto(f.as_uri()); pg.evaluate("document.fonts.ready"); pg.wait_for_timeout(300)
            if pg.evaluate("(()=>{const b=document.querySelector('.box');return b.scrollHeight>b.clientHeight+1})()"):
                over.append(i)
            png = out / f"{i:02d}.png"; pg.screenshot(path=str(png)); written.append(png)
        b.close()
    if over:
        print(f"WARNING: text overflows slide(s) {over}; shorten the text", file=sys.stderr); sys.exit(2)
    for w in written: print(w)

if __name__ == "__main__": main()
