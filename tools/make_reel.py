#!/usr/bin/env python3
"""Render a Plain Spoken News Reel (vertical 1080x1920 MP4, about 25 seconds).

Usage: python3 tools/make_reel.py reel.json reels/<article-id>.mp4

reel.json fields:
  label     short section label, e.g. "U.S. SENATE"
  date      e.g. "Dec. 7, 2026"
  headline  short headline (aim for under ~60 characters)
  facts     list of exactly 3 plain, neutral sentences (aim for under ~110 characters each)

The video is five slides in the site's style (white, charcoal, amber accent):
headline, the three facts one at a time, then "Full story and sources at
plainspokennews.com". Slides cross-fade, an amber bar along the bottom shows
progress, and the file has a silent audio track (some apps reject video with
no audio). Text stays clear of the areas where Facebook and Instagram place
their buttons and captions. Also writes reels/<article-id>.jpg, a cover image.
Exits with code 2 and a warning if text overflows a slide.
"""
import html, json, pathlib, subprocess, sys, tempfile
from playwright.sync_api import sync_playwright

ROOT = pathlib.Path(__file__).resolve().parent
FONTS = (ROOT / "fonts").as_uri()
W, H = 1080, 1920
DUR = [5.0, 5.5, 5.5, 5.5, 4.5]   # seconds per slide
FADE = 0.5

def esc(s): return html.escape(str(s))

CSS = f"""
@font-face{{font-family:Newsreader;src:url('{FONTS}/Newsreader.ttf');font-style:normal;font-weight:200 800}}
@font-face{{font-family:Newsreader;src:url('{FONTS}/Newsreader-Italic.ttf');font-style:italic;font-weight:200 800}}
@font-face{{font-family:Archivo;src:url('{FONTS}/Archivo.ttf');font-weight:100 900}}
body{{margin:0}}
.s{{width:{W}px;height:{H}px;box-sizing:border-box;background:#fff;padding:260px 96px 0 96px;display:flex;flex-direction:column}}
.box{{height:1240px;display:flex;flex-direction:column;justify-content:center;overflow:hidden}}
.top{{display:flex;justify-content:space-between;align-items:baseline;padding-bottom:20px;border-bottom:2px solid #D9D6D0;font:700 30px Archivo,sans-serif;letter-spacing:3px;color:#5B5B5B}}
.mark{{display:flex;align-items:center;gap:18px}}
.ps{{font:800 56px/1 Newsreader,serif;letter-spacing:-2px;color:#151515}}
.nw{{font:700 24px Archivo,sans-serif;letter-spacing:6px;color:#151515}}
h1{{text-wrap:balance;margin:0;font-family:Newsreader,serif;font-weight:800;line-height:1.02;letter-spacing:-3px;color:#151515}}
.bar{{margin-top:44px;width:140px;height:8px;background:#E3A82B}}
.num{{font:800 150px/1 Newsreader,serif;color:#E3A82B;margin-bottom:28px}}
.fact{{text-wrap:pretty;margin:0;font:500 70px/1.22 Newsreader,serif;color:#151515}}
.kicker{{font:700 30px Archivo,sans-serif;letter-spacing:4px;color:#5B5B5B;margin-top:56px}}
.out1{{margin:0;font:italic 400 64px/1.25 Newsreader,serif;color:#3A3A3A}}
.out2{{margin:28px 0 0;font:800 84px/1.05 Newsreader,serif;letter-spacing:-2px;color:#151515}}
.tag{{margin-top:44px;font:italic 400 44px/1.3 Newsreader,serif;color:#5B5B5B}}
"""

def page(inner, label="", date=""):
    top = (f'<div class="top"><span>{esc(label).upper()}</span><span>{esc(date).upper()}</span></div>'
           if label else
           '<div class="top"><span class="mark"><span class="ps">PS</span><span class="nw">NEWS</span></span><span></span></div>')
    return f'<!doctype html><html><head><meta charset="utf-8"><style>{CSS}</style></head><body><div class="s">{top}<div class="box"><div>{inner}</div></div></div></body></html>'

def slides(c):
    n = len(c["headline"])
    hs = 150 if n <= 30 else 128 if n <= 45 else 112 if n <= 62 else 96
    out = [page(f'<h1 style="font-size:{hs}px">{esc(c["headline"])}</h1><div class="bar"></div>'
                f'<div class="kicker">THE FACTS, PLAINLY</div>', c["label"], c["date"])]
    for i, f in enumerate(c["facts"], 1):
        out.append(page(f'<div class="num">{i}</div><p class="fact">{esc(f)}</p>', c["label"], c["date"]))
    out.append(page('<p class="out1">Full story, both sides and every source at</p>'
                    '<p class="out2">plainspoken<wbr>news.com</p><div class="bar"></div>'
                    '<div class="tag">Say what we mean. Mean what we say.</div>'))
    return out

def main():
    if len(sys.argv) != 3: sys.exit(__doc__)
    c = json.loads(pathlib.Path(sys.argv[1]).read_text())
    if len(c.get("facts", [])) != 3: sys.exit("reel.json needs exactly 3 facts")
    out = pathlib.Path(sys.argv[2]); out.parent.mkdir(parents=True, exist_ok=True)
    over = []
    with tempfile.TemporaryDirectory() as td, sync_playwright() as p:
        td = pathlib.Path(td); b = p.chromium.launch(); pg = b.new_page(viewport={"width": W, "height": H})
        pngs = []
        for i, h in enumerate(slides(c)):
            f = td / f"s{i}.html"; f.write_text(h)
            pg.goto(f.as_uri()); pg.evaluate("document.fonts.ready"); pg.wait_for_timeout(300)
            if pg.evaluate("(()=>{const b=document.querySelector('.box');return b.scrollHeight>b.clientHeight+1})()"):
                over.append(i)
            png = td / f"s{i}.png"; pg.screenshot(path=str(png)); pngs.append(png)
        b.close()
        if over:
            print(f"WARNING: text overflows slide(s) {over}; shorten the headline or facts", file=sys.stderr); sys.exit(2)
        total = sum(DUR) - FADE * (len(DUR) - 1)
        cmd = ["ffmpeg", "-y", "-loglevel", "error"]
        for png, d in zip(pngs, DUR):
            cmd += ["-loop", "1", "-framerate", "30", "-t", f"{d}", "-i", str(png)]
        cmd += ["-f", "lavfi", "-t", f"{total}", "-i", "anullsrc=channel_layout=stereo:sample_rate=44100"]
        fc, prev, off = [], "0:v", 0.0
        for i in range(1, len(pngs)):
            off += DUR[i - 1] - FADE
            lab = f"x{i}"
            fc.append(f"[{prev}][{i}:v]xfade=transition=fade:duration={FADE}:offset={off:.2f}[{lab}]")
            prev = lab
        fc.append(f"color=c=0xE3A82B:s={W}x14:r=30:d={total:.2f}[pb]")
        fc.append(f"[{prev}][pb]overlay=x='-w+w*t/{total:.2f}':y={H-14}:shortest=1,format=yuv420p[v]")
        cmd += ["-filter_complex", ";".join(fc), "-map", "[v]", "-map", f"{len(pngs)}:a",
                "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-r", "30", "-pix_fmt", "yuv420p",
                "-c:a", "aac", "-b:a", "128k", "-shortest", "-movflags", "+faststart", str(out)]
        subprocess.run(cmd, check=True)
        cover = out.with_suffix(".jpg")
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(pngs[0]), "-q:v", "3", str(cover)], check=True)
    print(out)

if __name__ == "__main__": main()
