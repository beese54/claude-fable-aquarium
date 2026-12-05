"""Evidence pack for judging the short, cut from the rendered files.

  python src/qa/short_evidence.py --version a --out <folder>

Strips of consecutive frames, as in the judging notes of Meng To's
long-video-to-short skill: the first 0.6 s, the turn, cuts, a label change, the
closing card; plus an overview, phone-size frames, the 4:5 file, and facts.md.
"""
import argparse
import sys
from pathlib import Path

SRC = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SRC))
sys.path.insert(0, str(SRC / "comp"))
sys.path.insert(0, str(SRC / "qa"))
import short  # noqa: E402
import evidence as ev  # noqa: E402
import paths  # noqa: E402

import cv2  # noqa: E402
import numpy as np  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--version", required=True)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    sh = short.Short(a.version)
    video = paths.OUTPUT / f"aquarium_dream_short_{a.version}.mp4"
    video45 = paths.OUTPUT / f"aquarium_dream_short_{a.version}_4x5.mp4"
    cap = cv2.VideoCapture(str(video))
    fps, total = sh.fps, min(sh.total, int(cap.get(cv2.CAP_PROP_FRAME_COUNT)) - 1)   # the muxer may drop the last frame to end with the sound
    cap.release()
    sec = lambda j: f"{j / fps:.2f}s"  # noqa: E731
    light = next(s for s in sh.shots if s["id"] in ("light", "rise"))["start"] - 4      # the lamp coming on
    mid_cut = sh.flares[len(sh.flares) // 2]
    plan = {
        "01_overview": (list(range(0, total, 15)), 270, 10),
        "02_first_0.6s": (list(range(0, 20, 2)), 360, 10),
        "03_light_on": ([light + k for k in range(0, 20, 2)], 360, 10),
        "04_first_cut": ([sh.flares[0] + k for k in range(-3, 9)], 300, 12),
        "05_middle_cut": ([mid_cut + k for k in range(-3, 9)], 300, 12),
        "06_last_cut": ([sh.flares[-1] + k for k in range(-3, 9)], 300, 12),
        "07_closing_lines": ([sh.finale_start + k for k in range(30, total - sh.finale_start, 10)][:11], 330, 11),
        "08_phone_size": ([0] + [(t[2] + min(t[3], total)) // 2 for t in sh.texts if t[0] == "say"][1:3] + [mid_cut + 12, total - 1], 390, 5),
    }
    wanted = sorted({j for v in plan.values() for j in v[0] if 0 <= j < total})
    got = ev.grab(video, wanted)
    for name, (js, width, cols) in plan.items():
        js = [j for j in js if j in got]
        cv2.imwrite(str(out / f"{name}.jpg"), ev.sheet([got[j] for j in js], [sec(j) for j in js], width, cols), [cv2.IMWRITE_JPEG_QUALITY, 90])
    g45 = ev.grab(video45, [0, sh.flares[0] + 14, sh.flares[3] + 14, sh.finale_start + 40, total - 1])
    cv2.imwrite(str(out / "09_four_by_five_file.jpg"), ev.sheet(list(g45.values()), [sec(j) for j in g45], 432, 5), [cv2.IMWRITE_JPEG_QUALITY, 90])
    for j in (0, total - 1):
        cv2.imwrite(str(out / f"full_{j:03d}.png"), got[j])

    i_lufs, lra, tp = ev.loudness(video)
    lines = [f"# Facts measured from aquarium_dream_short_{a.version}.mp4", "",
             f"- {total / fps:.1f} s, 1080x1920, {fps} fps, {video.stat().st_size / 1e6:.1f} MB; a 4:5 crop (1080x1350) is delivered beside it",
             f"- Sound: {i_lufs} LUFS integrated, true peak {tp} dBFS. Synthesised: room hush and handling while the tank is empty, the lamp's click, water rushing in, "
             "a soft bell on each change of scape climbing a scale over a held pad, resolving on the last scape. A feed plays it muted first.",
             "", "## Shots", "", "| Starts | Length | What | Enters by |", "|---|---|---|---|"]
    names = sh.cfg["names"]
    for s in sh.shots:
        what = {"intro": "filmed footage of the real tank", "film": "water rises, first scape appears"}.get(s["src"], "scape: " + names.get(s["src"], s["src"]))
        speed = (s["f1"] - s["f0"]) / s["n"]
        if speed > 1.2:
            what += f" (played {speed:.1f}x)"
        how = {"flare": "cut inside a flare of the tank's lamp", "hard": "hard cut", "none": "continuous"}[s["cut"]]
        if s["window"]:
            what += ", framed close" if s["window"][2] > 1.5 else ", framed tight"
        lines.append(f"| {sec(s['start'])} | {s['n'] / fps:.2f} s | {what} | {how} |")
    lines += ["", "## Type on screen", ""]
    for j0, j1, words in sh.text_table():
        lines.append(f"- {sec(j0)} to {sec(min(j1, total))}: {words}")
    x0, y0, x1, y1 = sh.type_box()
    least = 9999                                      # each piece of type against the 4:5 crop as it stands while that piece is on screen
    for kind, payload, j0, j1, *_ in sh.texts:
        inked = np.where(sh.mask(kind, payload).max(axis=1) > 0.05)[0]
        for j in range(j0, min(j1, sh.total)):
            least = min(least, sh.crop_top(j) + 1350 - int(inked.max()), int(inked.min()) - sh.crop_top(j))
    lines += ["", f"All type falls inside x {x0} to {x1}, y {y0} to {y1} of the 1080x1920 frame. The 4:5 file is a crop of rows {sh.cfg['crop45_top']} to {sh.cfg['crop45_top'] + 1350}, "
              f"rising by {sh.cfg['crop45_top'] - sh.cfg.get('crop45_top_end', sh.cfg['crop45_top'])} px as the camera pulls back at the end; measured frame by frame, no type is ever closer than {least} px to that crop's top or bottom edge. "
              "In the 9:16 file the rows below the type are left clear on purpose: a full-screen player puts its own caption and buttons there.",
              "", "## Files", "",
              "- 01_overview.jpg: every 15th frame of the whole short",
              "- 02_first_0.6s.jpg: the first 20 frames, every 2nd (frame 0 is the cover)",
              "- 03_light_on.jpg: the lamp being switched on, every 2nd frame",
              "- 04_first_cut.jpg, 05_middle_cut.jpg, 06_last_cut.jpg: twelve consecutive frames around three changes of scape",
              "- 07_closing_lines.jpg: the closing lines arriving, every 6th frame",
              "- 08_phone_size.jpg: five frames at the width of a phone screen (390 px)",
              "- 09_four_by_five_file.jpg: five frames of the 4:5 file",
              "- full_000.png and the last frame at full size"]
    (out / "facts.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"wrote {out}")


if __name__ == "__main__":
    main()
