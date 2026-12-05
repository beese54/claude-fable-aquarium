"""Checks on the short's rendered files. Each can fail.

  python src/qa/short_checks.py            # both versions, 9:16 and 4:5

S1 container   H.264 yuv420p, 1080x1920 (or 1080x1350), 30 fps, 10 to 20 s, AAC stereo 48 kHz, moov first, under 28 MB
S2 designs     all ten scapes, each named and on screen for at least 0.9 s
S3 cover       frame 0 already carries its headline
S4 type        every piece of type sits inside the safe area and at least 60 px above the bottom of the 4:5 crop
S5 sound       integrated loudness -15 to -13 LUFS, true peak at or below -1 dBFS
"""
import re
import sys
from pathlib import Path

SRC = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(SRC), str(SRC / "comp"), str(SRC / "qa")]
import short  # noqa: E402
import checks  # noqa: E402
import paths  # noqa: E402

import cv2  # noqa: E402
import numpy as np  # noqa: E402

MAX_BYTES = 28_000_000
MIN_SCAPE_FRAMES = 27
MARGIN_45 = 60
LUFS = (-15.0, -13.0)
PEAK_MAX = -1.0


def container(path, h):
    ctx = checks.Ctx(video=path)
    info = checks.ffprobe(ctx, path)
    v = next(s for s in info["streams"] if s.get("codec_type") == "video")
    a = [s for s in info["streams"] if s.get("codec_type") == "audio"]
    dur = float(info["format"]["duration"])
    atoms = checks.top_level_atoms(path)
    bad = []
    if v.get("codec_name") != "h264" or v.get("pix_fmt") != "yuv420p":
        bad.append(f"{v.get('codec_name')} {v.get('pix_fmt')}")
    if (v.get("width"), v.get("height")) != (1080, h):
        bad.append(f"{v.get('width')}x{v.get('height')}")
    if v.get("avg_frame_rate") != "30/1":
        bad.append(f"rate {v.get('avg_frame_rate')}")
    if not 10.0 <= dur <= 20.0:
        bad.append(f"{dur:.2f} s")
    if not a or a[0].get("codec_name") != "aac" or a[0].get("channels") != 2 or str(a[0].get("sample_rate")) != "48000":
        bad.append("audio not AAC stereo 48 kHz")
    if not ("moov" in atoms and "mdat" in atoms and atoms.index("moov") < atoms.index("mdat")):
        bad.append("moov not first")
    if path.stat().st_size >= MAX_BYTES:
        bad.append(f"{path.stat().st_size / 1e6:.1f} MB")
    return not bad, f"1080x{h} {dur:.2f}s {path.stat().st_size / 1e6:.1f}MB", "; ".join(bad)


def sound(path):
    rc, out, err = checks.run_cmd(["ffmpeg", "-hide_banner", "-nostats", "-nostdin", "-i", str(path), "-map", "0:a:0",
                                   "-af", "ebur128=peak=true:framelog=verbose", "-f", "null", "-"])
    lufs = float(re.findall(r"\bI:\s+(-?[\d.]+) LUFS", err)[-1])
    peak = float(re.findall(r"Peak:\s+(-?[\d.]+) dBFS", err)[-1])
    ok = LUFS[0] <= lufs <= LUFS[1] and peak <= PEAK_MAX
    return ok, f"{lufs:.1f} LUFS, peak {peak:+.1f} dBFS", "" if ok else "outside the range"


def main():
    rows, failed = [], 0
    for version in sorted(short.cfg()["versions"]):
        sh = short.Short(version)
        wide = paths.OUTPUT / f"aquarium_dream_short_{version}.mp4"
        tall = paths.OUTPUT / f"aquarium_dream_short_{version}_4x5.mp4"
        for path, h in ((wide, 1920), (tall, 1350)):
            rows.append((f"S1 container {path.name}",) + container(path, h))
        seen = {}
        for s in sh.shots:
            if s["label"]:
                seen[s["src"]] = seen.get(s["src"], 0) + s["n"]
        names = {t[1][0] for t in sh.texts if t[0] == "name"}
        brief = [k for k in checks.SCAPES if seen.get(k, 0) < MIN_SCAPE_FRAMES]
        unnamed = [k for k in checks.SCAPES if sh.cfg["names"][k] not in names]
        ok = not brief and not unnamed
        rows.append((f"S2 designs {version}", ok, f"{len(seen)} scapes, shortest {min(seen.values())} frames",
                     "; ".join(([f"brief or missing: {brief}"] if brief else []) + ([f"not named: {unnamed}"] if unnamed else []))))
        cap = cv2.VideoCapture(str(wide))
        okf, first = cap.read()
        cap.release()
        a0 = sh.type_alpha(0)
        ink = float(a0.sum())
        # light type: where the mask is, the rendered frame must be bright
        lit = float(cv2.cvtColor(first, cv2.COLOR_BGR2GRAY)[a0 > 0.9].mean()) if okf and ink > 0 else 0.0
        ok = ink > 5000 and lit > 200
        rows.append((f"S3 cover {version}", ok, f"headline covers {int(ink)} px on frame 0, drawn at brightness {lit:.0f}", "" if ok else "no headline on the first frame"))
        x0, y0, x1, y1 = sh.type_box()
        sx, sy = sh.cfg["safe"]["x"], sh.cfg["safe"]["y"]
        # each piece of type against the 4:5 crop as it stands while that piece is on screen
        least = 9999
        for kind, payload, j0, j1, *_ in sh.texts:
            rows_inked = np.where(sh.mask(kind, payload).max(axis=1) > 0.05)[0]
            for j in range(j0, min(j1, sh.total)):
                top = sh.crop_top(j)
                least = min(least, top + 1350 - int(rows_inked.max()), int(rows_inked.min()) - top)
        ok = sx[0] <= x0 and x1 <= sx[1] and sy[0] <= y0 and y1 <= sy[1] and least >= MARGIN_45
        rows.append((f"S4 type {version}", ok, f"type x {x0}-{x1}, y {y0}-{y1}; never closer than {least} px to the 4:5 crop's edge",
                     "" if ok else f"outside safe {sx} {sy} or under {MARGIN_45} px from the 4:5 edge"))
        rows.append((f"S5 sound {version}",) + sound(wide))
    for name, ok, value, reason in rows:
        failed += not ok
        print(f"{'PASS' if ok else 'FAIL'}  {name:44s} {value}" + (f"   <- {reason}" if reason else ""))
    print(f"{len(rows) - failed}/{len(rows)} pass")
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
