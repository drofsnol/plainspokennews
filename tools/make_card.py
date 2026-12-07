#!/usr/bin/env python3
"""Render a Plain Spoken News post card (1080x1350 PNG) from a JSON file.

Usage: python3 tools/make_card.py card.json cards/<article-id>.png

card.json fields:
  label     short section label, e.g. "U.S. SENATE"
  date      e.g. "DEC. 7, 2026"
  headline  short headline (aim for under ~60 characters)
  deck      one plain sentence of context (aim for under ~140 characters)
  facts     optional; only used with --full. List of 3 {"big": "56-44", "small": "..."}

By default the card is the short version: label/date line, headline, amber bar
and deck, 1080 px wide with the height fitted to the text (no facts, no footer).
Add --full for the tall 1080x1350 card with the three facts and footer.
"""
import html, json, pathlib, sys
from playwright.sync_api import sync_playwright

ROOT = pathlib.Path(__file__).resolve().parent
FONTS = (ROOT / "fonts").as_uri()

def esc(s): return html.escape(str(s))

def build(c, full=False):
    facts = "".join(
        f'<div class="f"><span class="big">{esc(f["big"])}</span><span class="small">{esc(f["small"])}</span></div>'
        for f in c.get("facts", [])[:3])
    n = len(c["headline"])
    hsize = 112 if n <= 42 else 96 if n <= 62 else 84
    return f"""<!doctype html><html><head><meta charset="utf-8"><style>
@font-face{{font-family:Newsreader;src:url('{FONTS}/Newsreader.ttf');font-style:normal;font-weight:200 800}}
@font-face{{font-family:Newsreader;src:url('{FONTS}/Newsreader-Italic.ttf');font-style:italic;font-weight:200 800}}
@font-face{{font-family:Archivo;src:url('{FONTS}/Archivo.ttf');font-weight:100 900}}
body{{margin:0}}
.card{{width:1080px;height:1350px;box-sizing:border-box;background:#fff;padding:88px 92px 80px;display:flex;flex-direction:column}}
.card.short{{height:auto;padding:80px 92px 72px}}
.endrule{{margin-top:52px;border-top:2px solid #151515}}
.top{{display:flex;justify-content:space-between;align-items:baseline;padding-bottom:18px;border-bottom:2px solid #D9D6D0;font:700 26px Archivo,sans-serif;letter-spacing:3px;color:#5B5B5B}}
h1{{text-wrap:balance;margin:64px 0 0;font-family:Newsreader,serif;font-size:{hsize}px;font-weight:800;line-height:1.02;letter-spacing:-3px;color:#151515}}
.bar{{margin-top:36px;width:120px;height:6px;background:#E3A82B}}
.deck{{margin:36px 0 0;font:italic 400 44px/1.3 Newsreader,serif;color:#3A3A3A}}
.facts{{margin-top:auto;display:grid;grid-template-columns:1fr 1fr 1fr;gap:32px;padding:36px 0;border-top:2px solid #151515;border-bottom:2px solid #D9D6D0}}
.f{{display:flex;flex-direction:column;gap:10px}}
.big{{font:800 64px/1 Newsreader,serif;color:#151515}}
.small{{font:500 24px/1.35 Archivo,sans-serif;color:#5B5B5B}}
.foot{{margin-top:40px;display:flex;justify-content:space-between;align-items:center}}
.mark{{display:flex;align-items:center;gap:20px}}
.ps{{font:800 52px/1 Newsreader,serif;letter-spacing:-2px;color:#151515}}
.nw{{font:700 22px Archivo,sans-serif;letter-spacing:6px;color:#151515}}
.url{{font:700 24px Archivo,sans-serif;letter-spacing:3px;color:#5B5B5B}}
</style></head><body><div class="card{'' if full else ' short'}">
<div class="top"><span>{esc(c["label"]).upper()}</span><span>{esc(c["date"]).upper()}</span></div>
<h1>{esc(c["headline"])}</h1><div class="bar"></div>
<p class="deck">{esc(c["deck"])}</p>
{f'<div class="facts">{facts}</div><div class="foot"><div class="mark"><span class="ps">PS</span><span class="nw">NEWS</span></div><span class="url">PLAINSPOKENNEWS.COM</span></div>' if full else '<div class="endrule"></div>'}
</div></body></html>"""

def main():
    args = [a for a in sys.argv[1:] if a != "--full"]; full = "--full" in sys.argv
    c = json.loads(pathlib.Path(args[0]).read_text())
    out = pathlib.Path(args[1]); out.parent.mkdir(parents=True, exist_ok=True)
    tmp = ROOT / "_card.html"; tmp.write_text(build(c, full))
    with sync_playwright() as p:
        b = p.chromium.launch(); pg = b.new_page(viewport={"width":1080,"height":1350})
        pg.goto(tmp.as_uri()); pg.evaluate("document.fonts.ready"); pg.wait_for_timeout(300)
        over = pg.evaluate("(()=>{const c=document.querySelector('.card');return c.scrollHeight>c.clientHeight})()") if full else False
        h = 1350 if full else pg.evaluate("document.querySelector('.card').getBoundingClientRect().height")
        if not full and h > 1350: over = True
        pg.screenshot(path=str(out), clip={"x":0,"y":0,"width":1080,"height":min(int(h),1350)})
        b.close()
    tmp.unlink()
    if over: print("WARNING: text overflows the card; shorten the headline or deck", file=sys.stderr); sys.exit(2)
    print(out)

if __name__ == "__main__": main()
