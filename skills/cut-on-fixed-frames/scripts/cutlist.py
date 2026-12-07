"""An edit list over fixed frame numbers: the film as shown is a cut of frames
that keep their numbers, so an edit never forces a re-render.

As a module:

    from cutlist import Cut, crop_zoom
    cut = Cut.load("timeline.json")
    for j in range(cut.total):                 # j: frame of the film as shown
        shot, n = cut.src_at(j)                # n: the source frame to show
        img = load_source_frame(n)             # your own loader
        w = cut.window_at(j)                   # None, or (centre x, centre y, zoom)
        if w:
            img = crop_zoom(img, w, cut.size)  # img may be larger than the film

As a tool:

    python cutlist.py show     timeline.json
    python cutlist.py validate timeline.json [--size 1080x1920] [--strict]
    python cutlist.py map      timeline.json --out 1234     (or --src 2100)
    python cutlist.py diff     old.json new.json
    python cutlist.py pieces   timeline.json --frames 210
    python cutlist.py selftest

The file is JSON:

    {"fps": 30, "total_frames": 3450, "size": [1080, 1920],
     "edit": [
       {"id": "wide_a",  "from": 556, "to": 760},
       {"id": "hands",   "from": 128, "to": 318, "speed": 3},
       {"id": "close_a", "from": 820, "to": 880, "window": [490, 840, 1.5], "window_to": [540, 840, 1.5], "ease": "out"},
       {"id": "pull_a",  "from": 880, "to": 920, "window": [540, 840, 1.5], "window_to": [540, 960, 1.0], "ease": true}],
     "captions": [{"text": "...", "at": ["wide_a", 44], "for": 150}]}

Optional: "render_scale": 2 (the source frames are twice the film's size, so
a framing up to 2x enlarges nothing) and "available": [[606, 967], ...] (the
source frames that exist; a cut that asks for any other frame is an error).

"from" is the first source frame of a shot and "to" is one past its last.
"window" is a closer framing, (centre x, centre y, zoom) in film pixels;
"window_to" makes it a move; "ease": true starts and settles gently, "out"
only settles. Other keys in the file are ignored, so a larger project file
can carry the edit list.
"""
import argparse
import json
import sys
from pathlib import Path


def _smooth(x):
    x = min(1.0, max(0.0, x))
    return x * x * (3 - 2 * x)


class Cut:
    """The film as shown, for one edit list (a dict as read from the JSON file)."""

    def __init__(self, tl, size=None):
        self.tl = tl
        self.fps = tl.get("fps", 30)
        self.size = tuple(size or tl.get("size") or ()) or None
        self.render_scale = tl.get("render_scale")
        self.available = tl.get("available")
        shots = tl.get("edit") or [{"id": "all", "from": 0, "to": tl["total_frames"]}]
        self.shots, o = [], 0
        for s in shots:
            d = dict(s)
            d.setdefault("speed", 1)
            d.setdefault("window", None)
            d.setdefault("window_to", None)
            d["n"] = -(-(d["to"] - d["from"]) // d["speed"])       # frames on screen
            d["o0"] = o                                             # first frame on screen
            o += d["n"]
            self.shots.append(d)
        self.total = o

    @classmethod
    def load(cls, path, size=None):
        return cls(json.loads(Path(path).read_text(encoding="utf-8-sig")), size)

    def src_at(self, j):
        """(shot, source frame) shown at output frame j."""
        for s in self.shots:
            if s["o0"] <= j < s["o0"] + s["n"]:
                return s, s["from"] + (j - s["o0"]) * s["speed"]
        raise ValueError(f"output frame {j} is outside the film")

    def window_at(self, j):
        """The closer framing at output frame j as (centre x, centre y, zoom), or None for the full frame."""
        s, _ = self.src_at(j)
        if not s["window"]:
            return None
        u = (j - s["o0"]) / max(1, s["n"] - 1)
        if s.get("ease") == "out":                 # a drift that comes to rest, so a pull-back after it starts from stillness
            u = 1 - (1 - u) ** 2
        elif s.get("ease"):                        # a push-in or a pull-back: starts and settles gently
            u = _smooth(u)
        w0, w1 = s["window"], s["window_to"] or s["window"]
        return tuple(a + (b - a) * u for a, b in zip(w0, w1))

    def out_frame(self, n):
        """The output frame at which source frame n is first shown; if n was cut out, the next frame shown after it."""
        for s in self.shots:
            if n < s["from"]:
                return s["o0"]
            if n < s["to"]:
                return s["o0"] + (n - s["from"]) // s["speed"]
        return self.total

    def captions(self):
        """Captions with start and end in output frames. A caption is placed by
        "at": [shot id, frames into the shot] and "for": frames, so it moves with its shot when the cut changes;
        or by source frames in "start"/"end"."""
        by_id = {s["id"]: s for s in self.shots}
        out = []
        for c in self.tl.get("captions", []):
            d = dict(c)
            if "at" in c:
                d["start"] = by_id[c["at"][0]]["o0"] + c["at"][1]
                d["end"] = d["start"] + c["for"]
            else:
                d["start"], d["end"] = self.out_frame(c["start"]), self.out_frame(c["end"])
            out.append(d)
        return out


def window_rect(window, size):
    """(x0, y0, w, h) in film pixels of a closer framing, kept inside the frame."""
    W, H = size
    cx, cy, z = window
    w, h = W / z, H / z
    return min(max(cx - w / 2, 0.0), W - w), min(max(cy - h / 2, 0.0), H - h), w, h


def crop_zoom(img, window, size):
    """Cut the closer framing out of img and bring it to the film's size. img may be
    larger than the film (rendered with margin): a 2x render gives a 2x close-up with
    nothing enlarged. At zoom 1.0 the result is the whole frame."""
    import cv2
    import numpy as np
    W, H = size
    scale = img.shape[1] / W
    x0, y0, w, h = window_rect(window, size)
    if w * scale >= W:                             # as many source pixels as output pixels, or more: average, do not sample
        xa, ya = int(round(x0 * scale)), int(round(y0 * scale))
        xb, yb = int(round((x0 + w) * scale)), int(round((y0 + h) * scale))
        part = img[ya:yb, xa:xb]
        return part.copy() if part.shape[:2] == (H, W) else cv2.resize(part, (W, H), interpolation=cv2.INTER_AREA)
    M = np.array([[w * scale / W, 0, x0 * scale + (w * scale / W - 1) / 2],
                  [0, h * scale / H, y0 * scale + (h * scale / H - 1) / 2]], np.float32)
    return cv2.warpAffine(img, M, (W, H), flags=cv2.INTER_CUBIC | cv2.WARP_INVERSE_MAP, borderMode=cv2.BORDER_REPLICATE)


# --- reading a cut ---------------------------------------------------------------

def _ends(s):
    """(framing at the shot's first frame, framing at its last), None for the whole frame."""
    if not s["window"]:
        return None, None
    return tuple(s["window"]), tuple(s["window_to"] or s["window"])


def _close(w):
    return w is not None and w[2] > 1.0 + 1e-9


def _same(a, b):
    return a is not None and b is not None and abs(a[0] - b[0]) < 0.5 and abs(a[1] - b[1]) < 0.5 and abs(a[2] - b[2]) < 0.005


def kind(s):
    a, b = _ends(s)
    if a is None:
        return "whole frame"
    if not _close(a) and _close(b):
        return f"push-in to {b[2]:.3g}x"
    if _close(a) and not _close(b):
        return f"pull-back from {a[2]:.3g}x"
    if not _close(a):
        return "whole frame (given as a window)"
    return f"close, {a[2]:.3g}x, " + ("held" if _same(a, b) else "drifting" if abs(a[2] - b[2]) < 0.005 else f"moving to {b[2]:.3g}x")


def excursions(cut):
    """Runs of shots away from the whole frame, as (first shot index, last shot index)."""
    out, start = [], None
    for i, s in enumerate(cut.shots):
        away = s["window"] is not None and (_close(_ends(s)[0]) or _close(_ends(s)[1]))
        if away and start is None:
            start = i
        if not away and start is not None:
            out.append((start, i - 1))
            start = None
    if start is not None:
        out.append((start, len(cut.shots) - 1))
    return out


def validate(cut, min_rest=3.0, max_moves_per_min=5.0, caption_max_zoom=1.2, min_look=2.5, min_pull=0.75):
    """(errors, warnings, notes). Errors will look broken on screen; warnings are judgement."""
    err, warn, note = [], [], []
    fps, sh = cut.fps, cut.shots
    t = lambda f: f"{f / fps:.1f} s"  # noqa: E731
    ids = [s["id"] for s in sh]
    for i in set(x for x in ids if ids.count(x) > 1):
        err.append(f"shot id '{i}' is used more than once")
    total_src = cut.tl.get("total_frames")
    for s in sh:
        if s["to"] <= s["from"]:
            err.append(f"{s['id']}: 'to' ({s['to']}) is not after 'from' ({s['from']})")
        if not isinstance(s["speed"], int) or s["speed"] < 1:
            err.append(f"{s['id']}: speed must be a whole number, 1 or more")
        if total_src and (s["from"] < 0 or s["to"] > total_src):
            err.append(f"{s['id']}: frames {s['from']}-{s['to']} are outside the source (0-{total_src})")
        for w in _ends(s):
            if w is None:
                continue
            if w[2] < 1.0 - 1e-9:
                err.append(f"{s['id']}: zoom {w[2]} is below 1.0; there is no picture outside the frame")
            if cut.size:
                W, H = cut.size
                if not _close(w) and (abs(w[0] - W / 2) > 0.01 or abs(w[1] - H / 2) > 0.01):
                    err.append(f"{s['id']}: a framing at zoom 1.0 must be centred on ({W / 2:g}, {H / 2:g}) so that it is the whole frame exactly; it is at ({w[0]:g}, {w[1]:g})")
                x0, y0, ww, hh = w[0] - W / (2 * w[2]), w[1] - H / (2 * w[2]), W / w[2], H / w[2]
                if x0 < -0.5 or y0 < -0.5 or x0 + ww > W + 0.5 or y0 + hh > H + 0.5:
                    near = (min(max(w[0], ww / 2), W - ww / 2), min(max(w[1], hh / 2), H - hh / 2))
                    warn.append(f"{s['id']}: the framing {tuple(round(v, 3) for v in w)} reaches outside the frame and will be held at its edge, so a drift there stalls. "
                                f"The nearest centre that fits at {w[2]:.3g}x is ({near[0]:g}, {near[1]:g})")
            if cut.render_scale and w[2] > cut.render_scale + 1e-9:
                warn.append(f"{s['id']}: {w[2]:.3g}x is closer than the source allows (rendered at {cut.render_scale:g}x the film's size), so the picture is enlarged and will look soft")
        if cut.available:
            lost = [f for f in range(s["from"], s["to"], s["speed"]) if not any(a0 <= f <= a1 for a0, a1 in cut.available)]
            if lost:
                err.append(f"{s['id']}: needs source frames that do not exist: {lost[0]} to {lost[-1]} ({len(lost)} frames)")
    if not cut.size and any(s["window"] for s in sh):
        note.append("no frame size given (\"size\" in the file or --size WxH), so framings were not checked against the frame")

    for a, b in zip(sh, sh[1:]):
        at = t(b["o0"])
        (_, a_end), (b_start, b_end) = _ends(a), _ends(b)
        runs_on = b["from"] == a["to"]
        if _close(a_end) and not _close(b_start):
            err.append(f"{a['id']} -> {b['id']} at {at}: cuts back from a close-up ({a_end[2]:.3g}x) to the whole frame. "
                       f"Put an eased pull-back between them: window {list(a_end)} to the whole frame, \"ease\": true, with time running on")
        elif _close(a_end) and _close(b_start):
            if not _same(a_end, b_start):
                err.append(f"{a['id']} -> {b['id']} at {at}: the framing jumps from {tuple(a_end)} to {tuple(b_start)}")
            if not runs_on:
                err.append(f"{a['id']} -> {b['id']} at {at}: time skips ({a['to']} to {b['from']}) inside a close-up, so everything moving jumps while the framing stays")
        elif not runs_on:
            what = "a cut into a closer framing" if _close(b_start) else "a cut in the whole frame"
            if not _close(b_start) and 0 < b["from"] - a["to"] < fps:
                warn.append(f"{a['id']} -> {b['id']} at {at}: skips only {b['from'] - a['to']} frames in the same whole-frame framing, which reads as a stutter. "
                            "Let the first shot run on to where the second starts, or skip more than a second")
            note.append(f"{a['id']} -> {b['id']} at {at}: {what}, skipping source frames {a['to']} to {b['from']}"
                        if b["from"] > a["to"] else f"{a['id']} -> {b['id']} at {at}: {what}, going back to source frame {b['from']}")
        if _close(b_start) and not _close(b_end):                       # b is a pull-back
            if not runs_on:
                err.append(f"{b['id']} at {at}: a pull-back must carry on from the shot before it (source frame {a['to']}), not start at {b['from']}")
            if not b.get("ease"):
                warn.append(f"{b['id']} at {at}: a pull-back with no ease starts and stops abruptly")
            if b["n"] / fps < min_pull:
                warn.append(f"{b['id']} at {at}: a pull-back of {b['n'] / fps:.2f} s reads as a snap; about 1.3 s worked")
            if _close(_ends(a)[0]) and not _same(_ends(a)[0], a_end) and not a.get("ease"):
                warn.append(f"{a['id']} -> {b['id']} at {at}: the drift is still moving when the pull-back starts from rest. Give {a['id']} \"ease\": \"out\" so it settles first")
            if a["window"] and not _close(_ends(a)[0]) and _close(a_end):       # a is a push-in
                warn.append(f"{a['id']} -> {b['id']} at {at}: the push-in reverses at once; hold at the closest framing for a second or more before pulling back")
    for a, b in zip(sh, sh[1:]):
        (a_start, a_end) = _ends(a)
        if _close(a_start) and not _close(a_end) and b["from"] != a["to"]:
            err.append(f"{a['id']} -> {b['id']} at {t(b['o0'])}: the pull-back lands on a different moment (source {a['to']} then {b['from']}), so the picture jumps as the move ends")

    for a, b, c in zip(sh, sh[1:], sh[2:]):
        if a["window"] and not _close(_ends(a)[0]) and _close(_ends(a)[1]) and _same(*_ends(b)) and _close(_ends(c)[0]) and not _close(_ends(c)[1]) and b["n"] / fps < 1.0:
            warn.append(f"{b['id']} at {t(b['o0'])}: the hold between the push-in and the pull-back is {b['n'] / fps:.1f} s; under a second it still reads as reversing at once (1.5 s worked)")

    ex = excursions(cut)
    for (i0, i1) in ex:
        n = sum(s["n"] for s in sh[i0:i1 + 1])
        if n / fps < min_look:
            warn.append(f"{sh[i0]['id']} at {t(sh[i0]['o0'])}: this closer look lasts {n / fps:.1f} s in all; under {min_look:g} s reads as a blip")
    for (_, a1), (b0, _) in zip(ex, ex[1:]):
        rest = sum(s["n"] for s in sh[a1 + 1:b0])
        if rest / fps < min_rest:
            warn.append(f"between {sh[a1]['id']} and {sh[b0]['id']} the camera rests on the whole frame for {rest / fps:.1f} s; under {min_rest:g} s it reads as never resting")
    if ex and cut.total:
        per_min = len(ex) * 60 * fps / cut.total
        away = sum(s["n"] for i0, i1 in ex for s in sh[i0:i1 + 1])
        note.append(f"{len(ex)} closer looks in {t(cut.total)} ({per_min:.1f} a minute); the camera is away from the whole frame {100 * away / cut.total:.0f}% of the time")
        if per_min > max_moves_per_min:
            warn.append(f"{per_min:.1f} closer looks a minute; above about {max_moves_per_min:g} the camera reads as never at rest. Cut the number of moves, not their length")

    try:
        caps = sorted(cut.captions(), key=lambda c: c["start"])
    except KeyError as e:
        err.append(f"a caption is anchored to a shot that does not exist: {e}")
        caps = []
    for c in caps:
        name = repr(c.get("text", "")[:40])
        if c["start"] < 0 or c["end"] > cut.total:
            err.append(f"caption {name} runs {t(c['start'])} to {t(c['end'])}, outside the film ({t(cut.total)})")
            continue
        zmax = max((cut.window_at(j) or (0, 0, 1.0))[2] for j in range(c["start"], c["end"]))
        if zmax > caption_max_zoom:
            warn.append(f"caption {name} ({t(c['start'])} to {t(c['end'])}) is on screen while the framing is at {zmax:.2f}x; over a close-up it sits on the picture. Start it once the pull-back is nearly out")
    for a, b in zip(caps, caps[1:]):
        if b["start"] < a["end"]:
            err.append(f"captions {a.get('text', '')[:30]!r} and {b.get('text', '')[:30]!r} overlap ({t(b['start'])} to {t(a['end'])})")
    return err, warn, note


def show(cut):
    fps = cut.fps
    print(f"{cut.total} frames, {cut.total / fps:.2f} s at {fps} fps" + (f", {cut.size[0]}x{cut.size[1]}" if cut.size else ""))
    print(f"{'shot':<16}{'on screen':>18}{'length':>9}  {'source frames':<16}{'speed':<7}framing")
    for s in cut.shots:
        print(f"{s['id']:<16}{s['o0'] / fps:>8.1f} to {(s['o0'] + s['n']) / fps:>5.1f}{s['n'] / fps:>8.1f}s  {str(s['from']) + '-' + str(s['to']):<16}{str(s['speed']) + 'x':<7}{kind(s)}")
    ex = excursions(cut)
    if ex:
        rests = [sum(s["n"] for s in cut.shots[a1 + 1:b0]) / fps for (_, a1), (b0, _) in zip(ex, ex[1:])]
        print(f"{len(ex)} closer looks; rest on the whole frame between them: " + (", ".join(f"{r:.1f} s" for r in rests) or "n/a")
              + f"; before the first {cut.shots[ex[0][0]]['o0'] / fps:.1f} s, after the last {(cut.total - cut.shots[ex[-1][1]]['o0'] - cut.shots[ex[-1][1]]['n']) / fps:.1f} s")
    caps = cut.captions()
    if caps:
        print("captions:")
        for c in caps:
            print(f"  {c['start'] / fps:>6.1f} to {c['end'] / fps:>5.1f} s  {c.get('text', '')}")


def _ranges(frames):
    out = []
    for f in sorted(frames):
        if out and f == out[-1][1] + 1:
            out[-1][1] = f
        else:
            out.append([f, f])
    return ", ".join(f"{a}-{b}" if b > a else str(a) for a, b in out) or "none"


def diff(old, new):
    """What a re-cut changed: where the two films first differ, the source frames newly needed, and every caption's move."""
    fps = new.fps
    print(f"length: {old.total / fps:.2f} s ({old.total} frames) -> {new.total / fps:.2f} s ({new.total} frames)")
    same = 0
    while same < min(old.total, new.total) and old.src_at(same)[1] == new.src_at(same)[1] and old.window_at(same) == new.window_at(same):
        same += 1
    if same == old.total == new.total:
        print("the two cuts show the same frames in the same framings throughout")
    else:
        print(f"identical for the first {same} frames ({same / fps:.1f} s)" + (f"; they first differ in shot {new.src_at(same)[0]['id']}" if same < new.total else ""))
    shown = lambda c: {f for s in c.shots for f in range(s["from"], s["to"], s["speed"])}  # noqa: E731
    a, b = shown(old), shown(new)
    print(f"source frames the new cut needs that the old one never showed: {_ranges(b - a)}")
    print(f"source frames no longer shown: {_ranges(a - b)}")
    oc = {c.get("text"): c for c in old.captions()}
    for c in new.captions():
        o = oc.pop(c.get("text"), None)
        where = f"{c['start'] / fps:.1f} to {c['end'] / fps:.1f} s, over source frame {new.src_at(min(c['start'], new.total - 1))[1]}"
        if o is None:
            print(f"caption added: {c.get('text')!r} at {where}")
        elif (o["start"], o["end"]) != (c["start"], c["end"]) or old.src_at(min(o["start"], old.total - 1))[1] != new.src_at(min(c["start"], new.total - 1))[1]:
            longer = (c["end"] - c["start"]) - (o["end"] - o["start"])
            print(f"caption moved: {c.get('text')!r} was {o['start'] / fps:.1f} to {o['end'] / fps:.1f} s over source frame {old.src_at(min(o['start'], old.total - 1))[1]}; now {where}"
                  + (f"; {abs(longer)} frames {'longer' if longer > 0 else 'shorter'}" if longer else ""))
    for text in oc:
        print(f"caption removed: {text!r}")


def selftest():
    """The properties a cut relies on, tested on a made-up picture."""
    import cv2
    import numpy as np
    size = (270, 480)
    rng = np.random.default_rng(1)
    ok = True

    def check(name, good):
        nonlocal ok
        ok = ok and good
        print(f"{'PASS' if good else 'FAIL'}  {name}")

    img = rng.random((size[1], size[0], 3)).astype(np.float32)
    check("a framing at zoom 1.0 is the whole frame exactly (same-size source)",
          float(np.abs(crop_zoom(img, (size[0] / 2, size[1] / 2, 1.0), size) - img).max()) == 0.0)
    big = rng.random((size[1] * 2, size[0] * 2, 3)).astype(np.float32)
    check("a framing at zoom 1.0 is the whole frame exactly (double-size source)",
          float(np.abs(crop_zoom(big, (size[0] / 2, size[1] / 2, 1.0), size) - cv2.resize(big, size, interpolation=cv2.INTER_AREA)).max()) == 0.0)
    check("a 2x framing of a double-size source copies its pixels (nothing enlarged)",
          float(np.abs(crop_zoom(big, (size[0] / 2, size[1] / 2, 2.0), size) - big[size[1] // 2:size[1] // 2 + size[1], size[0] // 2:size[0] // 2 + size[0]]).max()) == 0.0)
    good = {"fps": 30, "total_frames": 600, "size": list(size), "edit": [
        {"id": "wide", "from": 0, "to": 150}, {"id": "close", "from": 200, "to": 260, "window": [100, 200, 1.5], "window_to": [130, 200, 1.5], "ease": "out"},
        {"id": "pull", "from": 260, "to": 300, "window": [130, 200, 1.5], "window_to": [135, 240, 1.0], "ease": True}, {"id": "wide2", "from": 300, "to": 600}],
        "captions": [{"text": "one", "at": ["wide", 10], "for": 90}, {"text": "two", "at": ["wide2", 20], "for": 90}]}
    e, w, _ = validate(Cut(good))
    check("a cut that goes in by a cut and comes back by an eased pull-back has no errors", not e)
    c = Cut(good)
    check("the pull-back ends on the whole frame", c.window_at(c.shots[2]["o0"] + c.shots[2]["n"] - 1) == (135, 240, 1.0))
    bad = json.loads(json.dumps(good))
    del bad["edit"][2]
    bad["edit"][2]["from"] = 260
    e, _, _ = validate(Cut(bad))
    check("removing the pull-back is reported as a cut back from a close-up", any("cuts back" in x for x in e))
    bad = json.loads(json.dumps(good))
    bad["edit"][3]["from"] = 320
    e, _, _ = validate(Cut(bad))
    check("a pull-back that lands on a different moment is reported", any("lands on a different moment" in x for x in e))
    bad = json.loads(json.dumps(good))
    bad["edit"][2]["window_to"] = [100, 240, 1.0]
    e, _, _ = validate(Cut(bad))
    check("a zoom-1.0 framing that is off centre is reported", any("whole frame exactly" in x for x in e))
    bad = json.loads(json.dumps(good))
    bad["captions"][1] = {"text": "two", "at": ["close", 5], "for": 50}
    _, w, _ = validate(Cut(bad))
    check("a caption over a close-up is reported", any("sits on the picture" in x for x in w))
    return ok


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("command", choices=["show", "validate", "map", "diff", "pieces", "selftest"])
    ap.add_argument("file", nargs="?")
    ap.add_argument("other", nargs="?", help="diff: the new edit list (the first file is the old one)")
    ap.add_argument("--size", help="frame size of the film, WxH (overrides \"size\" in the file)")
    ap.add_argument("--strict", action="store_true", help="validate: count warnings as failures")
    ap.add_argument("--min-rest", type=float, default=3.0, help="validate: seconds on the whole frame between two closer looks")
    ap.add_argument("--caption-max-zoom", type=float, default=1.2, help="validate: closest framing a caption may be shown over")
    ap.add_argument("--out", type=int, help="map: a frame of the film as shown")
    ap.add_argument("--src", type=int, help="map: a source frame")
    ap.add_argument("--frames", type=int, default=210, help="pieces: frames in each piece")
    a = ap.parse_args()
    if a.command == "selftest":
        sys.exit(0 if selftest() else 1)
    if not a.file:
        ap.error("this command needs the edit list file")
    size = tuple(int(v) for v in a.size.lower().split("x")) if a.size else None
    cut = Cut.load(a.file, size)
    if a.command == "show":
        show(cut)
    elif a.command == "diff":
        if not a.other:
            ap.error("diff needs two files: the old edit list, then the new one")
        diff(cut, Cut.load(a.other, size))
    elif a.command == "map":
        if a.out is not None:
            s, n = cut.src_at(a.out)
            print(f"output frame {a.out} ({a.out / cut.fps:.2f} s): shot {s['id']}, source frame {n}, framing {cut.window_at(a.out) or 'whole frame'}")
        if a.src is not None:
            j = cut.out_frame(a.src)
            shown = j < cut.total and cut.src_at(j)[1] <= a.src < cut.src_at(j)[1] + cut.src_at(j)[0]["speed"]
            print(f"source frame {a.src}: " + (f"shown at output frame {j} ({j / cut.fps:.2f} s)" if shown else f"not shown; the next frame shown after it is output frame {j}"))
    elif a.command == "pieces":
        for k in range(0, cut.total, a.frames):
            print(f"{k}-{min(cut.total, k + a.frames) - 1}")
    elif a.command == "validate":
        err, warn, note = validate(cut, min_rest=a.min_rest, caption_max_zoom=a.caption_max_zoom)
        for tag, items in (("ERROR", err), ("WARNING", warn), ("note", note)):
            for x in items:
                print(f"{tag}: {x}")
        print(f"{len(err)} errors, {len(warn)} warnings; {cut.total} frames, {cut.total / cut.fps:.2f} s")
        sys.exit(1 if err or (a.strict and warn) else 0)


if __name__ == "__main__":
    main()
