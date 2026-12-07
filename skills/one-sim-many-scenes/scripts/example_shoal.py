"""Worked example of one simulation shared by every scene: a shoal of small fish
in a tank whose contents change from scene to scene.

  python example_shoal.py --plan plan_example.json --cache cache/
  python shared_sim.py check cache/<the file it names> --plan plan_example.json

The plan says which scene is on screen when, and what water each scene leaves
open. The shoal is simulated once for the whole film and saved; every scene
poses its fish from that one run, so when the picture changes from one scene to
the next the fish are in the same place in both and carry straight on.

The model is a small boids system (keep apart, roughly agree, follow a shared
roaming target) with one rule that matters more than the rest: a fish can only
swim the way it points. It turns its body toward where it wants to be, no
faster than a fish can, and moves forward along its own heading. That is what
stops creatures sliding sideways or backward, which the eye catches at once.

Units are millimetres and seconds (x right, y away from the camera, z up); the
numbers are tuned for 30 mm fish in a 300 mm tank. For another subject scale
the lengths and speeds together, or use this file only as the pattern and
write the model the subject needs. The run is a pure function of the plan, the
constants and the seed, so any frame of any render can be reproduced.
"""
import argparse
import json
import math
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import shared_sim  # noqa: E402
from shared_sim import environment, _smooth  # noqa: E402,F401

FPS = 30
SUBSTEPS = 4
VERSION = 35     # bump whenever the model changes, so that saved runs are not reused
COUNT = 12       # fish in the shoal
SEED = 4
LEAD = 100       # frames before a scene appears that the shoal starts making room for it
RAMP = 60        # frames a change of water takes
STEER_T = 0.55   # seconds ahead a fish plans its course
TURN_RATE = 1.7  # fastest a cruising fish turns its body, rad/s (quicker in a dart)
PACE_MIN = 0.3   # a hovering fish barely creeps forward, mm/s; it never goes backward
HOVER = 2.0      # typical creep of a fish that is where it wants to be, mm/s
CONTENT = 8.5    # pull (mm/s) below which a fish leaves its heading alone
DEPTH_ROAM = 0.40  # share of the open depth the shoal's centre ranges over (its length: all of it)
SIDE_ON = 0.45   # how much of a wish to move toward or away from the camera a fish acts on (1 = all of it)
REST_TURN = 0.7  # how briskly an unhurried fish swings back to side-on, per second
HOLD = 5.0       # how firmly a fish keeps its course against a pull, as mm/s of pull
PITCH = 0.21     # most a fish may nose up or down, as rise over run (about 12 degrees)
MIN_SHARED = (90.0, 60.0, 40.0)     # least width (x, y, z) worth calling water common to two scenes
WORLD = {                            # the container: a 300 mm tank
    "soft_lo": (22.0, 22.0, 0.0), "soft_hi": (278.0, 278.0, 250.0),     # where the walls start to push back
    "hard_lo": (24.0, 18.0, 30.0), "hard_hi": (276.0, 282.0, 254.0),    # a fish's middle never passes these
    "depth": 300.0,                                                     # front to back, for the sloping floor
}


def simulate(plan, frame_start, frame_end, n=COUNT, seed=SEED,
             spread=(58.0, 45.0, 30.0), cruise=22.0, tour=(30.0, 26.0, 21.0), warmup_s=12.0, world=None,
             lead=LEAD, ramp=RAMP, min_shared=MIN_SHARED):
    """Simulate `n` fish for frames [frame_start, frame_end) of the film.

    plan       the scenes in film order, each a dict with first, last (frames on
               screen), box, floor, obstacles (see plan_example.json)
    world      the container, a dict that may override any key of WORLD
    spread     how loosely the fish sit around the shoal's centre
    cruise     typical speed in mm/s
    tour       periods (s) of the shoal centre's wander in x, y, z
    Returns a dict of arrays with first axis = frame:
      pos (F,N,3) mm, fwd (F,N,3) unit, speed (F,N), phase (F,N) rad,
      amp (F,N) 0..1, bend (F,N) -1..1, roll (F,N) rad
    """
    W = dict(WORLD)
    W.update(world or {})
    rng = np.random.default_rng(seed)
    spread0 = np.array(spread)
    tour = np.array(tour)
    tour_phase = rng.uniform(0, 2 * math.pi, 3)

    warm = int(round(warmup_s * FPS))
    F = frame_end - frame_start
    env_frames = np.arange(frame_start - warm, frame_end + 1)
    ENV, WGT = environment(plan, env_frames, lead, ramp, min_shared)
    obs, owner = [], []
    for s, p in enumerate(plan):
        for o in p["obstacles"]:
            obs.append(tuple(o) + (-1.0e9,) * (5 - len(o)))       # no bottom given: it stands on the bed
            owner.append(s)
    obs = np.array(obs, dtype=np.float64).reshape(-1, 5)
    owner = np.array(owner, dtype=np.int64)
    hanging = obs[:, 4] > -1.0e8
    mid = np.where(hanging, (obs[:, 3] + obs[:, 4]) / 2, -1.0e9)

    def water(e):
        centre = np.array([(e[0] + e[1]) / 2, (e[2] + e[3]) / 2, (e[4] + e[5]) / 2])
        half = np.array([(e[1] - e[0]) / 2, (e[3] - e[2]) / 2, (e[5] - e[4]) / 2])
        # In a shallow box the group tightens so that it still has room to travel:
        # depth is what shows the tank is three-dimensional.
        sp = np.minimum(spread0, half * np.array([0.8, 0.36, 0.8]))
        # The shoal ranges the length of the tank and only a little front to back, as
        # fish in a tank do: seen from the room they pass to and fro, side-on.
        return centre, np.maximum(half - sp * 0.9, 0.0) * np.array([1.0, DEPTH_ROAM, 1.0]), sp

    centre, roam, sp = water(ENV[0])
    # Each fish's place in the group. Real neons do not space themselves evenly:
    # they hang about in twos, threes and fours with gaps between, and the knots
    # slowly shift. So the fish belong to a few sub-groups, each with its own
    # centre that breathes in and out, and each fish keeps its own distance.
    n_knots = max(2, n // 4)
    knot_c = np.clip(rng.normal(0, 0.85, (n_knots, 3)), -1.25, 1.25)
    knot_of = rng.choice(n_knots, n, p=np.arange(n_knots, 0, -1) / np.arange(n_knots, 0, -1).sum())
    own = rng.normal(0, 0.22, (n, 3))
    knot_T = rng.uniform(19.0, 37.0, (n_knots, 3))
    knot_ph = rng.uniform(0, 2 * math.pi, (n_knots, 3))
    personal = rng.uniform(15.0, 46.0, n)                 # how near this fish lets a neighbour come, mm
    reach = (personal[:, None] + personal[None, :]) / 2
    unit = np.clip(knot_c[knot_of] + own, -1.6, 1.6)
    P = centre + unit * sp + rng.normal(0, 4, (n, 3))
    V = rng.normal(0, 6, (n, 3)) * np.array([1, 1, 0.3])
    H = V / (np.linalg.norm(V, axis=1, keepdims=True) + 1e-6)
    phase = rng.uniform(0, 2 * math.pi, n)
    mood_ph = rng.uniform(0, 2 * math.pi, (n, 3))
    mood_T = rng.uniform(2.5, 7.0, (n, 3))
    wander_ph = rng.uniform(0, 2 * math.pi, (n, 3, 2))
    wander_T = rng.uniform(11.0, 23.0, (n, 3, 2))
    burst = np.zeros(n)
    pace = np.linalg.norm(V, axis=1)                      # speed along the heading, mm/s; never negative
    turn_side = rng.choice([-1.0, 1.0], n)                # which way this fish turns about when it must reverse
    calm = np.zeros((n, 3))                               # the pull on each fish, averaged over a moment
    drift = np.zeros((n, 3))                              # the velocity of each fish's place in the shoal
    goal_prev = None
    V = H * pace[:, None]
    lo, hi = np.array(W["soft_lo"], float), np.array(W["soft_hi"], float)
    HARD_LO, HARD_HI = np.array(W["hard_lo"], float), np.array(W["hard_hi"], float)   # a fish's middle never passes these

    dt = 1.0 / (FPS * SUBSTEPS)
    out = {k: np.zeros((F, n) + s, dtype=np.float32) for k, s in
           (("pos", (3,)), ("fwd", (3,)), ("speed", ()), ("phase", ()), ("amp", ()), ("bend", ()), ("roll", ()))}
    yaw_rate = np.zeros(n)
    t = frame_start / FPS - warmup_s
    total_steps = (warm + F) * SUBSTEPS
    first_out = warm * SUBSTEPS
    for step in range(total_steps):
        e = ENV[step // SUBSTEPS]
        centre, roam, sp = water(e)

        # where the shoal as a whole wants to be
        T = centre + roam * np.sin(2 * math.pi * t / tour + tour_phase)
        wander = np.mean(np.sin(2 * math.pi * t / wander_T + wander_ph), axis=2) * sp * 0.30
        knots = knot_c * (1.0 + 0.45 * np.sin(2 * math.pi * t / knot_T + knot_ph))
        unit = np.clip(knots[knot_of] + own, -1.6, 1.6)
        goal = T + unit * sp + wander
        # A fish's own spot never lies outside the scape's open water or inside
        # its hardscape; otherwise it would spend the shot pressed against a wall
        # or a rock, straining toward a place it cannot reach.
        goal = np.clip(goal, e[[0, 2, 4]], e[[1, 3, 5]])
        w = WGT[step // SUBSTEPS][owner] if len(owner) else np.zeros(0)
        act = w > 0
        if act.any():
            o, wa = obs[act], w[act]
            r = goal[:, None, :2] - o[None, :, :2]
            d = np.linalg.norm(r, axis=2) + 1e-6
            gz = goal[:, 2][:, None]
            inz = (gz < o[None, :, 3] + 10.0) & (gz > o[None, :, 4] - 10.0)
            push = np.clip(o[None, :, 2] + 26.0 - d, 0, None) * inz * wa[None, :]
            goal[:, :2] += np.sum(r / d[..., None] * push[..., None], axis=1)
            goal = np.clip(goal, e[[0, 2, 4]], e[[1, 3, 5]])
        # The place moves with the shoal. A fish that can only swim forward keeps
        # its place by swimming along with it, not by chasing it: so it is given
        # the velocity of its place (averaged over a moment) as well as the pull back to it.
        if goal_prev is None:
            goal_prev = goal.copy()
        drift += ((goal - goal_prev) / dt - drift) * min(1.0, dt / 0.40)
        goal_prev = goal.copy()
        A = (goal - P) * np.array([0.40, 0.55, 0.40])

        # neighbours: keep apart, roughly agree on direction
        D = P[:, None, :] - P[None, :, :]
        dist = np.linalg.norm(D, axis=2) + np.eye(n) * 1e6
        near = dist < reach
        A += np.sum(np.where(near[..., None], D / dist[..., None] * (reach - dist)[..., None] * 12.0, 0.0), axis=1)
        touching = dist < 20.0                     # bodies are 6 mm thick and 33 long: never through each other
        A += np.sum(np.where(touching[..., None], D / dist[..., None] * (20.0 - dist)[..., None] * 60.0, 0.0), axis=1)
        nb = dist < 75.0
        cnt = np.maximum(nb.sum(axis=1, keepdims=True), 1)
        A += (np.sum(np.where(nb[..., None], V[None, :, :], 0.0), axis=1) / cnt - V) * 1.3 * (nb.any(axis=1, keepdims=True))

        # soft walls, surface and floor
        floor = e[6] + (e[7] - e[6]) * np.clip(P[:, 1], 0.0, W["depth"]) / W["depth"]
        lo_i = np.column_stack([np.full(n, lo[0]), np.full(n, lo[1]), floor + 18.0])
        m = np.array([32.0, 22.0, 32.0])           # fish come nearer the front and back glass than the sides
        A += np.clip(lo_i + m - P, 0, None) * 9.0
        A -= np.clip(P - (hi - m), 0, None) * 9.0

        # hardscape of every scape that is on screen or about to be
        if act.any():
            r = P[:, None, :2] - o[None, :, :2]
            d = np.linalg.norm(r, axis=2) + 1e-6
            z = P[:, 2][:, None]
            vz = np.clip(np.minimum(o[None, :, 3] + 16.0 - z, z - (o[None, :, 4] - 16.0)) / 16.0, 0.0, 1.0)
            pen = np.clip(o[None, :, 2] + 20.0 - d, 0, None) * vz * wa[None, :]
            A[:, :2] += np.sum(r / d[..., None] * pen[..., None], axis=1) * 14.0
            away = np.where(hanging[act][None, :] & (z < mid[act][None, :]), -1.0, 1.0)   # under a hanging piece: go down
            A[:, 2] += np.sum(pen * away, axis=1) * 3.0

        # --- a fish can only swim the way it points ------------------------------------
        # Everything above is what the fish would like: A is the pull of its place
        # in the group, its neighbours, the glass and the hardscape. It cannot
        # simply drift that way. It turns its body toward where it wants to go, no
        # faster than a tetra can, and moves along its own heading only: forward,
        # slower through a hard turn, down to a hover when it is where it wants to
        # be, and never backward or sideways.
        mood = 0.5 + 0.5 * np.mean(np.sin(2 * math.pi * t / mood_T + mood_ph), axis=1)
        darting = rng.random(n) < 0.07 * dt
        burst = burst * math.exp(-dt / 0.45) + darting * rng.uniform(40, 75, n)
        A[:, 2] *= 0.35
        # A fish holds its course against small or passing pulls: what it responds
        # to is the pull averaged over a moment, set against the way it is facing.
        calm += (A - calm) * min(1.0, dt / 0.30)
        pull = drift + calm * STEER_T              # the velocity it would like: with its place, plus corrections
        Dv = H * HOLD + pull                       # set against the way it is already facing
        if darting.any():
            Dv = np.where(darting[:, None], Dv + rng.normal(0, 1, (n, 3)) * np.array([30.0, 30.0, 6.0]), Dv)
        Dv[:, 1] *= SIDE_ON                        # a strong preference for swimming across the tank, side-on to the room
        demand = np.linalg.norm(pull, axis=1)
        dvn = np.linalg.norm(Dv, axis=1)
        Dd = np.where(dvn[:, None] > 0.5, Dv / (dvn[:, None] + 1e-9), H)
        hxy = np.linalg.norm(Dd[:, :2], axis=1)
        flat = hxy < 0.2
        Dd[flat, :2] = H[flat, :2]
        hxy = np.maximum(np.linalg.norm(Dd[:, :2], axis=1), 1e-6)
        Dd[:, 2] = np.clip(Dd[:, 2], -PITCH * hxy, PITCH * hxy)     # tetras swim close to level
        Dd /= np.linalg.norm(Dd, axis=1, keepdims=True)

        cosang = np.clip(np.sum(H * Dd, axis=1), -1.0, 1.0)
        ang = np.arccos(cosang)
        perp = Dd - cosang[:, None] * H
        pn = np.linalg.norm(perp, axis=1)
        about = pn < 1e-4                          # wants to go straight back: turn about, to its own side
        if about.any():
            side = np.column_stack([-H[:, 1], H[:, 0], np.zeros(n)]) * turn_side[:, None]
            perp = np.where(about[:, None], side, perp)
            pn = np.where(about, np.linalg.norm(side, axis=1) + 1e-9, pn)
        # A fish that is near enough to where it wants to be does not fuss: it
        # holds its heading and hovers. Only a real pull makes it turn, lazily at
        # first and smartly when it is being left behind.
        urgency = np.clip((demand - CONTENT) / 20.0, 0.0, 1.0)
        turn = np.minimum(ang, TURN_RATE * urgency * (1.0 + burst / 35.0) * dt)
        Hn = H * np.cos(turn)[:, None] + perp / pn[:, None] * np.sin(turn)[:, None]
        # A fish with nothing pressing settles side-on to the length of the tank,
        # the way resting tetras hang in the water, turning gently on the spot.
        Hn[:, 0] += np.where(Hn[:, 0] >= 0, 1.0, -1.0) * REST_TURN * dt * (1.0 - urgency)
        hxy = np.maximum(np.linalg.norm(Hn[:, :2], axis=1), 1e-6)
        Hn[:, 2] = np.clip(Hn[:, 2], -PITCH * hxy, PITCH * hxy)
        Hn /= np.linalg.norm(Hn, axis=1, keepdims=True)

        # Pace: a content fish hovers, creeping forward; it swims when what it
        # wants lies ahead of it, as fast as its mood allows; it eases off through
        # a turn; a dart is a short burst on top.
        ahead = np.clip(np.sum(pull * Hn, axis=1), 0.0, None)
        want = np.minimum(HOVER * (0.4 + 1.2 * mood) + 1.15 * ahead, cruise * (1.2 + 1.3 * mood))
        want = want * (0.35 + 0.65 * np.clip((cosang + 0.2) / 1.2, 0.0, 1.0))
        want = want + burst
        pace += (want - pace) * min(1.0, dt / 0.35)
        pace = np.clip(pace, PACE_MIN, 110.0)
        V = Hn * pace[:, None]
        # the glass and the surface are hard limits whatever the fish intends
        P = np.clip(P + V * dt, HARD_LO, HARD_HI)
        speed = pace

        yaw_now = (H[:, 0] * Hn[:, 1] - H[:, 1] * Hn[:, 0]) / dt
        yaw_rate += (yaw_now - yaw_rate) * min(1.0, dt / 0.12)
        H = Hn
        phase += 2 * math.pi * (2.2 + 0.085 * speed) * dt
        t += dt

        k = step - first_out
        if k >= 0 and k % SUBSTEPS == 0:
            f = k // SUBSTEPS
            out["pos"][f] = P
            out["fwd"][f] = H
            out["speed"][f] = speed
            out["phase"][f] = phase
            out["amp"][f] = np.clip(0.18 + speed / 75.0, 0.15, 1.0)
            out["bend"][f] = np.clip(yaw_rate / 2.6, -1.0, 1.0)
            out["roll"][f] = np.clip(yaw_rate * 0.07, -0.25, 0.25)
    out["frame_start"] = np.array(frame_start)
    return out


def run(plan_file, cache_dir, count=COUNT, seed=SEED):
    """The shoal for this plan: loaded if it was made before with the same model, plan and settings, else simulated and saved."""
    plan = shared_sim.load_plan(plan_file)
    scenes = plan["scenes"]
    first, end = min(s["first"] for s in scenes), plan["frames"]
    hand = (plan["lead"], plan["ramp"], tuple(plan["min_shared"]))
    inputs = [count, seed, hand, first, end, scenes, plan.get("world")]
    data, path, made = shared_sim.cached(cache_dir, "shoal", VERSION, inputs,
                                         lambda: simulate(scenes, first, end, n=count, seed=seed, world=plan.get("world"),
                                                          lead=hand[0], ramp=hand[1], min_shared=hand[2]))
    return data, path, made


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--plan", required=True)
    ap.add_argument("--cache", required=True, help="folder for saved runs")
    ap.add_argument("--count", type=int, default=COUNT)
    ap.add_argument("--seed", type=int, default=SEED)
    a = ap.parse_args()
    import time
    t0 = time.time()
    data, path, made = run(a.plan, a.cache, a.count, a.seed)
    f0 = int(data["frame_start"])
    print(f"{'simulated' if made else 'loaded'} {path} in {time.time() - t0:.1f} s: {data['pos'].shape[1]} fish, "
          f"frames {f0}..{f0 + data['pos'].shape[0] - 1}")
    print(f"check it with: python \"{Path(__file__).resolve().parent / 'shared_sim.py'}\" check \"{path}\" --plan \"{a.plan}\"")
