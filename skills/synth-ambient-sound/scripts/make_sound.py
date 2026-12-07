"""Redo a film's soundtrack from its edit list with one command.

  python make_sound.py                                   # edit.json + film_silent.mp4 -> film.mp4
  python make_sound.py --edit edit.json --video film_silent.mp4 --out film.mp4
  python make_sound.py --edit example_edit.json --no-video    # the track and its picture only

This is a template: copy it and ambient.py next to the film, then change the
two tables below to say what each shot and each moment should sound like. After
that, whoever changes the cut runs this file again and every sound is back on
its picture. It writes cues.json (the cue sheet it derived), track.wav,
track.png and, unless --no-video, the video with the track on it.

THE EDIT LIST it reads (JSON):

  {"fps": 30, "total_frames": 600,
   "shots":   [{"id": "desk", "first": 0, "last": 119}, ...],     first and last frame of each shot, both inclusive
   "moments": [{"frame": 45, "id": "tap"}, ...]}                  single things seen on screen

If your edit list has another shape, change read_edit() to return the same
three things. Shots are matched to SHOTS by "id"; a shot or moment with no entry
gets no sound and is named in a NOTE, so a renamed shot is noticed.
"""
import argparse
import json
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent

# What each shot sounds like. A shot is either a held atmosphere (a "section":
# any of bed, pad, bubbles) or a passing sound across its length (an "event":
# swell, whoosh, flurry), usually a transition. Shots that are events leave the
# gap in which the sections either side cross over.
SHOTS = {
    "desk":     {"section": {"bed": {"kind": "room", "db": -50, "hum_hz": 50, "hum_db": -63}}},
    "fill":     {"events": [{"kind": "swell", "db": -22}]},
    "shallows": {"section": {"bed": {"kind": "water", "db": -25, "cut": 1300, "fizz": 0.3},
                             "pad": {"root": 146.83, "ratios": [1, 1.5, 2], "cut": 900, "db": -35},
                             "bubbles": {"rate": 2.0, "radius_mm": [0.8, 2.0], "cut": 4500}}},
    "dive":     {"events": [{"kind": "whoosh", "db": -25}, {"kind": "flurry", "count": 40}]},
    "deep":     {"section": {"bed": {"kind": "water", "db": -25, "cut": 450, "fizz": 0.1},
                             "pad": {"root": 110.0, "ratios": [1, 1.5, 2, 3], "cut": 600, "db": -35},
                             "bubbles": {"rate": 1.0, "radius_mm": [1.5, 4.0], "cut": 2500}}},
}

# What each moment sounds like: one or more events at its frame. "offset" is in
# frames, for a sound that follows the moment (a shimmer after a switch).
MOMENTS = {
    "tap":    [{"kind": "tap", "db": -27}],
    "switch": [{"kind": "click", "db": -24},
               {"kind": "shimmer", "duration": 3.0, "root": 146.83, "db": -38, "offset": 1}],
}

SETTINGS = {"target_lufs": -16, "ceiling_dbtp": -1.5, "fade_out": 2.0, "seed": 2}


def read_edit(path):
    """(fps, total frames, shots as (id, first, last), moments as (id, frame))."""
    e = json.loads(Path(path).read_text(encoding="utf-8-sig"))
    shots = [(s["id"], int(s["first"]), int(s["last"])) for s in e["shots"]]
    moments = [(m["id"], int(m["frame"])) for m in e.get("moments", [])]
    return e["fps"], int(e["total_frames"]), shots, moments


def cue_sheet(fps, total, shots, moments):
    cues = {"fps": fps, "frames": total, "times": "frames", **SETTINGS, "sections": [], "events": []}
    for sid, first, last in shots:
        rule = SHOTS.get(sid)
        if rule is None:
            print(f"NOTE: shot '{sid}' has no entry in SHOTS and gets no sound", flush=True)
            continue
        if "section" in rule:
            cues["sections"].append({"id": sid, "start": first, "end": last + 1, **rule["section"]})    # end = the frame after the last
        for ev in rule.get("events", []):
            cues["events"].append({"at": first, "end": last + 1, **ev})
    for mid, frame in moments:
        rule = MOMENTS.get(mid)
        if rule is None:
            print(f"NOTE: moment '{mid}' at frame {frame} has no entry in MOMENTS and gets no sound", flush=True)
            continue
        for ev in rule:
            ev = dict(ev)
            cues["events"].append({"at": frame + ev.pop("offset", 0), **ev})
    return cues


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--edit", default="edit.json")
    ap.add_argument("--video", default="film_silent.mp4")
    ap.add_argument("--out", default="film.mp4")
    ap.add_argument("--no-video", action="store_true", help="make the track and its picture only")
    a = ap.parse_args()
    folder = Path(a.edit).resolve().parent
    cues = cue_sheet(*read_edit(a.edit))
    (folder / "cues.json").write_text(json.dumps(cues, indent=1) + "\n", encoding="utf-8")
    print(f"wrote {folder / 'cues.json'}: {len(cues['sections'])} sections, {len(cues['events'])} events", flush=True)
    tool = [sys.executable, str(HERE / "ambient.py")]
    if subprocess.call(tool + ["render", str(folder / "cues.json"), str(folder / "track.wav"), "--png", str(folder / "track.png")]):
        sys.exit("the track has problems (listed above); nothing was put on the video")
    if a.no_video:
        return
    if subprocess.call(tool + ["mux", a.video, str(folder / "track.wav"), a.out]):
        sys.exit("the track could not be put on the video (see the message above)")
    subprocess.call(tool + ["measure", a.out])       # the sound as it is in the finished file, after encoding


if __name__ == "__main__":
    main()
