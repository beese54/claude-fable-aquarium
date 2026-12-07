"""Solve a camera's position, aim and focal length from an object of known size
seen in one frame of footage, so a 3D scene can be rendered through the same
camera and sit in the picture.

  python solve_camera.py --picks picks.json --out camera.json \
      [--image frame.png] [--overlay overlay.jpg] [--size 1080x1920] [--max-rms 2.0]

picks.json ties features read off the frame (pixels, x right, y down) to the
object's geometry in millimetres:

  {"points": [{"name": "front top left", "px": [212.5, 371.0], "mm": [0, 0, 400]}, ...],
   "lines":  [{"name": "left floor edge", "px": [301.0, 1422.5], "a_mm": [0, 0, 0], "b_mm": [0, 600, 0]}, ...],
   "box_mm": [600, 600, 400], "wall_mm": 5,          (optional: draws the box, and an inner box, on the overlay)
   "edges_mm": [[[0, 0, 0], [600, 0, 0]], ...]}       (optional: any other edges to draw)

(The numbers above are made up, to show the shape.)

A point is a corner you can see: it pulls the fit in both directions. A line
is any pixel lying on a straight edge: give the pixel, and any two positions
on that edge in millimetres (they need not be visible). It pulls the fit only
across the edge, which is what you know when an edge's ends are hidden. The
same edge may be picked at several pixels by repeating the entry. Use at
least six points, spread over the depth of the object as well as across the
picture; add lines freely, and use them for whatever the points cannot reach.

The object's frame: X right, Y away from the camera, Z up, origin at the
object's outer front-bottom-left corner. That drops straight into Blender,
and it is what "box_mm" assumes when it draws the box.

The overlay: red is the outer box, light blue the inner box (walls of
"wall_mm", open at the top), magenta the edges you gave as lines, yellow any
"edges_mm"; green circles are your points and green crosses your line picks.
It is written at the frame's size and again at twice the size (..._2x.jpg);
judge it on the larger one, or enlarge parts of it with pick_helper.py.

The fit fails if the points alone, or points and lines together, are worse
than --max-rms pixels RMS. Line errors are measured in one direction only and
run smaller, so many good lines must not be allowed to hide poor points.

"lens_mm" in the output is for the nominal 36 mm sensor it is written with,
not the phone's real lens; use the two together.

The lens is taken to have no distortion and its axis through the middle of
the frame, which holds for a phone's main camera well enough to fit to about
a pixel and a half.

Needs Python with numpy, scipy and opencv-python.
"""
import argparse
import json
import sys
from pathlib import Path

import cv2
import numpy as np
from scipy.optimize import least_squares


def project(params, pts_mm, cx, cy):
    rvec, tvec, f = params[0:3], params[3:6], params[6]
    R, _ = cv2.Rodrigues(rvec)
    cam = (R @ np.asarray(pts_mm, dtype=np.float64).T).T + tvec
    return np.stack([f * cam[:, 0] / cam[:, 2] + cx, f * cam[:, 1] / cam[:, 2] + cy], axis=1)


def residuals(params, picks, cx, cy):
    res = []
    p3 = np.array([p["mm"] for p in picks["points"]], dtype=np.float64)
    p2 = np.array([p["px"] for p in picks["points"]], dtype=np.float64)
    res.extend((project(params, p3, cx, cy) - p2).ravel())
    for ln in picks.get("lines", []):
        a, b = project(params, [ln["a_mm"], ln["b_mm"]], cx, cy)
        d = b - a
        n = np.array([-d[1], d[0]]) / (np.linalg.norm(d) + 1e-9)
        res.append(float(n @ (np.array(ln["px"]) - a)))          # distance from the picked pixel to the projected edge
    return np.array(res)


def initial_guess(picks, W, H):
    """Try a range of focal lengths with a plain pose solve and keep the best as the start."""
    p3 = np.array([p["mm"] for p in picks["points"]], dtype=np.float64)
    p2 = np.array([p["px"] for p in picks["points"]], dtype=np.float64)
    best = None
    for f in np.linspace(0.45, 1.4, 18) * max(W, H):
        K = np.array([[f, 0, W / 2], [0, f, H / 2], [0, 0, 1]], dtype=np.float64)
        ok, rvec, tvec = cv2.solvePnP(p3, p2, K, None, flags=cv2.SOLVEPNP_ITERATIVE)
        if not ok:
            continue
        x0 = np.concatenate([rvec.ravel(), tvec.ravel(), [f]])
        cost = float(np.sum(residuals(x0, picks, W / 2, H / 2) ** 2))
        if best is None or cost < best[0]:
            best = (cost, x0)
    if best is None:
        sys.exit("no starting pose could be found; check that the points are not all in one plane and that px and mm are in the same order")
    return best[1]


def box_edges(x0, y0, z0, x1, y1, z1):
    c = [(x0, y0, z0), (x1, y0, z0), (x1, y1, z0), (x0, y1, z0), (x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1)]
    e = [(0, 1), (1, 2), (2, 3), (3, 0), (4, 5), (5, 6), (6, 7), (7, 4), (0, 4), (1, 5), (2, 6), (3, 7)]
    return [(c[a], c[b]) for a, b in e]


def draw_overlay(params, picks, image, out_path, W, H):
    """The solved object drawn over the frame: if the lines sit on the real edges, the camera is right."""
    img = cv2.imread(str(image), cv2.IMREAD_UNCHANGED)
    if img is None:
        sys.exit(f"could not read {image}")
    if img.dtype == np.uint16:
        img = (img / 257).astype(np.uint8)
    if img.ndim == 2:
        img = cv2.cvtColor(img, cv2.COLOR_GRAY2BGR)
    S = 2                                                        # draw at double size for clean thin lines
    big = cv2.resize(img[..., :3], (W * S, H * S), interpolation=cv2.INTER_CUBIC)
    groups = []
    box = picks.get("box_mm") or picks.get("tank_mm")
    if box:
        groups.append((box_edges(0, 0, 0, *box), (0, 0, 255)))
        t = picks.get("wall_mm", picks.get("glass_mm"))
        if t:
            groups.append((box_edges(t, t, t, box[0] - t, box[1] - t, box[2]), (255, 160, 0)))
    if picks.get("edges_mm"):
        groups.append(([tuple(e) for e in picks["edges_mm"]], (0, 200, 255)))
    for ln in picks.get("lines", []):
        groups.append(([(ln["a_mm"], ln["b_mm"])], (255, 0, 255)))
    for edges, col in groups:
        for a, b in edges:
            pa, pb = project(params, [a, b], W / 2, H / 2) * S
            cv2.line(big, tuple(int(v) for v in np.round(pa)), tuple(int(v) for v in np.round(pb)), col, 1, cv2.LINE_AA)
    for p in picks["points"]:
        cv2.circle(big, tuple(int(v) for v in np.round(np.array(p["px"]) * S)), 7, (0, 255, 0), 1, cv2.LINE_AA)
    for ln in picks.get("lines", []):
        cv2.drawMarker(big, tuple(int(v) for v in np.round(np.array(ln["px"]) * S)), (0, 255, 0), cv2.MARKER_CROSS, 12, 1, cv2.LINE_AA)
    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    cv2.imwrite(str(out_path), cv2.resize(big, (W, H), interpolation=cv2.INTER_AREA), [cv2.IMWRITE_JPEG_QUALITY, 92])
    cv2.imwrite(str(out_path.with_name(out_path.stem + "_2x" + out_path.suffix)), big, [cv2.IMWRITE_JPEG_QUALITY, 92])


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--picks", required=True)
    ap.add_argument("--out", required=True, help="camera.json to write")
    ap.add_argument("--image", help="the frame the picks were read from (gives the size, and is needed for --overlay)")
    ap.add_argument("--overlay", help="write the solved geometry drawn over the frame")
    ap.add_argument("--size", help="frame size WxH, if no --image is given")
    ap.add_argument("--max-rms", type=float, default=2.0, help="fail if the fit is worse than this many pixels")
    a = ap.parse_args()
    picks = json.loads(Path(a.picks).read_text(encoding="utf-8"))
    if a.size:
        W, H = (int(v) for v in a.size.lower().split("x"))
    elif a.image:
        im = cv2.imread(a.image, cv2.IMREAD_UNCHANGED)
        if im is None:
            sys.exit(f"could not read {a.image}")
        H, W = im.shape[:2]
    else:
        ap.error("give --size WxH or --image")
    if len(picks["points"]) < 4:
        sys.exit("at least four points are needed to start, and six or more for a fit you can trust")
    cx, cy = W / 2, H / 2

    x0 = initial_guess(picks, W, H)
    sol = least_squares(residuals, x0, args=(picks, cx, cy), method="lm", xtol=1e-12, ftol=1e-12)
    p = sol.x
    r = residuals(p, picks, cx, cy)
    n_pt = 2 * len(picks["points"])
    pt_err = np.linalg.norm(r[:n_pt].reshape(-1, 2), axis=1)
    ln_err = r[n_pt:]
    rms_pts = float(np.sqrt(np.mean(pt_err ** 2)))
    rms_lines = float(np.sqrt(np.mean(ln_err ** 2))) if len(ln_err) else 0.0
    rms_all = float(np.sqrt((np.sum(pt_err ** 2) + np.sum(ln_err ** 2)) / (len(pt_err) + len(ln_err))))

    R, _ = cv2.Rodrigues(p[0:3])
    t, f = p[3:6], float(p[6])
    cam_pos_mm = -R.T @ t
    # Blender's camera looks down -Z with +Y up; OpenCV's looks down +Z with +Y down.
    M = np.eye(4)
    M[:3, :3] = R.T @ np.diag([1.0, -1.0, -1.0])
    M[:3, 3] = cam_pos_mm / 1000.0                               # metres
    tall = H >= W

    for q, e in zip(picks["points"], pt_err):
        print(f"  {e:5.2f} px  {q.get('name', '')}")
    for ln, e in zip(picks.get("lines", []), ln_err):
        print(f"  {e:+5.2f} px  line: {ln.get('name', '')}")
    print(f"focal {f:.1f} px  (vertical field of view {np.degrees(2 * np.arctan(H / 2 / f)):.2f} deg)")
    print(f"camera at {np.round(cam_pos_mm, 1)} mm in the object's frame")
    print(f"RMS points {rms_pts:.2f} px, lines {rms_lines:.2f} px, all {rms_all:.2f} px")

    out = {
        "image_size": [W, H],
        "focal_px": round(f, 3),
        "principal_point": [cx, cy],
        "vertical_fov_deg": round(float(np.degrees(2 * np.arctan(H / 2 / f))), 4),
        "opencv": {"rvec": [round(float(v), 8) for v in p[0:3]], "tvec_mm": [round(float(v), 4) for v in t]},
        "blender": {
            "units": "metres, in the frame the picks were given in",
            "matrix_world": [[round(float(v), 8) for v in row] for row in M],
            "sensor_fit": "VERTICAL" if tall else "HORIZONTAL",
            ("sensor_height_mm" if tall else "sensor_width_mm"): 36.0,
            "lens_mm": round(f * 36.0 / (H if tall else W), 5),
        },
        "camera_position_mm": [round(float(v), 2) for v in cam_pos_mm],
        "fit": {"rms_points_px": round(rms_pts, 3), "rms_lines_px": round(rms_lines, 3), "rms_all_px": round(rms_all, 3),
                "max_point_px": round(float(pt_err.max()), 3)},
    }
    Path(a.out).parent.mkdir(parents=True, exist_ok=True)
    Path(a.out).write_text(json.dumps(out, indent=2), encoding="utf-8")
    if a.overlay:
        if not a.image:
            ap.error("--overlay needs --image")
        draw_overlay(p, picks, a.image, a.overlay, W, H)
    if max(rms_all, rms_pts) > a.max_rms:
        sys.exit(f"FAIL: the fit is {rms_pts:.2f} px RMS on the points and {rms_all:.2f} px overall; the limit is {a.max_rms} px. "
                 "Re-read the worst features listed above before using this camera")
    print("OK")


if __name__ == "__main__":
    main()
