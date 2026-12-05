"""The short: the film condensed to about fifteen seconds for a social feed.

Every frame is a pure function of its number: which shot it falls in
(config/short.json), which source frame that shot shows, the flare of the tank's
lamp that carries each cut, and the type over it. So a still of any frame costs
one composite, and a render is repeatable.

Structure (after the short-form rules in Meng To's long-video-to-short skill):
frame 0 is the cover, with its headline already set; the story reads with the
sound off; a counter says how much is left; all type stays inside the area a
4:5 crop keeps.

  python src/comp/short.py --version a --out output/aquarium_dream_short_a.mp4 --out45 output/aquarium_dream_short_a_4x5.mp4
  python src/comp/short.py --version a --sheet sheet.jpg          # stills of every cut and text change
  python src/comp/short.py --version a --still 120 --out f.jpg    # one frame
"""
import argparse
import json
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import assemble as asm  # noqa: E402  (first: it switches on OpenCV's EXR reader before cv2 loads)
import composite as comp  # noqa: E402
import paths  # noqa: E402

import cv2  # noqa: E402
import numpy as np  # noqa: E402
from PIL import Image, ImageDraw  # noqa: E402

W, H = asm.W, asm.H
INK = np.array(asm.CAPTION_INK, np.float32) / 255.0
LIGHT_INK = np.array([0.97, 0.97, 0.97], np.float32)                # for type set over the picture itself
FLARE = {-1: 0.30, 0: 1.0, 1: 0.62, 2: 0.36, 3: 0.18, 4: 0.07}   # strength of the lamp's flare around a cut, by frames from it
FLARE_VEIL, FLARE_GLOW = 0.36, 0.24                                # how far the water whitens and the lamp swells at full strength
SETTLE = 9                                                        # frames a new shot takes to ease from a slight push-in
PIVOT = (540.0, 420.0)                                            # the push-in turns about the tank's top rim, so the lamp stays in frame

# Type. Two voices, as in the film: a serif italic for what is said, spaced
# capitals for what is counted. Sizes are for a phone in a feed, not a cinema.
# Everything sits between the tray and the bottom edge of the 4:5 crop.
STYLES = {
    "lead":   dict(italic=True, size=104, weight=600, y=1478),
    "line1":  dict(italic=True, size=76, weight=600, y=1462),
    "line2":  dict(italic=True, size=76, weight=600, y=1538),
    "caps":   dict(italic=False, size=50, weight=600, y=1552, track=0.20),
}


def cfg():
    return json.loads((paths.CONFIG / "short.json").read_text(encoding="utf-8"))


class Short:
    def __init__(self, version):
        c = self.cfg = cfg()
        v = c["versions"][version]
        self.fps = c["fps"]
        self.film = None
        self.shots = []
        names = c["names"]
        order = [h["src"] for h in c["hook"] if h.get("label")] + [m[0] for m in c["montage"]] + [c["finale"][0]]
        self.order = order
        t = 0

        def add(**s):
            nonlocal t
            s.setdefault("blend", False)
            s.setdefault("cut", "none")
            s.setdefault("window", None)
            s.setdefault("window_to", None)
            s.setdefault("label", False)
            s["start"] = t
            self.shots.append(s)
            t += s["n"]

        for h in c["hook"]:
            add(id=h["id"], src=h["src"], f0=h["from"], f1=h["to"], n=h["frames"], blend=h.get("blend", False),
                cut=h.get("cut", "none"), window=h.get("window"), window_to=h.get("window_to"), label=h.get("label", False))
        self.montage_start = t
        for sid, f0 in c["montage"]:
            add(id=sid, src=sid, f0=f0, f1=f0 + c["beat"], n=c["beat"], cut="flare", label=True)
        p = c["payoff"]
        sid, f0 = c["finale"]
        self.finale_start = t
        n = p["credit_at"] + p["credit_for"]
        add(id="finale", src=sid, f0=f0, f1=f0 + n, n=n, cut="flare", label=True)
        self.total = t
        self.flares = [s["start"] for s in self.shots if s["cut"] == "flare"]
        self.cuts = [s["start"] for s in self.shots if s["cut"] != "none"]

        anchor = {s["id"]: s["start"] for s in self.shots}
        anchor.update(montage=self.montage_start, end=self.total)
        self.texts = []                                       # (style, text, first frame, end frame, frames in, frames out, ink)
        for x in v["texts"]:
            j0 = anchor[x["from"][0]] + x["from"][1]
            j1 = anchor[x["to"][0]] + x["to"][1]
            self.texts.append((x["style"], x["text"], j0, j1, 0 if j0 == 0 else 6, 3, x.get("ink", "dark")))
        for s in self.shots:
            if not s["label"]:
                continue
            k = order.index(s["src"]) + 1
            end = s["start"] + (p["label_frames"] if s["id"] == "finale" else s["n"])
            tin = 0 if s["cut"] == "flare" else 5              # a label is there from the first frame of its cut
            self.texts.append(("lead", names[s["src"]], s["start"], end, tin, 2, "dark"))
            self.texts.append(("caps", f"{k:02d} / {len(order)}", s["start"], end, tin, 2, "dark"))
        fs = self.finale_start
        for style, line in zip(("line1", "line2"), p["lines"]):
            self.texts.append((style, line, fs + p["lines_at"], fs + p["lines_at"] + p["lines_for"], 7, 4, "dark"))
        self.texts.append(("lead", p["credit"], fs + p["credit_at"], self.total + 99, 7, 4, "dark"))

    # --- picture -------------------------------------------------------------------

    def shot_at(self, j):
        for s in reversed(self.shots):
            if j >= s["start"]:
                return s
        raise ValueError(j)

    def _source(self, s, n, window=None):
        if self.film is None:
            self.film = asm.Film()
        if s["src"] == "intro":
            return self.film.intro.frame(min(n, 498))
        if s["src"] == "film":
            return self.film.frame(n, captions=False)
        return asm.scape_frame(s["src"], n, window=window)

    def picture(self, j):
        """(image, source frame) for output frame j, before flare and type."""
        s = self.shot_at(j)
        k = j - s["start"]
        speed = (s["f1"] - s["f0"]) / s["n"]
        a = s["f0"] + k * speed
        window = None
        if s["window"]:
            u = k / max(1, s["n"] - 1)
            w0, w1 = s["window"], s["window_to"] or s["window"]
            window = tuple(p0 + (p1 - p0) * u for p0, p1 in zip(w0, w1))
        if s["blend"] and speed > 1.5:
            ns = list(range(int(round(a)), max(int(round(a)) + 1, int(round(a + speed)))))
            img = sum(self._source(s, n, window) for n in ns) / len(ns)
            return img, ns[len(ns) // 2]
        n = int(a + 1e-6)
        return self._source(s, n, window), n

    def flare(self, j):
        """Strength of the lamp's flare on frame j. Alternate cuts flare a little less, so the changes do not strobe."""
        best = 0.0
        for i, c in enumerate(self.flares):
            best = max(best, FLARE.get(j - c, 0.0) * (1.0 if i % 2 == 0 else 0.78))
        return best

    def frame(self, j):
        img, n = self.picture(j)
        s = self.shot_at(j)
        if s["cut"] == "flare":
            z = 1.0 + 0.02 * (1.0 - asm._smooth(0, SETTLE, j - s["start"]))
            if z > 1.0005:
                M = np.array([[z, 0, PIVOT[0] * (1 - z)], [0, z, PIVOT[1] * (1 - z)]], np.float32)
                img = cv2.warpAffine(img, M, (W, H), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE)
        e = self.flare(j)
        if e > 0:
            # The lamp flares, the water whitens from the top down, and the cut happens inside it.
            if s["window"]:
                m = comp.crop_zoom(comp.wet_matte(frame=n), self.picture_window(j))[..., None]
                glow = comp.crop_zoom(asm.lamp_glow(), self.picture_window(j))
            else:
                m = comp.wet_matte(frame=None if s["src"] == "intro" else n)[..., None]
                glow = asm.lamp_glow()
            yy = np.linspace(0, 1, H, dtype=np.float32)[:, None, None]
            white = np.array([1.0, 0.985, 0.96], np.float32) * (1.0 - 0.2 * yy)
            veil = FLARE_VEIL * e
            img = img * (1 - m * veil) + white * (m * veil)
            img = img * (1 + 0.04 * e) + glow[..., None] * (FLARE_GLOW * e) * np.array([1.0, 0.97, 0.93], np.float32)
        return np.clip(self.type_over(np.clip(img, 0, 1), j), 0, 1)

    def picture_window(self, j):
        s = self.shot_at(j)
        u = (j - s["start"]) / max(1, s["n"] - 1)
        w0, w1 = s["window"], s["window_to"] or s["window"]
        return tuple(p0 + (p1 - p0) * u for p0, p1 in zip(w0, w1))

    # --- type ----------------------------------------------------------------------

    _masks = {}

    def mask(self, style, text):
        key = (style, text)
        if key not in self._masks:
            st = STYLES[style]
            im = Image.new("L", (W, H), 0)
            d = ImageDraw.Draw(im)
            limit = self.cfg["safe"]["x"][1] - self.cfg["safe"]["x"][0] - 40
            if st["italic"]:
                font = asm._font(True, st["size"], st["weight"])
                w = d.textlength(text, font=font)
                if w > limit:
                    font = asm._font(True, int(st["size"] * limit / w), st["weight"])
                d.text((W / 2, st["y"]), text, font=font, fill=255, anchor="ms")
            else:
                t = text.upper()
                font = asm._jost(st["size"], st["weight"])
                probe = sum(d.textlength(ch, font=font) for ch in t) + st["track"] * st["size"] * (len(t) - 1)
                if probe > limit:
                    font = asm._jost(int(st["size"] * limit / probe), st["weight"])
                asm._tracked(d, t, font, st["y"], st["track"])
            self._masks[key] = np.asarray(im, np.float32) / 255.0
        return self._masks[key]

    def type_layers(self, j):
        """(alpha of dark type, alpha of light type) on frame j, each HxW float."""
        dark = np.zeros((H, W), np.float32)
        light = np.zeros((H, W), np.float32)
        for style, text, j0, j1, tin, tout, ink in self.texts:
            if not (j0 <= j < j1):
                continue
            a = (1.0 if tin == 0 else asm._smooth(-1, tin, j - j0)) * asm._smooth(0, tout, j1 - j)
            m = self.mask(style, text)
            rise = 0 if tin == 0 else int(round(12 * (1 - asm._smooth(-1, tin + 2, j - j0))))
            if rise:
                m = np.roll(m, rise, axis=0)
            if ink == "light":
                light = np.maximum(light, m * a)
            else:
                dark = np.maximum(dark, m * a * 0.94)
        return dark, light

    def type_alpha(self, j):
        dark, light = self.type_layers(j)
        return np.maximum(dark, light)

    def type_over(self, img, j):
        dark, light = self.type_layers(j)
        if dark.any():
            img = img * (1 - dark[..., None]) + INK * dark[..., None]
        if light.any():
            # light type over the picture: a soft shade first, so it holds on any ground
            shade = np.clip(cv2.GaussianBlur(light, (0, 0), 14) * 1.5, 0, 1)[..., None]
            img = img * (1 - 0.55 * shade)
            img = img * (1 - light[..., None]) + LIGHT_INK * light[..., None]
        return img

    def type_box(self):
        """(x0, y0, x1, y1) of everything ever drawn as type, at full strength."""
        acc = np.zeros((H, W), bool)
        for style, text, *_ in self.texts:
            acc |= self.mask(style, text) > 0.05
        ys, xs = np.where(acc)
        return int(xs.min()), int(ys.min()), int(xs.max()), int(ys.max())


def to8(img):
    return np.clip(img * 255 + 0.5, 0, 255).astype(np.uint8)


def encoder(out, w, h, fps, audio, crf, maxrate="11500k"):
    cmd = ["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{w}x{h}", "-r", str(fps), "-i", "-"]
    if audio:
        cmd += ["-i", str(audio)]
    cmd += ["-c:v", "libx264", "-preset", "slow", "-crf", str(crf), "-maxrate", maxrate, "-bufsize", "23000k",
            "-pix_fmt", "yuv420p", "-profile:v", "high", "-color_primaries", "bt709", "-color_trc", "bt709", "-colorspace", "bt709",
            "-movflags", "+faststart"]
    if audio:
        cmd += ["-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-ac", "2", "-shortest"]
    Path(out).parent.mkdir(parents=True, exist_ok=True)
    return subprocess.Popen(cmd + [str(out)], stdin=subprocess.PIPE)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--version", required=True, choices=sorted(cfg()["versions"]))
    ap.add_argument("--out")
    ap.add_argument("--out45", help="also write a 4:5 crop (1080x1350) here")
    ap.add_argument("--still", type=int)
    ap.add_argument("--sheet", help="write stills of every cut and text change to this image")
    ap.add_argument("--frames", help="comma-separated frames for --sheet instead of the automatic choice")
    ap.add_argument("--audio")
    ap.add_argument("--crf", type=int, default=16)
    ap.add_argument("--plan", action="store_true", help="print the shot and text table")
    a = ap.parse_args()
    sh = Short(a.version)
    top = sh.cfg["crop45_top"]
    if a.plan:
        for s in sh.shots:
            print(f"{s['start']:4d} +{s['n']:3d}  {s['id']:14s} {s['src']:14s} {s['f0']}-{s['f1']}  cut={s['cut']}" + (f"  window {s['window']}" if s['window'] else ""))
        for t in sorted(sh.texts, key=lambda t: t[2]):
            print(f"  {t[2]:4d}-{min(t[3], sh.total):4d}  {t[0]:6s} {t[1]}")
        print("type box", sh.type_box(), "safe", sh.cfg["safe"])
        return
    if a.still is not None:
        cv2.imwrite(a.out, to8(sh.frame(a.still)), [cv2.IMWRITE_JPEG_QUALITY, 94])
        print(f"wrote {a.out}")
        return
    if a.sheet:
        if a.frames:
            js = [int(x) for x in a.frames.split(",")]
        else:
            js = {0, sh.total - 1}
            for c in sh.cuts:
                js |= {c - 1, c, c + 3}
            for t in sh.texts:
                js |= {t[2] + t[4] + 2}
            js = sorted(j for j in js if 0 <= j < sh.total)
        cells = []
        for j in js:
            f = cv2.resize(to8(sh.frame(j)), (270, 480), interpolation=cv2.INTER_AREA)
            cv2.rectangle(f, (0, int(top * 0.25)), (269, int((top + 1350) * 0.25)), (0, 200, 255), 1)
            cv2.putText(f, str(j), (6, 24), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 0, 255), 2, cv2.LINE_AA)
            cells.append(f)
        cols = 10
        while len(cells) % cols:
            cells.append(np.zeros_like(cells[0]))
        cv2.imwrite(a.sheet, np.vstack([np.hstack(cells[i:i + cols]) for i in range(0, len(cells), cols)]), [cv2.IMWRITE_JPEG_QUALITY, 88])
        print(f"wrote {a.sheet}: frames {js}")
        return
    if not a.out:
        sys.exit("--out is required")
    procs = [(encoder(a.out, W, H, sh.fps, a.audio, a.crf), None)]
    if a.out45:
        procs.append((encoder(a.out45, W, 1350, sh.fps, a.audio, a.crf), (top, top + 1350)))
    for j in range(sh.total):
        img = to8(sh.frame(j))
        for p, rows in procs:
            p.stdin.write((img if rows is None else np.ascontiguousarray(img[rows[0]:rows[1]])).tobytes())
        if j % 60 == 0:
            print(f"  frame {j}/{sh.total}", flush=True)
    for p, _ in procs:
        p.stdin.close()
        if p.wait() != 0:
            sys.exit("ffmpeg failed")
    print(f"wrote {a.out}" + (f" and {a.out45}" if a.out45 else ""))


if __name__ == "__main__":
    main()
