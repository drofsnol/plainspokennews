#!/usr/bin/env python3
"""Render a voiced Plain Spoken News Reel (vertical 1080x1920 MP4, about 40-50 seconds).

SAMPLE / PROPOSED FORMAT. The daily Reel task still uses tools/make_reel.py.

Usage:
  python3 tools/make_reel_v2.py reel2.json reels/<id>.mp4 --engine kokoro --model kokoro.onnx --voices voices.npz --voice af_heart --music bed.wav
  python3 tools/make_reel_v2.py reel2.json reels/<id>.mp4 --engine piper --model en_US-lessac-high.onnx

Kokoro (Kokoro-82M, Apache 2.0) sounds the most natural. Model: onnx-community/Kokoro-82M-v1.0-ONNX on
Hugging Face (onnx/model.onnx); voices.npz is built from its voices/*.bin files. --music takes a WAV bed
(tools/make_bed.py makes one); it is mixed quietly and ducks under the voice.

reel2.json:
  {"label": "CONGRESS", "date": "Dec. 9, 2026",
   "beats": [ {"kind": ..., "say": "narration", "caption": "optional on-screen version of say", ...}, ... ]}

Beat kinds and their fields:
  hook       big (large words), sub (smaller line)          first frame is the cover, so it shows at t=0
  vote       kicker, yes, no, yes_label, no_label, note      two bars that grow and count up
  statement  kicker, big, sub
  list       kicker, items [3-4 short lines]                  items appear one by one
  outro      (no fields)                                      site address and tagline

Each beat lasts as long as its narration plus a short pause. Narration is read with a
Piper voice (open source, runs offline). Spoken words show as burned-in captions in a
band above the area where Instagram and Facebook draw their buttons and caption.
Also writes reels/<id>.jpg, the cover (first frame).
"""
import argparse, html, json, pathlib, re, subprocess, sys, tempfile, wave

ROOT = pathlib.Path(__file__).resolve().parent
FONTS = (ROOT / "fonts").as_uri()
W, H, FPS = 1080, 1920, 30
PAUSE = 0.45      # seconds of silence after each beat's narration
LEAD = 0.15       # seconds before narration starts in each beat

def esc(s): return html.escape(str(s))

CSS = f"""
@font-face{{font-family:Newsreader;src:url('{FONTS}/Newsreader.ttf');font-weight:200 800}}
@font-face{{font-family:Newsreader;src:url('{FONTS}/Newsreader-Italic.ttf');font-style:italic;font-weight:200 800}}
@font-face{{font-family:Archivo;src:url('{FONTS}/Archivo.ttf');font-weight:100 900}}
body{{margin:0}}
.s{{width:{W}px;height:{H}px;box-sizing:border-box;background:#fff;padding:230px 96px 0;position:relative;overflow:hidden}}
.top{{display:flex;justify-content:space-between;align-items:baseline;padding-bottom:20px;border-bottom:2px solid #D9D6D0;font:700 30px Archivo,sans-serif;letter-spacing:3px;color:#5B5B5B}}
.mark{{display:flex;align-items:center;gap:18px}}
.ps{{font:800 56px/1 Newsreader,serif;letter-spacing:-2px;color:#151515}}
.nw{{font:700 24px Archivo,sans-serif;letter-spacing:6px;color:#151515}}
.box{{position:absolute;left:96px;right:96px;top:330px;height:930px;display:flex;flex-direction:column;justify-content:center}}
.kicker{{font:700 32px Archivo,sans-serif;letter-spacing:4px;color:#5B5B5B;margin-bottom:34px}}
.big{{margin:0;font:800 132px/1.0 Newsreader,serif;letter-spacing:-3px;color:#151515;text-wrap:balance}}
.mid{{margin:0;font:800 104px/1.02 Newsreader,serif;letter-spacing:-2px;color:#151515;text-wrap:balance}}
.sub{{margin:34px 0 0;font:500 58px/1.22 Newsreader,serif;color:#3A3A3A;text-wrap:pretty}}
.bar{{margin-top:40px;width:140px;height:8px;background:#E3A82B}}
.row{{margin-top:30px}}
.rl{{display:flex;justify-content:space-between;font:700 40px Archivo,sans-serif;letter-spacing:2px;color:#151515;margin-bottom:12px}}
.track{{height:64px;background:#F1EFEA}}
.fill{{height:64px;width:0}}
.yes{{background:#151515}} .no{{background:#9A968E}}
.item{{display:flex;gap:30px;align-items:baseline;padding:26px 0;border-top:2px solid #D9D6D0}}
.item:last-child{{border-bottom:2px solid #D9D6D0}}
.n{{font:800 64px/1 Newsreader,serif;color:#E3A82B;min-width:46px}}
.it{{font:500 56px/1.18 Newsreader,serif;color:#151515}}
.out1{{margin:0;font:italic 400 64px/1.25 Newsreader,serif;color:#3A3A3A}}
.out2{{margin:28px 0 0;font:800 96px/1.05 Newsreader,serif;letter-spacing:-2px;color:#151515}}
.tag{{margin-top:44px;font:italic 400 44px/1.3 Newsreader,serif;color:#5B5B5B}}
.cap{{position:absolute;left:70px;right:70px;top:1300px;height:200px;display:flex;align-items:center;justify-content:center}}
.cap span{{background:#151515;color:#fff;font:700 54px/1.25 Archivo,sans-serif;padding:14px 26px;text-align:center;box-decoration-break:clone;-webkit-box-decoration-break:clone}}
.cap span:empty{{display:none}}
.in{{opacity:0}}
"""

JS = """
const clamp=(x)=>Math.max(0,Math.min(1,x));
const ease=(x)=>1-Math.pow(1-clamp(x),3);
window.render=(t,cap)=>{
  document.querySelectorAll('.in').forEach(e=>{const d=+e.dataset.d||0;const o=ease((t-d)/0.35);
    e.style.opacity=o;e.style.transform=`translateY(${(1-o)*36}px)`;});
  document.querySelectorAll('[data-to]').forEach(e=>{const d=+e.dataset.d||0;const v=Math.round(ease((t-d)/0.9)*(+e.dataset.to));e.textContent=v;});
  document.querySelectorAll('[data-w]').forEach(e=>{const d=+e.dataset.d||0;e.style.width=(ease((t-d)/0.9)*(+e.dataset.w))+'%';});
  document.querySelector('.cap span').textContent=cap;
};
"""

def page(inner, label="", date=""):
    top = (f'<div class="top"><span>{esc(label).upper()}</span><span>{esc(date).upper()}</span></div>'
           if label else
           '<div class="top"><span class="mark"><span class="ps">PS</span><span class="nw">NEWS</span></span><span></span></div>')
    return (f'<!doctype html><html><head><meta charset="utf-8"><style>{CSS}</style><script>{JS}</script></head>'
            f'<body><div class="s">{top}<div class="box"><div>{inner}</div></div><div class="cap"><span></span></div></div></body></html>')

def beat_html(b, c):
    k = b["kind"]
    if k == "hook":   # visible from t=0 so the first frame works as the cover
        inner = (f'<p class="big">{esc(b["big"])}</p><div class="bar"></div>'
                 f'<p class="sub in" data-d="-1">{esc(b.get("sub", ""))}</p>')
    elif k == "vote":
        tot = max(b["yes"], b["no"])
        inner = (f'<div class="kicker in" data-d="0">{esc(b["kicker"])}</div>'
                 f'<div class="row in" data-d="0.1"><div class="rl"><span>{esc(b.get("yes_label","YES"))}</span><span data-to="{b["yes"]}" data-d="0.3">0</span></div>'
                 f'<div class="track"><div class="fill yes" data-w="{100*b["yes"]/tot:.1f}" data-d="0.3"></div></div></div>'
                 f'<div class="row in" data-d="0.3"><div class="rl"><span>{esc(b.get("no_label","NO"))}</span><span data-to="{b["no"]}" data-d="0.5">0</span></div>'
                 f'<div class="track"><div class="fill no" data-w="{100*b["no"]/tot:.1f}" data-d="0.5"></div></div></div>'
                 f'<p class="sub in" data-d="1.6">{esc(b.get("note",""))}</p>')
    elif k == "statement":
        inner = (f'<div class="kicker in" data-d="0">{esc(b["kicker"])}</div>'
                 f'<p class="mid in" data-d="0.15">{esc(b["big"])}</p><div class="bar in" data-d="0.3"></div>'
                 f'<p class="sub in" data-d="{b.get("sub_at", 1.4)}">{esc(b.get("sub",""))}</p>')
    elif k == "list":
        n = len(b["items"]); step = b.get("step", 1.6)
        items = "".join(f'<div class="item in" data-d="{0.4+i*step:.2f}"><span class="n">{i+1}</span><span class="it">{esc(x)}</span></div>'
                        for i, x in enumerate(b["items"]))
        inner = f'<div class="kicker in" data-d="0">{esc(b["kicker"])}</div>{items}'
    elif k == "outro":
        inner = ('<p class="out1 in" data-d="0">Full story, both sides and every source at</p>'
                 '<p class="out2 in" data-d="0.2">plainspoken<wbr>news.com</p><div class="bar in" data-d="0.3"></div>'
                 '<p class="tag in" data-d="0.5">Say what we mean. Mean what we say.</p>')
        return page(inner)
    else:
        sys.exit(f"unknown beat kind {k}")
    return page(inner, c["label"], c["date"])

def chunks(text, maxw=5):
    """Split caption text into short phrases, breaking after punctuation where possible."""
    out, cur = [], []
    for w in text.split():
        cur.append(w)
        if len(cur) >= maxw or (re.search(r"[.,;:?!]$", w) and len(cur) >= 2):
            out.append(" ".join(cur)); cur = []
    if cur:
        if out and len(cur) == 1: out[-1] += " " + cur[0]
        else: out.append(" ".join(cur))
    return out

def wav_dur(p):
    with wave.open(str(p)) as w: return w.getnframes() / w.getframerate()

def main():
    ap = argparse.ArgumentParser(); ap.add_argument("json"); ap.add_argument("out")
    ap.add_argument("--engine", choices=["kokoro", "piper"], default="kokoro")
    ap.add_argument("--model", required=True); ap.add_argument("--voices"); ap.add_argument("--voice", default="af_heart")
    ap.add_argument("--speed", type=float, default=1.05); ap.add_argument("--music")
    a = ap.parse_args()
    c = json.loads(pathlib.Path(a.json).read_text())
    out = pathlib.Path(a.out); out.parent.mkdir(parents=True, exist_ok=True)
    from playwright.sync_api import sync_playwright
    with tempfile.TemporaryDirectory() as td:
        td = pathlib.Path(td)
        # 1. narration, one file per beat
        durs, wavs = [], []
        if a.engine == "kokoro":
            from kokoro_onnx import Kokoro
            import soundfile as sf
            kk = Kokoro(a.model, a.voices)
        for i, b in enumerate(c["beats"]):
            wv = td / f"b{i}.wav"
            if a.engine == "kokoro":
                samples, sr = kk.create(b["say"], voice=a.voice, speed=a.speed, lang="en-us")
                sf.write(str(wv), samples, sr, subtype="PCM_16")
            else:
                subprocess.run([sys.executable, "-m", "piper", "-m", a.model, "--length-scale", f"{1/a.speed:.3f}",
                                "--sentence-silence", "0.25", "-f", str(wv)], input=b["say"].encode(), check=True,
                               stderr=subprocess.DEVNULL)
            d = wav_dur(wv); wavs.append(wv); durs.append(LEAD + d + PAUSE)
            b["_speech"] = d
        total = sum(durs)
        # 2. frames
        vid = td / "v.mp4"
        enc = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "image2pipe", "-framerate", str(FPS),
                                "-c:v", "mjpeg", "-i", "-", "-c:v", "libx264", "-preset", "veryfast", "-crf", "20",
                                "-pix_fmt", "yuv420p", str(vid)], stdin=subprocess.PIPE)
        over = []
        with sync_playwright() as p:
            br = p.chromium.launch(); pg = br.new_page(viewport={"width": W, "height": H})
            frame_no, t0 = 0, 0.0
            for i, (b, d) in enumerate(zip(c["beats"], durs)):
                f = td / f"b{i}.html"; f.write_text(beat_html(b, c))
                pg.goto(f.as_uri()); pg.evaluate("document.fonts.ready"); pg.wait_for_timeout(200)
                caps = chunks(b.get("caption", b["say"]))
                weights = [len(x) + 4 for x in caps]; sw = sum(weights)
                bounds, acc = [], LEAD
                for wgt in weights:
                    acc += b["_speech"] * wgt / sw; bounds.append(acc)
                n = round((t0 + d) * FPS) - frame_no
                for j in range(n):
                    t = (frame_no + j) / FPS - t0
                    cap = next((caps[k] for k, e in enumerate(bounds) if t < e), "") if t >= LEAD * 0.5 else ""
                    if t >= bounds[-1]: cap = ""
                    pg.evaluate("([t,c])=>render(t,c)", [t, cap])
                    # progress bar
                    pg.evaluate(f"""(()=>{{let pb=document.getElementById('pb');if(!pb){{pb=document.createElement('div');pb.id='pb';
                        pb.style.cssText='position:absolute;left:0;bottom:0;height:14px;background:#E3A82B';document.querySelector('.s').appendChild(pb);}}
                        pb.style.width='{100*((frame_no+j)/FPS)/total:.3f}%';}})()""")
                    if j == 0 and i == 0:
                        pg.screenshot(path=str(out.with_suffix(".jpg")), type="jpeg", quality=88)
                    enc.stdin.write(pg.screenshot(type="jpeg", quality=90))
                if pg.evaluate("(()=>{const b=document.querySelector('.box');return b.scrollHeight>b.clientHeight+1})()"):
                    over.append(i)
                frame_no += n; t0 += d
            br.close()
        enc.stdin.close(); enc.wait()
        if over:
            print(f"WARNING: text overflows beat(s) {over}", file=sys.stderr)
        # 3. audio: each beat's narration, padded to the beat length
        ins, fc = [], []
        for i, (wv, d) in enumerate(zip(wavs, durs)):
            ins += ["-i", str(wv)]
            fc.append(f"[{i}:a]adelay={int(LEAD*1000)}:all=1,apad,atrim=0:{d:.3f},aresample=44100[a{i}]")
        if a.music:
            ins += ["-stream_loop", "-1", "-i", a.music]; m = len(wavs)
            fc.append("".join(f"[a{i}]" for i in range(len(wavs))) + f"concat=n={len(wavs)}:v=0:a=1,asplit=2[vo][sc]")
            fc.append(f"[{m}:a]aresample=44100,atrim=0:{total:.3f},volume=0.22,afade=t=out:st={max(0,total-2):.3f}:d=2[bed]")
            fc.append("[bed][sc]sidechaincompress=threshold=0.03:ratio=4:attack=20:release=400[duck]")
            fc.append("[vo][duck]amix=inputs=2:duration=first:normalize=0,loudnorm=I=-16:TP=-1.5[a]")
        else:
            fc.append("".join(f"[a{i}]" for i in range(len(wavs))) + f"concat=n={len(wavs)}:v=0:a=1,loudnorm=I=-16:TP=-1.5[a]")
        aud = td / "a.m4a"
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", *ins, "-filter_complex", ";".join(fc), "-map", "[a]",
                        "-ac", "2", "-c:a", "aac", "-b:a", "160k", str(aud)], check=True)
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(vid), "-i", str(aud), "-map", "0:v", "-map", "1:a",
                        "-c:v", "copy", "-c:a", "copy", "-shortest", "-movflags", "+faststart", str(out)], check=True)
    print(f"{out}  ({total:.1f} s)")
    if over: sys.exit(2)

if __name__ == "__main__": main()
