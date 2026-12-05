"""The short: the film condensed to under twenty seconds for a social feed.

Every frame is a pure function of its number: which shot it falls in
(config/short.json), which source frame and framing that shot shows, the flare
of the tank's lamp that carries each cut, and the type over it. So a still of
any frame costs one composite, and a render is repeatable.

Structure (after the short-form rules in Meng To's long-video-to-short skill,
and three rounds of independent judging recorded in review/scorecard.md):

- frame 0 is the cover: a finished scape, close, with the hook already set;
- the story reads with the sound off: none of this is real / an empty tank was
  filmed / an AI built ten worlds in it;
- every scape gets about a second in one tight framing, with its name and a
  counter that says how much is left;
- all type is light, set over a shade along the bottom of the picture, large
  enough for a phone, and well inside the 4:5 crop that is delivered beside the
  9:16 file.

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
LIGHT_INK = np.array([0.98, 0.98, 0.98], np.float32)
FLARE = {-1: 0.30, 0: 1.0, 1: 0.62, 2: 0.36, 3: 0.18, 4: 0.07}   # strength of the lamp's flare around a cut, by frames from it
FLARE_VEIL, FLARE_GLOW = 0.36, 0.24                                # how far the water whitens and the lamp swells at full strength
WHITEOUT = 0.80                                                   # mean brightness above which a filmed frame is eased toward the lit plate
SHADE_TOP, SHADE_FULL, SHADE = 1150, 1430, 0.56                    # the shade under the type: rows it eases in over, and its strength
CARD_SHADE_TOP, CARD_SHADE = 1040, 0.76                            # deeper under the closing card, which sits over the white tray

# Type: a sans for what is said, a serif italic for each scape's name, capitals
# for the count. One scale throughout, set for a phone held in the hand.
SAY = dict(size=94, weight=600, last_y=1528, pitch=1.12)          # one or two lines; the last baseline is fixed
NAME = dict(size=124, weight=700, y=1440)
COUNT = dict(size=62, weight=600, y=1532, track=0.14)
CLOSING = dict(size=94, weight=600, last_y=1498, pitch=1.12)      # the closing thought: set a little higher, the 4:5 crop is rising under it
CARD = dict(size=94, weight=600, last_y=1440, pitch=1.12)         # the closing card: two lines and a line of capitals beneath
SUB = dict(size=54, weight=600, y=1522, track=0.10)


def cfg():
    return json.loads((paths.CONFIG / "short.json").read_text(encoding="utf-8"))


def _ease(u):
    u = min(1.0, max(0.0, u))
    return u * u * (3 - 2 * u)


class Short:
    def __init__(self, version):
        c = self.cfg = cfg()
        v = c["versions"][version]
        self.fps = c["fps"]
        self.film = None
        self.shots = []
        names = c["names"]
        fin = c["finale"]
        order = [h["src"] for h in c["hook"] if h.get("label")] + [m[0] for m in c["montage"]] + [fin["src"]]
        self.order = order
        t = 0

        def add(**s):
            nonlocal t
            for k, d in (("cut", "none"), ("window", None), ("window_to", None), ("label", False), ("zoom", None)):
                s.setdefault(k, d)
            s["start"] = t
            self.shots.append(s)
            t += s["n"]

        for h in c["hook"]:
            add(id=h["id"], src=h["src"], f0=h["from"], f1=h["to"], n=h["frames"], cut=h.get("cut", "none"),
                window=h.get("window"), window_to=h.get("window_to"), label=h.get("label", False))
        self.montage_start = t
        for (sid, f0, win), n in zip(c["montage"], c["beats"]):
            add(id=sid, src=sid, f0=f0, f1=f0 + n, n=n, cut="flare", label=True, window=win)
        self.finale_start = t
        n = fin["label_frames"] + fin["closing_frames"] + fin["credit_frames"]
        # the last scape is named in the tight framing, then the camera eases back to the whole tank in its room
        add(id="finale", src=fin["src"], f0=fin["from"], f1=fin["from"] + n, n=n, cut="flare", label=True,
            window=fin["window"], window_to=[540, 960, 1.0], zoom=(fin["label_frames"] - 4, fin["closing_frames"]))
        self.total = t
        self.flares = [s["start"] for s in self.shots if s["cut"] == "flare"]
        self.cuts = [s["start"] for s in self.shots if s["cut"] != "none"]

        anchor = {s["id"]: s["start"] for s in self.shots}
        anchor.update(montage=self.montage_start, end=self.total)
        self.texts = []                                       # (kind, payload, first frame, end frame, frames in, frames out)
        for x in v["texts"]:
            j0 = anchor[x["from"][0]] + x["from"][1]
            j1 = anchor[x["to"][0]] + x["to"][1]
            self.texts.append(("say", tuple(x["say"]), j0, j1, 0 if j0 == 0 else x.get("in", 3), 2))
        for s in self.shots:
            if not s["label"]:
                continue
            k = order.index(s["src"]) + 1
            end = s["start"] + (fin["label_frames"] if s["id"] == "finale" else s["n"])
            self.texts.append(("name", (names[s["src"]], f"{k:02d} / {len(order)}"), s["start"], end, 0, 2))
        j = self.finale_start + fin["label_frames"]
        self.closing_start = j
        self.texts.append(("closing", tuple(fin["closing"]), j, j + fin["closing_frames"], 4, 3))
        j += fin["closing_frames"]
        self.texts.append(("card", (tuple(fin["credit"]), fin["credit_sub"]), j, self.total + 99, 4, 3))

    # --- picture -------------------------------------------------------------------

    def shot_at(self, j):
        for s in reversed(self.shots):
            if j >= s["start"]:
                return s
        raise ValueError(j)

    def window_at(self, j):
        s = self.shot_at(j)
        if not s["window"]:
            return None
        k = j - s["start"]
        if s["zoom"]:
            u = _ease((k - s["zoom"][0]) / s["zoom"][1])
        else:
            u = k / max(1, s["n"] - 1)
        w0, w1 = s["window"], s["window_to"] or s["window"]
        return tuple(a + (b - a) * u for a, b in zip(w0, w1))

    def pull_back(self, j):
        """0 while the last scape is framed tight, 1 once the camera has eased back to the whole tank."""
        s = self.shots[-1]
        return _ease((j - s["start"] - s["zoom"][0]) / s["zoom"][1]) if j >= s["start"] else 0.0

    def crop_top(self, j):
        """First row of the 4:5 file's crop at frame j. It rises as the camera pulls back, to keep the lamp in frame."""
        a, b = self.cfg["crop45_top"], self.cfg.get("crop45_top_end", self.cfg["crop45_top"])
        return int(round(a + (b - a) * self.pull_back(j)))

    def _source(self, s, n, window=None):
        if self.film is None:
            self.film = asm.Film()
        if s["src"] == "intro":
            img = self.film.intro.frame(min(n, 498))
            mean = float(img.mean())
            if mean > WHITEOUT:
                # the phone's exposure blows out for a few frames as the lamp comes on; keep the tank readable through it
                k = min(0.6, (mean - WHITEOUT) / 0.12 * 0.6)
                img = img * (1 - k) + comp.lit_plate() * k
            return img
        if s["src"] == "film":
            return self.film.frame(n)
        return asm.scape_frame(s["src"], n, window=window)

    def picture(self, j):
        """(image, source frame) for output frame j, before flare and type."""
        s = self.shot_at(j)
        n = int(s["f0"] + (j - s["start"]) * (s["f1"] - s["f0"]) / s["n"] + 1e-6)
        return self._source(s, n, self.window_at(j)), n

    def flare(self, j):
        """Strength of the lamp's flare on frame j. Alternate cuts flare a little less, so the changes do not strobe."""
        best = 0.0
        for i, c in enumerate(self.flares):
            best = max(best, FLARE.get(j - c, 0.0) * (1.0 if i % 2 == 0 else 0.78))
        return best

    def frame(self, j):
        img, n = self.picture(j)
        s = self.shot_at(j)
        e = self.flare(j)
        if e > 0:
            # The lamp flares, the water whitens from the top down, and the cut happens inside it.
            m = comp.wet_matte(frame=None if s["src"] == "intro" else n)
            glow = asm.lamp_glow()
            w = self.window_at(j)
            if w:
                m, glow = comp.crop_zoom(m, w), comp.crop_zoom(glow, w)
            m = m[..., None]
            yy = np.linspace(0, 1, H, dtype=np.float32)[:, None, None]
            white = np.array([1.0, 0.985, 0.96], np.float32) * (1.0 - 0.2 * yy)
            veil = FLARE_VEIL * e
            img = img * (1 - m * veil) + white * (m * veil)
            img = img * (1 + 0.04 * e) + glow[..., None] * (FLARE_GLOW * e) * np.array([1.0, 0.97, 0.93], np.float32)
        return np.clip(self.type_over(np.clip(img, 0, 1), j), 0, 1)

    # --- type ----------------------------------------------------------------------

    _masks = {}

    def _fit(self, d, lines, size, weight, track=0.0):
        """A Jost font at `size`, or smaller if the longest line would leave the safe width."""
        limit = self.cfg["safe"]["x"][1] - self.cfg["safe"]["x"][0]
        font = asm._jost(size, weight)
        widest = max(sum(d.textlength(ch, font=font) for ch in ln) + track * size * (len(ln) - 1) for ln in lines)
        return font if widest <= limit else asm._jost(int(size * limit / widest), weight)

    def mask(self, kind, payload):
        key = (kind, payload)
        if key not in self._masks:
            im = Image.new("L", (W, H), 0)
            d = ImageDraw.Draw(im)
            limit = self.cfg["safe"]["x"][1] - self.cfg["safe"]["x"][0]
            if kind in ("say", "closing", "card"):
                st = {"say": SAY, "closing": CLOSING, "card": CARD}[kind]
                lines, sub = payload if kind == "card" else (payload, None)
                font = self._fit(d, lines, st["size"], st["weight"])
                pitch = st["pitch"] * font.size
                for i, ln in enumerate(lines):
                    d.text((W / 2, st["last_y"] - (len(lines) - 1 - i) * pitch), ln, font=font, fill=255, anchor="ms")
                if sub:
                    t = sub.upper()
                    asm._tracked(d, t, self._fit(d, [t], SUB["size"], SUB["weight"], SUB["track"]), SUB["y"], SUB["track"])
            else:
                name, count = payload
                font = asm._font(True, NAME["size"], NAME["weight"])
                w = d.textlength(name, font=font)
                if w > limit:
                    font = asm._font(True, int(NAME["size"] * limit / w), NAME["weight"])
                d.text((W / 2, NAME["y"]), name, font=font, fill=255, anchor="ms")
                asm._tracked(d, count, asm._jost(COUNT["size"], COUNT["weight"]), COUNT["y"], COUNT["track"])
            self._masks[key] = np.asarray(im, np.float32) / 255.0
        return self._masks[key]

    def type_alpha(self, j):
        """Alpha of all type on frame j (HxW float)."""
        alpha = np.zeros((H, W), np.float32)
        for kind, payload, j0, j1, tin, tout in self.texts:
            if not (j0 <= j < j1):
                continue
            a = (1.0 if tin == 0 else asm._smooth(-1, tin, j - j0)) * asm._smooth(0, tout, j1 - j)
            m = self.mask(kind, payload)
            rise = 0 if tin == 0 else int(round(10 * (1 - asm._smooth(-1, tin + 2, j - j0))))
            if rise:
                m = np.roll(m, rise, axis=0)
            alpha = np.maximum(alpha, m * a)
        return alpha

    def type_over(self, img, j):
        # a shade along the bottom of every frame, so light type holds on soil, sand, tray or floor alike
        u = round(_ease((j - self.closing_start + 4) / 6.0), 2)     # deeper from the closing thought on: it runs to three lines
        if ("shade", u) not in self._masks:
            yy = np.arange(H, dtype=np.float32)[:, None, None]
            top = SHADE_TOP + (CARD_SHADE_TOP - SHADE_TOP) * u
            t = np.clip((yy - top) / (SHADE_FULL - top), 0, 1)
            self._masks[("shade", u)] = 1.0 - (SHADE + (CARD_SHADE - SHADE) * u) * t * t * (3 - 2 * t)
        img = img * self._masks[("shade", u)]
        a = self.type_alpha(j)
        if a.any():
            soft = np.clip(cv2.GaussianBlur(a, (0, 0), 9) * 1.6, 0, 1)[..., None]
            img = img * (1 - 0.35 * soft)
            img = img * (1 - a[..., None]) + LIGHT_INK * a[..., None]
        return img

    def type_box(self):
        """(x0, y0, x1, y1) of everything ever drawn as type, at full strength."""
        acc = np.zeros((H, W), bool)
        for kind, payload, *_ in self.texts:
            acc |= self.mask(kind, payload) > 0.05
        ys, xs = np.where(acc)
        return int(xs.min()), int(ys.min()), int(xs.max()), int(ys.max())

    def text_table(self):
        """[(first frame, end frame, the words)] in order of appearance."""
        rows = []
        for kind, payload, j0, j1, *_ in sorted(self.texts, key=lambda t: t[2]):
            if kind in ("say", "closing"):
                words = " / ".join(payload)
            elif kind == "card":
                words = " / ".join(payload[0]) + " / " + payload[1].upper()
            else:
                words = f"{payload[0]} / {payload[1]}"
            rows.append((j0, min(j1, self.total), words))
        return rows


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
        cmd += ["-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-ac", "2"]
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
        for j0, j1, words in sh.text_table():
            print(f"  {j0:4d}-{j1:4d}  {words.encode('ascii', 'replace').decode()}")
        print("total", sh.total, "frames,", round(sh.total / sh.fps, 2), "s; type box", sh.type_box(), "safe", sh.cfg["safe"], "4:5 rows", top, top + 1350)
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
            cv2.rectangle(f, (0, int(sh.crop_top(j) * 0.25)), (269, int((sh.crop_top(j) + 1350) * 0.25)), (0, 200, 255), 1)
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
        procs.append((encoder(a.out45, W, 1350, sh.fps, a.audio, a.crf), True))
    for j in range(sh.total):
        img = to8(sh.frame(j))
        for p, crop in procs:
            p.stdin.write((np.ascontiguousarray(img[sh.crop_top(j):sh.crop_top(j) + 1350]) if crop else img).tobytes())
        if j % 60 == 0:
            print(f"  frame {j}/{sh.total}", flush=True)
    for p, _ in procs:
        p.stdin.close()
        if p.wait() != 0:
            sys.exit("ffmpeg failed")
    print(f"wrote {a.out}" + (f" and {a.out45}" if a.out45 else ""))


if __name__ == "__main__":
    main()
