"""Sound for the short, synthesised from the same shot table that draws it
(src/comp/short.py), so every sound lands on its picture.

A feed plays the short muted first, so the sound is a reward for unmuting, not
a carrier of meaning: the room and the lamp's click while the tank is empty,
water arriving, then one soft bell per change of scape climbing a pentatonic
scale over a held pad, resolving on the last scape.

  python src/comp/short_audio.py --version a      # writes <work>/audio/short_a.wav
"""
import argparse
import sys
from pathlib import Path

import numpy as np
from scipy import signal
from scipy.io import wavfile

sys.path.insert(0, str(Path(__file__).resolve().parent))
import audio as au  # noqa: E402
import paths  # noqa: E402
import short  # noqa: E402

SR = au.SR
TARGET_LUFS = -14.0
CEILING_DBTP = -1.5
LIGHT_ON = 420                                   # source frame of the switch, from the footage
HANDLING = [(162, "tap"), (210, "tap"), (276, "tap"), (339, "clip")]   # source frames, as in the film's sound
ROOT = 146.83                                    # D3
SCALE = [0, 2, 4, 7, 9, 12, 14, 16, 19, 21]      # D major pentatonic, semitones above the root


def out_time(sh, src_frame):
    """Output time (s) at which an intro source frame is shown, or None if it is not."""
    for s in sh.shots:
        if s["src"] == "intro" and s["f0"] <= src_frame < s["f1"]:
            return (s["start"] + (src_frame - s["f0"]) * s["n"] / (s["f1"] - s["f0"])) / sh.fps
    return None


def band_noise(rng, n, lo, hi):
    x = rng.standard_normal(n)
    return signal.sosfilt(signal.butter(2, [lo, hi], "bp", fs=SR, output="sos"), x)


def bell(rng, f, dur=1.1):
    y = au.modal_hit(rng, [(f, 0.30, 1.0), (2 * f, 0.16, 0.30), (3.01 * f, 0.08, 0.10), (4.2 * f, 0.04, 0.04)],
                     dur, noise_amp=0.04, noise_tau=0.002, noise_hp=3000)
    return au.fade_edges(y, 0.004, dur * 0.5)


def pad(t, env, freqs, rng):
    y = np.zeros_like(t)
    for k, f in enumerate(freqs):
        for det in (-0.0016, 0.0016):
            ph = rng.uniform(0, 2 * np.pi)
            drift = 1.0 + 0.25 * np.sin(2 * np.pi * rng.uniform(0.07, 0.19) * t + ph)
            y += drift * np.sin(2 * np.pi * f * (1 + det) * t + ph) / (1.0 + 0.6 * k)
    return y / np.max(np.abs(y)) * env


def render(version):
    sh = short.Short(version)
    fps = sh.fps
    n = int(sh.total / fps * SR)
    t = np.arange(n) / SR
    rng = np.random.default_rng([au.SEED, 77, ord(version)])
    buf = np.zeros((2, n))
    sec = lambda j: j / fps  # noqa: E731

    rise = next(s for s in sh.shots if s["id"] == "rise")
    t_rise0, t_rise1 = sec(rise["start"]), sec(rise["start"] + rise["n"])
    t_light = out_time(sh, LIGHT_ON)
    if t_light is None:                                    # the cut goes from the unlit tank straight to the lit one: the click lands on that cut
        t_light = t_rise0
    t_fin = sec(sh.finale_start)
    wet = [(sec(s["start"]), sec(s["start"] + s["n"])) for s in sh.shots if s["src"] not in ("intro",)]
    wet_env = np.zeros(n)
    for a, b in wet:
        wet_env = np.maximum(wet_env, au.smooth01(t, a - 0.05, a + 0.25) * (1 - au.smooth01(t, b - 0.03, b + 0.03)) if b < sh.total / fps - 0.01
                             else au.smooth01(t, a - 0.05, a + 0.25))
    # during the rise the water is only arriving
    wet_env *= np.where((t >= t_rise0) & (t < t_rise1), au.smooth01(t, t_rise0, t_rise1), 1.0)

    # the dry room: a hush of air wherever the tank is empty
    room = band_noise(rng, n, 120, 2200) * (1 - wet_env)
    for ch in (0, 1):
        buf[ch] += au.db2a(-53) * room / (np.std(room) + 1e-9) * (0.9 + 0.1 * ch)

    # handling and the switch
    for f, kind in HANDLING:
        tt = out_time(sh, f)
        if tt is not None:
            au.place(buf, au.glass_tap(rng) if kind == "tap" else au.clip_on(rng), tt, pan=rng.uniform(-0.2, 0.2), gain=au.db2a(-19))
    au.place(buf, au.switch_click(rng), t_light, gain=au.db2a(-13))

    # water arriving: a rush that swells and darkens, then a quiet bed
    m = int((t_rise1 - t_rise0 + 0.6) * SR)
    u = np.arange(m) / m
    pour = band_noise(rng, m, 350, 5200) * np.sin(np.pi * np.clip(u / 0.9, 0, 1)) ** 1.5
    pour += 0.7 * band_noise(rng, m, 120, 900) * au.smooth01(u, 0.1, 0.8) * (1 - au.smooth01(u, 0.85, 1.0))
    au.place(buf, pour / np.max(np.abs(pour)), t_rise0 - 0.1, gain=au.db2a(-20))
    bed = signal.sosfilt(signal.butter(2, 420, "lp", fs=SR, output="sos"), rng.standard_normal((2, n)), axis=1)
    buf += au.db2a(-33) * bed / np.std(bed) * wet_env

    # bubbles: a cluster as the water comes in, then now and then
    for _ in range(26):
        tt = rng.uniform(t_rise0 + 0.2, t_rise1 + 0.5)
        au.place(buf, au.bubble(rng.uniform(0.0012, 0.0034), rng.uniform(0.02, 0.1)), tt, pan=rng.uniform(-0.6, 0.6), gain=au.db2a(rng.uniform(-30, -22)))
    for _ in range(int((sh.total / fps - t_rise1) * 3.0)):
        tt = rng.uniform(t_rise1, sh.total / fps - 0.4)
        au.place(buf, au.bubble(rng.uniform(0.0014, 0.004), rng.uniform(0.02, 0.1)), tt, pan=rng.uniform(-0.7, 0.7), gain=au.db2a(rng.uniform(-34, -26)))

    # a held pad from the moment the light is on, opening as the scapes go by
    t_on = t_light
    penv = (0.35 * au.smooth01(t, t_on, t_on + 1.2) + 0.35 * au.smooth01(t, t_rise0, sec(sh.montage_start)) + 0.30 * au.smooth01(t, t_fin - 0.4, t_fin + 1.0))
    if wet and wet[0][0] == 0.0:                               # a version that opens on a scape: the pad is there, then drops with the cut
        first_end = wet[0][1]
        penv = np.maximum(penv, 0.55 * (1 - au.smooth01(t, first_end - 0.02, first_end + 0.02)))
    low = pad(t, penv, [ROOT / 2, ROOT * 0.75, ROOT, ROOT * 1.5], rng)
    air = pad(t, penv * au.smooth01(t, t_fin - 0.3, t_fin + 1.5), [ROOT * 2, ROOT * 2.5, ROOT * 3, ROOT * 4.5], rng)
    for ch, w in ((0, 1.0), (1, 0.96)):
        buf[ch] += au.db2a(-25) * low * w + au.db2a(-31) * air * (2 - w - 0.04)

    # one bell and a breath of air on every change of scape, climbing; the last lands on the root.
    # A cut back to the filmed tank gets the breath alone.
    cuts = [s for s in sh.shots if s["cut"] == "flare"]
    bells = [s for s in cuts if s["src"] != "intro"]
    for s in cuts:
        tc = sec(s["start"])
        w = int(0.26 * SR)
        air_b = band_noise(rng, w, 700, 4200) * np.hanning(w) ** 2
        au.place(buf, air_b / np.max(np.abs(air_b)), tc - 0.16, gain=au.db2a(-27))
        if s["src"] == "intro":
            continue
        i = bells.index(s)
        last = i == len(bells) - 1
        semi = 12 if last else SCALE[1 + i % (len(SCALE) - 1)]
        f = ROOT * 2 * 2 ** (semi / 12)
        au.place(buf, bell(rng, f, 1.8 if last else 1.0), tc, pan=0.25 * (-1) ** i if not last else 0.0, gain=au.db2a(-17 if last else -19))
        if last:
            for semi2 in (4, 7):
                au.place(buf, bell(rng, ROOT * 2 * 2 ** ((12 + semi2) / 12), 1.8), tc + 0.02, pan=0.3 * (1 if semi2 == 4 else -1), gain=au.db2a(-24))

    # master: no rumble, short fade at the very end, loudness and ceiling
    env = 1 - au.smooth01(t, sh.total / fps - 0.45, sh.total / fps - 0.02)
    x = signal.sosfiltfilt(signal.butter(2, 28.0, "hp", fs=SR, output="sos"), buf, axis=1) * env
    gain_db = 0.0
    for _ in range(5):
        y, gmin, frac, tmin = au.limit(x * au.db2a(gain_db), CEILING_DBTP)
        err = TARGET_LUFS - au.integrated_lufs(y)
        if abs(err) < 0.05:
            break
        gain_db += err
    print(f"version {version}: gain {gain_db:+.1f} dB, {au.integrated_lufs(y):.2f} LUFS, true peak {au.a2db(au.true_peak_per_sample(y).max()):.2f} dBTP, "
          f"limiter max {-au.a2db(gmin):.2f} dB on {100 * frac:.2f}% of samples")
    return y


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--version", required=True)
    ap.add_argument("--out")
    a = ap.parse_args()
    y = render(a.version)
    out = Path(a.out) if a.out else paths.WORK / "audio" / f"short_{a.version}.wav"
    out.parent.mkdir(parents=True, exist_ok=True)
    wavfile.write(str(out), SR, np.clip(np.round(y.T * 32767.0), -32767, 32767).astype(np.int16))
    print(f"wrote {out}")


if __name__ == "__main__":
    main()
