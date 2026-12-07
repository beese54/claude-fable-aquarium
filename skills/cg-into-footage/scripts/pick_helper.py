"""Read pixel positions off a frame accurately enough to solve a camera from them.

An image viewer shows a 1080 px frame far too small to place a corner to half
a pixel. This writes views you can read coordinates from:

  python pick_helper.py --image frame.png --out views --overview
      the whole frame with a labelled grid every 100 px: find roughly where each feature is

  python pick_helper.py --image frame.png --out views --at 84,409 --at 1001,432
      one enlarged view per position (default 30 px either side, 14x; change
      with --radius and --scale, e.g. --radius 55 --scale 8 for more context).
      A grid line runs through the MIDDLE of every pixel whose coordinate is a
      multiple of 5, labelled along the top and left edges. Each enlarged block
      is one pixel: a block's middle is a whole number, and the boundary
      between pixel 84 and pixel 85 is 84.5. Read each feature to half a pixel.

  python pick_helper.py --image frame.png --out views --picks picks.json
      an enlarged view of every point and line pixel already in a picks file,
      with the pick marked, to check each one sits on its feature; and all of
      them together on picks_sheet.jpg

Coordinates are x right, y down, with (0, 0) the middle of the top-left pixel,
the same as solve_camera.py expects. --stretch spreads each view's own range
of brightness over black to white, which helps with faint edges (glass) but
changes colours from view to view; leave it off when you need to recognise
where you are. The file name carries the radius, so views of one spot at
different sizes do not replace each other.

Needs Python with numpy and opencv-python.
"""
import argparse
import json
from pathlib import Path

import cv2
import numpy as np


def load(path):
    img = cv2.imread(str(path), cv2.IMREAD_UNCHANGED)
    if img is None:
        raise SystemExit(f"could not read {path}")
    if img.dtype == np.uint16:
        img = (img / 257).astype(np.uint8)
    if img.ndim == 2:
        img = cv2.cvtColor(img, cv2.COLOR_GRAY2BGR)
    return img[..., :3]


def text(img, s, org, scale=0.4, col=(0, 255, 255)):
    cv2.putText(img, s, org, cv2.FONT_HERSHEY_SIMPLEX, scale, (0, 0, 0), 3, cv2.LINE_AA)
    cv2.putText(img, s, org, cv2.FONT_HERSHEY_SIMPLEX, scale, col, 1, cv2.LINE_AA)


def overview(img, step=100):
    out = img.copy()
    h, w = out.shape[:2]
    for x in range(0, w, step):
        cv2.line(out, (x, 0), (x, h - 1), (0, 255, 255), 1)
        text(out, str(x), (x + 3, 14))
    for y in range(0, h, step):
        cv2.line(out, (0, y), (w - 1, y), (0, 255, 255), 1)
        text(out, str(y), (3, y + 14))
    return out


def view(img, x, y, radius, scale, stretch, mark=None):
    """An enlarged view centred on (x, y). mark: a picked position to draw as a small cross."""
    h, w = img.shape[:2]
    x0, y0 = int(round(x)) - radius, int(round(y)) - radius
    n = 2 * radius + 1
    crop = np.zeros((n, n, 3), np.uint8)
    xa, ya, xb, yb = max(x0, 0), max(y0, 0), min(x0 + n, w), min(y0 + n, h)
    crop[ya - y0:yb - y0, xa - x0:xb - x0] = img[ya:yb, xa:xb]
    if stretch:
        lo, hi = np.percentile(crop, 1), np.percentile(crop, 99)
        crop = np.clip((crop.astype(np.float32) - lo) / max(hi - lo, 1) * 255, 0, 255).astype(np.uint8)
    big = cv2.resize(crop, (n * scale, n * scale), interpolation=cv2.INTER_NEAREST)
    pad = 34
    out = np.zeros((n * scale + pad, n * scale + pad, 3), np.uint8)
    out[pad:, pad:] = big
    for k in range(n + 1):                                   # pixel k of the view covers k*scale .. (k+1)*scale
        gx, gy = x0 + k, y0 + k
        if gx % 5 == 0:
            p = pad + k * scale + scale // 2                 # the line runs through the middle of pixel gx
            cv2.line(out, (p, pad), (p, out.shape[0] - 1), (0, 255, 255) if gx % 10 == 0 else (0, 140, 140), 1)
            if gx % 10 == 0 or scale >= 10:
                text(out, str(gx), (p - 12, 12 if gx % 10 == 0 else 26), 0.38 if gx % 10 == 0 else 0.3)
        if gy % 5 == 0:
            p = pad + k * scale + scale // 2
            cv2.line(out, (pad, p), (out.shape[1] - 1, p), (0, 255, 255) if gy % 10 == 0 else (0, 140, 140), 1)
            if gy % 10 == 0 or scale >= 10:
                text(out, str(gy), (1, p + 4), 0.38 if gy % 10 == 0 else 0.3)
    if mark is not None:
        mx = pad + (mark[0] - x0) * scale + scale / 2
        my = pad + (mark[1] - y0) * scale + scale / 2
        cv2.drawMarker(out, (int(round(mx)), int(round(my))), (0, 0, 255), cv2.MARKER_CROSS, 3 * scale, 1, cv2.LINE_AA)
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--image", required=True)
    ap.add_argument("--out", required=True, help="folder for the views")
    ap.add_argument("--overview", action="store_true")
    ap.add_argument("--at", action="append", default=[], help="x,y of a position to enlarge (repeatable)")
    ap.add_argument("--picks", help="a picks file: enlarge every pick in it")
    ap.add_argument("--radius", type=int, default=30, help="pixels shown either side of the position")
    ap.add_argument("--scale", type=int, default=14, help="enlargement")
    ap.add_argument("--stretch", action="store_true", help="spread each view's brightness over the full range")
    a = ap.parse_args()
    img = load(a.image)
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    made = []
    if a.overview:
        cv2.imwrite(str(out / "overview.jpg"), overview(img), [cv2.IMWRITE_JPEG_QUALITY, 92])
        made.append("overview.jpg")
    for s in a.at:
        x, y = (float(v) for v in s.split(","))
        name = f"at_{int(round(x)):04d}_{int(round(y)):04d}_r{a.radius}.png"
        cv2.imwrite(str(out / name), view(img, x, y, a.radius, a.scale, a.stretch))
        made.append(name)
    if a.picks:
        picks = json.loads(Path(a.picks).read_text(encoding="utf-8"))
        small = []
        for k, p in enumerate(picks.get("points", []) + picks.get("lines", [])):
            kind = "point" if "mm" in p else "line"
            name = f"pick_{k:02d}_{kind}.png"
            v = view(img, p["px"][0], p["px"][1], a.radius, a.scale, a.stretch, mark=p["px"])
            text(v, f"{kind}: {p.get('name', '')} {p['px']}", (40, v.shape[0] - 8), 0.45, (255, 255, 255))
            cv2.imwrite(str(out / name), v)
            made.append(name)
            small.append(cv2.resize(v, (480, 480), interpolation=cv2.INTER_AREA))
        for k in range(0, len(small), 20):                   # 4 across, 5 down: small enough to be read at full size
            part = small[k:k + 20]
            while len(part) % 4:
                part.append(np.zeros_like(part[0]))
            sheet = np.vstack([np.hstack(part[i:i + 4]) for i in range(0, len(part), 4)])
            name = "picks_sheet.jpg" if len(small) <= 20 else f"picks_sheet_{k // 20 + 1}.jpg"
            cv2.imwrite(str(out / name), sheet, [cv2.IMWRITE_JPEG_QUALITY, 92])
            made.append(name)
    print(f"wrote {len(made)} views to {out}: " + ", ".join(made[:8]) + (" ..." if len(made) > 8 else ""))


if __name__ == "__main__":
    main()
