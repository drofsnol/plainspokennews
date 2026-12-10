#!/usr/bin/env python3
"""Generate a soft, neutral music bed for Reels (original, so no licensing questions).

Usage: python3 tools/make_bed.py out.wav SECONDS [--seed N]

A slow four-chord pad (Am7, Fmaj7, Cmaj7, G6) with a quiet plucked arpeggio at 88 BPM,
low-passed and faded in and out. Meant to sit far under a voice.
"""
import argparse, numpy as np, wave

SR = 44100

def note(f): return 440.0 * 2 ** ((f - 69) / 12)

CHORDS = [[57, 60, 64, 67], [53, 57, 60, 64], [48, 55, 59, 64], [55, 59, 62, 64]]  # Am7 Fmaj7 Cmaj7 G6

def pad(freqs, dur):
    t = np.arange(int(dur * SR)) / SR
    s = np.zeros_like(t)
    for f in freqs:
        for det in (-0.12, 0.0, 0.12):
            ff = f * 2 ** (det / 12)
            s += np.sin(2 * np.pi * ff * t) + 0.18 * np.sin(2 * np.pi * 2 * ff * t)
    env = np.minimum(1, t / 1.4) * np.minimum(1, (dur - t) / 1.4)
    return s * env / (len(freqs) * 3)

def pluck(f, dur=1.2):
    t = np.arange(int(dur * SR)) / SR
    s = np.sin(2 * np.pi * f * t) + 0.35 * np.sin(2 * np.pi * 2 * f * t) + 0.1 * np.sin(2 * np.pi * 3 * f * t)
    return s * np.exp(-t * 4.5) * np.minimum(1, t / 0.006)

def lowpass(x, cutoff):
    a = np.exp(-2 * np.pi * cutoff / SR); y = np.empty_like(x); acc = 0.0
    for i, v in enumerate(x):  # simple one-pole, run twice for a gentler slope
        acc = (1 - a) * v + a * acc; y[i] = acc
    return y

def main():
    ap = argparse.ArgumentParser(); ap.add_argument("out"); ap.add_argument("seconds", type=float)
    ap.add_argument("--seed", type=int, default=0); a = ap.parse_args()
    rng = np.random.default_rng(a.seed)
    total = int((a.seconds + 1) * SR); out = np.zeros(total + SR * 6)
    beat = 60 / 88; bar = beat * 4 * 2  # two bars per chord
    i, pos = 0, 0.0
    while pos < a.seconds + 1:
        ch = CHORDS[i % 4]
        seg = pad([note(m - 12) for m in ch[:1]] + [note(m) for m in ch], bar + 1.4)
        st = int(pos * SR); seg = seg[: len(out) - st]; out[st:st + len(seg)] += 0.55 * seg
        arp = [ch[0] + 12, ch[1] + 12, ch[2] + 12, ch[3] + 12, ch[2] + 12, ch[1] + 12]
        for k in range(int(bar / (beat / 2))):
            if rng.random() < 0.22: continue  # leave gaps so it breathes
            m = arp[k % len(arp)]; p = pluck(note(m)) * 0.16
            s2 = int((pos + k * beat / 2) * SR); p = p[: max(0, len(out) - s2)]; out[s2:s2 + len(p)] += p
        pos += bar; i += 1
    out = out[:total]
    out = lowpass(lowpass(out, 2600), 2600)
    t = np.arange(total) / SR
    out *= np.minimum(1, t / 1.5) * np.minimum(1, (a.seconds + 1 - t) / 2.0).clip(0)
    out = out / (np.abs(out).max() + 1e-9) * 0.8
    pcm = (out * 32767).astype("<i2")
    with wave.open(a.out, "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR); w.writeframes(pcm.tobytes())

if __name__ == "__main__": main()
