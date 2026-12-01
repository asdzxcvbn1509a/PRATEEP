"""Synthesized audio for PRATEEP — every sound is generated here (no samples, no downloads).

Instruments are modelled after Thai timbres: ฆ้อง (gong), ระฆัง (bell), ระนาด (ranat, struck
wooden bars with inharmonic overtones) and ขิม (khim, hammered strings). Music loops use pentatonic
scales and circular (FFT) reverb so they loop without a seam.

blender --background --factory-startup --python gen_audio.py -- <Assets/_Game/Audio dir>
"""
import math
import os
import sys
import wave

import numpy as np

SR = 44100
TAU = 2 * math.pi
rng = np.random.default_rng(42)


def t_axis(sec):
    return np.arange(int(sec * SR)) / SR


def write(path, data):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    data = np.asarray(data, dtype=np.float64)
    stereo = data.ndim == 2
    if not stereo:  # one-shot SFX: short fade-out so nothing ends with a click
        k = min(len(data), int(0.03 * SR))
        data = data.copy()
        data[-k:] *= np.linspace(1.0, 0.0, k)
    pcm = (np.clip(data, -1, 1) * 32767).astype(np.int16)
    with wave.open(path, "wb") as w:
        w.setnchannels(2 if stereo else 1)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(pcm.reshape(-1).tobytes())  # (N, 2) row-major == interleaved L R
    print("[PRATEEP] audio", path, "%.2fs" % (data.shape[0] / SR))


def norm(x, peak=0.89):
    m = np.max(np.abs(x)) or 1.0
    return x * (peak / m)


def lp_fft(x, cutoff, slope=2.0):
    """Zero-phase spectral low-pass (fast for long signals)."""
    X = np.fft.rfft(x)
    f = np.fft.rfftfreq(len(x), 1 / SR)
    X *= 1.0 / (1.0 + (f / max(cutoff, 1.0)) ** (2 * slope))
    return np.fft.irfft(X, len(x))


def bp_fft(x, lo, hi):
    X = np.fft.rfft(x)
    f = np.fft.rfftfreq(len(x), 1 / SR)
    X *= (f > lo) & (f < hi)
    return np.fft.irfft(X, len(x))


def env(sec, attack=0.005, decay=1.0):
    t = t_axis(sec)
    return np.minimum(t / max(attack, 1e-4), 1.0) * np.exp(-t / decay)


def partials(sec, f0, ratios, amps, decays, attack=0.003, glide=0.0, detune=0.0):
    t = t_axis(sec)
    out = np.zeros_like(t)
    for r, a, d in zip(ratios, amps, decays):
        f = f0 * r * (1 + glide * np.exp(-t * 4))
        phase = TAU * np.cumsum(f) / SR
        tone = np.sin(phase)
        if detune:
            tone = 0.5 * tone + 0.5 * np.sin(phase * (1 + detune) + 0.7)
        out += a * tone * np.minimum(t / attack, 1) * np.exp(-t / d)
    return out


def noise(sec):
    return rng.standard_normal(int(sec * SR))


def reverb_circular(x, seconds=1.6, mix=0.35, seed=1):
    """Circular convolution with a decaying noise tail: the loop end feeds its start (seamless)."""
    n = len(x)
    r = np.random.default_rng(seed)
    ir_len = int(seconds * SR)
    ir = r.standard_normal(ir_len) * np.exp(-np.arange(ir_len) / (seconds * SR / 6.5))
    ir = lp_fft(ir, 5200)
    ir /= np.sqrt(np.sum(ir ** 2))
    pad = np.zeros(n)
    pad[:ir_len] = ir[:n]
    wet = np.fft.irfft(np.fft.rfft(x) * np.fft.rfft(pad), n)
    return (1 - mix) * x + mix * wet * 2.2


def reverb_tail(x, seconds=1.2, mix=0.3):
    tail = np.concatenate([x, np.zeros(int(seconds * SR))])
    return reverb_circular(tail, seconds, mix)


# ------------------------------------------------------------------------------------- instruments
def gong(sec=4.0, f0=96.0):
    tone = partials(sec, f0, [1.0, 1.52, 2.0, 2.41, 2.98, 3.73, 4.62],
                    [1.0, 0.62, 0.5, 0.36, 0.3, 0.2, 0.14],
                    [3.0, 2.3, 1.7, 1.3, 1.0, 0.8, 0.6], attack=0.004, glide=0.015, detune=0.004)
    hit = bp_fft(noise(sec), 300, 3000) * env(sec, 0.001, 0.03) * 0.6
    return norm(tone + hit)


def bell(sec=3.0, f0=523.25):
    return norm(partials(sec, f0, [0.5, 1.0, 1.19, 1.5, 2.0, 2.52, 3.01],
                         [0.35, 1.0, 0.45, 0.35, 0.3, 0.2, 0.12],
                         [2.4, 1.8, 1.2, 1.0, 0.8, 0.6, 0.45], detune=0.002))


def ranat(f, sec=0.9, bright=1.0):
    tone = partials(sec, f, [1.0, 2.76, 5.4], [1.0, 0.42 * bright, 0.16 * bright], [0.32, 0.12, 0.06],
                    attack=0.0015)
    click = bp_fft(noise(sec), 1500, 6000) * env(sec, 0.0005, 0.006) * 0.25
    return tone + click


def khim(f, sec=1.6):
    t = t_axis(sec)
    out = np.zeros_like(t)
    for k in range(1, 8):
        fk = f * k * (1 + 0.0004 * k * k)
        a = 1.0 / k ** 1.35
        d = 1.4 / (1 + 0.35 * k)
        out += a * (np.sin(TAU * fk * t) + np.sin(TAU * fk * 1.0009 * t + 1.3)) * 0.5 * np.exp(-t / d)
    return out * np.minimum(t / 0.002, 1)


def pad(f, sec, attack=1.5, release=1.5, voices=4):
    t = t_axis(sec)
    out = np.zeros_like(t)
    for v in range(voices):
        det = 1 + (v - voices / 2) * 0.0025
        for k, a in ((1, 1.0), (2, 0.35), (3, 0.18), (4, 0.08)):
            out += a * np.sin(TAU * f * k * det * t + v)
    e = np.minimum(t / attack, 1) * np.minimum((sec - t) / release, 1)
    return out * np.clip(e, 0, 1) / voices


def drum(sec=0.6, f0=72):
    t = t_axis(sec)
    f = f0 * (1 + 0.8 * np.exp(-t * 25))
    body = np.sin(TAU * np.cumsum(f) / SR) * np.exp(-t / 0.22)
    skin = bp_fft(noise(sec), 200, 1200) * np.exp(-t / 0.03) * 0.3
    return body + skin


def midi(n):
    return 440.0 * 2 ** ((n - 69) / 12)


# ------------------------------------------------------------------------------------- sfx
def sfx(out):
    write(f"{out}/SFX/gong.wav", norm(reverb_tail(gong(), 1.4, 0.25)))
    write(f"{out}/SFX/bell.wav", norm(reverb_tail(bell(), 1.2, 0.25)))
    write(f"{out}/SFX/bell_low.wav", norm(reverb_tail(bell(3.5, 261.6), 1.5, 0.3)))
    notes = [72, 74, 76, 79, 84]
    chime = np.zeros(int(1.1 * SR))
    for i, n in enumerate(notes[:4]):
        s = ranat(midi(n), 0.9)
        o = int(i * 0.075 * SR)
        chime[o:o + len(s)] += s[: len(chime) - o] * (0.8 + 0.1 * i)
    write(f"{out}/SFX/collect.wav", norm(reverb_tail(chime, 0.9, 0.25)))
    ck = bp_fft(noise(0.18), 500, 2500) * env(0.18, 0.001, 0.02) + 0.5 * partials(0.18, 220, [1, 2.7], [1, .3], [.05, .02])
    write(f"{out}/SFX/click.wav", norm(ck))
    grind_t = t_axis(1.8)
    grind = lp_fft(noise(1.8), 380) * (0.6 + 0.4 * np.sin(TAU * 7 * grind_t)) + 0.5 * np.sin(TAU * 46 * grind_t)
    grind *= np.sin(np.pi * np.clip(grind_t / 1.8, 0, 1)) ** 0.6
    write(f"{out}/SFX/stone_door.wav", norm(grind, 0.8))
    sp_t = t_axis(0.9)
    sp = noise(0.9) * np.exp(-sp_t / 0.18)
    sp = lp_fft(sp, 2600) * 0.7 + bp_fft(noise(0.9), 3000, 9000) * np.exp(-sp_t / 0.05) * 0.3
    write(f"{out}/SFX/splash.wav", norm(sp, 0.8))
    wt = t_axis(1.3)
    wh = bp_fft(noise(1.3), 300, 2400) * np.sin(np.pi * wt / 1.3) ** 2
    write(f"{out}/SFX/whoosh.wav", norm(wh, 0.7))
    ft = t_axis(1.6)
    rumble = lp_fft(noise(1.6), 160) * np.exp(-ft / 0.9) * 1.5
    crack = (rng.random(len(ft)) > 0.9985) * rng.standard_normal(len(ft)) * 3.0
    crack = bp_fft(crack, 1500, 7000)
    rise = bp_fft(noise(1.6), 500, 3000) * np.minimum(ft / 0.4, 1) * np.exp(-ft / 0.7)
    write(f"{out}/SFX/fireball.wav", norm(rumble + crack + rise * 0.6, 0.85))
    tt = t_axis(1.4)
    sh = np.zeros_like(tt)
    for k, f0 in enumerate((440, 660, 880, 1320)):
        f = f0 * (1 + 1.2 * tt / 1.4)
        sh += np.sin(TAU * np.cumsum(f) / SR) * (0.5 + 0.5 * np.sin(TAU * (9 + k) * tt))
    sh *= np.sin(np.pi * tt / 1.4)
    write(f"{out}/SFX/teleport.wav", norm(reverb_tail(sh, 0.8, 0.3), 0.7))
    wr = partials(0.7, 150, [1, 2, 3], [1, .5, .3], [.25, .15, .1]) + partials(0.7, 159, [1, 2], [1, .4], [.25, .1])
    write(f"{out}/SFX/wrong.wav", norm(wr, 0.75))
    cp = np.zeros(int(1.4 * SR))
    for o, n in ((0.0, 79), (0.12, 86)):
        s = bell(1.2, midi(n)) * 0.6
        i = int(o * SR)
        cp[i:i + len(s)] += s[: len(cp) - i]
    write(f"{out}/SFX/checkpoint.wav", norm(reverb_tail(cp, 0.9, 0.3), 0.7))
    # stage clear: ranat run up the pentatonic, then a bell over a warm chord
    jingle = np.zeros(int(4.2 * SR))
    run = [60, 62, 64, 67, 69, 72, 74, 76, 79, 81, 84]
    for i, n in enumerate(run):
        s = ranat(midi(n), 0.8, 1.2)
        o = int(i * 0.085 * SR)
        jingle[o:o + len(s)] += s[: len(jingle) - o] * 0.7
    b = bell(3.0, midi(84)) * 0.55
    o = int(1.0 * SR)
    jingle[o:o + len(b)] += b[: len(jingle) - o]
    for n in (60, 64, 67, 72):
        p = pad(midi(n), 3.0, 0.4, 1.4) * 0.22
        jingle[o:o + len(p)] += p[: len(jingle) - o]
    write(f"{out}/SFX/stage_clear.wav", norm(reverb_tail(jingle, 1.5, 0.3)))
    wind_t = t_axis(1.6)
    wd = bp_fft(noise(1.6), 200, 1600) * (0.5 + 0.5 * np.sin(TAU * 0.9 * wind_t)) * np.sin(np.pi * wind_t / 1.6)
    write(f"{out}/SFX/wind_gust.wav", norm(wd, 0.6))


# ------------------------------------------------------------------------------------- music
def compose(scale, root, bpm, bars, seed, voice="ranat", density=0.55, drone=True, drums=False,
            bells=False, pad_chords=True, sparkle=False, reverb=1.8, octave=0):
    """Seeded pentatonic loop. Returns stereo float array (N, 2)."""
    r = np.random.default_rng(seed)
    beat = 60.0 / bpm
    total = bars * 4 * beat
    n = int(total * SR)
    L = np.zeros(n)
    R = np.zeros(n)

    def place(sig, at, pan=0.0, gain=1.0):
        i = int(at * SR) % n
        seg = sig * gain
        end = i + len(seg)
        gl, gr = math.cos((pan + 1) * math.pi / 4), math.sin((pan + 1) * math.pi / 4)
        if end <= n:
            L[i:end] += seg * gl
            R[i:end] += seg * gr
        else:  # wrap around: the loop end flows into its start
            k = n - i
            L[i:] += seg[:k] * gl
            R[i:] += seg[:k] * gr
            L[: end - n] += seg[k:] * gl
            R[: end - n] += seg[k:] * gr

    degrees = [root + 12 * octave + s for s in scale]
    pitches = degrees + [d + 12 for d in degrees] + [degrees[0] + 24]
    idx = len(degrees)
    # melody: phrases of 2 bars, contour random walk on the pentatonic
    for bar in range(bars):
        for step in range(8):
            t0 = (bar * 4 + step * 0.5) * beat
            strong = step % 2 == 0
            if r.random() < (density + (0.2 if strong else -0.1)):
                idx = int(np.clip(idx + r.choice([-2, -1, -1, 0, 1, 1, 2]), 0, len(pitches) - 1))
                f = midi(pitches[idx])
                sig = ranat(f, 1.0) if voice == "ranat" else khim(f, 1.8)
                place(sig, t0, pan=r.uniform(-0.35, 0.35), gain=0.32 if strong else 0.24)
                if voice == "ranat" and r.random() < 0.25:  # ranat-style octave doubling
                    place(ranat(f * 2, 0.6), t0 + beat * 0.25, pan=0.3, gain=0.12)
    if pad_chords:
        prog = [0, 3, 4, 2] if len(scale) >= 5 else [0, 2, 3, 1]
        for bar in range(0, bars, 2):
            deg = prog[(bar // 2) % len(prog)]
            notes = [degrees[deg % len(degrees)] - 12, degrees[(deg + 2) % len(degrees)] - 12,
                     degrees[(deg + 4) % len(degrees)]]
            for k, nn in enumerate(notes):
                place(pad(midi(nn), 8 * beat + 1.0, 1.6, 1.8), bar * 4 * beat, pan=(k - 1) * 0.5, gain=0.09)
    if drone:
        place(pad(midi(root - 24), total, 3.0, 3.0, voices=6), 0.0, 0.0, 0.12)
        place(pad(midi(root - 17), total, 3.0, 3.0, voices=4), 0.0, 0.2, 0.06)
    if drums:
        for bar in range(bars):
            for b, g in ((0, 0.55), (2.5, 0.3), (3, 0.4)):
                place(drum(), (bar * 4 + b) * beat, pan=-0.1, gain=g * 0.5)
    if bells:
        for bar in range(0, bars, 2):
            nn = degrees[r.integers(0, len(degrees))] + 24
            place(bell(3.0, midi(nn)), (bar * 4 + r.choice([0, 1, 2])) * beat, pan=r.uniform(-0.6, 0.6), gain=0.12)
    if sparkle:
        for _ in range(bars * 2):
            nn = degrees[r.integers(0, len(degrees))] + 36
            place(partials(1.5, midi(nn), [1, 2.0, 3.0], [1, .3, .1], [.8, .4, .2]), r.uniform(0, total),
                  pan=r.uniform(-0.8, 0.8), gain=0.05)
    L = reverb_circular(L, reverb, 0.38, seed=3)
    R = reverb_circular(R, reverb, 0.38, seed=4)
    st = np.stack([L, R], axis=1)
    return norm(st, 0.7)


def ambience_water(sec=24.0):
    n = int(sec * SR)
    base = lp_fft(rng.standard_normal(n), 900) * 0.6
    t = np.arange(n) / SR
    lap = bp_fft(rng.standard_normal(n), 300, 1800) * (0.5 + 0.5 * np.sin(TAU * t * 0.25) ** 2)
    x = base + lap * 0.5
    return norm(np.stack([x, np.roll(x, int(0.37 * SR))], axis=1), 0.35)


def ambience_night(sec=24.0):
    n = int(sec * SR)
    t = np.arange(n) / SR
    wind = lp_fft(rng.standard_normal(n), 500) * (0.6 + 0.4 * np.sin(TAU * t / sec * 2))
    crickets = np.zeros(n)
    for _ in range(int(sec * 1.4)):
        at = rng.uniform(0, sec)
        f = rng.uniform(4200, 5200)
        dur = 0.18
        tt = np.arange(int(dur * SR)) / SR
        chirp = np.sin(TAU * f * tt) * (np.sin(TAU * 32 * tt) > 0) * np.sin(np.pi * tt / dur)
        i = int(at * SR) % n
        end = min(n, i + len(chirp))
        crickets[i:end] += chirp[: end - i] * 0.25
    x = wind * 0.8 + crickets
    return norm(np.stack([x, np.roll(x, int(0.5 * SR))], axis=1), 0.3)


def music(out):
    maj = [0, 2, 4, 7, 9]
    minp = [0, 3, 5, 7, 10]
    write(f"{out}/Music/menu.wav", compose(minp, 62, 64, 16, seed=5, voice="khim", density=0.38, bells=True,
                                           reverb=2.2))
    write(f"{out}/Music/stage1_lotus_dawn.wav", compose(maj, 60, 84, 16, seed=11, density=0.55, sparkle=True))
    write(f"{out}/Music/stage2_naga_river.wav", compose(minp, 62, 78, 16, seed=23, density=0.5, drums=True,
                                                        octave=-1))
    write(f"{out}/Music/stage3_yi_peng.wav", compose(minp, 57, 66, 16, seed=31, voice="khim", density=0.36,
                                                     bells=True, sparkle=True, reverb=2.6))
    write(f"{out}/Music/ending.wav", compose(maj, 65, 72, 16, seed=47, voice="khim", density=0.45, bells=True,
                                             sparkle=True, reverb=2.4))
    write(f"{out}/Music/amb_water.wav", ambience_water())
    write(f"{out}/Music/amb_night.wav", ambience_night())


def main():
    out = sys.argv[sys.argv.index("--") + 1]
    sfx(out)
    music(out)


if __name__ == "__main__":
    main()
