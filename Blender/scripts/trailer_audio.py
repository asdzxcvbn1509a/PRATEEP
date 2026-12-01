"""PRATEEP trailer — the trailer score, synthesized with the game's own Thai instruments (gen_audio.py).

blender --background --factory-startup --python trailer_audio.py
Writes Trailer/audio/trailer_theme.wav (stereo 44.1 kHz). 100 BPM, 38 bars (91.2 s) + reverb tail; every section
boundary is a bar line, which is where the edit cuts:
  1-4 prologue drone | 5 riser | 6-7 TITLE HIT | 8-15 Lotus Dawn | 16-23 Naga River | 24-31 Yi Peng
  32-33 climax (stop on the last beat) | 34-35 dawn | 36-38 end card
"""
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import numpy as np  # noqa: E402

import gen_audio as GA  # noqa: E402
import trailer_common as C  # noqa: E402

SR = GA.SR
BEAT_S = 60.0 / C.BPM
BAR_S = 4 * BEAT_S
TOTAL = 38 * BAR_S + 4.0
N = int(TOTAL * SR)
MAJ = [0, 2, 4, 7, 9]
MINP = [0, 3, 5, 7, 10]
ROOT = 62  # D4
THEME_MAJ = [(7, 1.0), (12, 0.5), (14, 0.5), (16, 1.0), (12, 1.0)]   # A4 D5 E5 F#5 D5
THEME_MIN = [(7, 1.0), (12, 0.5), (15, 0.5), (17, 1.0), (12, 1.0)]   # A4 D5 F5 G5 D5


class Bus:
    def __init__(self, reverb=1.5, mix=0.3):
        self.L = np.zeros(N)
        self.R = np.zeros(N)
        self.reverb, self.mix = reverb, mix

    def place(self, sig, t, pan=0.0, gain=1.0):
        i = int(t * SR)
        if i >= N or i + len(sig) <= 0:
            return
        sig = np.asarray(sig) * gain
        if i < 0:
            sig, i = sig[-i:], 0
        end = min(N, i + len(sig))
        gl, gr = math.cos((pan + 1) * math.pi / 4), math.sin((pan + 1) * math.pi / 4)
        self.L[i:end] += sig[:end - i] * gl
        self.R[i:end] += sig[:end - i] * gr

    def render(self):
        if self.mix <= 0:
            return np.stack([self.L, self.R], axis=1)
        L = GA.reverb_circular(np.concatenate([self.L, np.zeros(int(self.reverb * SR))]), self.reverb, self.mix, seed=3)[:N]
        R = GA.reverb_circular(np.concatenate([self.R, np.zeros(int(self.reverb * SR))]), self.reverb, self.mix, seed=4)[:N]
        return np.stack([L, R], axis=1)


mel = Bus(1.9, 0.36)
pads = Bus(2.6, 0.42)
perc = Bus(0.9, 0.16)
fx = Bus(2.2, 0.3)
rng = np.random.default_rng(1509)


def tb(bar, beat=0.0):
    """Seconds at a bar (1-based) + beat offset."""
    return ((bar - 1) * 4 + beat) * BEAT_S


def hz(n):
    return GA.midi(n)


def scale_pitches(root, scale, lo=-12, hi=24):
    return [root + o + s for o in range(lo, hi + 1, 12) for s in scale if lo <= o + s <= hi]


# ------------------------------------------------------------------------------------------------ building blocks
def melody(bars, root, scale, voice="ranat", density=0.6, step=0.5, gain=0.3, seed=0, register=(0, 19), pan=0.3):
    r = np.random.default_rng(seed)
    pitches = [p for p in scale_pitches(root, scale) if register[0] <= p - root <= register[1]]
    idx = len(pitches) // 2
    b0, b1 = bars
    t = 0.0
    while t < (b1 - b0) * 4:
        strong = abs(t % 1.0) < 1e-6
        if r.random() < density + (0.2 if strong else -0.1):
            idx = int(np.clip(idx + r.choice([-2, -1, -1, 0, 1, 1, 2]), 0, len(pitches) - 1))
            f = hz(pitches[idx])
            sig = GA.ranat(f, 1.0) if voice == "ranat" else GA.khim(f, 1.8)
            mel.place(sig, tb(b0, t), pan=r.uniform(-pan, pan), gain=gain * (1.0 if strong else 0.78))
            if voice == "ranat" and r.random() < 0.2:
                mel.place(GA.ranat(f * 2, 0.6), tb(b0, t + step / 2), pan=0.3, gain=gain * 0.35)
        t += step


def theme(bar, root, motif, voice="khim", gain=0.34, octave=0, beat=0.0):
    t = beat
    for semis, dur in motif:
        f = hz(root + semis + 12 * octave)
        sig = GA.khim(f, 2.4) if voice == "khim" else GA.ranat(f, 1.2)
        mel.place(sig, tb(bar, t), pan=0.0, gain=gain)
        t += dur


def chord(t, root, intervals, sec, gain=0.1, attack=1.2, release=1.6):
    for k, iv in enumerate(intervals):
        pads.place(GA.pad(hz(root + iv), sec, attack, release, voices=4), t, pan=(k / max(1, len(intervals) - 1) - 0.5),
                   gain=gain)


def drums(bars, pattern, gain=0.45, accent=1.0, f0=72):
    for bar in range(bars[0], bars[1]):
        for beat, g in pattern:
            perc.place(GA.drum(0.6, f0), tb(bar, beat), pan=-0.08, gain=gain * g * (accent if beat == 0 else 1.0))


def ticks(bars, gain=0.12, step=0.5):
    for bar in range(bars[0], bars[1]):
        t = 0.0
        while t < 4:
            sig = GA.bp_fft(GA.noise(0.08), 3000, 9000) * GA.env(0.08, 0.001, 0.02)
            perc.place(sig, tb(bar, t + step / 2), pan=0.35, gain=gain)
            t += step


def roll(t0, t1, gain=0.35):
    """Accelerating snare-like roll (band-passed noise hits), crescendo."""
    t = t0
    while t < t1:
        u = (t - t0) / (t1 - t0)
        sig = GA.bp_fft(GA.noise(0.12), 400, 4000) * GA.env(0.12, 0.001, 0.045)
        perc.place(sig, t, pan=rng.uniform(-0.2, 0.2), gain=gain * (0.25 + 0.75 * u))
        t += BEAT_S / (2 + 2 * int(u * 3))


def riser(t0, t1, gain=0.5, f_lo=200, f_hi=4000):
    """Noise sweep (crossfaded band-passes, no block edges) + rising glide, swelling to the end."""
    sec = t1 - t0
    n = int(sec * SR)
    u = np.arange(n) / n
    x = GA.noise(sec)[:n]
    bands = 7
    out = np.zeros(n)
    for k in range(bands):
        lo = f_lo * (f_hi / f_lo) ** (k / (bands - 1))
        w = np.exp(-0.5 * ((u * (bands - 1) - k) / 0.8) ** 2)
        out += GA.bp_fft(x, lo, lo * 2.0) * w
    gl = np.sin(2 * np.pi * np.cumsum(110 * 2 ** (u * 3)) / SR) * 0.3
    sig = (GA.norm(out, 1.0) * 0.8 + gl) * u ** 2
    fx.place(sig, t0, pan=0.0, gain=gain)


def hit(t, big=1.0, key=ROOT):
    perc.place(GA.gong(6.0, 58), t, pan=0.0, gain=0.55 * big)
    perc.place(GA.drum(1.2, 44), t, pan=0.0, gain=0.9 * big)
    fx.place(GA.bell(4.0, hz(key + 12)), t, pan=-0.2, gain=0.22 * big)
    fx.place(GA.bell(4.0, hz(key + 19)), t + 0.01, pan=0.25, gain=0.16 * big)
    crash = GA.bp_fft(GA.noise(2.5), 1500, 12000) * GA.env(2.5, 0.002, 0.7)
    fx.place(crash, t, pan=0.0, gain=0.18 * big)


def sparkles(t0, t1, count, root, scale, gain=0.05):
    for _ in range(count):
        n = root + 24 + scale[rng.integers(0, len(scale))]
        sig = GA.partials(1.5, hz(n), [1, 2.0, 3.0], [1, .3, .1], [.8, .4, .2])
        mel.place(sig, rng.uniform(t0, t1), pan=rng.uniform(-0.8, 0.8), gain=gain)


def wind(t0, t1, gain=0.12):
    sec = t1 - t0
    x = GA.lp_fft(GA.noise(sec), 420)
    t = np.arange(len(x)) / SR
    x *= (0.5 + 0.5 * np.sin(2 * np.pi * t / 5.0)) * np.minimum(t / 1.5, 1) * np.minimum((sec - t) / 1.5, 1)
    fx.place(GA.norm(x, 1.0), t0, pan=0.0, gain=gain)
    fx.place(GA.norm(np.roll(x, int(0.4 * SR)), 1.0), t0, pan=0.6, gain=gain * 0.6)


# ------------------------------------------------------------------------------------------------ the score
def score():
    D = ROOT
    # 1-4 prologue: drone, distant gongs, sparse khim (minor), wind
    chord(tb(1), D - 24, [0, 7], 4 * BAR_S + 1.0, gain=0.16, attack=3.0, release=2.0)
    chord(tb(3), D - 12, [0, 3, 7], 2 * BAR_S + 1.5, gain=0.06, attack=2.5, release=2.0)
    perc.place(GA.gong(6.0, 52), tb(1), gain=0.32)
    perc.place(GA.gong(6.0, 49), tb(3), gain=0.26)
    wind(tb(1), tb(6), gain=0.10)
    for bar, beat, semis in ((1, 2, 7), (2, 0, 3), (2, 2.5, 5), (3, 2, 12), (4, 0, 10), (4, 2, 7)):
        mel.place(GA.khim(hz(D + semis), 2.6), tb(bar, beat), pan=rng.uniform(-0.4, 0.4), gain=0.22)
    # 5: ignition riser, cut just before the title hit
    riser(tb(5), tb(5, 3.8), gain=0.55)
    roll(tb(5, 2.0), tb(5, 3.8), gain=0.25)
    sparkles(tb(5), tb(5, 3.6), 10, D, MAJ, gain=0.05)
    # 6-7 TITLE: big hit + theme (major) + arpeggio
    hit(tb(6), big=1.0)
    chord(tb(6), D - 12, [0, 7, 12, 16], 2 * BAR_S + 1.0, gain=0.12, attack=0.08, release=2.2)
    theme(6, D, THEME_MAJ, "khim", gain=0.36, beat=1.0)
    melody((7, 8), D, MAJ, "khim", density=0.55, step=0.5, gain=0.22, seed=6, register=(7, 24))
    sparkles(tb(6), tb(8), 14, D, MAJ, gain=0.05)
    # 8-15 Act I, Lotus Dawn: bright ranat, pads, light pulse from bar 10
    perc.place(GA.gong(5.0, 62), tb(8), gain=0.3)
    melody((8, 16), D, MAJ, "ranat", density=0.6, step=0.5, gain=0.3, seed=11, register=(0, 19))
    for i, (deg, iv) in enumerate([(0, [0, 7, 16]), (9, [0, 7, 12]), (7, [0, 4, 9]), (2, [0, 7, 14])]):
        chord(tb(8 + 2 * i), D - 12 + deg, iv, 2 * BAR_S + 0.8, gain=0.09)
    drums((10, 16), [(0, 1.0), (2, 0.6)], gain=0.42)
    ticks((12, 16), gain=0.06)
    sparkles(tb(8), tb(16), 24, D, MAJ, gain=0.045)
    theme(14, D, THEME_MAJ, "ranat", gain=0.3, octave=0)
    # 16-23 Act II, Naga River: minor, low khim + ranat, driving drums
    hit(tb(16), big=0.55, key=D - 2)
    chord(tb(16), D - 24, [0, 7], 8 * BAR_S, gain=0.12, attack=2.0, release=2.0)
    melody((16, 24), D, MINP, "khim", density=0.5, step=0.5, gain=0.28, seed=23, register=(-5, 12))
    melody((18, 24), D, MINP, "ranat", density=0.42, step=0.25, gain=0.16, seed=29, register=(7, 19))
    for i, (deg, iv) in enumerate([(0, [0, 3, 7]), (5, [0, 3, 7]), (3, [0, 4, 7]), (7, [0, 3, 7])]):
        chord(tb(16 + 2 * i), D - 12 + deg, iv, 2 * BAR_S + 0.8, gain=0.08)
    drums((17, 24), [(0, 1.0), (1.5, 0.45), (2, 0.7), (3, 0.55), (3.5, 0.4)], gain=0.5, f0=66)
    ticks((20, 24), gain=0.07, step=0.5)
    theme(22, D, THEME_MIN, "khim", gain=0.3, octave=0)
    # 24-31 Act III, Yi Peng: night, high khim, bells, build from 28
    perc.place(GA.gong(6.0, 55), tb(24), gain=0.38)
    chord(tb(24), D - 12, [0, 7, 15], 4 * BAR_S + 0.5, gain=0.1, attack=1.8)
    chord(tb(28), D - 14, [0, 7, 16], 4 * BAR_S, gain=0.1, attack=1.0)
    melody((24, 32), D, MINP, "khim", density=0.45, step=0.5, gain=0.24, seed=31, register=(7, 24))
    for bar in range(24, 32, 2):
        fx.place(GA.bell(3.0, hz(D + 24 + MINP[rng.integers(0, 5)])), tb(bar, rng.choice([0, 1, 2])), pan=rng.uniform(-0.5, 0.5),
                 gain=0.11)
    sparkles(tb(24), tb(32), 30, D, MINP, gain=0.05)
    drums((26, 28), [(0, 0.8), (2, 0.5)], gain=0.38, f0=60)
    drums((28, 30), [(0, 1.0), (1, 0.5), (2, 0.8), (3, 0.5)], gain=0.46, f0=64)
    drums((30, 32), [(0, 1.0), (0.5, 0.45), (1, 0.6), (1.5, 0.45), (2, 0.85), (2.5, 0.45), (3, 0.6), (3.5, 0.5)], gain=0.5, f0=68)
    riser(tb(30), tb(32), gain=0.45)
    roll(tb(31), tb(32), gain=0.3)
    # 32-33 climax: hit, full ensemble in major, stop on the last beat of 33
    hit(tb(32), big=0.9)
    melody((32, 34), D, MAJ, "ranat", density=0.75, step=0.25, gain=0.26, seed=41, register=(0, 19))
    chord(tb(32), D - 12, [0, 7, 12, 16], 2 * BAR_S - 0.4, gain=0.12, attack=0.2, release=0.4)
    drums((32, 34), [(0, 1.0), (0.5, 0.5), (1, 0.7), (1.5, 0.5), (2, 0.9), (2.5, 0.5), (3, 0.8)], gain=0.55, f0=70)
    riser(tb(33), tb(33, 3.0), gain=0.6, f_lo=400, f_hi=7000)
    # 34-35 dawn: the light returns
    hit(tb(34), big=1.1, key=D + 7)
    chord(tb(34), D - 12, [0, 7, 12, 16, 21], 2 * BAR_S + 2.0, gain=0.13, attack=0.1, release=2.5)
    theme(34, D, THEME_MAJ, "khim", gain=0.36, octave=0, beat=0.5)
    melody((35, 36), D, MAJ, "khim", density=0.5, step=0.5, gain=0.2, seed=47, register=(12, 26))
    sparkles(tb(34), tb(36), 18, D, MAJ, gain=0.05)
    # 36-38 end card: logo bell + gong, theme on ranat, long final chord
    perc.place(GA.gong(7.0, 58), tb(36), gain=0.42)
    fx.place(GA.bell(5.0, hz(D + 12)), tb(36), gain=0.2)
    chord(tb(36), D - 12, [0, 7, 12, 16], 3 * BAR_S + 3.5, gain=0.11, attack=0.4, release=4.0)
    theme(36, D, THEME_MAJ, "ranat", gain=0.3, octave=0, beat=1.0)
    theme(37, D, THEME_MAJ, "khim", gain=0.24, octave=1, beat=1.0)
    sparkles(tb(36), tb(39), 14, D, MAJ, gain=0.04)


def main():
    score()
    mix = mel.render() * 1.0 + pads.render() * 1.0 + perc.render() * 0.95 + fx.render() * 0.9
    # gentle master fade on the tail
    t = np.arange(N) / SR
    fade = np.clip((TOTAL - t) / 3.0, 0, 1)
    mix *= fade[:, None]
    mix = GA.norm(mix, 0.89)
    os.makedirs(C.AUDIO, exist_ok=True)
    out = os.path.join(C.AUDIO, "trailer_theme.wav")
    GA.write(out, mix)
    C.log("music", out, "%.1fs" % TOTAL)


if __name__ == "__main__":
    main()
