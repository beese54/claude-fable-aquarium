"""Make an ambient soundtrack entirely in code, from a cue sheet, to a loudness
target and an exact length. No recorded samples, so nothing to license.

  python ambient.py example cues.json                # a cue sheet to start from
  python ambient.py render cues.json track.wav       # make the track; prints what it measured
  python ambient.py render cues.json track.wav --png track.png --stems stems/
  python ambient.py measure track.wav [--cues cues.json] [--png track.png]     # also takes a finished video
  python ambient.py mux film_silent.mp4 track.wav film.mp4     # put the track on a video (needs ffmpeg)

Needs numpy and scipy. matplotlib (optional) gives a labelled spectrogram;
without it a plain one is written with opencv or Pillow if either is there.

THE CUE SHEET (JSON). "start", "end" and "at" are seconds, or frame numbers if
"times" is "frames". An "end" is where the next thing begins: a shot whose last
frame is 119 ends at 120. Lengths ("duration", "fade_in", "fade_out", "xfade")
are always seconds.

  {
    "fps": 30, "frames": 900,            the length: frames / fps (or give "seconds")
    "times": "frames",                   optional: every time below is then a frame number
    "target_lufs": -16, "ceiling_dbtp": -1.5, "fade_out": 2.0, "seed": 1, "xfade": 1.5,
    "sections": [ ... ],                 held atmospheres, in order; they crossfade in the gaps between them
    "events": [ ... ]                    single sounds placed at a time
  }

A section: {"id": "pond", "start": 300, "end": 620, optional "fade_in" / "fade_out" in seconds, and any of:
  "bed":     {"kind": "water" | "room" | "wind", "db": -25, "cut": 900, "fizz": 0.3, "hum_hz": 50, "hum_db": -63}
  "pad":     {"root": 146.83, "ratios": [1, 1.5, 2], "cut": 900, "db": -35, "air_db": -42}
  "bubbles": {"rate": 0.6, "radius_mm": [1.0, 3.0], "cut": 4000, "db": -11.5} }
An event: {"at": 420, "kind": ..., "db": ..., "pan": -1..1} with kinds
  tap, click, clip                      short struck sounds (db is the peak)
  hit        + "modes": [[Hz, decay s, level], ...], "duration": s      your own struck object
  whoosh     + "end"                    a breath of air that sweeps up and back down
  swell      + "end"                    a rush that rises to a peak and settles (water arriving, a wave, a crowd)
  flurry     + "end", "count"           a cluster of fine bubbles
  shimmer    + "duration", "root"       soft rising glitter of high partials

Levels are dB before the final loudness adjustment, so only their differences
matter: the whole mix is then moved to the target loudness.
"""
import argparse
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

import numpy as np
from scipy import signal
from scipy.interpolate import PchipInterpolator
from scipy.io import wavfile
from scipy.ndimage import minimum_filter1d

SR = 48000
PAD_SR = 16000      # the pad has nothing above about 7 kHz: made at a third of the rate, then upsampled

DEFAULTS = {"target_lufs": -16.0, "ceiling_dbtp": -1.5, "fade_in": 0.02, "fade_out": 2.0, "seed": 1, "xfade": 1.5,
            "max_gap": 6.0}
BED_KINDS = {
    #          high-pass, tilt per octave-ish, reference Hz, how far the cutoff wanders (octaves), level wander (dB)
    "water": dict(hp=55.0, tilt=-0.2, ref=200.0, move=0.35, amp=0.9, db=-25.0, cut=900.0),
    "room":  dict(hp=45.0, tilt=-0.35, ref=1000.0, move=0.0, amp=0.5, db=-50.0, cut=9000.0),
    "wind":  dict(hp=60.0, tilt=0.0, ref=500.0, move=0.6, amp=3.0, db=-30.0, cut=500.0),
}
EVENT_DB = {"tap": -27.0, "click": -24.0, "clip": -27.0, "hit": -27.0, "whoosh": -25.0, "swell": -22.0,
            "flurry": -11.5, "shimmer": -45.0}

EXAMPLE = {
    "fps": 30, "frames": 900, "times": "frames",
    "target_lufs": -16, "ceiling_dbtp": -1.5, "fade_out": 2.0, "seed": 1,
    "sections": [
        {"id": "room", "start": 0, "end": 240,
         "bed": {"kind": "room", "db": -50, "hum_hz": 50, "hum_db": -63}},
        {"id": "pond", "start": 300, "end": 580,
         "bed": {"kind": "water", "db": -25, "cut": 900, "fizz": 0.3},
         "pad": {"root": 146.83, "ratios": [1, 1.5, 2], "cut": 900, "db": -35},
         "bubbles": {"rate": 0.6, "radius_mm": [1.0, 3.0], "cut": 4000}},
        {"id": "deep", "start": 640, "end": 900,
         "bed": {"kind": "water", "db": -25, "cut": 500, "fizz": 0.1},
         "pad": {"root": 110.0, "ratios": [1, 1.5, 2, 3], "cut": 600, "db": -35},
         "bubbles": {"rate": 0.3, "radius_mm": [1.5, 4.0], "cut": 2500}},
    ],
    "events": [
        {"at": 90, "kind": "tap", "db": -27, "pan": -0.1},
        {"at": 150, "kind": "tap", "db": -29, "pan": 0.1},
        {"at": 225, "kind": "click", "db": -24},
        {"at": 240, "end": 300, "kind": "swell", "db": -22},
        {"at": 580, "end": 640, "kind": "whoosh", "db": -25},
        {"at": 580, "end": 640, "kind": "flurry", "count": 55},
    ],
}


# ------------------------------------------------------------------ helpers

def db2a(db):
    return 10.0 ** (np.asarray(db) / 20.0)


def a2db(a):
    return 20.0 * np.log10(np.maximum(a, 1e-12))


def smooth01(t, a, b):
    """0 before a, 1 after b, smoothstep in between (no corners, no clicks)."""
    u = np.clip((np.asarray(t, float) - a) / max(b - a, 1e-9), 0.0, 1.0)
    return u * u * (3.0 - 2.0 * u)


def lin01(t, a, b):
    return np.clip((np.asarray(t, float) - a) / max(b - a, 1e-9), 0.0, 1.0)


def lp2(f, fc):
    """Magnitude of a 2nd-order low-pass; used as a spectral gain."""
    return 1.0 / np.sqrt(1.0 + (f / fc) ** 4)


def hp2(f, fc):
    r = (f / fc) ** 2
    return r / np.sqrt(1.0 + r * r)


def log_bump(f, fc, oct_sigma):
    """Gaussian band in log-frequency: a soft, natural-sounding band-pass."""
    return np.exp(-0.5 * (np.log2(np.maximum(f, 1.0) / fc) / oct_sigma) ** 2)


def pan_gains(p):
    """Equal-power pan, p in [-1, 1]."""
    th = (np.clip(p, -1, 1) + 1.0) * np.pi / 4.0
    return np.cos(th), np.sin(th)


def slow_noise(rng, t, spacing):
    """Smooth random curve (about unit spread) through jittered control points.
    Jittered spacing and fresh random values mean the movement never repeats,
    unlike an LFO. This is what keeps a held sound from sounding like a loop."""
    t = np.asarray(t, float)
    t0, t1 = float(t.min()) - 2 * spacing, float(t.max()) + 2 * spacing
    knots = [t0]
    while knots[-1] < t1:
        knots.append(knots[-1] + spacing * rng.uniform(0.6, 1.4))
    vals = rng.standard_normal(len(knots))
    return PchipInterpolator(np.array(knots), vals)(t)


def fade_edges(y, att_s, rel_s):
    """Raised-cosine attack and release so nothing starts or stops abruptly."""
    n = len(y)
    na = min(n, max(2, int(att_s * SR)))
    nr = min(n, max(2, int(rel_s * SR)))
    e = np.ones(n)
    e[:na] *= 0.5 - 0.5 * np.cos(np.pi * np.arange(na) / na)
    e[n - nr:] *= 0.5 + 0.5 * np.cos(np.pi * (np.arange(nr) + 1) / nr)
    return y * e


def place(buf, y, t, pan=0.0, gain=1.0):
    """Mix mono y into stereo buf starting at time t (s)."""
    i0 = int(round(t * SR))
    if i0 >= buf.shape[1] or i0 + len(y) <= 0:
        return
    j0 = max(0, -i0)
    i0c = max(i0, 0)
    m = min(len(y) - j0, buf.shape[1] - i0c)
    gl, gr = pan_gains(pan)
    buf[0, i0c:i0c + m] += gain * gl * y[j0:j0 + m]
    buf[1, i0c:i0c + m] += gain * gr * y[j0:j0 + m]


def shaped_noise(rng, n, gain_fn, nper=4096):
    """White noise shaped by a time-varying spectral gain G(f, t) via STFT.
    One mechanism gives every noise layer its moving filter."""
    n = max(int(n), nper)
    x = rng.standard_normal(n)
    nov = nper * 3 // 4
    f, tt, z = signal.stft(x, fs=SR, window="hann", nperseg=nper, noverlap=nov)
    z *= gain_fn(f[:, None], tt[None, :])
    _, y = signal.istft(z, fs=SR, window="hann", nperseg=nper, noverlap=nov)
    y = y[:n]
    if len(y) < n:
        y = np.pad(y, (0, n - len(y)))
    return y


def rms(x):
    return float(np.sqrt(np.mean(np.square(x)) + 1e-30)) if np.size(x) else 1e-15


# ------------------------------------------------------------------ the cue sheet

class Cues:
    def __init__(self, raw):
        c = dict(DEFAULTS)
        c.update(raw)
        self.raw = c
        self.fps = float(c.get("fps", 30))
        if "frames" in c:
            self.total = c["frames"] / self.fps
        elif "seconds" in c:
            self.total = float(c["seconds"])
        else:
            sys.exit('the cue sheet needs "frames" (with "fps") or "seconds"')
        k = 1.0 / self.fps if c.get("times") == "frames" else 1.0
        self.n = int(round(self.total * SR))
        self.seed = int(c["seed"])
        self.xfade = float(c["xfade"])
        self.sections = []
        for s in c.get("sections", []):
            d = dict(s)
            d["t0"], d["t1"] = s["start"] * k, s["end"] * k
            if not 0 <= d["t0"] < d["t1"] <= self.total + 1e-6:
                sys.exit(f'section {s.get("id")}: start {s["start"]} and end {s["end"]} must lie in order inside the track')
            self.sections.append(d)
        self.sections.sort(key=lambda d: d["t0"])
        for a, b in zip(self.sections, self.sections[1:]):
            if b["t0"] < a["t1"] - 1e-6:
                sys.exit(f'sections {a.get("id")} and {b.get("id")} overlap; they must follow one another')
        self.events = []
        for e in c.get("events", []):
            d = dict(e)
            if d.get("kind") not in EVENT_DB:
                sys.exit(f'event kind "{d.get("kind")}" is not one of {sorted(EVENT_DB)}')
            d["t"] = e["at"] * k
            if "end" in e:
                d["t_end"] = e["end"] * k
            self.events.append(d)

    def rng(self, *key):
        return np.random.default_rng([self.seed, *key])

    def window(self, a, b):
        """Where two neighbouring sections cross over: the gap between them, or a
        window of `xfade` seconds centred on the join if the gap is shorter."""
        if b["t0"] - a["t1"] >= self.xfade:
            return a["t1"], b["t0"]
        mid = 0.5 * (a["t1"] + b["t0"])
        return mid - self.xfade / 2, mid + self.xfade / 2

    def runs(self, layer, same=None):
        """Sections that carry `layer`, grouped into runs that follow one another
        (gap no longer than max_gap, and `same` true for each neighbouring pair).
        Each run comes with its fade windows (a, b, c, d): in over a..b, out over c..d."""
        have = [s for s in self.sections if layer in s]
        groups = []
        for s in have:
            if groups and s["t0"] - groups[-1][-1]["t1"] <= self.raw["max_gap"] and (same is None or same(groups[-1][-1], s)):
                groups[-1].append(s)
            else:
                groups.append([s])
        out = []
        for i, g in enumerate(groups):
            first, last = g[0], g[-1]
            prev = groups[i - 1][-1] if i else None
            nxt = groups[i + 1][0] if i + 1 < len(groups) else None
            if prev is not None and first["t0"] - prev["t1"] <= self.raw["max_gap"]:
                a, b = self.window(prev, first)
            else:       # nothing before it: it fades in inside the section (quickly, if the track opens with it)
                a, b = first["t0"], first["t0"] + float(first.get("fade_in", 0.3 if first["t0"] < 0.05 else min(self.xfade, 0.5 * (first["t1"] - first["t0"]))))
            if nxt is not None and nxt["t0"] - last["t1"] <= self.raw["max_gap"]:
                c, d = self.window(last, nxt)
            else:       # nothing after it: it fades out inside the section (the master fade handles the end of the track)
                c, d = last["t1"] - float(last.get("fade_out", 0.0 if last["t1"] > self.total - 0.05 else min(self.xfade, 0.5 * (last["t1"] - last["t0"])))), last["t1"]
            out.append((g, a, b, c, d))
        return out

    def curve(self, run, layer, key, t, default, log=False):
        """A setting over time: flat inside each section of a run, smoothstepped
        across the joins. log=True moves it evenly in pitch (for frequencies)."""
        t = np.asarray(t, float)
        tf = (lambda v: np.log(v)) if log else (lambda v: v)
        val = lambda s: tf(float(s[layer].get(key, default)))  # noqa: E731
        v = np.full(t.shape, val(run[0]), float)
        for s0, s1 in zip(run, run[1:]):
            x0, x1 = self.window(s0, s1)
            u = smooth01(t, x0, x1)
            v = np.where(t >= x0, val(s0) + (val(s1) - val(s0)) * u, v)
        return np.exp(v) if log else v

    def master_env(self, t):
        fi, fo = self.raw["fade_in"], self.raw["fade_out"]
        return smooth01(t, 0.0, fi) * (0.5 + 0.5 * np.cos(np.pi * lin01(t, self.total - fo, self.total)))


def section_env(t, a, b, c, d):
    """Equal-power fade in over a..b and out over c..d (layers that cross over
    are unrelated signals, so it is their power that should add up)."""
    return np.sin(0.5 * np.pi * lin01(t, a, b)) * np.cos(0.5 * np.pi * lin01(t, c, d))


# ------------------------------------------------------------------ held layers

SAME_BED = lambda x, y: x["bed"].get("kind", "water") == y["bed"].get("kind", "water")  # noqa: E731


def beds(cues):
    """A bed of shaped noise under each run of sections of one kind: room air,
    the muffled body of water, wind. The filter and the level wander slowly and
    never repeat; the two channels share part of that movement and each has some
    of its own, which is what makes it wide without sounding like two tracks."""
    out = np.zeros((2, cues.n))
    for ri, (run, a, b, c, d) in enumerate(cues.runs("bed", same=SAME_BED)):
        kind = run[0]["bed"].get("kind", "water")
        if kind not in BED_KINDS:
            sys.exit(f'bed kind "{kind}" is not one of {sorted(BED_KINDS)}')
        k = BED_KINDS[kind]
        i0, i1 = max(0, int(a * SR)), min(cues.n, int(d * SR) + 1)
        n = i1 - i0
        t0 = i0 / SR
        rs = cues.rng(6, ri)
        tk = np.arange(0, n / SR + 1, 0.05)
        shared_cut = slow_noise(rs, tk, 4.0) + 0.45 * slow_noise(rs, tk, 1.1)
        shared_amp = slow_noise(rs, tk, 5.0) + 0.8 * slow_noise(rs, tk, 0.9)
        db0 = float(run[0]["bed"].get("db", k["db"]))
        seg = np.zeros((2, max(n, 4096)))
        for ch in range(2):
            r = cues.rng(6, ri, 10 + ch)
            ch_cut, ch_amp, fizz_mod = slow_noise(r, tk, 3.0), slow_noise(r, tk, 3.5), slow_noise(r, tk, 2.5)

            def g(f, tt):
                ta = tt + t0
                interp = lambda v: np.interp(tt, tk, v)  # noqa: E731
                fc = cues.curve(run, "bed", "cut", ta, k["cut"], log=True) * 2 ** (k["move"] * (interp(shared_cut) + 0.4 * interp(ch_cut)))
                amp = db2a(cues.curve(run, "bed", "db", ta, k["db"]) - db0 + k["amp"] * (interp(shared_amp) + 0.65 * interp(ch_amp)))
                if kind == "wind":
                    body = hp2(f, k["hp"]) * log_bump(f, fc, 1.1)
                else:
                    body = hp2(f, k["hp"]) * lp2(f, fc) * (np.maximum(f, 20.0) / k["ref"]) ** k["tilt"]
                # Each moment is brought to the same strength, so a darker
                # section is more muffled, not quieter.
                body = body / np.sqrt(np.mean(body ** 2, axis=0, keepdims=True))
                fz = cues.curve(run, "bed", "fizz", ta, 0.0) * 0.08 * log_bump(f, 3000, 0.7) * np.clip(1.0 + 0.6 * interp(fizz_mod), 0.1, None)
                return amp * (body + fz)
            seg[ch] = shaped_noise(r, n, g)
        seg = seg[:, :n]
        t = np.arange(n) / SR + t0
        inside = (t >= run[0]["t0"]) & (t <= run[0]["t1"])
        seg *= db2a(db0) / rms(seg[:, inside] if inside.sum() > SR // 4 else seg)
        # Mains hum under a room: one source, so nearly the same in both channels.
        hum_hz = run[0]["bed"].get("hum_hz")
        if hum_hz:
            r = cues.rng(6, ri, 30)
            hum = sum(am * np.sin(2 * np.pi * hum_hz * h * t + r.uniform(0, 2 * np.pi)) for h, am in zip((1, 2, 3, 4), (1.0, 0.55, 0.3, 0.12)))
            hum *= db2a(float(run[0]["bed"].get("hum_db", -63.0))) / rms(hum) * (1.0 + 0.15 * np.interp(t - t0, tk, slow_noise(r, tk, 2.0)))
            seg[0] += hum
            seg[1] += 0.97 * hum
        out[:, i0:i1] += seg * section_env(t, a, b, c, d)
    return out


def pad_spans(cues):
    return [(run[0], a, b, c, d) for run, a, b, c, d in cues.runs("pad", same=lambda x, y: False)]


def pads(cues):
    """A held chord per section: a few voices, each three slightly detuned
    oscillators that differ between the channels, so it beats slowly and has
    width. Chords cross over with equal power in the gaps between sections."""
    n16 = int(np.ceil(cues.n / 3)) + 1
    t = np.arange(n16) / PAD_SR
    out = np.zeros((2, n16))
    for si, (s, a, b, c, d) in enumerate(pad_spans(cues)):
        p = s["pad"]
        i0, i1 = max(0, int(a * PAD_SR)), min(n16, int(d * PAD_SR) + 1)
        tt = t[i0:i1]
        cut = float(p.get("cut", 900.0)) * 2 ** (0.45 * slow_noise(cues.rng(7, si), tt, 3.5))
        sec = np.zeros((2, len(tt)))
        for ch in range(2):
            r = cues.rng(7, si, ch)
            for vi, ratio in enumerate(p.get("ratios", (1, 1.5, 2))):
                f0 = float(p["root"]) * ratio
                vamp = db2a(2.0 * slow_noise(r, tt, 4.0)) / (1.0 + 0.4 * vi)
                for cents in r.uniform(-7, 7, 3):
                    f = f0 * 2 ** (cents / 1200)
                    h = 1
                    while h * f < 7000 and h <= 8:
                        sec[ch] += vamp * h ** -1.4 * lp2(h * f, cut) * np.sin(2 * np.pi * h * f * tt + r.uniform(0, 2 * np.pi))
                        h += 1
        mid = (tt > b) & (tt < c)
        sec *= db2a(float(p.get("db", -35.0))) / rms(sec[:, mid] if mid.sum() > PAD_SR else sec)
        out[:, i0:i1] += sec * section_env(tt, a, b, c, d)
    return signal.resample_poly(out, 3, 1, axis=1)[:, :cues.n]


def pad_air(cues):
    """A breath of noise focused at each chord's partials: makes the pad airy."""
    out = np.zeros((2, cues.n))
    spans = pad_spans(cues)
    if not spans:
        return out
    i0 = max(0, int(spans[0][1] * SR))
    n = cues.n - i0
    tk = np.arange(0, n / SR + 1, 0.05)
    level = np.mean([float(s["pad"].get("air_db", float(s["pad"].get("db", -35.0)) - 7.0)) for s, *_ in spans])
    for ch in range(2):
        r = cues.rng(8, ch)
        mv = slow_noise(r, tk, 3.0)

        def g(f, tt):
            ta = tt + i0 / SR
            G = np.zeros((f.shape[0], tt.shape[1]))
            for s, a, b, c, d in spans:
                p = s["pad"]
                bumps = np.zeros_like(f)
                for vi, ratio in enumerate(p.get("ratios", (1, 1.5, 2))):
                    for h in (1, 2, 3):
                        fp = float(p["root"]) * ratio * h
                        bumps = bumps + np.exp(-0.5 * ((f - fp) / max(0.03 * fp, 6.0)) ** 2) / (h * (1 + 0.4 * vi))
                G += section_env(ta, a, b, c, d) * bumps * lp2(f, float(p.get("cut", 900.0)) * 1.5)
            return G * db2a(1.5 * np.interp(tt, tk, mv))
        out[ch, i0:] = shaped_noise(r, n, g, nper=8192)[:n]
    t = np.arange(cues.n) / SR
    ref = np.zeros(cues.n, bool)
    for s, a, b, c, d in spans:
        ref |= (t > b) & (t < c)
    return out * db2a(level) / rms(out[:, ref] if ref.sum() > SR else out)


# ------------------------------------------------------------------ single sounds

def modal_hit(rng, modes, dur, noise_amp=0.5, noise_tau=0.0008, noise_hp=1500.0):
    """A struck object: a few exponentially decaying modes (Hz, decay s, level) plus a contact tick."""
    n = int(dur * SR)
    t = np.arange(n) / SR
    y = np.zeros(n)
    for f, tau, a in modes:
        y += a * np.exp(-t / tau) * np.sin(2 * np.pi * f * t + rng.uniform(0, 0.4))
    if noise_amp:
        nz = rng.standard_normal(n) * np.exp(-t / noise_tau)
        nz = signal.sosfilt(signal.butter(2, noise_hp, "hp", fs=SR, output="sos"), nz)
        y += noise_amp * nz / (np.max(np.abs(nz)) + 1e-12) * np.max(np.abs(y))
    y = fade_edges(y, 0.0003, dur * 0.4)
    return y / np.max(np.abs(y))


def tap(rng):
    """A fingertip or a small tool on glass and plastic. Each one lands a little differently."""
    j = lambda: rng.uniform(0.94, 1.06)  # noqa: E731
    return modal_hit(rng, [(760 * j(), 0.007, 0.9), (1650 * j(), 0.035, 1.0), (2950 * j(), 0.025, 0.55),
                           (4350 * j(), 0.018, 0.35), (6100 * j(), 0.012, 0.2)], 0.16, noise_amp=0.6)


def click(rng):
    """A small switch: a crisp press at t = 0 and a quieter release 115 ms later."""
    press = modal_hit(rng, [(3400, 0.004, 1.0), (5200, 0.003, 0.7), (7600, 0.0025, 0.5), (1250, 0.005, 0.3)],
                      0.04, noise_amp=1.0, noise_tau=0.0005, noise_hp=2500)
    rel = modal_hit(rng, [(3000, 0.003, 1.0), (4700, 0.003, 0.6)], 0.03, noise_amp=0.8)
    y = np.zeros(int(0.2 * SR))
    y[:len(press)] += press
    i = int(0.115 * SR)
    y[i:i + len(rel)] += 0.35 * rel
    return y / np.max(np.abs(y))


CLIP_LEAD = 0.12    # the snap of a clip comes this long after its scrape begins


def clip(rng):
    """A spring clip: a brief plastic scrape, a snap, then a smaller seat click."""
    y = np.zeros(int(0.32 * SR))
    sc_n = int(CLIP_LEAD * SR)
    sc_t = np.arange(sc_n) / SR
    scrape = signal.sosfilt(signal.butter(2, [1800, 4200], "bp", fs=SR, output="sos"), rng.standard_normal(sc_n))
    scrape = fade_edges(scrape * (0.3 + sc_t / sc_t[-1]), 0.03, 0.01)
    y[:sc_n] += 0.12 * scrape / np.max(np.abs(scrape))
    snap = modal_hit(rng, [(2300, 0.006, 1.0), (3700, 0.005, 0.7), (5900, 0.004, 0.45)], 0.06, noise_amp=0.8, noise_tau=0.0006, noise_hp=2000)
    seat = modal_hit(rng, [(1950, 0.006, 1.0), (3150, 0.005, 0.6)], 0.05, noise_amp=0.6)
    y[sc_n:sc_n + len(snap)] += snap
    i2 = sc_n + int(0.028 * SR)
    y[i2:i2 + len(seat)] += 0.45 * seat
    return y / np.max(np.abs(y))


def whoosh(cues, k, e):
    """A soft band of noise that sweeps up and back down across a..b, drifting across the picture."""
    a, b = e["t"] - 0.35, e.get("t_end", e["t"] + 1.5) + 0.35
    w0 = a - 0.1
    n = int((b - w0 + 0.1) * SR)
    t = np.arange(n) / SR + w0
    seg = np.zeros((2, n))
    for ch in range(2):
        def g(f, tt):
            bell = np.sin(np.pi * lin01(tt + w0, a, b)) ** 2
            fc = 320 * (3000 / 320) ** bell
            return bell ** 1.5 * (log_bump(f, fc, 1.0) + 0.25 * hp2(f, 5000) * lp2(f, 12000) * bell)
        seg[ch] = shaped_noise(cues.rng(9, k, ch), n, g, nper=2048)[:n]
    direction = e.get("direction", 1 if k % 2 == 0 else -1)
    gl, gr = pan_gains(direction * 0.25 * (2 * smooth01(lin01(t, a, b), 0, 1) - 1))
    seg[0] = fade_edges(seg[0] * gl * np.sqrt(2), 0.05, 0.05)
    seg[1] = fade_edges(seg[1] * gr * np.sqrt(2), 0.05, 0.05)
    mid = int((0.5 * (a + b) - w0) * SR)
    w = int(0.15 * SR)
    return seg * db2a(e.get("db", EVENT_DB["whoosh"])) / rms(seg[:, max(mid - w, 0):mid + w]), w0


def swell(cues, k, e):
    """A rush that swells to a peak 42% of the way through and settles: water
    arriving, a wave, a passing crowd. It starts bright and darkens, and a
    resonance rises through it as if a space were filling."""
    t0, dur = e["t"], max(e.get("t_end", e["t"] + 2.0) - e["t"], 0.3)
    span = dur + 1.0
    n = int(span * SR)
    t = np.arange(n) / SR
    u_peak = 0.42
    seg = np.zeros((2, n))

    def env_u(u):
        rise = np.sin(0.5 * np.pi * np.clip(u / u_peak, 0, 1)) ** 2
        fall = np.where(u > u_peak, np.exp(-((u - u_peak) / 0.45) ** 2 * 2.2), 1.0)
        return rise * fall * (1.0 - smooth01(u, 1.05, span / dur))

    for ch in range(2):
        r = cues.rng(5, k, ch)

        def g(f, tt):
            u = tt / dur
            bright = smooth01(u, 0.0, u_peak) * (1.0 - smooth01(u, u_peak, 1.0))
            fc = 900 * (9000 / 900) ** bright
            res = 450 * (1700 / 450) ** smooth01(u, 0.1, 0.95)
            body = hp2(f, 60) * lp2(f, fc) * (np.maximum(f, 20) / 500) ** -0.3 * (1.0 + 1.6 * log_bump(f, res, 0.35))
            rumble = log_bump(f, 80, 0.8) * 1.8 * np.exp(-((u - 0.55) / 0.3) ** 2)
            return env_u(u) * body + rumble * (1.0 - smooth01(u, 1.05, span / dur))
        y = shaped_noise(r, n, g)[:n]
        y *= np.clip(1.0 + 0.25 * slow_noise(r, t, 0.06), 0.3, None)       # the flutter of moving water: random, not periodic
        seg[ch] = fade_edges(y, 0.05, 0.3)
    pk = int(u_peak * dur * SR)
    w = int(min(0.25, 0.2 * dur) * SR)
    return seg * db2a(e.get("db", EVENT_DB["swell"])) / rms(seg[:, max(pk - w, 0):pk + w]), t0


def shimmer(cues, k, e):
    """High partials of a chord entering one after another and gliding up a
    little, with a breath of bright noise: light, or something waking."""
    r = cues.rng(4, k)
    dur = float(e.get("duration", 4.0))
    n = int(dur * SR)
    t = np.arange(n) / SR
    root = float(e.get("root", 146.83))
    ratios = [8, 12, 16, 18, 24, 27, 32]
    out = np.zeros((2, n))
    for j, rt in enumerate(ratios):
        on = 0.06 + 0.27 * dur * j / (len(ratios) - 1) + r.uniform(0.0, 0.2)
        att = r.uniform(0.7, 1.0)
        tl = np.clip(t - on, 0, None)
        env = np.where(t < on, 0.0, np.sin(0.5 * np.pi * np.clip(tl / att, 0, 1)) ** 2) * np.exp(-np.clip(tl - att, 0, None) / 1.4)
        env *= 1.0 + 0.3 * slow_noise(r, t, 0.09)
        f = root * rt * 2 ** (0.5 / 12 * smooth01(t, on, dur))
        y = env * np.sin(2 * np.pi * np.cumsum(f) / SR + r.uniform(0, 2 * np.pi)) / (1.0 + 0.18 * j)
        gl, gr = pan_gains(r.uniform(-0.6, 0.6))
        out[0] += gl * y
        out[1] += gr * y
    for ch in range(2):
        sp = shaped_noise(cues.rng(4, k, 10 + ch), n, lambda f, tt: log_bump(f, 2500 * (7000 / 2500) ** smooth01(tt, 0, 0.7 * dur), 0.5))[:n]
        sp *= np.sin(0.5 * np.pi * lin01(t, 0, 0.3 * dur)) ** 2 * np.exp(-np.clip(t - 0.3 * dur, 0, None) / 1.2)
        out[ch] += 0.35 * sp / (rms(sp) + 1e-12) * rms(out[ch]) * (0.6 + 0.4 * smooth01(t, 0.0, 0.7 * dur))
        out[ch] = fade_edges(out[ch], 0.01, min(0.8, 0.3 * dur))
    win = int(min(0.5, 0.25 * dur) * SR)
    e2 = np.mean(out ** 2, axis=0)
    peak = np.sqrt(np.max(np.convolve(e2, np.ones(win) / win, "same")))
    return out * db2a(e.get("db", EVENT_DB["shimmer"])) / peak, e["t"]


def bubble(r_m, xi):
    """One bubble (van den Doel's model): a damped sine at the Minnaert frequency
    (about 3 / radius in metres, in Hz) whose pitch rises as it dies. Smaller
    bubbles are higher and shorter."""
    f0 = 3.0 / r_m
    d = 0.043 * f0 + 0.0014 * f0 ** 1.5
    dur = min(6.9 / d, 0.35)
    t = np.arange(int(dur * SR) + 1) / SR
    y = np.exp(-d * t) * np.sin(2 * np.pi * np.cumsum(f0 * (1.0 + xi * d * t)) / SR)
    return fade_edges(y, min(0.0012, 0.4 / d), dur * 0.2)


def bubble_events(cues):
    """(time, radius m, pitch rise, gain dB, pan, muffling Hz, level dB) for every bubble."""
    ev = []
    # Flurries: a cluster of fine bubbles centred on the middle of a..end.
    for k, e in enumerate([e for e in cues.events if e["kind"] == "flurry"]):
        r = cues.rng(11, k)
        a, b = e["t"], e.get("t_end", e["t"] + 1.5)
        mid, sd = 0.5 * (a + b), 0.16 * (b - a)
        lo, hi = e.get("radius_mm", (0.6, 2.0))
        for _ in range(int(e.get("count", 55))):
            tt = float(np.clip(mid + sd * r.standard_normal(), a, b))
            rad = float(np.clip(np.sqrt(lo * hi) * np.exp(0.3 * r.standard_normal()), lo, hi)) * 1e-3
            ev.append((tt, rad, r.uniform(0.05, 0.12), r.uniform(-11, -1), r.uniform(-0.9, 0.9),
                       float(e.get("cut", 6000.0)), float(e.get("db", EVENT_DB["flurry"]))))
    # Under each run of sections with bubbles: sparse singles and now and then a
    # short run, at a rate that wanders. Arrival times are random (a Poisson
    # process thinned to the wandering rate), so there is never a pattern.
    for ri, (run, a, b, c, d) in enumerate(cues.runs("bubbles")):
        r = cues.rng(12, ri)
        t_start, t_end = a + 0.3, min(d, cues.total - 0.6 * cues.raw["fade_out"])
        if t_end <= t_start:
            continue
        tk = np.arange(t_start - 5, t_end + 5, 0.1)
        mod = 2 ** (0.8 * slow_noise(r, tk, 3.0))
        base = lambda tt: float(cues.curve(run, "bubbles", "rate", tt, 0.5)) * float(section_env(tt, a, b, c, d))  # noqa: E731
        lam_max = float(np.max(mod)) * max(float(s["bubbles"].get("rate", 0.5)) for s in run) * 1.01
        tt = t_start
        while True:
            tt += r.exponential(1.0 / lam_max)
            if tt > t_end:
                break
            if r.uniform() * lam_max > np.interp(tt, tk, mod) * base(tt):
                continue
            sec = next((s for s in run if tt < s["t1"]), run[-1])
            lo, hi = sec["bubbles"].get("radius_mm", (1.0, 3.0))
            cut = float(cues.curve(run, "bubbles", "cut", tt, 4000.0, log=True))
            level = float(sec["bubbles"].get("db", -11.5))
            rad = np.exp(r.uniform(np.log(lo), np.log(hi))) * 1e-3
            if r.uniform() < 0.12:
                p, ts = r.uniform(-0.8, 0.8), tt
                for j in range(int(r.integers(3, 9))):
                    rj = rad * (0.93 ** j) * np.exp(0.12 * r.standard_normal())
                    ev.append((ts, rj, r.uniform(0.06, 0.12), r.uniform(-10, -2) - 0.6 * j, float(np.clip(p + 0.05 * j * r.choice([-1, 1]), -1, 1)), cut, level))
                    ts += r.gamma(2.0, 0.045)
                tt = ts
            else:
                ev.append((tt, rad, r.uniform(0.06, 0.12), r.uniform(-12, 0), r.uniform(-0.85, 0.85), cut, level))
    return ev


def bubbles(cues):
    out = np.zeros((2, cues.n))
    ev = bubble_events(cues)
    for tt, rad, xi, gdb, pan, cut, level in ev:
        # Bigger bubbles are louder (capped, so one big bubble cannot own the peaks); water muffles high ones.
        g = db2a(level + gdb) * min((rad / 2e-3) ** 0.5, 1.35) * lp2(3.0 / rad, cut)
        place(out, bubble(rad, xi), tt, pan=pan, gain=g)
    return out, ev


def one_shots(cues):
    out = np.zeros((2, cues.n))
    counts = {}
    for e in cues.events:
        kind = e["kind"]
        k = counts[kind] = counts.get(kind, -1) + 1
        r = cues.rng(2, sorted(EVENT_DB).index(kind), k)
        db = e.get("db", EVENT_DB[kind])
        pan = e.get("pan", float(r.uniform(-0.12, 0.12)))
        if kind == "tap":
            place(out, tap(r), e["t"], pan, db2a(db))
        elif kind == "click":
            place(out, click(r), e["t"], pan, db2a(db))
        elif kind == "clip":
            place(out, clip(r), e["t"] - CLIP_LEAD, pan, db2a(db))        # the snap lands on the cue
        elif kind == "hit":
            if "modes" not in e:
                sys.exit('a "hit" event needs "modes": [[Hz, decay seconds, level], ...]')
            place(out, modal_hit(r, e["modes"], float(e.get("duration", 0.2))), e["t"], pan, db2a(db))
        elif kind in ("whoosh", "swell", "shimmer"):
            seg, t0 = {"whoosh": whoosh, "swell": swell, "shimmer": shimmer}[kind](cues, k, e)
            i0 = int(round(t0 * SR))
            j0 = max(0, -i0)
            m = min(seg.shape[1] - j0, cues.n - max(i0, 0))
            if m > 0:
                out[:, max(i0, 0):max(i0, 0) + m] += seg[:, j0:j0 + m]
    return out


# ------------------------------------------------------------------ mastering

def integrated_lufs(x):
    """ITU-R BS.1770-4 integrated loudness (K-weighting, gated), for 48 kHz stereo."""
    b1, a1 = [1.53512485958697, -2.69169618940638, 1.19839281085285], [1.0, -1.69065929318241, 0.73248077421585]
    b2, a2 = [1.0, -2.0, 1.0], [1.0, -1.99004745483398, 0.99007225036621]
    y = signal.lfilter(b2, a2, signal.lfilter(b1, a1, x, axis=1), axis=1)
    blk, hop = int(0.4 * SR), int(0.1 * SR)
    if y.shape[1] < blk:
        return -70.0
    cs = np.concatenate([np.zeros((2, 1)), np.cumsum(y * y, axis=1)], axis=1)
    st = np.arange(0, y.shape[1] - blk + 1, hop)
    z = (cs[:, st + blk] - cs[:, st]) / blk
    lk = -0.691 + 10 * np.log10(z.sum(0) + 1e-30)
    g = lk > -70
    if not g.any():
        return -70.0
    l_abs = -0.691 + 10 * np.log10(z[:, g].mean(1).sum())
    g2 = g & (lk > l_abs - 10)
    return float(-0.691 + 10 * np.log10(z[:, g2].mean(1).sum()))


def true_peak_per_sample(x):
    os_ = signal.resample_poly(x, 4, 1, axis=1)
    pk = np.abs(os_).max(axis=0)[: x.shape[1] * 4].reshape(-1, 4).max(axis=1)
    return np.maximum(pk, np.abs(x).max(axis=0))


def limit(x, ceiling_db):
    """Look-ahead limiter on the peaks between samples; does nothing if the
    track is already under the ceiling. Returns (track, deepest gain, share of
    samples touched, time of the deepest cut)."""
    thr = db2a(ceiling_db)
    g = np.minimum(1.0, thr / np.maximum(true_peak_per_sample(x), 1e-12))
    if g.min() >= 1.0:
        return x, 1.0, 0.0, 0.0
    L = int(0.005 * SR)
    g = minimum_filter1d(g, 2 * L + 1, mode="nearest")
    k = np.hanning(2 * L + 3)[1:-1]
    g = np.convolve(np.pad(g, L, mode="edge"), k / k.sum(), mode="valid")
    return x * g, float(g.min()), float(np.mean(g < 0.999)), int(np.argmin(g)) / SR


def master(cues, mix):
    t = np.arange(cues.n) / SR
    env = cues.master_env(t)
    x = signal.sosfiltfilt(signal.butter(2, 20.0, "hp", fs=SR, output="sos"), mix * env, axis=1)   # no DC, no sub-rumble
    x -= x.mean(axis=1, keepdims=True)
    x *= env                                                # exact silence at the very end
    gain_db = 0.0
    for _ in range(6):                                      # gain, limit, measure again
        y, gmin, frac, tmin = limit(x * db2a(gain_db), cues.raw["ceiling_dbtp"])
        err = cues.raw["target_lufs"] - integrated_lufs(y)
        if abs(err) < 0.05:
            break
        gain_db += err
    return y, gain_db, env, (gmin, frac, tmin)


def to_int16(x, env, seed):
    """16-bit with dither (seeded), faded with the master so the end is digital silence."""
    r = np.random.default_rng([seed, 99])
    d = (r.uniform(-0.5, 0.5, x.shape) + r.uniform(-0.5, 0.5, x.shape)) * (env > 1e-4)
    return np.clip(np.round(x * 32767.0 + d), -32767, 32767).astype(np.int16).T.copy()


def render(cues):
    stems = {"beds": beds(cues), "pads": pads(cues), "pad_air": pad_air(cues), "events": one_shots(cues)}
    stems["bubbles"], bub = bubbles(cues)
    mix = sum(stems.values())
    if rms(mix) < 1e-9:
        sys.exit("the cue sheet makes no sound: it has no sections with a bed, pad or bubbles and no events")
    out, gain_db, env, lim = master(cues, mix)
    return out, gain_db, env, stems, bub, lim


# ------------------------------------------------------------------ measuring

def read_wav(path):
    if Path(path).suffix.lower() != ".wav":          # a video or another sound file: decode its sound with ffmpeg
        if not shutil.which("ffmpeg"):
            sys.exit(f"measuring {Path(path).suffix} files needs ffmpeg on the PATH")
        import tempfile
        tmp = Path(tempfile.gettempdir()) / f"ambient_measure_{abs(hash(str(path)))}.wav"
        r = subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(path), "-vn", "-ar", str(SR), "-ac", "2", "-c:a", "pcm_s16le", str(tmp)],
                           capture_output=True, text=True)
        if r.returncode or not tmp.is_file():
            sys.exit(f"ffmpeg could not read sound from {path}: {r.stderr.strip()[:200]}")
        try:
            return read_wav(tmp)
        finally:
            tmp.unlink(missing_ok=True)
    sr, x = wavfile.read(str(path))
    if sr != SR:
        sys.exit(f"{path} is {sr} Hz; this tool measures 48000 Hz files (convert with: ffmpeg -i in.wav -ar 48000 out.wav)")
    if x.dtype == np.int16:
        x = x / 32768.0
    elif x.dtype == np.int32:
        x = x / 2147483648.0
    x = np.atleast_2d(x.T if x.ndim == 2 else np.vstack([x, x])).astype(np.float64)
    return x[:2] if x.shape[0] >= 2 else np.vstack([x[0], x[0]])


def section_stats(x, a, b):
    s = x[:, int(a * SR):int(b * SR)]
    if s.shape[1] < 2048:
        return float(a2db(rms(s))), 0.0, 0.0
    f, p = signal.welch(s.mean(0), fs=SR, nperseg=min(8192, s.shape[1]))
    corr = float(np.corrcoef(s[0], s[1])[0, 1]) if s[0].std() > 0 and s[1].std() > 0 else 1.0
    return float(a2db(rms(s))), float((f * p).sum() / (p.sum() + 1e-30)), corr


def ffmpeg_loudness(path):
    if not shutil.which("ffmpeg"):
        return None
    p = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", str(path), "-af", "ebur128=peak=true", "-f", "null", "-"],
                       capture_output=True, text=True)
    summ = p.stderr[p.stderr.rfind("Summary:"):]
    i_m = re.search(r"I:\s+(-?[\d.]+) LUFS", summ)
    tp_m = re.search(r"Peak:\s+(-?[\d.]+) dBFS", summ)
    return (float(i_m.group(1)) if i_m else None, float(tp_m.group(1)) if tp_m else None)


def measure(x, cues=None, wav_path=None, stems=None, gain_db=0.0):
    """Print what can be measured, and return a list of problems (empty when all is well)."""
    problems = []
    secs = x.shape[1] / SR
    lufs, tp = integrated_lufs(x), float(a2db(true_peak_per_sample(x).max()))
    print(f"length {secs:.3f} s ({x.shape[1]} samples); loudness {lufs:.2f} LUFS; true peak {tp:.2f} dBTP")
    if wav_path is not None:
        ff = ffmpeg_loudness(wav_path)
        if ff and ff[0] is not None:
            print(f"ffmpeg's own meter: {ff[0]:.1f} LUFS, true peak {ff[1]} dBFS")
            if abs(ff[0] - lufs) > 0.5:
                problems.append(f"this tool's loudness ({lufs:.2f}) and ffmpeg's ({ff[0]:.1f}) differ by more than 0.5")
    last = float(np.abs(x[:, -int(0.01 * SR):]).max())
    dc = float(np.abs(x.mean(axis=1)).max())
    full = int((np.abs(x) >= 32767 / 32768).sum())
    print(f"last 10 ms peak {a2db(last):.0f} dB; DC offset {dc:.6f}; samples at full scale {full}")
    if last > db2a(-60):
        problems.append("the track does not end in silence: the last 10 ms are above -60 dB, so it will click when it stops")
    if full:
        problems.append(f"{full} samples are at full scale (clipped)")
    if cues is None:
        return problems
    if abs(secs - cues.total) > 1.0 / SR + 1e-9:
        problems.append(f"length is {secs:.4f} s but the cue sheet says {cues.total:.4f} s")
    if abs(lufs - cues.raw["target_lufs"]) > 0.5:
        problems.append(f"loudness {lufs:.2f} LUFS is more than 0.5 from the target {cues.raw['target_lufs']}")
    if tp > cues.raw["ceiling_dbtp"] + 0.3:
        problems.append(f"true peak {tp:.2f} dBTP is over the ceiling {cues.raw['ceiling_dbtp']}")

    print(f"\n{'section':16s} {'start':>7s} {'end':>7s} {'RMS dB':>7s} {'centre Hz':>9s} {'L/R corr':>8s}")
    rows = [(s.get("id", f"section {i}"), s["t0"], s["t1"]) for i, s in enumerate(cues.sections)]
    levels = {}
    for name, a, b in rows:
        lv, cen, cor = section_stats(x, a, b)
        levels[name] = lv
        print(f"{str(name):16s} {a:7.2f} {b:7.2f} {lv:7.1f} {cen:9.0f} {cor:8.2f}")
        if lv < -75:
            problems.append(f"section {name} is silent ({lv:.0f} dB)")
        if cor > 0.98 and b - a > 2:
            problems.append(f"section {name} is close to mono (left/right correlation {cor:.2f})")
    if stems:
        g = db2a(gain_db)
        names = list(stems)
        print("\nlevel of each layer in each section (RMS dB, after the loudness adjustment):")
        print(f"{'section':16s} " + " ".join(f"{k:>8s}" for k in names))
        for name, a, b in rows:
            print(f"{str(name):16s} " + " ".join(f"{a2db(rms(stems[k][:, int(a * SR):int(b * SR)] * g)):8.1f}" for k in names))

    # Do the struck sounds land on their cues? (This is what the eye catches when sound and picture drift.)
    hp = signal.butter(4, 2000, "hp", fs=SR, output="sos")
    for e in cues.events:
        if e["kind"] not in ("tap", "click", "clip", "hit"):
            continue
        a, b = max(int((e["t"] - 0.25) * SR), 0), min(int((e["t"] + 0.25) * SR), x.shape[1])
        if b - a < SR // 10:
            continue
        env = np.abs(signal.sosfilt(hp, x.mean(0)[max(a - SR, 0):b]))[a - max(a - SR, 0):]
        if e["kind"] == "clip":                        # its scrape leads in; the snap is what must land on the cue
            c0 = int(0.2 * SR)
            env, a = env[c0:], a + c0
        # the loudest moment near the cue, then back to where that sound began (a bed can have its own small peaks)
        pk = int(np.argmax(env))
        back = max(pk - int(0.012 * SR), 0)
        onset = (a + back + int(np.argmax(env[back:pk + 1] > 0.5 * env[pk]))) / SR
        err = 1000 * (onset - e["t"])
        print(f"{e['kind']} at {e['t']:.3f} s: heard at {onset:.4f} s ({err:+.1f} ms)")
        if abs(err) > 20:
            problems.append(f"{e['kind']} cued at {e['t']:.3f} s is heard {err:+.0f} ms off (more than half a frame at 30 fps)")

    # Does a held layer repeat? Autocorrelation of the level over time; a loop shows as a peak near 1.
    for run, a, b, c, d in cues.runs("bed", same=SAME_BED):
        if c - b < 12:
            continue
        seg = x.mean(0)[int(b * SR):int(c * SR)]
        hop = int(0.05 * SR)
        lv = np.sqrt(np.mean(seg[: len(seg) // hop * hop].reshape(-1, hop) ** 2, axis=1))
        lv = np.log(lv + 1e-12) - np.log(lv + 1e-12).mean()
        ac = np.correlate(lv, lv, "full")[len(lv) - 1:]
        ac /= ac[0]
        z0 = int(np.argmax(ac < 0))
        sel = (np.arange(len(ac)) > z0) & (np.arange(len(ac)) * 0.05 <= min(20.0, 0.5 * (c - b)))
        if z0 and sel.any():
            pk = float(ac[sel].max())
            print(f"sections {run[0].get('id')}..{run[-1].get('id')}: level stops resembling itself after {z0 * 0.05:.1f} s; "
                  f"largest later likeness {pk:.2f} (a loop would be near 1)")
            if pk > 0.7:
                problems.append(f"the bed under {run[0].get('id')} repeats (likeness {pk:.2f})")
    return problems


def spectrogram_png(x, path, cues=None, title=""):
    nper = 4096 if x.shape[1] / SR > 30 else 2048
    f, tt, s = signal.spectrogram(x.mean(0), fs=SR, nperseg=nper, noverlap=nper * 3 // 4)
    fl = np.geomspace(20, 20000, 480)
    img = np.empty((len(fl), len(tt)))
    for j in range(len(tt)):
        img[:, j] = np.interp(fl, f, s[:, j])
    img = 10 * np.log10(img + 1e-14)
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
    except ImportError:
        v = (np.clip((img - img.max() + 90) / 90, 0, 1)[::-1] * 255).astype(np.uint8)
        try:
            import cv2
            cv2.imwrite(str(path), cv2.resize(v, (2000, 600)))
        except ImportError:
            from PIL import Image
            Image.fromarray(v).resize((2000, 600)).save(path)
        return
    hop = int(0.05 * SR)
    m = x.shape[1] // hop * hop
    lv = a2db(np.sqrt(np.mean(x[:, :m].reshape(2, -1, hop) ** 2, axis=2)) + 1e-9)
    pk = a2db(np.abs(x[:, :m]).reshape(2, -1, hop).max(axis=2) + 1e-9)
    tl = (np.arange(lv.shape[1]) + 0.5) * hop / SR
    fig, (ax, ax2) = plt.subplots(2, 1, figsize=(20, 8), sharex=True, gridspec_kw=dict(height_ratios=[3, 1]))
    vmax = np.percentile(img, 99.9)
    ax.imshow(img, origin="lower", aspect="auto", cmap="magma", vmin=vmax - 90, vmax=vmax, extent=[tt[0], tt[-1], 0, len(fl)])
    ticks = [30, 50, 100, 200, 500, 1000, 2000, 5000, 10000, 20000]
    ax.set_yticks([np.interp(np.log(v), np.log(fl), np.arange(len(fl))) for v in ticks])
    ax.set_yticklabels([f"{v:g}" for v in ticks])
    ax.set_ylabel("Hz")
    if cues is not None:
        for s_ in cues.sections:
            for a_ in (ax, ax2):
                a_.axvline(s_["t0"], color="w" if a_ is ax else "k", ls="--", lw=0.8, alpha=0.7)
                a_.axvline(s_["t1"], color="w" if a_ is ax else "k", ls=":", lw=0.6, alpha=0.5)
            ax.text(s_["t0"] + 0.1, len(fl) - 15, str(s_.get("id", "")), color="w", fontsize=9, va="top")
        for e in cues.events:
            ax.plot([e["t"], e.get("t_end", e["t"])], [8, 8], marker="^", color="c", lw=1.5)
    ax.set_title(title)
    ax2.plot(tl, lv[0], lw=0.6, label="RMS left (50 ms)")
    ax2.plot(tl, lv[1], lw=0.6, label="RMS right")
    ax2.plot(tl, np.maximum(pk[0], pk[1]), lw=0.4, color="0.5", label="sample peak")
    ax2.axhline(-1, color="r", lw=0.8, label="-1 dBFS")
    ax2.set_ylim(-80, 0)
    ax2.set_ylabel("dBFS")
    ax2.set_xlabel("seconds")
    ax2.legend(loc="lower left", fontsize=8, ncol=4)
    fig.tight_layout()
    fig.savefig(path, dpi=100)
    plt.close(fig)


# ------------------------------------------------------------------ commands

def load_cues(path):
    raw = Path(path).read_bytes()
    text = raw.decode("utf-16") if raw[:2] in (b"\xff\xfe", b"\xfe\xff") else raw.decode("utf-8-sig")   # a shell's ">" may write UTF-16
    try:
        return Cues(json.loads(text))
    except json.JSONDecodeError as e:
        sys.exit(f"{path} is not valid JSON: {e}")


def finish(problems):
    if problems:
        print("\nPROBLEMS")
        for p in problems:
            print(f"  - {p}")
        sys.exit(1)
    print("\nno problems found by measurement (nobody has listened to it yet)")


def cmd_render(a):
    cues = load_cues(a.cues)
    out, gain_db, env, stems, bub, (gmin, frac, tmin) = render(cues)
    Path(a.out).parent.mkdir(parents=True, exist_ok=True)
    wavfile.write(str(a.out), SR, to_int16(out, env, cues.seed))
    print(f"wrote {a.out}: {cues.n} samples, {cues.n / SR:.3f} s; gain to reach the target {gain_db:+.2f} dB; "
          f"limiter took off at most {-float(a2db(gmin)):.2f} dB, on {100 * frac:.3f}% of samples")
    if bub:
        where = [(str(s_.get("id", "?")), sum(1 for b in bub if s_["t0"] <= b[0] < s_["t1"])) for s_ in cues.sections]
        inside = sum(c for _, c in where)
        print(f"{len(bub)} bubbles: " + ", ".join(f"{name} {c}" for name, c in where if c) + (f", between sections {len(bub) - inside}" if len(bub) > inside else ""))
        for s_ in cues.sections:
            if "bubbles" in s_ and not dict(where).get(str(s_.get("id", "?"))):
                rate = float(s_["bubbles"].get("rate", 0.5))
                print(f"note: section {s_.get('id')} asked for bubbles and got none ({rate}/s over {s_['t1'] - s_['t0']:.1f} s is about "
                      f"{rate * (s_['t1'] - s_['t0']):.0f} on average, and chance left it empty): raise its rate or change the seed")
    if -float(a2db(gmin)) > 3.0 or frac > 0.02:
        print("note: the limiter is working hard (more than 3 dB, or on more than 2% of samples). One layer is much peakier "
              "than the rest: lower its db instead of leaning on the limiter.")
    if a.stems:
        Path(a.stems).mkdir(parents=True, exist_ok=True)
        for name, s in stems.items():
            wavfile.write(str(Path(a.stems) / f"{name}.wav"), SR, np.clip(np.round(s * db2a(gain_db) * 32767), -32767, 32767).astype(np.int16).T.copy())
        print(f"layers written to {a.stems}")
    if a.png:
        spectrogram_png(read_wav(a.out), a.png, cues, title=Path(a.out).name)
        print(f"picture of the sound: {a.png}")
    finish(measure(read_wav(a.out), cues, a.out, stems, gain_db))


def cmd_measure(a):
    cues = load_cues(a.cues) if a.cues else None
    x = read_wav(a.wav)
    if a.png:
        spectrogram_png(x, a.png, cues, title=Path(a.wav).name)
        print(f"picture of the sound: {a.png}")
    finish(measure(x, cues, a.wav))


def probe_seconds(path, stream):
    r = subprocess.run(["ffprobe", "-v", "error", "-select_streams", stream, "-show_entries", "stream=duration", "-of", "csv=p=0", str(path)],
                       capture_output=True, text=True)
    try:
        return float(r.stdout.strip().split("\n")[0])
    except ValueError:
        return None


def cmd_mux(a):
    if not shutil.which("ffmpeg"):
        sys.exit("mux needs ffmpeg on the PATH")
    v, s = probe_seconds(a.video, "v:0"), read_wav(a.wav).shape[1] / SR
    if v is None:
        sys.exit(f"cannot read a video stream from {a.video}")
    if abs(v - s) > 0.02:
        sys.exit(f"the video is {v:.3f} s and the track {s:.3f} s. Make the track to the video's length (frames / fps in the cue sheet) rather than trimming either.")
    subprocess.check_call(["ffmpeg", "-v", "error", "-y", "-i", str(a.video), "-i", str(a.wav), "-map", "0:v", "-map", "1:a", "-c:v", "copy",
                           "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-ac", "2", "-shortest", "-movflags", "+faststart", str(a.out)])
    print(f"wrote {a.out}: video {v:.3f} s (copied, not re-encoded), sound {s:.3f} s as AAC 192 kbit/s")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="command", required=True)
    ex = sub.add_parser("example")
    ex.add_argument("out", nargs="?", help="file to write (default: print it)")
    r = sub.add_parser("render")
    r.add_argument("cues")
    r.add_argument("out")
    r.add_argument("--png")
    r.add_argument("--stems")
    m = sub.add_parser("measure")
    m.add_argument("wav")
    m.add_argument("--cues")
    m.add_argument("--png")
    x = sub.add_parser("mux")
    x.add_argument("video")
    x.add_argument("wav")
    x.add_argument("out")
    a = ap.parse_args()
    if a.command == "example":
        if a.out:
            Path(a.out).write_text(json.dumps(EXAMPLE, indent=1) + "\n", encoding="utf-8")
            print(f"wrote {a.out}")
        else:
            print(json.dumps(EXAMPLE, indent=1))
    else:
        {"render": cmd_render, "measure": cmd_measure, "mux": cmd_mux}[a.command](a)


if __name__ == "__main__":
    main()
