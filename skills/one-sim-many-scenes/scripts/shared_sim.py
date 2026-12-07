"""One simulation shared by every scene of a film: the plan, the saved run, the
hand-over between scenes, and the checks. numpy and the standard library only,
so it runs in ordinary Python and inside Blender alike.

  python shared_sim.py plan --timeline timeline.json --scenes scenes/ --out plan.json   # the plan, from the scenes' own literals
  python shared_sim.py check run.npz --plan plan.json      # is the run fit to render from? exits 1 if not
  python shared_sim.py selftest                            # the checks pass a good run and fail six spoiled ones

THE PLAN (JSON): which scene is on screen when, and the room each leaves free.

  {"fps": 30, "frames": 900,
   "lead": 100, "ramp": 60, "min_shared": [90, 60, 40],        optional: how the room changes hands (see environment)
   "world": {...},                                             optional, for example_shoal.py: the container (its WORLD)
   "scenes": [
     {"id": "meadow", "first": 0, "last": 329,                 frames it is on screen, counting the dissolves either side
      "box": [60, 240, 40, 170, 140, 225],                     xmin, xmax, ymin, ymax, zmin, zmax the movers may roam
      "floor": [60, 110],                                      ground height at the front and at the back
      "obstacles": [[150, 120, 40, 150], [80, 60, 20, 200, 150]]},   x, y, radius, top (standing on the ground),
     ...]}                                                           or x, y, radius, top, bottom (hanging)

THE RUN (.npz), arrays with the frame as the first axis:
  pos (F, N, 3)   where each mover is         fwd (F, N, 3)   the way it points (unit vectors; optional)
  frame_start     the film frame of row 0     anything else the renderer needs (phase, bend ...)

Functions for your own code
  load_plan(file)                         the plan, checked
  build_plan(timeline, scenes_dir, ...)   the plan from a timeline of cut points and each scene script's literal
  cached(folder, name, version, inputs, make)   run make() once per distinct (version, inputs); load it after that
  environment(scenes, frames, lead, ramp, min_shared)   the room over time, easing through room common to both
                                          scenes around each change, and each scene's obstacle weight
  check(data, plan, ...)                  (lines to print, problems, things to look at in the built scene)
  read_literal(py_file, NAME)             a scene script's declared room, without importing the script
"""
import argparse
import ast
import hashlib
import json
import sys
from pathlib import Path

import numpy as np

LIMITS = {
    "max_step": 4.5,          # farthest a mover may travel in one frame (plan units): more is a jump
    "max_backward": 0.5,      # fastest it may move against its own heading, units per second
    "max_sideways_share": 0.10,   # share of moving samples that go more sideways than forward
    "max_inside_share": 0.03,     # share of samples inside a scene's own obstacles while it is on screen. Obstacles are
                                  # generous covers, so a brush with one is not a collision; the film's worst scene had 2.6%
    "max_inside_frames": 12,      # longest one mover may stay inside one obstacle, in frames. A brush lasts a few frames;
                                  # a mover caught in a rock at a change of scene stays for many, and the share above hides it
    "inside_depth": 10.0,         # deeper inside an obstacle than this for that long is a PROBLEM; shallower is a mover
                                  # skimming the rim of a cover, listed under LOOK AT for the test against the real geometry
    "max_outside_share": 0.25,    # share of samples outside the room the movers have at that moment, by more than `slack`.
                                  # The room is where movers want to be, not a wall, and they lag when it moves at a change
                                  # of scene (the film's worst scene had 11%). A large share means the run was made for
                                  # another plan, or the room changes hands too fast for the movers to follow
    "slack": 25.0,            # how far outside the room a mover may stray before it counts
    "min_pair": 0.0,          # closest two movers may come (0 = not checked)
}


# ------------------------------------------------------------------ the plan

def load_plan(path):
    try:
        plan = json.loads(Path(path).read_text(encoding="utf-8-sig"))
    except json.JSONDecodeError as e:
        sys.exit(f"{path} is not valid JSON: {e}")
    if "scenes" not in plan or not plan["scenes"]:
        sys.exit(f'{path} has no "scenes"')
    scenes = plan["scenes"]
    for s in scenes:
        for key in ("id", "first", "last", "box"):
            if key not in s:
                sys.exit(f'scene {s.get("id", "?")} has no "{key}"')
        if len(s["box"]) != 6 or not all(s["box"][2 * k] < s["box"][2 * k + 1] for k in range(3)):
            sys.exit(f'scene {s["id"]}: "box" must be xmin, xmax, ymin, ymax, zmin, zmax with each min below its max')
        s.setdefault("floor", [s["box"][4], s["box"][4]])
        s.setdefault("obstacles", [])
        for o in s["obstacles"]:
            if len(o) not in (4, 5):
                sys.exit(f'scene {s["id"]}: an obstacle is x, y, radius, top or x, y, radius, top, bottom')
        if s["last"] < s["first"]:
            sys.exit(f'scene {s["id"]}: last is before first')
    scenes.sort(key=lambda s: s["first"])
    plan.setdefault("fps", 30)
    plan.setdefault("lead", 100)
    plan.setdefault("ramp", 60)
    plan.setdefault("min_shared", [90.0, 60.0, 40.0])
    plan.setdefault("frames", max(s["last"] for s in scenes) + 1)
    return plan


def build_plan(timeline_file, scenes_dir, literal="SWIM", out=None):
    """The plan, from a timeline of cut points and the room each scene script declares.

    The timeline is JSON: {"fps": 30, "total_frames": 1200, "dissolve_frames": 30,
    "scenes": [{"id": "reef", "start": 0, "end": 320}, ...]} with start and end the
    cut points (end = the next scene's start) and each dissolve centred on its cut.
    A scene is then on screen from start - dissolve/2 to end + dissolve/2 - 1.
    Each scene's room is the top-level literal `SWIM = {"box": ..., "floor": ...,
    "obstacles": [...]}` in <scenes_dir>/<id>.py, read without importing the
    script. If your timeline has another shape, build the same dict yourself."""
    tl = json.loads(Path(timeline_file).read_text(encoding="utf-8-sig"))
    half = int(tl.get("dissolve_frames", 0)) // 2
    total = int(tl["total_frames"])
    scenes = []
    for s in tl["scenes"]:
        script = Path(scenes_dir) / f"{s['id']}.py"
        if not script.is_file():
            sys.exit(f"no scene script {script}")
        room = read_literal(script, literal)
        if room is None:
            sys.exit(f"{script} has no top-level {literal} = {{...}} literal")
        scenes.append({"id": s["id"], "first": max(int(s["start"]) - half, 0), "last": min(int(s["end"]) + half, total) - 1,
                       "box": list(room["box"]), "floor": list(room.get("floor", [room["box"][4]] * 2)),
                       "obstacles": [list(o) for o in room.get("obstacles", [])]})
    plan = {"fps": tl.get("fps", 30), "frames": total, "scenes": scenes}
    for key in ("lead", "ramp", "min_shared", "world"):
        if key in tl:
            plan[key] = tl[key]
    if out:
        Path(out).write_text(json.dumps(plan, indent=1) + "\n", encoding="utf-8")
    return plan


def read_literal(py_file, name, default=None):
    """The value of a top-level `NAME = <literal>` in a Python file, read without
    importing it. A scene script that needs a 3D program to import can still
    declare its room this way for the simulation to read."""
    for node in ast.parse(Path(py_file).read_text(encoding="utf-8-sig")).body:
        if isinstance(node, ast.Assign) and any(getattr(t, "id", None) == name for t in node.targets):
            v = node.value
            if isinstance(v, ast.Call) and getattr(v.func, "id", None) == "dict" and not v.args:
                return {k.arg: ast.literal_eval(k.value) for k in v.keywords}
            return ast.literal_eval(v)
    return default


# ------------------------------------------------------------------ the saved run

def cache_file(folder, name, version, inputs):
    """The file a run is saved in. Its name carries a hash of the model's
    version and of everything the run was computed from, so a run made by an
    older model, or for an earlier plan, is never loaded by mistake."""
    sig = json.dumps([version, inputs], sort_keys=True, default=str)
    return Path(folder) / f"{name}_{hashlib.sha1(sig.encode()).hexdigest()[:12]}.npz"


def cached(folder, name, version, inputs, make):
    """Return (arrays, file, made). make() is called only when no saved run
    matches this version and these inputs. Bump `version` in the model's file
    whenever the model's code changes: the inputs cannot know that it did.

    Beside the runs it keeps <name>_current.json, naming the run in use. When
    that changes it prints a NOTE: frames rendered from the earlier run belong
    to a different motion and cannot be mixed with frames from this one."""
    path = cache_file(folder, name, version, inputs)
    made = not path.is_file()
    if made:
        data = make()
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_name(path.stem + "_tmp.npz")
        np.savez_compressed(tmp, **data)
        tmp.replace(path)                 # never leave a half-written run under the real name
    else:
        data = dict(np.load(path))
    note = path.parent / f"{name}_current.json"
    before = None
    if note.is_file():
        try:
            before = json.loads(note.read_text(encoding="utf-8")).get("file")
        except (json.JSONDecodeError, OSError):
            before = None
    if before != path.name:
        if before:
            print(f"NOTE: the run in use changed from {before} to {path.name}. Frames rendered from the earlier run are from a different motion.", flush=True)
        import time
        note.write_text(json.dumps({"file": path.name, "version": version, "since": time.strftime("%Y-%m-%d %H:%M:%S")}, indent=1) + "\n", encoding="utf-8")
    return data, path, made


# ------------------------------------------------------------------ the hand-over between scenes

def _smooth(x):
    x = np.clip(x, 0.0, 1.0)
    return x * x * (3 - 2 * x)


def _shared(a, b, min_shared):
    """Room open in both scenes: the overlap of their boxes, axis by axis. Where
    they barely overlap the movers go to the next scene's room early (the
    current scene's obstacles are still in force, so they stay out of its set)."""
    box = []
    for k in range(3):
        lo, hi = max(a["box"][2 * k], b["box"][2 * k]), min(a["box"][2 * k + 1], b["box"][2 * k + 1])
        if hi - lo < min_shared[k]:
            lo, hi = b["box"][2 * k], b["box"][2 * k + 1]
        box += [lo, hi]
    return np.array(box + [max(a["floor"][0], b["floor"][0]), max(a["floor"][1], b["floor"][1])])


def environment(scenes, frames, lead=100, ramp=60, min_shared=(90.0, 60.0, 40.0)):
    """For each frame: the roaming box and floor (F, 8), and each scene's obstacle weight (F, S).

    `lead` frames before a scene appears the movers start easing, over `ramp`
    frames, into room that is open in both the current scene and the next. They
    stay there through the change and then ease out into the new scene's room.
    The next scene's obstacles are switched on at the same moment, before it is
    on screen. So nothing is caught inside a rock when the picture changes."""
    vec = lambda p: np.array(list(p["box"]) + list(p["floor"]), dtype=float)  # noqa: E731
    keys = [(-1.0e9, vec(scenes[0]))]
    for a, b in zip(scenes, scenes[1:]):
        both = _shared(a, b, min_shared)
        t0 = b["first"] - lead
        keys += [(t0, vec(a)), (t0 + ramp, both), (a["last"], both), (a["last"] + ramp, vec(b))]
    keys.append((1.0e9, keys[-1][1]))
    kf = np.array([k[0] for k in keys])
    kv = np.array([k[1] for k in keys])
    if (np.diff(kf) < 0).any():
        raise ValueError(f"lead ({lead}) and ramp ({ramp}) do not fit: a scene must be on screen for longer than lead frames, "
                         "and ramp may not exceed lead, or one hand-over would start before the last has finished")
    frames = np.asarray(frames, dtype=np.float64)
    i = np.clip(np.searchsorted(kf, frames, side="right") - 1, 0, len(kf) - 2)
    u = _smooth((frames - kf[i]) / np.maximum(kf[i + 1] - kf[i], 1e-9))[:, None]
    env = kv[i] * (1 - u) + kv[i + 1] * u
    wgt = np.zeros((len(frames), len(scenes)))
    for s, p in enumerate(scenes):
        on = np.ones(len(frames)) if s == 0 else _smooth((frames - (p["first"] - lead)) / ramp)
        wgt[:, s] = on * (1.0 - _smooth((frames - p["last"]) / 20.0))
    return env, wgt


# ------------------------------------------------------------------ the checks

def check(data, plan, limits=None):
    """Is this run fit to render from? Returns (lines, problems, look_at).

    The run is one continuous motion (no jump anywhere, least of all at a change
    of scene), it covers the film, every mover goes the way it points, and in
    each scene the movers keep to the room that scene declared and out of its
    obstacles."""
    L = dict(LIMITS)
    L.update(limits or {})
    fps = plan.get("fps", 30)
    pos = np.asarray(data["pos"], dtype=np.float64)
    f0 = int(data["frame_start"]) if "frame_start" in data else 0
    lines, bad, look = [], [], []
    if pos.ndim != 3 or pos.shape[2] != 3:
        return ["pos must have the shape (frames, movers, 3)"], ["the run's pos array has the wrong shape"], []
    F, N = pos.shape[:2]
    lines.append(f"one run of {N} movers, film frames {f0}..{f0 + F - 1}")
    if not np.isfinite(pos).all():
        bad.append("the run contains values that are not numbers")
        return lines, bad, look
    if f0 + F < plan["frames"]:
        bad.append(f"the run ends at frame {f0 + F - 1} but the film has {plan['frames']} frames")
    if f0 > min(s["first"] for s in plan["scenes"]):
        bad.append(f"the run starts at frame {f0}, after the first scene is on screen")

    d = np.diff(pos, axis=0)
    step = np.linalg.norm(d, axis=2)
    if step.size:
        k = np.unravel_index(int(step.argmax()), step.shape)
        lines.append(f"largest move in one frame {step.max():.2f} (mover {k[1]}, frame {f0 + k[0]}); median {np.median(step):.2f}")
        if step.max() > L["max_step"]:
            bad.append(f"mover {k[1]} jumps {step.max():.1f} in one frame at frame {f0 + k[0]} (limit {L['max_step']})")
        for s in plan["scenes"][1:]:
            j = s["first"] - f0
            if 1 <= j < F:
                lines.append(f"at the change into {s['id']} (frame {s['first']}): largest move {step[j - 1].max():.2f}")

    if "fwd" in data and step.size:
        fwd = np.asarray(data["fwd"], dtype=np.float64)[:-1]
        along = np.sum(d * fwd, axis=2) * fps
        side = np.linalg.norm(d * fps - along[..., None] * fwd, axis=2)
        moving = step * fps > 1.0
        share = float((side[moving] > np.abs(along[moving])).mean()) if moving.any() else 0.0
        lines.append(f"slowest motion along a mover's own heading {along.min():.2f} per second; "
                     f"{100 * share:.1f}% of moving samples go more sideways than forward")
        if along.min() < -L["max_backward"]:
            k = np.unravel_index(int(along.argmin()), along.shape)
            bad.append(f"mover {k[1]} moves backward at {-along.min():.1f} per second at frame {f0 + k[0]} (it must go the way it points)")
        if share > L["max_sideways_share"]:
            bad.append(f"{100 * share:.0f}% of moving samples slide sideways (limit {100 * L['max_sideways_share']:.0f}%)")
    else:
        lines.append("no fwd array: cannot check that movers go the way they point")

    if L["min_pair"] > 0 and N > 1:
        D = np.linalg.norm(pos[:, :, None, :] - pos[:, None, :, :], axis=3) + np.eye(N) * 1e9
        lines.append(f"closest two movers come {D.min():.1f}")
        if D.min() < L["min_pair"]:
            bad.append(f"two movers come within {D.min():.1f} of each other (limit {L['min_pair']})")

    # The room the movers have at each frame: a scene's own box, or around a
    # change of scene the room common to both (they leave a scene's box early on purpose).
    env, _ = environment(plan["scenes"], f0 + np.arange(F), plan.get("lead", 100), plan.get("ramp", 60), plan.get("min_shared", (90.0, 60.0, 40.0)))
    for s in plan["scenes"]:
        a, b = max(s["first"] - f0, 0), min(s["last"] + 1 - f0, F)
        if b <= a:
            bad.append(f"{s['id']}: the run has no frames while this scene is on screen")
            continue
        p = pos[a:b]
        room = env[a:b]
        inside = 0
        # Longest stay of one mover inside one obstacle, at any depth and deeper than
        # inside_depth: (frames, mover, first frame, obstacle, deepest it went).
        stay, deep = (0, None, None, None, 0.0), (0, None, None, None, 0.0)
        for oi, o in enumerate(s["obstacles"]):
            o = tuple(o) + (-1.0e9,) * (5 - len(o))
            dist = np.linalg.norm(p[..., :2] - np.array(o[:2]), axis=2)
            depth = np.minimum(o[2] - dist, np.minimum(o[3] - p[..., 2], p[..., 2] - o[4]))
            inside += int((depth > 0).sum())
            for kind, m in (("any", depth > 0), ("deep", depth > L["inside_depth"])):
                if not m.any():
                    continue
                best = stay if kind == "any" else deep
                run = np.zeros(m.shape[1], dtype=int)
                for j in range(m.shape[0]):
                    run = np.where(m[j], run + 1, 0)
                    if run.max() > best[0]:
                        k = int(run.argmax())
                        n = int(run.max())
                        best = (n, k, f0 + a + j - n + 1, oi, float(depth[j - n + 1:j + 1, k].max()))
                if kind == "any":
                    stay = best
                else:
                    deep = best
        out = ((p < room[:, None, [0, 2, 4]] - L["slack"]) | (p > room[:, None, [1, 3, 5]] + L["slack"])).any(axis=2)
        out0 = ((p < room[:, None, [0, 2, 4]]) | (p > room[:, None, [1, 3, 5]])).any(axis=2)
        lo, hi = p.reshape(-1, 3).min(axis=0), p.reshape(-1, 3).max(axis=0)
        in_share = inside / p[..., 0].size
        lines.append(f"{str(s['id']):14s} x {lo[0]:6.0f}..{hi[0]:6.0f}  y {lo[1]:6.0f}..{hi[1]:6.0f}  z {lo[2]:6.0f}..{hi[2]:6.0f}  "
                     f"inside its obstacles {100 * in_share:.1f}% (longest stay {stay[0]} frames)  "
                     f"outside its room {100 * out0.mean():.0f}%, by more than {L['slack']:g}: {100 * out.mean():.1f}%")
        if in_share > L["max_inside_share"]:
            bad.append(f"{s['id']}: {100 * in_share:.0f}% of samples are inside the scene's own obstacles (limit {100 * L['max_inside_share']:.0f}%)")
        first_scene = s is plan["scenes"][0]
        for best, deeply in ((deep, True), (stay, False)):
            if best[0] <= L["max_inside_frames"] or (not deeply and deep[0] > L["max_inside_frames"]):
                continue
            o = s["obstacles"][best[3]]
            when = ("; that is at the change into this scene, so the room to change may be the one the scene before it declares"
                    if not first_scene and best[2] <= s["first"] + plan.get("lead", 100) else "")
            if deeply:
                bad.append(f"{s['id']}: mover {best[1]} is inside obstacle {best[3]} {o} for {best[0]} frames from frame {best[2]}, "
                           f"up to {best[4]:.0f} deep{when}")
            else:
                look.append(f"{s['id']}: mover {best[1]} skims obstacle {best[3]} {o} for {best[0]} frames from frame {best[2]}, at most "
                            f"{best[4]:.0f} inside it. If the obstacle is drawn generously this may clear the real thing: "
                            f"run the touch check over these frames in the built scene{when}")
        if out.mean() > L["max_outside_share"]:
            bad.append(f"{s['id']}: {100 * out.mean():.0f}% of samples are more than {L['slack']} outside the room the movers have at that moment")
    return lines, bad, look


# ------------------------------------------------------------------ self-test

def _good_run(plan, n=6, seed=1):
    """A simple run that should pass: each mover follows a smooth closed path inside the room, pointing along it."""
    env, _ = environment(plan["scenes"], np.arange(plan["frames"]))
    rng = np.random.default_rng(seed)
    t = np.arange(plan["frames"])[:, None] / plan["fps"]
    ph = rng.uniform(0, 2 * np.pi, (n, 3))
    per = rng.uniform(40, 70, (n, 3))
    centre = np.stack([(env[:, 0] + env[:, 1]) / 2, (env[:, 2] + env[:, 3]) / 2, (env[:, 4] + env[:, 5]) / 2], axis=1)
    half = np.stack([(env[:, 1] - env[:, 0]) / 2, (env[:, 3] - env[:, 2]) / 2, (env[:, 5] - env[:, 4]) / 2], axis=1)
    pos = centre[:, None, :] + half[:, None, :] * 0.35 * np.sin(2 * np.pi * t[..., None] / per + ph)
    fwd = np.gradient(pos, axis=0)
    fwd /= np.linalg.norm(fwd, axis=2, keepdims=True) + 1e-12
    return {"pos": pos.astype(np.float32), "fwd": fwd.astype(np.float32), "frame_start": np.array(0)}


def selftest():
    plan = {"fps": 30, "frames": 600, "scenes": [
        {"id": "one", "first": 0, "last": 329, "box": [60, 240, 40, 170, 140, 225], "floor": [60, 110], "obstacles": [[30, 30, 12, 120]]},
        {"id": "two", "first": 300, "last": 599, "box": [40, 200, 60, 200, 90, 200], "floor": [50, 90], "obstacles": []}]}
    good = _good_run(plan)

    def spoil(how):
        d = {k: np.array(v) for k, v in good.items()}
        if how == "jump":                      # the classic: a second simulation starts at the change of scene
            d["pos"][300:] += np.array([40.0, 0.0, 0.0], dtype=np.float32)
        elif how == "backward":
            d["fwd"][:, 2] *= -1.0
        elif how == "short":
            d["pos"], d["fwd"] = d["pos"][:400], d["fwd"][:400]
        elif how == "in a rock":
            plan2 = json.loads(json.dumps(plan))
            c = d["pos"][100:200, 0].mean(axis=0)
            plan2["scenes"][0]["obstacles"] = [[float(c[0]), float(c[1]), 60.0, 400.0]]
            return d, plan2
        elif how == "out of its room":
            d["pos"][..., 2] += 150.0
        elif how == "caught at a change":      # one mover inside the next scene's obstacle for a second, as it appears
            plan2 = json.loads(json.dumps(plan))
            c = d["pos"][315, 3]
            plan2["scenes"][1]["obstacles"] = [[float(c[0]), float(c[1]), 16.0, float(c[2]) + 16.0, float(c[2]) - 16.0]]
            return d, plan2
        return d, plan

    expect = {"jump": "jumps", "backward": "backward", "short": "the run ends", "in a rock": "inside the scene's own obstacles",
              "out of its room": "outside the room", "caught at a change": "is inside obstacle"}
    cases = [("a good run", good, plan, None)] + [(h, *spoil(h), expect[h]) for h in expect]
    ok = True
    for name, d, p, want in cases:
        _, bad, _ = check(d, p)
        hit = [b for b in bad if want and want in b]
        right = (not bad) if want is None else bool(hit)
        ok &= right
        print(f"{'ok  ' if right else 'WRONG'} {name:18s} {'passes' if not bad else 'fails: ' + (hit or bad)[0]}")
    print("self-test " + ("passed: the checks accept a good run and reject each spoiled one" if ok else "FAILED"))
    return 0 if ok else 1


# ------------------------------------------------------------------ commands

def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="command", required=True)
    c = sub.add_parser("check")
    c.add_argument("run")
    c.add_argument("--plan", required=True)
    for key, val in LIMITS.items():
        c.add_argument(f"--{key.replace('_', '-')}", type=float, default=None, help=f"default {val}")
    b = sub.add_parser("plan")
    b.add_argument("--timeline", required=True)
    b.add_argument("--scenes", required=True, help="folder of scene scripts named <scene id>.py")
    b.add_argument("--literal", default="SWIM")
    b.add_argument("--out", required=True)
    sub.add_parser("selftest")
    a = ap.parse_args()
    if a.command == "selftest":
        sys.exit(selftest())
    if a.command == "plan":
        plan = build_plan(a.timeline, a.scenes, a.literal, a.out)
        for s in plan["scenes"]:
            print(f"{str(s['id']):14s} on screen {s['first']:5d}..{s['last']:5d}  box {s['box']}  {len(s['obstacles'])} obstacles")
        print(f"wrote {a.out}")
        return
    plan = load_plan(a.plan)
    if not Path(a.run).is_file():
        sys.exit(f"not found: {a.run}")
    data = dict(np.load(a.run))
    limits = {k: getattr(a, k) for k in LIMITS if getattr(a, k) is not None}
    lines, bad, look = check(data, plan, limits)
    print("\n".join(lines))
    if look:
        print("\nLOOK AT (not failures by themselves)")
        for item in look:
            print(f"  - {item}")
    if bad:
        print("\nPROBLEMS")
        for b in bad:
            print(f"  - {b}")
        sys.exit(1)
    print("\nno problems found: one continuous run, movers go the way they point, none caught in an obstacle. "
          "The test against the scenes' real geometry (the touch check) is still to do.")


if __name__ == "__main__":
    main()
