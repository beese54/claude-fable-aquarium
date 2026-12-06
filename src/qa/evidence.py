"""Evidence pack for scoring the film: everything a judge looks at, cut from the
rendered file (never from the project), so a score is about what a viewer gets.

  python src/qa/evidence.py --video output/aquarium_dream.mp4 --out <folder>

Writes frame strips at phone size, full-size stills, and facts.md (container,
shot lengths, loudness). Moments are named in the timeline's own frame numbers
and mapped to the file's frames, so the same pack can be made after the opening
is re-timed.
"""
import argparse
import json
import re
import subprocess
import sys
from pathlib import Path

import cv2
import numpy as np

SRC = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SRC))
import paths  # noqa: E402
import timeline  # noqa: E402

out_frame = getattr(timeline, "out_frame", lambda n: n)      # timeline frame -> frame of the file
TANK = (40, 330, 1040, 1300)                                  # x0, y0, x1, y1 of the tank in the frame


def grab(video, wanted):
    """{file frame: BGR image} for the wanted frames, read in one pass."""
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


def sheet(frames, labels, width, cols, crop=None):
    cells = []
    for f, t in zip(frames, labels):
        if crop:
            f = f[crop[1]:crop[3], crop[0]:crop[2]]
        h = int(round(f.shape[0] * width / f.shape[1]))
        cells.append(label(cv2.resize(f, (width, h), interpolation=cv2.INTER_AREA), t))
    while len(cells) % cols:
        cells.append(np.zeros_like(cells[0]))
    rows = [np.hstack(cells[i:i + cols]) for i in range(0, len(cells), cols)]
    return np.vstack(rows)


def loudness(video):
    r = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", str(video), "-af", "ebur128=peak=true", "-f", "null", "-"],
                       capture_output=True, text=True)
    tail = r.stderr[r.stderr.rfind("Summary:"):]
    i = re.search(r"I:\s+(-?[\d.]+) LUFS", tail)
    lra = re.search(r"LRA:\s+(-?[\d.]+) LU", tail)
    tp = re.search(r"Peak:\s+(-?[\d.]+) dBFS", tail)
    return (i.group(1) if i else "?", lra.group(1) if lra else "?", tp.group(1) if tp else "?")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--video", required=True)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    tl = paths.timeline()
    fps = tl["fps"]
    segs = tl["segments"]
    scapes = [s for s in segs if s["kind"] == "scape"]
    by_id = {s["id"]: s for s in segs}
    cap = cv2.VideoCapture(a.video)
    total = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    cap.release()

    plan = {}                                               # name -> (file frames, labels, width, cols, crop)

    def secs(f):
        return f"{f / fps:.1f}s"

    ov = [int(round(i * (total - 1) / 23)) for i in range(24)]
    plan["01_overview"] = (ov, [secs(f) for f in ov], 300, 6, None)
    first_scape = out_frame(by_id["01_iwagumi"]["start"] + 20)
    op = [int(round(i * first_scape / 19)) for i in range(20)]
    plan["02_opening"] = (op, [secs(f) for f in op], 360, 10, None)
    aw = by_id["awakening"]
    wa = [out_frame(aw["rise"][0] - 16 + 4 * k) for k in range(10)]
    plan["02b_water_arrives"] = (wa, [secs(f) for f in wa], 360, 10, None)
    t = by_id["t_04"]
    di = [out_frame(t["start"] + k) for k in range(0, 60, 6)]
    plan["03_dissolve"] = (di, [secs(f) for f in di], 360, 10, None)
    for name, sid in (("04_fish_mountain", "06_mountain"), ("05_fish_jungle", "07_jungle")):
        s0 = by_id[sid]["start"] + 45
        fr = [out_frame(s0 + k) for k in range(0, 30, 3)]
        plan[name] = (fr, [secs(f) for f in fr], 360, 10, TANK)
    o = by_id["outro"]
    ou = [min(total - 1, out_frame(o["start"] - 30 + k)) for k in range(0, 150, 15)]
    plan["06_ending"] = (ou, [secs(f) for f in ou], 360, 10, None)
    last = [total - 1 - k for k in range(36, -1, -4)]
    plan["06b_last_second"] = (last, [secs(f) for f in last], 360, 10, None)
    ten = [out_frame(s["start"] + 50) for s in scapes]
    plan["07_all_ten"] = (ten, [s["id"] for s in scapes], 432, 5, None)
    caps = timeline.captions_out()
    pick = [caps[0], caps[len(caps) // 2], caps[-2], caps[-1]]
    cf = [out_frame(int(c["start"] + 0.6 * (c["end"] - c["start"]))) for c in pick]
    plan["08_captions_phone_size"] = (cf, [secs(f) for f in cf], 390, 4, None)
    full = {s: out_frame(by_id[s]["start"] + 50) for s in ("01_iwagumi", "02_dutch", "03_forest", "04_blackwater", "10_lotus", "05_floating")}
    shots = timeline.edit()
    zooms = lambda x: (x["window"][2], (x["window_to"] or x["window"])[2])  # noqa: E731

    def excursion(i):
        """Frames from shot i (which leaves the whole tank) to the end of the pull-back that returns to it."""
        k = i
        while k + 1 < len(shots) and shots[k]["window"] and zooms(shots[k])[1] > 1.0:
            k += 1
        last = shots[k] if shots[k]["window"] else shots[k - 1]
        return last["o0"] + last["n"]

    cuts_in = [i for i, x in enumerate(shots) if x["window"] and zooms(x)[0] > 1.0 and not shots[i - 1]["window"]]
    pushes = [i for i, x in enumerate(shots) if x["window"] and zooms(x)[0] == 1.0]
    pulls = {x["o0"]: x for x in shots if x["window"] and zooms(x)[1] == 1.0}
    if pushes:
        c = shots[pushes[0]]                                                 # a slow push-in, its hold, and the pull-back
        n = excursion(pushes[0]) - c["o0"] + 6
        fr = [c["o0"] - 3 + round(k * (n - 1) / 13) for k in range(14)]
        plan["09_push_in_and_pull_back"] = (fr, [secs(f) for f in fr], 300, 14, None)
    if len(cuts_in) > 1:
        c = shots[cuts_in[1]]                                                # a cut into a closer framing, then the way back out
        back = pulls.get(c["o0"] + c["n"])
        fr = [c["o0"] - 2, c["o0"] - 1, c["o0"], c["o0"] + 1]
        if back:
            fr += [back["o0"] - 6 + round(k * (back["n"] + 9) / 9) for k in range(10)]
        plan["10_cut_in_and_way_back"] = (fr, [secs(f) for f in fr], 300, 14, None)
    for i in (cuts_in[2:] + pushes[1:])[:4]:
        x = shots[i + 1] if zooms(shots[i])[0] == 1.0 else shots[i]          # after a push-in, its hold
        full["close_" + x["id"].replace("close_", "")] = x["o0"] + x["n"] // 2

    wanted = [f for v in plan.values() for f in v[0]] + list(full.values())
    got = grab(a.video, wanted)
    for name, (frames, labels, width, cols, crop) in plan.items():
        cv2.imwrite(str(out / f"{name}.jpg"), sheet([got[f] for f in frames], labels, width, cols, crop), [cv2.IMWRITE_JPEG_QUALITY, 90])
    for sid, f in full.items():
        cv2.imwrite(str(out / f"still_{sid}.png"), got[f])

    pr = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration,size:stream=codec_name,width,height,r_frame_rate,pix_fmt",
                         "-of", "json", a.video], capture_output=True, text=True)
    info = json.loads(pr.stdout)
    i_lufs, lra, tp = loudness(a.video)
    lines = ["# Facts measured from the file", "",
             f"- File: {Path(a.video).name}, {float(info['format']['duration']):.1f} s, {int(info['format']['size']) / 1e6:.1f} MB",
             "- Streams: " + "; ".join((f"{s['codec_name']} {s['width']}x{s['height']} {s.get('r_frame_rate', '')}" if s.get("width") else f"{s['codec_name']} sound") for s in info["streams"]),
             f"- Sound: integrated loudness {i_lufs} LUFS, loudness range {lra} LU, true peak {tp} dBFS. Synthesised: room tone, handling and a lamp click in the opening, water pouring in, an underwater bed, a soft pad, bubbles, a swell on each change of scape. No music with a beat, no voice.",
             "", "## What is on screen, in order", "", "| From | To | Length | What |", "|---|---|---|---|"]
    seg_at = lambda n: next((x for x in segs if x["start"] <= n < x["end"]), segs[-1])  # noqa: E731
    for x in timeline.edit():
        a, b = seg_at(x["from"]), seg_at(x["to"] - 1)
        def name(g):
            return {"footage": "filmed opening", "plate": "held frame of the lit empty tank", "outro": "last scape, closing lines"}.get(g["kind"]) or                 ("water rises, first scape appears" if "rise" in g else f"change to {g['to']}" if g["kind"] == "transition" else f"scape {g['id']}")
        parts = []
        for g in segs:
            if g["end"] > x["from"] and g["start"] < x["to"] and name(g) not in parts:
                parts.append(name(g))
        what = "; then ".join(parts)
        if x["speed"] != 1:
            what += f" (played {x['speed']}x)"
        if x["window"]:
            z0, z1 = x["window"][2], (x["window_to"] or x["window"])[2]
            what += (f" (the camera eases in from the whole tank to {z1:.2g}x)" if z0 == 1.0 else
                     f" (the camera eases back out from {z0:.2g}x to the whole tank)" if z1 == 1.0 else
                     f" (closer framing, {z0:.2g}x, held after the push-in)" if x["window_to"] is None else
                     f" (closer framing, {z0:.2g}x, entered by a cut, drifting)")
        lines.append(f"| {x['o0'] / fps:.1f} s | {(x['o0'] + x['n']) / fps:.1f} s | {x['n'] / fps:.1f} s | {what} |")
    lines += ["", "## Captions (text as drawn, with the time each is on screen)", ""]
    for c in timeline.captions_out():
        lines.append(f"- {c['start'] / fps:.1f} to {c['end'] / fps:.1f} s: {c['text']}")
    lines += ["", "## Files in this folder", "",
              "- 01_overview.jpg: 24 frames spread evenly over the whole film, labelled with their time",
              "- 02_opening.jpg: 20 frames from the first frame to the first scape",
              "- 02b_water_arrives.jpg: the second before the water starts to rise, every 4th frame (the lamp swells; the clamp and cable leave the tank inside that swell)",
              "- 03_dissolve.jpg: one change of scape, every 6th frame",
              "- 04_fish_mountain.jpg, 05_fish_jungle.jpg: one second of fish movement, every 3rd frame, cropped to the tank",
              "- 06_ending.jpg: the last five seconds, every 15th frame",
              "- 06b_last_second.jpg: the last 37 frames, every 4th (how the film goes out)",
              "- 07_all_ten.jpg: one frame from each of the ten scapes, in film order",
              "- 08_captions_phone_size.jpg: four caption frames scaled to the width of a phone screen (390 px)",
              "- 09_push_in_and_pull_back.jpg: a slow push-in, the hold at its closest, and the pull-back, 14 frames evenly spaced",
              "- 10_cut_in_and_way_back.jpg: the two frames either side of a cut into a closer framing, then the way back out to the whole tank, evenly spaced",
              "- still_*.png: frames at full size (1080x1920); still_close_* are closer framings"]
    (out / "facts.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"wrote {out}")


if __name__ == "__main__":
    main()
