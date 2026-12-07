"""Turn scene-linear renders into pictures to look at, and into review sheets.
Runs in ordinary Python (numpy and opencv-python), not inside Blender.

  python develop.py still  render.exr out.jpg [--exposure 0.5] [--width 1280] [--crop 0.2,0.5,0.6,0.9]
  python develop.py crops  render.exr out.jpg [--n 4] [--size 480] [--at 0.5,0.4 0.2,0.8 ...]
  python develop.py sheet  out.jpg a.exr b.exr c.exr ... [--labels "One,Two,Three"] [--cols 5] [--tile 400] [--crop 0.1,0.2,0.9,0.8]

still   one render through the display transform. It prints the mean brightness and
        the share of black and white pixels; with --crop (left,top,right,bottom as
        fractions of the picture) the picture and the numbers are of that part only,
        for comparing one surface between two renders.
crops   pieces of one render at 100% (one rendered pixel = one picture pixel), where
        clay-looking stone, plastic-looking leaves and noise show and a reduced
        still hides them. By default up to n of the most detailed parts, which are
        often ground texture: use --at to choose the centres yourself, each as
        x,y in fractions of the width and height from the top-left corner, and
        always include the subject.
sheet   several renders (or already developed .jpg/.png files) as numbered,
        labelled tiles on one picture, for comparing designs side by side. A
        sheet is kept under 2000 px wide so that it is read at full size; more
        tiles than fit make sheet_2, sheet_3 and so on. --tile is the width of
        one tile (three 640 px tiles fill a sheet); labels are separated by
        commas, so a label cannot contain one.

Every still, crop and sheet goes through the same curve (linear_to_display
below), the one the finished film must also use. Judging stills through one
curve and delivering frames through another means judging a different film.
"""
import argparse
import os
import sys
from pathlib import Path

os.environ["OPENCV_IO_ENABLE_OPENEXR"] = "1"
import cv2  # noqa: E402
import numpy as np  # noqa: E402

KNEE = 0.6           # linear values up to here are untouched; above it highlights roll off
_S = 1.0 - KNEE
MAX_W = 2000


def linear_to_display(x):
    """Scene-linear -> display sRGB in 0..1: a soft shoulder above KNEE, then the sRGB curve."""
    x = np.maximum(x, 0.0)
    x = np.where(x <= KNEE, x, KNEE + _S * (1.0 - np.exp(-(x - KNEE) / _S)))
    x = np.clip(x, 0.0, 1.0)
    return np.where(x <= 0.0031308, 12.92 * x, 1.055 * np.power(x, 1 / 2.4) - 0.055)


def load(path, exposure=0.0):
    """A picture as 8-bit BGR. EXR files are developed; other files are used as they are."""
    path = Path(path)
    if not path.is_file():
        sys.exit(f"not found: {path}")
    img = cv2.imread(str(path), cv2.IMREAD_UNCHANGED)
    if img is None:
        sys.exit(f"cannot read {path} (an EXR needs opencv-python with OpenEXR support)")
    if path.suffix.lower() == ".exr":
        lin = img[..., :3].astype(np.float64) * (2.0 ** exposure)
        return np.clip(linear_to_display(lin) * 255 + 0.5, 0, 255).astype(np.uint8)
    if img.dtype == np.uint16:
        img = (img / 257).astype(np.uint8)
    return img[..., :3] if img.ndim == 3 else cv2.cvtColor(img, cv2.COLOR_GRAY2BGR)


def save(path, img):
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    cv2.imwrite(str(path), img, [cv2.IMWRITE_JPEG_QUALITY, 93])
    print(f"wrote {path}  {img.shape[1]}x{img.shape[0]}")


def label(img, text):
    out = img.copy()
    cv2.rectangle(out, (0, 0), (out.shape[1], 30), (245, 245, 245), -1)
    cv2.putText(out, text, (8, 21), cv2.FONT_HERSHEY_SIMPLEX, 0.58, (40, 40, 40), 1, cv2.LINE_AA)
    return out


def stats(img):
    """What a glance cannot tell you reliably: is it too dark, too bright, clipped?"""
    g = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY).astype(np.float64) / 255
    return f"mean brightness {g.mean():.2f}, {100 * (g < 0.02).mean():.1f}% black, {100 * (g > 0.98).mean():.1f}% white"


def cmd_still(a):
    img = load(a.src, a.exposure)
    if a.crop:
        x0, y0, x1, y1 = (float(v) for v in a.crop.split(","))
        h, w = img.shape[:2]
        img = img[int(y0 * h):int(y1 * h), int(x0 * w):int(x1 * w)]
    print(stats(img))
    if a.width and img.shape[1] > a.width:
        img = cv2.resize(img, (a.width, round(img.shape[0] * a.width / img.shape[1])), interpolation=cv2.INTER_AREA)
    save(a.out, img)


def cmd_crops(a):
    img = load(a.src, a.exposure)
    h, w = img.shape[:2]
    s = min(a.size, h, w)
    if a.at:
        centres = [tuple(float(v) for v in p.split(",")) for p in a.at]
        boxes = [(min(max(int(cx * w - s / 2), 0), w - s), min(max(int(cy * h - s / 2), 0), h - s)) for cx, cy in centres]
    else:
        # the most detailed parts, no two overlapping
        g = cv2.Laplacian(cv2.cvtColor(img, cv2.COLOR_BGR2GRAY), cv2.CV_64F) ** 2
        step = s // 2
        cand = sorted(((g[y:y + s, x:x + s].mean(), x, y) for y in range(0, h - s + 1, step) for x in range(0, w - s + 1, step)), reverse=True)
        boxes = []
        for apart in (s, s // 2):                 # no overlap first; if the picture is too small for n, allow half
            for _, x, y in cand:
                if len(boxes) < a.n and all(abs(x - bx) >= apart or abs(y - by) >= apart for bx, by in boxes):
                    boxes.append((x, y))
        if len(boxes) < a.n:
            print(f"only {len(boxes)} crops of {s} px fit in a {w}x{h} picture; use a smaller --size for more")
    per_row = max(1, MAX_W // s)
    tiles = [label(img[y:y + s, x:x + s], f"100%  at x {x}-{x + s}, y {y}-{y + s}") for x, y in boxes]
    while len(tiles) % per_row and len(tiles) > per_row:
        tiles.append(np.full_like(tiles[0], 245))
    rows = [np.hstack(tiles[i:i + per_row]) for i in range(0, len(tiles), per_row)]
    save(a.out, np.vstack(rows) if len(rows) > 1 else rows[0])


def cmd_sheet(a):
    names = [n.strip() for n in a.labels.split(",")] if a.labels else [Path(p).stem for p in a.src]
    if len(names) != len(a.src):
        sys.exit(f"{len(names)} labels for {len(a.src)} pictures")
    cols = min(a.cols, max(1, MAX_W // a.tile), len(a.src))
    tiles = []
    for k, (p, name) in enumerate(zip(a.src, names)):
        img = load(p, a.exposure)
        if a.crop:
            x0, y0, x1, y1 = (float(v) for v in a.crop.split(","))
            h, w = img.shape[:2]
            img = img[int(y0 * h):int(y1 * h), int(x0 * w):int(x1 * w)]
        img = cv2.resize(img, (a.tile, round(img.shape[0] * a.tile / img.shape[1])), interpolation=cv2.INTER_AREA)
        tiles.append(label(img, f"{k + 1}. {name}"))
    th = max(t.shape[0] for t in tiles)
    tiles = [cv2.copyMakeBorder(t, 0, th - t.shape[0], 0, 0, cv2.BORDER_CONSTANT, value=(245, 245, 245)) for t in tiles]
    rows_per_sheet = max(1, 2400 // th)
    per_sheet = cols * rows_per_sheet
    out = Path(a.out)
    parts = [tiles[i:i + per_sheet] for i in range(0, len(tiles), per_sheet)]
    for n, part in enumerate(parts):
        while len(part) % cols:
            part.append(np.full_like(part[0], 245))
        sheet = np.vstack([np.hstack(part[i:i + cols]) for i in range(0, len(part), cols)])
        save(out if n == 0 else out.with_name(f"{out.stem}_{n + 1}{out.suffix}"), sheet)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="command", required=True)
    s = sub.add_parser("still")
    s.add_argument("src")
    s.add_argument("out")
    s.add_argument("--width", type=int)
    s.add_argument("--crop")
    c = sub.add_parser("crops")
    c.add_argument("src")
    c.add_argument("out")
    c.add_argument("--n", type=int, default=4)
    c.add_argument("--size", type=int, default=480)
    c.add_argument("--at", nargs="*")
    t = sub.add_parser("sheet")
    t.add_argument("out")
    t.add_argument("src", nargs="+")
    t.add_argument("--labels")
    t.add_argument("--cols", type=int, default=5)
    t.add_argument("--tile", type=int, default=400)
    t.add_argument("--crop")
    for p in (s, c, t):
        p.add_argument("--exposure", type=float, default=0.0, help="stops to brighten (+) or darken (-) an EXR before the curve; for looking only")
    a = ap.parse_args()
    {"still": cmd_still, "crops": cmd_crops, "sheet": cmd_sheet}[a.command](a)


if __name__ == "__main__":
    main()
