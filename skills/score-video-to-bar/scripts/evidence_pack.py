"""Evidence pack for scoring a finished video: everything a judge looks at, cut
from the rendered file (never from the project that made it), so a score is
about what a viewer gets.

  python evidence_pack.py --video film.mp4 --out pack
  python evidence_pack.py --video film.mp4 --out pack --text-at 3.5,41,88 --moments moments.json --notes notes.md

Writes labelled frame strips (JPG), full-size stills (PNG) and facts.md
(container, hard cuts and shot lengths, the longest still stretch, loudness).

Needs Python with opencv-python and numpy, and ffmpeg/ffprobe on the PATH.

--text-at   times in seconds of frames that carry on-screen text; they are
            shown at phone width so legibility can be judged.
--safe-area W:H of the centred area everything important must sit in (4:5
            for a feed that crops a tall video); outlined on those frames.
--moments   a JSON list of extra strips or stills for what matters in this
            video. Each item has a "name" and either
              "from", "to" (seconds) and optionally "frames" (default 10), or
              "at": [seconds, ...]
            and optionally "crop": [x0, y0, x1, y1], "width" (px per frame),
            "still": true (write full-size PNGs instead of a strip), "note".
--notes     a text or Markdown file appended to facts.md: what cannot be
            measured from the file (what the sound is, the caption texts,
            what each shot is meant to show).
"""
import argparse
import json
import re
import subprocess
from pathlib import Path

import cv2
import numpy as np


def scan(video):
    """One pass over the file: frame count and the change from each frame to the next (0..1)."""
    cap = cv2.VideoCapture(str(video))
    prev, diffs = None, []
    while True:
        ok, img = cap.read()
        if not ok:
            break
        small = cv2.cvtColor(cv2.resize(img, (64, 64), interpolation=cv2.INTER_AREA), cv2.COLOR_BGR2GRAY).astype(np.float32)
        diffs.append(0.0 if prev is None else float(np.abs(small - prev).mean()) / 255.0)
        prev = small
    cap.release()
    return np.array(diffs)


def hard_cuts(diffs, floor, ratio=6.0, reach=12):
    """Frames that start a new shot: a jump well above the movement around it.
    Dissolves, wipes and camera moves are not cuts and are not found."""
    cuts = []
    for i in range(1, len(diffs)):
        if diffs[i] < floor:
            continue
        near = np.concatenate([diffs[max(1, i - reach):i], diffs[i + 1:i + 1 + reach]])
        if len(near) and diffs[i] > ratio * max(float(np.median(near)), 1e-4) and diffs[i] >= near.max():
            cuts.append(i)
    return cuts


def still_stretch(diffs, quiet=0.0015):
    """(first frame, length in frames) of the longest run in which the picture barely changes."""
    best, start = (0, 0), None
    for i, d in enumerate(list(diffs[1:]) + [1.0], start=1):
        if d < quiet:
            start = i - 1 if start is None else start
        elif start is not None:
            if i - start > best[1]:
                best = (start, i - start)
            start = None
    return best


def grab(video, wanted):
    """{frame number: BGR image} for the wanted frames, read in one pass."""
    wanted = sorted(set(int(w) for w in wanted))
    cap = cv2.VideoCapture(str(video))
    got, i = {}, 0
    target = iter(wanted)
    nxt = next(target, None)
    while nxt is not None:
        ok, img = cap.read()
        if not ok:
            break
        if i == nxt:
            got[i] = img
            nxt = next(target, None)
        i += 1
    cap.release()
    return got


def label(img, text):
    img = img.copy()
    cv2.putText(img, text, (8, 26), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 0, 0), 4, cv2.LINE_AA)
    cv2.putText(img, text, (8, 26), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (255, 255, 255), 1, cv2.LINE_AA)
    return img


MAX_W, MAX_H = 2000, 2400        # image readers shrink anything much larger, and then a frame is no longer at its stated width


def sheets(frames, labels, width, crop=None, pairs=False, box=None):
    """The frames as one or more contact sheets, each small enough to be read at full size.
    pairs: keep frames two by two on a row. box: (x0, y0, x1, y1) as fractions, outlined on every frame."""
    cells = []
    for f, t in zip(frames, labels):
        if crop:
            f = f[crop[1]:crop[3], crop[0]:crop[2]]
        h = int(round(f.shape[0] * width / f.shape[1]))
        cell = label(cv2.resize(f, (width, h), interpolation=cv2.INTER_AREA), t)
        if box:
            cv2.rectangle(cell, (int(box[0] * width), int(box[1] * h)), (int(box[2] * width) - 1, int(box[3] * h) - 1), (0, 255, 255), 1)
        cells.append(cell)
    cols = max(1, MAX_W // width)
    if pairs and cols > 1:
        cols -= cols % 2
    cols = min(cols, len(cells))
    per = cols * max(1, MAX_H // cells[0].shape[0])
    out = []
    for k in range(0, len(cells), per):
        part = cells[k:k + per]
        while len(part) % cols:
            part.append(np.zeros_like(part[0]))
        out.append(np.vstack([np.hstack(part[i:i + cols]) for i in range(0, len(part), cols)]))
    return out


def loudness(video):
    r = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", str(video), "-af", "ebur128=peak=true", "-f", "null", "-"],
                       capture_output=True, text=True)
    tail = r.stderr[r.stderr.rfind("Summary:"):]
    i = re.search(r"I:\s+(-?[\d.]+) LUFS", tail)
    lra = re.search(r"LRA:\s+(-?[\d.]+) LU", tail)
    tp = re.search(r"Peak:\s+(-?[\d.]+) dBFS", tail)
    return (i.group(1) if i else "?", lra.group(1) if lra else "?", tp.group(1) if tp else "?")


def spread(first, last, n):
    """n frame numbers evenly spaced from first to last, both included."""
    if last <= first:
        return [first]
    return sorted(set(int(round(first + k * (last - first) / (n - 1))) for k in range(n)))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--video", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--text-at", default="", help="comma-separated seconds of frames with on-screen text")
    ap.add_argument("--moments", help="JSON file of extra strips and stills (see the top of this file)")
    ap.add_argument("--notes", help="text file appended to facts.md")
    ap.add_argument("--phone-width", type=int, default=390, help="width of the screen the video will be watched on, px")
    ap.add_argument("--safe-area", help="W:H of the centred area everything important must sit in, e.g. 4:5 for a feed crop; outlined on the phone-width frames")
    ap.add_argument("--cut-floor", type=float, default=0.04, help="smallest frame-to-frame change counted as a hard cut (0..1)")
    a = ap.parse_args()
    video, out = Path(a.video), Path(a.out)
    out.mkdir(parents=True, exist_ok=True)

    pr = subprocess.run(["ffprobe", "-v", "error", "-show_entries",
                         "format=duration,size:stream=codec_type,codec_name,width,height,r_frame_rate,pix_fmt,channels,sample_rate",
                         "-of", "json", str(video)], capture_output=True, text=True)
    info = json.loads(pr.stdout)
    vid = next(s for s in info["streams"] if s.get("codec_type") == "video")
    num, den = vid["r_frame_rate"].split("/")
    fps = float(num) / float(den)
    has_sound = any(s.get("codec_type") == "audio" for s in info["streams"])

    diffs = scan(video)
    total = len(diffs)
    if not total:
        raise SystemExit(f"no frames could be read from {video}")
    last = total - 1
    cuts = hard_cuts(diffs, a.cut_floor)
    bounds = [0] + cuts + [total]
    shots = [(bounds[i], bounds[i + 1]) for i in range(len(bounds) - 1)]

    def secs(f):
        return f"{f / fps:.1f}s"

    def fr(t):
        return max(0, min(last, int(round(t * fps))))

    step = max(1, int(round(fps / 10)))                      # ten frames to a second of movement
    plan, files = {}, []                                     # name -> (frames, labels, width, crop, pairs)

    ov = spread(0, last, 24)
    plan["01_overview"] = (ov, [secs(f) for f in ov], 300, None, False)
    files.append(("01_overview.jpg", "24 frames spread evenly over the whole video, labelled with their time"))
    op = spread(0, min(last, int(3 * fps)), 20)
    plan["02_first_three_seconds"] = (op, [secs(f) for f in op], 360, None, False)
    files.append(("02_first_three_seconds.jpg", "the first three seconds, 20 frames (the first frame is what a feed shows as the cover)"))
    if cuts:
        shown = [cuts[i] for i in spread(0, len(cuts) - 1, min(12, len(cuts)))]
        cf = [f for c in shown for f in (c - 1, c)]
        cl = [t for c in shown for t in (secs(c - 1) + " before", secs(c) + " after")]
        plan["03_hard_cuts"] = (cf, cl, 300, None, True)
        files.append(("03_hard_cuts.jpg", f"the frame before and the frame after {len(shown)} of the {len(cuts)} hard cuts found, in pairs"))
    for tag, part in (("a", 0.25), ("b", 0.5), ("c", 0.75)):
        mid = int(part * last)
        s0, s1 = next(s for s in shots if s[0] <= mid < s[1])
        start = max(s0, min(mid, s1 - 10 * step))            # keep the second inside one shot where it fits
        mv = [min(last, start + k * step) for k in range(10)]
        plan[f"04_motion_{tag}"] = (mv, [secs(f) for f in mv], 360, None, False)
    files.append(("04_motion_a.jpg, _b.jpg, _c.jpg", "one second of movement a quarter, half and three quarters of the way through, ten frames each"))
    en = spread(max(0, last - int(5 * fps)), last, 10)
    plan["05_ending"] = (en, [secs(f) for f in en], 360, None, False)
    ls = spread(max(0, last - int(fps)), last, 10)
    plan["05b_last_second"] = (ls, [secs(f) for f in ls], 360, None, False)
    files.append(("05_ending.jpg, 05b_last_second.jpg", "the last five seconds and the last second (how the video goes out)"))
    text_at = [float(t) for t in a.text_at.split(",") if t.strip()]
    ph = [fr(t) for t in text_at] or spread(int(0.2 * last), int(0.8 * last), 4)
    plan["06_phone_width"] = (ph, [secs(f) for f in ph], a.phone_width, None, False)
    box = None
    if a.safe_area:
        sw, sh_ = (float(v) for v in a.safe_area.split(":"))
        fw, fh = int(vid["width"]), int(vid["height"])
        bw, bh = min(fw, fh * sw / sh_), min(fh, fw * sh_ / sw)
        box = ((fw - bw) / 2 / fw, (fh - bh) / 2 / fh, (fw + bw) / 2 / fw, (fh + bh) / 2 / fh)
    files.append(("06_phone_width.jpg", f"frames at the width of a phone screen ({a.phone_width} px)"
                  + (", at the times given for on-screen text" if text_at else "; no text times were given, so these are evenly spaced")
                  + (f". The yellow outline is the centred {a.safe_area} area (rows {box[1] * fh:.0f} to {box[3] * fh:.0f}, columns {box[0] * fw:.0f} to {box[2] * fw:.0f} of the full frame)" if box else "")))

    stills = {}
    longest = sorted(sorted(shots, key=lambda s: s[0] - s[1])[:6])
    if len(shots) < 6:
        longest = [(f, f + 1) for f in spread(int(0.08 * last), int(0.92 * last), 6)]
    for s0, s1 in longest:
        f = (s0 + s1) // 2
        stills[f"still_{f / fps:06.1f}s"] = f
    stills["still_first_frame"] = 0
    files.append(("still_*.png", "frames at full size: the first frame, and the middle of the six longest shots (or six evenly spaced frames)"))

    if a.moments:
        for m in json.loads(Path(a.moments).read_text(encoding="utf-8")):
            mf = [fr(t) for t in m["at"]] if "at" in m else spread(fr(m["from"]), fr(m["to"]), m.get("frames", 10))
            if m.get("still"):
                for f in mf:
                    stills[f"still_{m['name']}_{f / fps:06.1f}s"] = f
                files.append((f"still_{m['name']}_*.png", m.get("note", "full-size frames asked for")))
            else:
                plan[f"07_{m['name']}"] = (mf, [secs(f) for f in mf], m.get("width", 360), m.get("crop"), False)
                files.append((f"07_{m['name']}.jpg", m.get("note", "a moment asked for")))

    wanted = [f for v in plan.values() for f in v[0]] + list(stills.values())
    got = grab(video, wanted)
    split = []
    for name, (frames, labels, width, crop, pairs) in plan.items():
        parts = sheets([got[f] for f in frames], labels, width, crop, pairs, box if name == "06_phone_width" else None)
        for k, img in enumerate(parts, start=1):
            cv2.imwrite(str(out / (f"{name}.jpg" if len(parts) == 1 else f"{name}_{k}.jpg")), img, [cv2.IMWRITE_JPEG_QUALITY, 90])
        if len(parts) > 1:
            split.append(f"{name}.jpg is in {len(parts)} parts ({name}_1.jpg to {name}_{len(parts)}.jpg)")
    for name, f in stills.items():
        cv2.imwrite(str(out / f"{name}.png"), got[f])

    def stream(s):
        if s.get("codec_type") == "video":
            return f"{s['codec_name']} {s['width']}x{s['height']} {fps:.2f} fps {s.get('pix_fmt', '')}".strip()
        return f"{s['codec_name']} sound, {s.get('channels', '?')} channels, {s.get('sample_rate', '?')} Hz"

    lens = sorted((s1 - s0) / fps for s0, s1 in shots)
    q0, qn = still_stretch(diffs)
    lines = ["# Facts measured from the file", "",
             f"- File: {video.name}, {total / fps:.1f} s ({total} frames), {int(info['format']['size']) / 1e6:.1f} MB",
             "- Streams: " + "; ".join(stream(s) for s in info["streams"])]
    if has_sound:
        i_lufs, lra, tp = loudness(video)
        lines.append(f"- Sound: integrated loudness {i_lufs} LUFS, loudness range {lra} LU, true peak {tp} dBFS")
    else:
        lines.append("- Sound: none")
    lines.append(f"- Hard cuts found: {len(cuts)}, so {len(shots)} shots; shortest {lens[0]:.1f} s, middle {lens[len(lens) // 2]:.1f} s, longest {lens[-1]:.1f} s. "
                 "Dissolves, wipes and camera moves are not hard cuts and are not counted.")
    lines.append(f"- Longest stretch with almost no change across the frame as a whole: {qn / fps:.1f} s, from {q0 / fps:.1f} s. "
                 "This is a pointer, not a finding: small things can still be moving, and a dark shot changes little. Look at the frames there before calling it a freeze."
                 if qn > 1 else "- The picture never holds still for two frames running")
    lines += ["", "## Shots between hard cuts", "", "| From | To | Length |", "|---|---|---|"]
    for s0, s1 in shots[:80]:
        lines.append(f"| {s0 / fps:.1f} s | {s1 / fps:.1f} s | {(s1 - s0) / fps:.1f} s |")
    if len(shots) > 80:
        lines.append(f"| ... | | {len(shots) - 80} more shots not listed |")
    if a.notes:
        lines += ["", "## Notes from the maker (not measured)", "", Path(a.notes).read_text(encoding="utf-8").strip()]
    lines += ["", "## Files in this folder", ""] + [f"- {n}: {d}" for n, d in files]
    if split:
        lines += ["", "Long strips are split so that every sheet can be read at full size: " + "; ".join(split) + "."]
    lines += ["", "## What this pack cannot show", "",
              "- How the video feels in motion: whether a cut jars, a move drags or a hold is too long. Strips show frames, not playback.",
              "- The sound, beyond its measured levels.",
              "- Anything between the sampled frames."]
    (out / "facts.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"wrote {out}: {len(plan)} strips, {len(stills)} stills, facts.md ({len(cuts)} hard cuts in {total / fps:.1f} s)")


if __name__ == "__main__":
    main()
