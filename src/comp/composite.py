"""Composite a rendered frame into the filmed plate.

While the camera is parked at the solved position, everything the water does
not touch is taken straight from the filmed plate: the room, the lamp, the rim
of the tank and the dry glass above the waterline, with their real smudges and
bloom. Only the wet part of the tank comes from the render. The seam between
the two is the waterline itself. The render is developed with the project's
display transform, given the phone's sharpening, and the whole frame then gets
grain measured from the footage (the plate is a temporal median, so it has none
of its own).

  python src/comp/composite.py <render.exr> <out.jpg|png> [--seed N] [--level-mm 268] [--no-plate]
"""
import argparse
import json
import os
import sys
from pathlib import Path

os.environ["OPENCV_IO_ENABLE_OPENEXR"] = "1"
import cv2  # noqa: E402
import numpy as np  # noqa: E402

SRC = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SRC))
sys.path.insert(0, str(SRC / "plate"))
import colour  # noqa: E402
import paths  # noqa: E402
from camera import Camera  # noqa: E402

W, H = 1080, 1920
_cache = {}


def lit_plate(frame=None):
    """The filmed frame of the lit, empty tank. Given a frame of the film, the plate as it
    stands then: from just before the water arrives it eases to a copy without the lamp's
    clamp and cable inside the tank (src/plate/clear_plate.py), which the scene does not have."""
    if "plate" not in _cache:
        p = cv2.imread(str(paths.PLATE / "lit_plate.png"), cv2.IMREAD_UNCHANGED)
        _cache["plate"] = p.astype(np.float32) / 65535.0
    if frame is None:
        return _cache["plate"]
    import timeline
    k = timeline.plate_clear(frame)
    if k <= 0:
        return _cache["plate"]
    if "plate_clear" not in _cache:
        c = cv2.imread(str(paths.PLATE / "lit_plate_clear.png"), cv2.IMREAD_UNCHANGED)
        _cache["plate_clear"] = _cache["plate"] if c is None else c.astype(np.float32) / 65535.0
    return _cache["plate_clear"] if k >= 1 else _cache["plate"] * (1 - k) + _cache["plate_clear"] * k


def wet_matte(level_mm=268.0, feather=1.2, frame=None):
    """1 where the camera looks into water: the front glass from the tray's rim
    up to the waterline, and, while the surface is still below the camera, the
    surface itself seen from above."""
    import camera_move
    off = camera_move.offset(frame) if frame is not None else np.zeros(3)
    key = ("wet", round(level_mm, 2), tuple(np.round(off, 2)))
    if key not in _cache:
        if len(_cache) > 40:                                  # a rising level makes many mattes; keep the cache small
            for k in [k for k in _cache if isinstance(k, tuple) and k[0] == "wet"]:
                del _cache[k]
        cam = Camera() if frame is None else Camera().at_frame(frame)
        room = json.loads((paths.CONFIG / "room.json").read_text(encoding="utf-8"))
        z0 = room["floor_z"] + room["tray"]["height"] + 1.0
        # The side panes seen edge-on (the outer 5 mm each side) stay as filmed:
        # water behind them barely changes how the glass edge looks.
        pts = [(5.5, 0, z0), (294.5, 0, z0), (294.5, 0, level_mm), (5.5, 0, level_mm),
               (5.5, 295, level_mm), (294.5, 295, level_mm)]
        px = cam.project(pts)
        S = 4
        m = np.zeros((H * S, W * S), np.uint8)
        cv2.fillConvexPoly(m, cv2.convexHull(np.round(px * S).astype(np.int32)), 255)
        m = cv2.resize(m, (W, H), interpolation=cv2.INTER_AREA).astype(np.float32) / 255.0
        _cache[key] = cv2.GaussianBlur(m, (0, 0), feather) if feather else m
    return _cache[key]

SPILL_DIM = 0.14      # share of the floor's light pool lost once the tank is full


def spill_matte(frame=None):
    """Where the lamp's light spills through the empty tank onto the floor in
    front of it. Filmed with the tank empty, that pool is brighter than it would
    be through water, soil and plants, so it is eased down as the tank fills."""
    import camera_move
    off = camera_move.offset(frame) if frame is not None else np.zeros(3)
    key = ("spill", tuple(np.round(off, 1)))
    if key not in _cache:
        cam = Camera() if frame is None else Camera().at_frame(frame)
        near = cam.project([(-420, -46, -2), (720, -46, -2), (720, -150, -2), (-420, -150, -2)])
        far = cam.project([(-420, -46, -2), (720, -46, -2), (720, -420, -2), (-420, -420, -2)])
        m = np.zeros((H, W), np.float32)
        a = np.zeros((H, W), np.uint8)
        cv2.fillConvexPoly(a, np.round(far).astype(np.int32), 255)
        m += 0.45 * cv2.GaussianBlur(a.astype(np.float32) / 255.0, (0, 0), 55)
        a[:] = 0
        cv2.fillConvexPoly(a, np.round(near).astype(np.int32), 255)
        m += 0.55 * cv2.GaussianBlur(a.astype(np.float32) / 255.0, (0, 0), 9)
        _cache[key] = np.clip(m, 0, 1)
    return _cache[key]


def dim_spill(img, fill, frame=None):
    """fill: 0 empty tank .. 1 full. Slightly greener as well as dimmer, as light through plants is."""
    if fill <= 0:
        return img
    k = (SPILL_DIM * fill) * spill_matte(frame)[..., None]
    return img * (1.0 - k * np.array([1.05, 0.97, 1.04], np.float32))

PANE_SLAT = (2.4, 6.0)    # px: the slats are finer than the first (vertically) and longer than the second (horizontally)
PANE_MIX = 1.0            # share of the slat pattern taken out inside the side panes
PANE_CLOSE_SOFT, PANE_CLOSE_MIX = 2.2, 0.8    # in closer framings: blur (film px before zoom) and its share inside the panes
PANE_CLOSE_FROM = 0.3                         # that softening eases in over this much zoom above 1.0
FALLOFF = (1.035, 0.93)   # light at the waterline and at the bed, relative to the render: brighter near the lamp


def pane_matte(frame=None, level_mm=268.0):
    """1 over the two side panes as the camera sees them through the front glass. The
    renders show the scape mirrored in those panes as fine horizontal slats, which
    reads as an artefact; the compositor takes the slat pattern out there."""
    import camera_move
    off = camera_move.offset(frame) if frame is not None else np.zeros(3)
    key = ("pane", round(level_mm, 1), tuple(np.round(off, 1)))
    if key not in _cache:
        cam = Camera() if frame is None else Camera().at_frame(frame)
        room = json.loads((paths.CONFIG / "room.json").read_text(encoding="utf-8"))
        z0 = room["floor_z"] + room["tray"]["height"] + 1.0
        m = np.zeros((H, W), np.uint8)
        for x in (5.5, 294.5):
            px = cam.project([(x, 0, z0), (x, 300, z0), (x, 300, level_mm), (x, 0, level_mm)])
            cv2.fillConvexPoly(m, cv2.convexHull(np.round(px).astype(np.int32)), 255)
        _cache[key] = cv2.GaussianBlur(m.astype(np.float32) / 255.0, (0, 0), 5)
    return _cache[key]


def falloff_field(frame=None, level_mm=268.0):
    """Gain over the wet part of the tank: a little brighter under the lamp, a little darker at the bed."""
    import camera_move
    off = camera_move.offset(frame) if frame is not None else np.zeros(3)
    key = ("fall", round(level_mm, 1), tuple(np.round(off, 1)))
    if key not in _cache:
        cam = Camera() if frame is None else Camera().at_frame(frame)
        top = float(cam.project([(150, 0, level_mm)])[0][1])
        bot = float(cam.project([(150, 0, 5.0)])[0][1])
        yy = np.arange(H, dtype=np.float32)[:, None]
        t = np.clip((yy - top) / max(bot - top, 1.0), 0, 1)
        g = FALLOFF[0] + (FALLOFF[1] - FALLOFF[0]) * t
        m = wet_matte(level_mm, frame=frame)
        _cache[key] = (1.0 + (g - 1.0) * m)[..., None].astype(np.float32)
    return _cache[key]


def grade(img, frame, level_mm, window=None):
    """Finishing done to the rendered picture before grain, once the tank is full:
    take the slats out of the reflections in the side panes, and shape the light top to bottom.

    The slats are fine horizontal lines: detail that changes quickly down the picture
    and slowly across it. That part alone is estimated (fine vertical detail, smoothed
    along the rows) and subtracted inside the panes, so leaves and stems seen directly
    through the glass there keep their edges."""
    if level_mm < 267.0:
        return img
    pm, ff = pane_matte(frame, level_mm), falloff_field(frame, level_mm)
    z = 1.0
    if window is not None:
        pm, ff, z = crop_zoom(pm, window), crop_zoom(ff[..., 0], window)[..., None], window[2]
    fine = img - cv2.GaussianBlur(img, (0, 0), sigmaX=0.01, sigmaY=PANE_SLAT[0] * z)
    slats = cv2.GaussianBlur(fine, (0, 0), sigmaX=PANE_SLAT[1] * z, sigmaY=0.01)
    out = img - slats * (PANE_MIX * pm)[..., None]
    if window is not None:
        # seen close, what is left of the mirrored copies in the side panes still shows its steps:
        # there the panes are softened outright, as glass seen at a slant is. It comes in with the
        # zoom, so a framing at 1.0 is the full frame exactly and a pull-back joins the wide shot unseen
        near = min(1.0, max(0.0, (z - 1.0) / PANE_CLOSE_FROM))
        near = near * near * (3 - 2 * near)
        if near > 0:
            k = (PANE_CLOSE_MIX * near * pm)[..., None]
            out = out * (1 - k) + cv2.GaussianBlur(out, (0, 0), PANE_CLOSE_SOFT * z) * k
    return out * ff


def grain(shape, luma, rng, stats=None):
    """Luma-weighted noise shaped like the footage's: slightly soft, strongest in the mid-tones."""
    if stats is None:
        stats = json.loads((paths.PLATE / "plate_stats.json").read_text(encoding="utf-8"))["grain_lit"]
    prof = stats["luma_sigma_by_brightness"]
    xs = np.array([(p["lo"] + p["hi"]) / 2 for p in prof])
    # The darkest bins in the footage are dominated by moving edges, not grain; cap them.
    ys = np.minimum(np.array([p["sigma"] for p in prof]), 0.014)
    sigma = np.interp(luma, xs, ys).astype(np.float32)
    n = rng.standard_normal(shape[:2]).astype(np.float32)
    n = cv2.GaussianBlur(n, (0, 0), 0.65)
    n /= n.std()
    chroma = rng.standard_normal(shape).astype(np.float32)
    chroma = cv2.GaussianBlur(chroma, (0, 0), 0.9)
    chroma /= chroma.std()
    return sigma[..., None] * (0.85 * n[..., None] + 0.35 * chroma)


def unsharp(img, radius=1.1, amount=0.45):
    return img + amount * (img - cv2.GaussianBlur(img, (0, 0), radius))


def window_rect(window):
    """(x0, y0, w, h) in film pixels of a close framing given as (centre x, centre y, zoom), kept inside the frame."""
    cx, cy, z = window
    w, h = W / z, H / z
    x0 = min(max(cx - w / 2, 0.0), W - w)
    y0 = min(max(cy - h / 2, 0.0), H - h)
    return x0, y0, w, h


def crop_zoom(img, window, scale=1.0):
    """Cut the close framing out of img (which is `scale` times the film's size) and bring it to the film's size."""
    x0, y0, w, h = window_rect(window)
    M = np.array([[w * scale / W, 0, x0 * scale + (w * scale / W - 1) / 2],
                  [0, h * scale / H, y0 * scale + (h * scale / H - 1) / 2]], np.float32)
    shrink = w * scale > W
    if shrink:
        # more source pixels than output pixels: average, do not sample
        xa, ya = int(round(x0 * scale)), int(round(y0 * scale))
        xb, yb = int(round((x0 + w) * scale)), int(round((y0 + h) * scale))
        return cv2.resize(img[ya:yb, xa:xb], (W, H), interpolation=cv2.INTER_AREA)
    return cv2.warpAffine(img, M, (W, H), flags=cv2.INTER_CUBIC | cv2.WARP_INVERSE_MAP, borderMode=cv2.BORDER_REPLICATE)


def composite(render_linear, level_mm=268.0, seed=0, use_plate=True, add_grain=True, plate_weight=1.0, frame=None, window=None):
    """render_linear: HxWx3 BGR scene-linear float. Returns HxWx3 BGR display float in 0..1.

    window: (centre x, centre y, zoom) for a closer framing, in film pixels. It is cut from the
    render at its own size, so a render made at twice the film's size gives a 2x close-up with
    no enlargement. Only where the render carries the whole frame (plate_weight 0)."""
    if window is not None and plate_weight <= 0:
        scale = render_linear.shape[1] / W
        disp = colour.linear_to_display(crop_zoom(render_linear, window, scale).astype(np.float64)).astype(np.float32)
        out = grade(unsharp(disp), frame, level_mm, window)
        fill = min(1.0, max(0.0, (level_mm - 39.0) / 229.0))
        if fill > 0:
            k = (SPILL_DIM * fill) * crop_zoom(spill_matte(frame), window)[..., None]
            out = out * (1.0 - k * np.array([1.05, 0.97, 1.04], np.float32))
        out = np.clip(out, 0, 1)
        if add_grain:
            luma = 0.0722 * out[..., 0] + 0.7152 * out[..., 1] + 0.2126 * out[..., 2]
            out = np.clip(out + grain(out.shape, luma, np.random.default_rng(seed)), 0, 1)
        return out
    if render_linear.shape[:2] != (H, W):
        # rendered larger than the film (quality "super"): average down in linear light
        render_linear = cv2.resize(render_linear, (W, H), interpolation=cv2.INTER_AREA)
    disp = colour.linear_to_display(render_linear.astype(np.float64)).astype(np.float32)
    if disp.shape[:2] != (H, W):
        disp = cv2.resize(disp, (W, H), interpolation=cv2.INTER_CUBIC)
    sharp = grade(unsharp(disp), frame, level_mm)
    if use_plate and plate_weight > 0:
        # plate_weight falls to 0 once the camera leaves the filmed position, where
        # the plate no longer lines up and the render carries the whole frame.
        m = wet_matte(level_mm)[..., None]
        out = lit_plate(frame) * (1 - m) + sharp * m
        if plate_weight < 1:
            out = out * plate_weight + sharp * (1 - plate_weight)
    else:
        out = sharp
    out = dim_spill(out, min(1.0, max(0.0, (level_mm - 39.0) / 229.0)), frame)
    out = np.clip(out, 0, 1)
    if add_grain:
        luma = 0.0722 * out[..., 0] + 0.7152 * out[..., 1] + 0.2126 * out[..., 2]
        out = np.clip(out + grain(out.shape, luma, np.random.default_rng(seed)), 0, 1)
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("exr")
    ap.add_argument("out")
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--level-mm", type=float, default=268.0)
    ap.add_argument("--no-plate", action="store_true")
    ap.add_argument("--beside-plate", action="store_true", help="put the filmed lit frame on the left for comparison")
    a = ap.parse_args()
    lin = cv2.imread(a.exr, cv2.IMREAD_UNCHANGED)
    if lin is None:
        sys.exit(f"cannot read {a.exr}")
    out = composite(lin[..., :3], a.level_mm, a.seed, use_plate=not a.no_plate)
    if a.beside_plate:
        plate = lit_plate()
        luma = 0.0722 * plate[..., 0] + 0.7152 * plate[..., 1] + 0.2126 * plate[..., 2]
        plate = np.clip(plate + grain(plate.shape, luma, np.random.default_rng(a.seed + 1)), 0, 1)
        out = np.hstack([plate, out])
    Path(a.out).parent.mkdir(parents=True, exist_ok=True)
    img8 = np.clip(out * 255 + 0.5, 0, 255).astype(np.uint8)
    if a.out.lower().endswith((".jpg", ".jpeg")):
        cv2.imwrite(a.out, img8, [cv2.IMWRITE_JPEG_QUALITY, 94])
    else:
        cv2.imwrite(a.out, img8)
    print(f"wrote {a.out}")


if __name__ == "__main__":
    main()
