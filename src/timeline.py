"""Things that depend on where we are in the film, shared by the Blender scene
and the compositor so the two can never disagree. Pure Python.

The awakening: after the light comes on, water rises through the empty tank
and the first scape is revealed beneath the surface as it climbs. The rise is
described in config/timeline.json on the `awakening` segment:
  "rise": [first_frame, last_frame], "level_from_mm": height the water starts at
"""
import json
from pathlib import Path

_TL = json.loads((Path(__file__).resolve().parent.parent / "config" / "timeline.json").read_text(encoding="utf-8"))
FULL_MM = 268.0


def _smooth(x):
    x = min(1.0, max(0.0, x))
    return x * x * (3 - 2 * x)


def _awakening():
    return next(s for s in _TL["segments"] if s["id"] == "awakening")


# Share of a transition over which one scape dissolves into the next. The shoal
# is the same in both (src/sim/school.py), so through the dissolve the fish hold
# their course while the scape changes around them.
MIX = (0.18, 0.82)


def visible(tl=None):
    """{scape id: (first, last)}: the frames each scape is on screen for, counting
    the part of the transitions on either side where it is still (or already) seen.
    These are the frames that must be rendered. Film order."""
    segs = (tl or _TL)["segments"]
    out = {}
    for i, s in enumerate(segs):
        if s["kind"] != "scape":
            continue
        first, last = s["start"], s["end"] - 1
        if i > 0 and segs[i - 1]["kind"] == "transition":
            t = segs[i - 1]
            first = t["rise"][0] if "rise" in t else t["start"] + int(MIX[0] * (t["end"] - t["start"])) - 1
        if i + 1 < len(segs) and segs[i + 1]["kind"] == "transition":
            t = segs[i + 1]
            last = t["start"] + int(MIX[1] * (t["end"] - t["start"])) + 1
        if i + 1 < len(segs) and segs[i + 1]["kind"] == "outro":
            last = segs[i + 1]["end"] - 1
        out[s["id"]] = (first, last)
    return out


def still_frame(scape_id):
    """The frame used for a scape's design still: two fifths of the way through its hold."""
    s = next(s for s in _TL["segments"] if s["id"] == scape_id)
    return int(s["start"] + 0.4 * (s["end"] - s["start"]))


def is_filling(scape_id):
    return _awakening().get("to") == scape_id


def water_level_mm(frame, scape_id):
    """Height of the water surface above the tank's outer base at this frame."""
    a = _awakening()
    if a.get("to") != scape_id or "rise" not in a:
        return FULL_MM
    f0, f1 = a["rise"]
    lo = a.get("level_from_mm", 39.0)
    # ease in, then a long gentle settle: fast through the middle, slowing as it nears the top
    p = (frame - f0) / (f1 - f0)
    p = _smooth(p) ** 0.85
    return lo + (FULL_MM - lo) * p


def turbulence(frame, scape_id):
    """Multiplier on the surface ripples: lively while the tank fills, calming afterwards."""
    a = _awakening()
    if a.get("to") != scape_id or "rise" not in a:
        return 1.0
    f0, f1 = a["rise"]
    if frame <= f0:
        return 3.2
    if frame <= f1:
        return 3.2
    return 1.0 + 2.2 * (1.0 - _smooth((frame - f1) / 75.0))


def arrival(frame, scape_id, index, count):
    """0..1 size of animal `index` of `count`: they appear one after another once the water is nearly in."""
    a = _awakening()
    if a.get("to") != scape_id or "rise" not in a:
        return 1.0
    f1 = a["rise"][1]
    start = f1 - 26 + (index * 37 % count) * (44.0 / max(count, 1))
    return _smooth((frame - start) / 16.0)


def plate_clear(frame):
    """0..1: how far the filmed plate has eased to the one without the lamp's clamp and cable.
    They leave inside the lamp's swell, just before the water arrives, so the water never
    has to hide them (the scene itself has none)."""
    a = _awakening()
    if frame is None or "rise" not in a:
        return 0.0
    f0 = a["rise"][0]
    return _smooth((frame - (f0 - 9)) / 14.0)


def lamp_pulse(frame):
    """0..1 extra glow from the lamp just before the water arrives."""
    a = _awakening()
    if "rise" not in a:
        return 0.0
    f0 = a["rise"][0]
    x = (frame - (f0 - 14)) / 30.0
    if x <= 0 or x >= 1:
        return 0.0
    return _smooth(x * 2) if x < 0.5 else _smooth((1 - x) * 2)


# --- the cut ---------------------------------------------------------------------
# Renders, the shoal and the camera move are all numbered in timeline frames, and
# stay that way. The film that is shown is a cut of those frames: config/timeline.json
# "edit" lists runs of timeline frames in the order they are shown, optionally
# faster (a whole-number speed) or through a closer framing. A cut from a wide
# run to a closer framing may skip time. The way back is never a cut: the camera
# eases out to the whole tank (a shot whose framing ends at zoom 1.0, which is the
# full frame) and time is continuous through it, so the fish never jump.

class Cut:
    """The film as shown, for one timeline (a dict as read from timeline.json)."""

    def __init__(self, tl=None):
        self.tl = tl or _TL
        shots = self.tl.get("edit") or [{"id": "all", "from": 0, "to": self.tl["total_frames"]}]
        self.shots, o = [], 0
        for s in shots:
            d = dict(s)
            d.setdefault("speed", 1)
            d.setdefault("window", None)
            d.setdefault("window_to", None)
            d["n"] = -(-(d["to"] - d["from"]) // d["speed"])
            d["o0"] = o
            o += d["n"]
            self.shots.append(d)
        self.total = o

    def src_at(self, j):
        """(shot, timeline frame) shown at output frame j."""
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
        if s.get("ease") == "out":                 # a drift that comes to rest, so the pull-back after it starts from stillness
            u = 1 - (1 - u) ** 2
        elif s.get("ease"):                        # a push-in or a pull-back: starts and settles gently
            u = _smooth(u)
        w0, w1 = s["window"], s["window_to"] or s["window"]
        return tuple(a + (b - a) * u for a, b in zip(w0, w1))

    def out_frame(self, n):
        """The output frame at which timeline frame n is shown; if n was cut out, the next frame shown after it."""
        for s in self.shots:
            if n < s["from"]:
                return s["o0"]
            if n < s["to"]:
                return s["o0"] + (n - s["from"]) // s["speed"]
        return self.total

    def captions(self):
        """Captions with start and end in output frames. A caption is placed either by
        "at": [shot id, frames into the shot] and "for": frames, or by timeline frames in "start"/"end"."""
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

    def on_screen(self):
        """{scape id: output frames in which it is seen}, counting the changes of scape on either side."""
        out = {}
        for sid, (first, last) in visible(self.tl).items():
            out[sid] = sum(len(range(max(s["from"], first), min(s["to"], last + 1), s["speed"]))
                           for s in self.shots if s["from"] <= last and s["to"] > first)
        return out


_cut = None


def _default():
    global _cut
    if _cut is None:
        _cut = Cut()
    return _cut


def edit():
    return _default().shots


def total_out():
    """Length of the film as shown, in frames."""
    return _default().total


def src_at(j):
    return _default().src_at(j)


def window_at(j):
    return _default().window_at(j)


def out_frame(n):
    return _default().out_frame(n)


def captions_out():
    return _default().captions()
